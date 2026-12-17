"""Existing Scrapy CrawlSpider with a small documented browser download middleware.

Scrapy owns all frontier scheduling, recursion, duplicate detection, scope,
depth and page limits. Playwright supplies rendered HTML from the already
authorized browser, one temporary tab per request. No custom crawler.
"""
import argparse, json, os, re, sys
from urllib.parse import urlsplit
from scrapy import signals
from scrapy.crawler import CrawlerProcess
from scrapy.http import HtmlResponse
from scrapy.linkextractors import LinkExtractor
from scrapy.spiders import CrawlSpider, Rule
from scrapy.exceptions import IgnoreRequest
from twisted.internet.threads import deferToThread

class ExistingBrowserMiddleware:
    @classmethod
    def from_crawler(cls,crawler):
        return cls(crawler.settings.get("IDA_BROWSER_ENDPOINT"),crawler.settings.get("IDA_SCOPE"))
    def __init__(self,endpoint,scope):
        self.endpoint=endpoint
        self.scope=scope.rstrip("/")
    def process_request(self,request,spider):
        return deferToThread(self.render,request)
    def render(self,request):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b=pw.chromium.connect_over_cdp(self.endpoint,timeout=30000)
            context=b.contexts[0]
            page=context.new_page()
            try:
                response=page.goto(request.url,wait_until="domcontentloaded",timeout=35000)
                page.wait_for_timeout(500)
                if not (page.url==self.scope or page.url.startswith(self.scope+"/") or page.url.startswith(self.scope+"?")):
                    raise IgnoreRequest("Redirected outside requested scope: "+page.url)
                if response is None:raise IgnoreRequest("No response")
                # Return rendered DOM to Scrapy's native CrawlSpider and LinkExtractor.
                return HtmlResponse(url=page.url,status=response.status,body=page.content().encode("utf-8"),encoding="utf-8",request=request)
            finally:
                page.close()

class WebsiteSpider(CrawlSpider):
    name="ida_discovery"
    def __init__(self,start,scope,*args,**kwargs):
        self.start_urls=[start]
        s=scope.rstrip("/")
        self.rules=(Rule(LinkExtractor(allow=(r"^"+re.escape(s)+r"(?:/|\?|$)",)),callback="page_record",follow=True,errback="page_error"),)
        super().__init__(*args,**kwargs)
    def parse_start_url(self,response,**kwargs):
        return self.page_record(response)
    def page_record(self,response):
        yield {"url":response.url,"status":response.status,"html":response.text}
    def page_error(self,failure):
        print("IDA_ISSUE "+json.dumps({"url":failure.request.url,"error":str(failure.value)}),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument("start");p.add_argument("scope");p.add_argument("endpoint");p.add_argument("--max-pages",type=int,default=1000);p.add_argument("--max-depth",type=int,default=50);args=p.parse_args()
    # Each invocation uses a fresh Scrapy process and native queue.
    settings={"IDA_BROWSER_ENDPOINT":args.endpoint,"IDA_SCOPE":args.scope,
              "DOWNLOADER_MIDDLEWARES":{"phase1.scrapy_discovery.ExistingBrowserMiddleware":50},
              "CONCURRENT_REQUESTS":1,"CONCURRENT_REQUESTS_PER_DOMAIN":1,
              "LOG_ENABLED":True,"LOG_LEVEL":"INFO","ROBOTSTXT_OBEY":False,"COOKIES_ENABLED":False,
              "DEPTH_LIMIT":args.max_depth,"CLOSESPIDER_PAGECOUNT":args.max_pages,
              "RETRY_TIMES":1,"TELNETCONSOLE_ENABLED":False}
    process=CrawlerProcess(settings)
    crawler=process.create_crawler(WebsiteSpider)
    def item_scraped(item,response,spider):
        print("IDA_PAGE "+json.dumps(dict(item)),flush=True)
    def spider_closed(spider,reason):
        print("IDA_DONE "+json.dumps({"reason":reason,"stats":{k:v for k,v in spider.crawler.stats.get_stats().items() if isinstance(v,(str,int,float,bool))}}),flush=True)
    crawler.signals.connect(item_scraped,signal=signals.item_scraped,weak=False)
    crawler.signals.connect(spider_closed,signal=signals.spider_closed,weak=False)
    process.crawl(crawler,start=args.start,scope=args.scope)
    process.start()
if __name__=="__main__":main()

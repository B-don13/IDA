"""Existing Scrapy CrawlSpider with a small documented browser download middleware.

Scrapy owns all frontier scheduling, recursion, duplicate detection, scope,
depth and page limits. Playwright supplies rendered HTML from the already
authorized browser, one temporary tab per request. No custom crawler.
"""
import argparse, asyncio, json, os, re, sys, threading, time
from urllib.parse import urlsplit
from scrapy import signals
from scrapy.crawler import CrawlerProcess
from scrapy.http import HtmlResponse, Request
from scrapy.linkextractors import LinkExtractor
from scrapy.spiders import CrawlSpider, Rule
from scrapy.exceptions import IgnoreRequest, CloseSpider
from .link_policy import is_resource_link, excluded_action
from twisted.internet.threads import deferToThread
from .readiness import wait_async
from .identity import logical_url, hash_route
from .dynamic_navigation import expand_async
from scrapy.utils.request import fingerprint
from .scope import inside, scope_pattern, course_alias_pattern, access_problem
from .curriculum import observed_course_aliases,observed_course_lesson_ids
from scrapy.downloadermiddlewares.retry import get_retry_request

class RouteFingerprinter:
    """Use Scrapy's native fingerprint, retaining only explicit SPA fragments."""
    def fingerprint(self,request):
        return fingerprint(request,keep_fragments=hash_route(request.url))

class ExistingBrowserMiddleware:
    @classmethod
    def from_crawler(cls,crawler):
        obj=cls(crawler.settings.get("IDA_BROWSER_ENDPOINT"),crawler.settings.get("IDA_SCOPE"))
        crawler.signals.connect(obj.close,signal=signals.spider_closed)
        return obj
    def __init__(self,endpoint,scope):
        self.endpoint=endpoint
        self.scope=scope.rstrip("/")
        self.loop=None; self.thread=None; self.pw=None; self.browser=None; self.page=None
    def process_request(self,request,spider):
        if spider.stop_requested.is_set():raise IgnoreRequest('Discovery stopped by user')
        self.stop_requested=spider.stop_requested
        self.include_images=spider.include_images
        self.lecture_aliases=set(spider.lecture_aliases)
        return deferToThread(self.render,request)
    def process_exception(self,request,exception,spider):
        if spider.stop_requested.is_set() or isinstance(exception,IgnoreRequest):return None
        retry=get_retry_request(request,spider=spider,reason=type(exception).__name__,max_retry_times=1)
        if retry is not None:
            print("IDA_RETRY "+json.dumps({"url":request.url,"error":str(exception)[:700]}),flush=True)
        if retry is None:
            print("IDA_ISSUE "+json.dumps({"url":request.url,"error":str(exception)[:1200],"depth":request.meta.get("depth",0)}),flush=True)
        return retry
    def render(self,request):
        # One Playwright connection per discovery, on its own subprocess-capable loop.
        if self.loop is None:
            self.loop=asyncio.ProactorEventLoop() if os.name=="nt" else asyncio.new_event_loop()
            self.thread=threading.Thread(target=self.loop.run_forever,daemon=True)
            self.thread.start()
        return asyncio.run_coroutine_threadsafe(self.render_async(request),self.loop).result()
    async def render_async(self,request):
        from playwright.async_api import async_playwright
        if self.browser is None or not self.browser.is_connected():
            if self.pw is not None:await self.pw.stop()
            self.pw=await async_playwright().start()
            self.browser=await self.pw.chromium.connect_over_cdp(self.endpoint,timeout=30000)
        context=self.browser.contexts[0]
        if self.page is None or self.page.is_closed():self.page=await context.new_page(background=True)
        page=self.page
        started=time.monotonic()
        observed=[]
        def on_response(response):
            try:
                kind=response.request.resource_type
                if kind=="image" and not getattr(self,"include_images",False):return
                if kind not in ("media","xhr","fetch","texttrack","other","document","image"):return
                content_type=response.headers.get("content-type","")
                disposition=response.headers.get("content-disposition","")
                if not content_type and not disposition:return
                from .observed import plausible_record
                # The tab is reused; record the initiating top-level URL NOW,
                # not whatever address the tab happens to have at render end.
                frame=response.request.frame
                if frame.page!=page:return
                while frame.parent_frame is not None:frame=frame.parent_frame
                item={"observed_top_url":logical_url(frame.url),"url":response.url,"status":response.status,
                      "content_type":content_type,"content_disposition":disposition,"request_type":kind}
                if plausible_record(item):observed.append(item)
            except Exception:pass
        page.on("response",on_response)
        try:
            # A reused tab navigating only by hash can return no response.
            # Reopen an explicit SPA route from its own URL, as capture does.
            if hash_route(request.url):await page.goto("about:blank")
            response=await page.goto(request.url,wait_until="domcontentloaded",timeout=35000)
            if response is None:raise IgnoreRequest("No response")
            problem=access_problem(request.url,page.url,response.status,await page.locator("input[type=password]").count()>0)
            if problem:raise IgnoreRequest(problem)
            if not inside(page.url,self.scope,self.lecture_aliases):
                raise IgnoreRequest("Redirected outside requested scope: "+page.url)
            content=await wait_async(page,request.url)
            if not inside(page.url,self.scope,self.lecture_aliases):
                raise IgnoreRequest("Rendered navigation left requested scope: "+page.url)
            accepted_source=logical_url(page.url)
            content,actions,notes=await expand_async(page,content,stopped=self.stop_requested.is_set)
            if logical_url(page.url)!=accepted_source:raise IgnoreRequest("Disclosure changed page address; not a reproducible additive navigation")
            request.meta["ida_navigation_actions"]=actions
            for note in notes:
                print("IDA_DYNAMIC "+json.dumps({"url":accepted_source,**note}),flush=True)
            matching_assets={v["url"]:v for v in observed
                             if v["observed_top_url"]==accepted_source}
            for asset in matching_assets.values():
                print("IDA_RESOURCE "+json.dumps({"page_url":accepted_source,**asset}),flush=True)
            print("IDA_TIMING "+json.dumps({"event":"page_rendered","url":request.url,"resolved_url":page.url,"duration_ms":round((time.monotonic()-started)*1000)}),flush=True)
            return HtmlResponse(url=logical_url(page.url),status=response.status,body=content.encode("utf-8"),encoding="utf-8",request=request)
        except Exception as exc:
            print("IDA_ATTEMPT "+json.dumps({"url":request.url,"error":f"{type(exc).__name__}: {str(exc)[:1200]}","depth":request.meta.get("depth",0),"observed_url":page.url,"observed_title":(await page.title()) if not page.is_closed() else ""}),flush=True)
            raise
        finally:
            page.remove_listener("response",on_response)  # No leakage to the next reused tab navigation.
    def close(self,spider,reason):
        if self.loop is not None:
            async def disconnect():
                if self.page is not None and not self.page.is_closed():await self.page.close()
                if self.pw is not None:await self.pw.stop()
                await self.loop.shutdown_asyncgens()
            try:asyncio.run_coroutine_threadsafe(disconnect(),self.loop).result(timeout=20)
            finally:
                self.loop.call_soon_threadsafe(self.loop.stop)
                self.thread.join(timeout=5)
                if not self.thread.is_alive():self.loop.close()

class WebsiteSpider(CrawlSpider):
    name="ida_discovery"
    def __init__(self,start,scope,stop_requested=None,seeds=None,known=None,exclude_terms=None,include_images=False,lecture_aliases=None,seed_depths=None,*args,**kwargs):
        self.start_urls=[logical_url(url) for url in (seeds or [start])]
        self.known=set(logical_url(url) for url in (known or []))
        self.seed_depths=seed_depths or {}
        self.start_url_set=set(self.start_urls)
        self.proposed_frontier={}
        self.visited_pages=set()
        self.stop_requested=stop_requested or threading.Event()
        self.include_images=bool(include_images)
        self.scope=scope
        self.lecture_aliases=set(lecture_aliases or ())
        self.advertised_lesson_ids=set()
        # Native Scrapy LinkExtractor deny expressions for owner-supplied literal terms.
        self.exclude_terms=[str(s).strip() for s in (exclude_terms or []) if str(s).strip()]
        allowed=[scope_pattern(scope)]
        alias_pattern=course_alias_pattern(scope)
        if alias_pattern:allowed.append(alias_pattern)
        self.rules=(Rule(LinkExtractor(allow=tuple(allowed),deny=tuple("(?i)"+re.escape(s) for s in self.exclude_terms)),callback="page_record",follow=True,errback="page_error",process_links="normalize_links",process_request="record_depth_candidate"),)
        super().__init__(*args,**kwargs)
    async def start(self):
        for url in sorted(self.start_urls,key=lambda u:self.seed_depths.get(u,0)):
            yield Request(url,dont_filter=True,meta={"depth":self.seed_depths.get(url,0)})
    def record_depth_candidate(self,request,response):
        url=logical_url(request.url)
        depth=response.meta.get("depth",0)+1
        limit=self.crawler.settings.getint("DEPTH_LIMIT")
        if url not in self.known and url not in self.visited_pages:
            old=self.proposed_frontier.get(url)
            if old is None or depth<old["depth"]:
                reason="Depth limit reached" if limit and depth>limit else "Not visited before discovery stopped"
                self.proposed_frontier[url]={"url":url,"depth":depth,"parent":response.url,"status":"deferred","reason":reason}
        request.meta["ida_parent"]=response.url
        return request
    def normalize_links(self,links):
        for link in links:
            from urllib.parse import urlsplit,urlunsplit
            u=urlsplit(link.url)
            if u.fragment and not hash_route(link.url):
                link.url=urlunsplit((u.scheme,u.netloc,u.path,u.query,""))
            else:link.url=logical_url(link.url)
        # Follow HTML pages only. Do not navigate download-labelled endpoints
        # that may redirect to attachments inside the owner's Chrome session.
        return [link for link in links if link.url not in self.known and link.url not in self.visited_pages and link.url not in self.start_url_set
                and inside(link.url,self.scope,self.lecture_aliases)
                and not excluded_action(link.url)
                and not is_resource_link(link.url,link.text)]
    def parse_start_url(self,response,**kwargs):
        return self.page_record(response)
    def page_record(self,response):
        if self.stop_requested.is_set():raise CloseSpider("ida_stopped")
        self.visited_pages.update((logical_url(response.url),logical_url(response.request.url)))
        aliases=observed_course_aliases(response.text,response.url,self.scope,self.lecture_aliases)
        new=aliases-self.lecture_aliases
        self.lecture_aliases.update(new)
        lesson_ids=observed_course_lesson_ids(response.text,response.url,self.scope,self.lecture_aliases)
        new_ids=lesson_ids-self.advertised_lesson_ids
        if new or new_ids:
            self.advertised_lesson_ids.update(new_ids)
            print("IDA_CURRICULUM "+json.dumps({"url":response.url,"aliases":sorted(new),"lesson_ids":sorted(new_ids,key=int)}),flush=True)
        yield {"url":response.url,"requested_url":response.request.url,"status":response.status,"depth":response.meta.get("depth",0),"html":response.text,"navigation_actions":response.meta.get("ida_navigation_actions",[])}
    def page_error(self,failure):
        print("IDA_ISSUE "+json.dumps({"url":failure.request.url,"error":str(failure.value),"depth":failure.request.meta.get("depth",0)}),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument("start");p.add_argument("scope");p.add_argument("endpoint");p.add_argument("--max-pages",type=int,default=1000);p.add_argument("--max-depth",type=int,default=50);p.add_argument("--seed-file");p.add_argument("--seed-depths");p.add_argument("--known-file");p.add_argument("--exclude-file");p.add_argument("--include-images",action="store_true");p.add_argument("--lecture-aliases");args=p.parse_args()
    # Each invocation uses a fresh Scrapy process and native queue.
    settings={"IDA_BROWSER_ENDPOINT":args.endpoint,"IDA_SCOPE":args.scope,
              "DOWNLOADER_MIDDLEWARES":{"phase1.scrapy_discovery.ExistingBrowserMiddleware":50},
              "REQUEST_FINGERPRINTER_CLASS":"phase1.scrapy_discovery.RouteFingerprinter",
              "CONCURRENT_REQUESTS":1,"CONCURRENT_REQUESTS_PER_DOMAIN":1,
              "LOG_ENABLED":True,"LOG_LEVEL":"INFO","ROBOTSTXT_OBEY":False,"COOKIES_ENABLED":False,
              "DEPTH_LIMIT":args.max_depth,"DEPTH_PRIORITY":1,
              "SCHEDULER_DISK_QUEUE":"scrapy.squeues.PickleFifoDiskQueue",
              "SCHEDULER_MEMORY_QUEUE":"scrapy.squeues.FifoMemoryQueue",
              "CLOSESPIDER_PAGECOUNT":args.max_pages,
              "RETRY_TIMES":1,"TELNETCONSOLE_ENABLED":False}
    process=CrawlerProcess(settings)
    crawler=process.create_crawler(WebsiteSpider)
    def item_scraped(item,response,spider):
        print("IDA_PAGE "+json.dumps(dict(item)),flush=True)
    scheduled={}
    visited=set()
    def request_scheduled(request,spider):
        url=logical_url(request.url)
        item={"url":url,"depth":request.meta.get("depth",0),"parent":request.meta.get("ida_parent",""),"status":"deferred","reason":"Not visited before discovery stopped"}
        if url not in scheduled or item["depth"]<scheduled[url]["depth"]:scheduled[url]=item
    def response_received(response,request,spider):
        visited.add(logical_url(request.url))
    def spider_closed(spider,reason):
        pending={u:v for u,v in scheduled.items() if u not in visited} if reason!="finished" or stop_requested.is_set() else {}
        if reason!="finished" or stop_requested.is_set():
            for u in spider.start_urls:
                if u not in visited:
                    pending.setdefault(u,{"url":u,"depth":spider.seed_depths.get(u,0),"parent":"","status":"deferred","reason":"Starting URL not visited before discovery stopped"})
        proposed={u:v for u,v in spider.proposed_frontier.items() if u not in visited and u not in spider.visited_pages and u not in spider.known}
        deferred={u:v for u,v in proposed.items() if v["reason"]=="Depth limit reached"}
        if reason!="finished" or stop_requested.is_set():
            for u,v in proposed.items():
                if u not in deferred and (u not in pending or v["depth"]<pending[u]["depth"]):
                    pending[u]=v
        frontier={**deferred,**pending}
        print("IDA_DONE "+json.dumps({"reason":reason,
            "pending_urls":sorted(pending),"frontier":list(frontier.values()),
            "depth_deferred_count":len(deferred),
            "stats":{k:v for k,v in spider.crawler.stats.get_stats().items() if isinstance(v,(str,int,float,bool))}}),flush=True)
    crawler.signals.connect(item_scraped,signal=signals.item_scraped,weak=False)
    crawler.signals.connect(spider_closed,signal=signals.spider_closed,weak=False)
    crawler.signals.connect(request_scheduled,signal=signals.request_scheduled,weak=False)
    crawler.signals.connect(response_received,signal=signals.response_received,weak=False)
    stop_requested=threading.Event()
    def stop_listener():
        # A raw pipe read avoids waiting on the text IO layer at interpreter exit.
        # The native crawler sees the same event in its spider and middleware,
        # independent of whether Twisted has started when the user clicks Stop.
        try:
            if os.read(sys.stdin.fileno(),64).strip()==b"STOP":
                stop_requested.set()
                print("IDA_STOP "+json.dumps({"requested":True}),flush=True)
        except (OSError,ValueError):pass
    threading.Thread(target=stop_listener,daemon=True).start()
    seeds=json.loads(open(args.seed_file,encoding="utf-8").read()) if args.seed_file else None
    depths=json.loads(open(args.seed_depths,encoding="utf-8").read()) if args.seed_depths else None
    known=json.loads(open(args.known_file,encoding="utf-8").read()) if args.known_file else None
    excluded=json.loads(open(args.exclude_file,encoding="utf-8").read()) if args.exclude_file else None
    aliases=json.loads(open(args.lecture_aliases,encoding="utf-8").read()) if args.lecture_aliases else None
    process.crawl(crawler,start=args.start,scope=args.scope,stop_requested=stop_requested,seeds=seeds,known=known,exclude_terms=excluded,include_images=args.include_images,lecture_aliases=aliases,seed_depths=depths)
    process.start()
if __name__=="__main__":main()


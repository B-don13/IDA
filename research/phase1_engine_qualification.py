import asyncio, hashlib, html, json, os, re, subprocess, tempfile, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy
from crawl4ai.deep_crawling.filters import FilterChain, URLPatternFilter

# Fictional lesson pages: nested paths, aliases, repeated tab titles, actual h3,
# runtime-inserted links and a srcdoc frame. No WGU data or real login.
N=6
def path(i): return f"/book/section-{(i-1)//2+1}/unit-{i}"
EXPECTED={path(i):i for i in range(1,N+1)}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,status,body,typ="text/html",headers=()):
        self.send_response(status)
        self.send_header("Content-Type",typ)
        self.send_header("Content-Length",str(len(body.encode())))
        for k,v in headers: self.send_header(k,v)
        self.end_headers(); self.wfile.write(body.encode())
    def do_GET(self):
        p=urlsplit(self.path).path
        if p=="/signin":
            return self.send(200,'<h1>Sign in</h1><form method="post"><button>Sign in</button></form>')
        if p=="/unrelated":
            return self.send(200,"<h1>Outside book</h1>")
        if p=="/image.svg":
            return self.send(200,'<svg xmlns="http://www.w3.org/2000/svg" width="30" height="20"><rect width="30" height="20" fill="blue"/></svg>',"image/svg+xml")
        if "fixture_session=authorized" not in self.headers.get("Cookie",""):
            return self.send(302,"",headers=[("Location","/signin")])
        if p in ("/book/first","/book/last"):
            return self.send(302,"",headers=[("Location",path(1 if p.endswith("first") else N))])
        if p not in EXPECTED: return self.send(404,"<h1>Missing</h1>")
        i=EXPECTED[p]; sec=(i-1)//2+1
        prev=f'<a href="{path(i-1)}">Previous</a>' if i>1 else ""
        nxt=f'<a href="{path(i+1)}">Next</a>' if i<N else ""
        # One hop exists only after a dynamic DOM update.
        if i==3:
            nxt=f'<span id="nav"></span><script>setTimeout(()=>document.querySelector("#nav").innerHTML={json.dumps(nxt)},100)</script>'
        frame=html.escape(f'<html><body><h2>Offline lesson {i}</h2><img src="{origin}/image.svg"><p>Frame content {i}</p></body></html>',quote=True)
        return self.send(200,f'''<!doctype html><html><head><title>Section {sec} - Textbook</title>
        <link rel="canonical" href="{origin}{p}"><style>body{{color:rgb(12,34,56)}}</style></head>
        <body><div class="unit"><h3>Unit {i} - Actual heading</h3><span class="section">Section {sec}</span></div>
        <iframe id="unit-iframe" srcdoc="{frame}"></iframe><img src="/image.svg">
        {prev}{nxt}<a href="/book/first">First</a><a href="/book/last">Last</a>
        <a href="/unrelated">Unrelated</a></body></html>''')
    def do_POST(self):
        self.send(302,"",headers=[("Set-Cookie","fixture_session=authorized; Path=/; HttpOnly"),("Location",path(3))])
server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
origin=f"http://127.0.0.1:{server.server_port}"
threading.Thread(target=server.serve_forever,daemon=True).start()
root=Path(os.environ["RUNNER_TEMP"])/"phase1-evidence"; root.mkdir(exist_ok=True)
profile=Path(tempfile.mkdtemp())/"chrome"
chrome=Path(os.environ["PROGRAMFILES"])/"Google/Chrome/Application/chrome.exe"
sf=Path(os.environ["RUNNER_TEMP"])/"single-file.exe"
proc=subprocess.Popen([str(chrome),"--headless=new",f"--user-data-dir={profile}","--remote-debugging-port=0","--no-first-run","--no-default-browser-check","about:blank"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
report={"fixture":"fictional six pages, three sections; isolated preauthenticated Chrome, not WGU or default profile"}
def record(key,value):
    report[key]=value
    print("CASE",key,json.dumps(value,sort_keys=True),flush=True)
    (root/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
def capture(url,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    r=subprocess.run([str(sf),url,str(dest),f"--browser-server={ep}","--browser-wait-delay=500"],capture_output=True,text=True,timeout=75)
    return {"exit":r.returncode,"exists":dest.exists(),"stderr":r.stderr[-500:]}
async def discovery():
    cfg=BrowserConfig(browser_mode="custom",cdp_url=ep,create_isolated_context=False,cdp_cleanup_on_close=False,verbose=False)
    strategy=BFSDeepCrawlStrategy(max_depth=8,max_pages=20,include_external=False,filter_chain=FilterChain([URLPatternFilter(patterns=r"^"+re.escape(origin)+r"/book/",use_glob=False)]))
    run=CrawlerRunConfig(cache_mode=CacheMode.BYPASS,deep_crawl_strategy=strategy,delay_before_return_html=.4,verbose=False)
    async with AsyncWebCrawler(config=cfg) as crawler:
        results=await crawler.arun(url=origin+path(3),config=run)
        rows=[]
        for r in results:
            soup=BeautifulSoup(r.html or "","html.parser")
            h=soup.select_one(".unit h3"); sec=soup.select_one(".section"); canon=soup.select_one("link[rel=canonical]")
            rows.append({"observed":r.url,"redirected":r.redirected_url,"status":r.status_code,"success":r.success,"canonical":urljoin(r.url,canon.get("href","")) if canon else None,"title":soup.title.get_text(strip=True) if soup.title else None,"heading":h.get_text(strip=True) if h else None,"section":sec.get_text(strip=True) if sec else None})
        return rows
try:
    for _ in range(100):
        if (profile/"DevToolsActivePort").exists(): break
        if proc.poll() is not None: raise RuntimeError("Chrome exited")
        time.sleep(.2)
    ep=f"http://127.0.0.1:{int((profile/'DevToolsActivePort').read_text().splitlines()[0])}"
    with sync_playwright() as pw:
        browser=pw.chromium.connect_over_cdp(ep); page=browser.contexts[0].new_page()
        page.goto(origin+path(3)); assert page.locator("h1").inner_text()=="Sign in"
        page.get_by_role("button",name="Sign in").click(); page.wait_for_url(origin+path(3))
        assert page.locator(".unit h3").inner_text()=="Unit 3 - Actual heading"
    rows=asyncio.run(discovery())
    unique={r["canonical"]:r for r in rows if r["success"] and r["canonical"] and r["heading"]}
    expected={origin+p for p in EXPECTED}
    record("crawl4ai",{"rows":rows,"missing":sorted(expected-set(unique)),"unexpected":sorted(set(unique)-expected),"count":len(unique),"browser_alive":proc.poll() is None})
    # Independent native SingleFile capture: use all six known addresses rather than discovery
    # results, so a discovery failure cannot hide capture qualification.
    direct=[]
    for p,i in EXPECTED.items():
        dest=root/"direct"/f"Section {(i-1)//2+1}"/f"Unit {i} - Actual heading.html"
        res=capture(origin+p,dest); direct.append({"i":i,"file":str(dest.relative_to(root)),**res})
    record("singlefile",direct)
    # Integration: use only actual discovered results, select 1, 3, 6, name by extracted heading.
    chosen={1,3,6}; selected=[]
    for url,row in unique.items():
        i=EXPECTED.get(urlsplit(url).path)
        if i not in chosen: continue
        dest=root/"integrated"/row["section"]/(row["heading"]+".html")
        res=capture(url,dest); selected.append({"i":i,"file":str(dest.relative_to(root)),**res})
    record("integrated_selected",selected)
    with sync_playwright() as pw:
        browser=pw.chromium.connect_over_cdp(ep); context=browser.new_context(offline=True)
        checks=[]
        for row in direct+selected:
            dest=root/row["file"]; i=row["i"]
            if not dest.exists(): continue
            page=context.new_page()
            try:
                page.goto(dest.as_uri(),wait_until="load",timeout=20000)
                h=page.locator(".unit h3").inner_text(timeout=3000)
                frame=page.frame_locator("#unit-iframe")
                f=frame.locator("h2").inner_text(timeout=3000)
                checks.append({"file":row["file"],"outer":h==f"Unit {i} - Actual heading","frame":f==f"Offline lesson {i}","outer_image":page.locator("img").first.evaluate("(i)=>i.complete&&i.naturalWidth>0"),"frame_image":frame.locator("img").evaluate("(i)=>i.complete&&i.naturalWidth>0"),"css":page.locator("body").evaluate("(e)=>getComputedStyle(e).color")=="rgb(12, 34, 56)","bytes":dest.stat().st_size,"sha256":hashlib.sha256(dest.read_bytes()).hexdigest()})
            except Exception as e: checks.append({"file":row["file"],"error":str(e)[:500]})
            finally: page.close()
        context.close()
        page=browser.contexts[0].new_page(); page.goto(origin+path(1))
        record("session_still_valid",page.locator(".unit h3").inner_text()=="Unit 1 - Actual heading")
    record("offline",checks)
    # Native SingleFile crawl: check whether prescoping by same origin alone also captures unrelated pages.
    native=root/"native-crawl"; native.mkdir()
    r=subprocess.run([str(sf),origin+path(3),f"--browser-server={ep}","--crawl-links=true","--crawl-inner-links-only=true","--crawl-max-depth=4","--browser-wait-delay=500","--filename-template={page-title}-{url-last-segment}.html"],cwd=native,capture_output=True,text=True,timeout=180)
    record("native_crawl",{"exit":r.returncode,"files":[p.name for p in native.rglob("*.html")],"stderr":r.stderr[-600:]})
except Exception as e:
    record("fatal",{"type":type(e).__name__,"error":str(e)[:2000]})
    raise
finally:
    proc.terminate()
    try: proc.wait(timeout=10)
    except subprocess.TimeoutExpired: proc.kill(); proc.wait()
    server.shutdown()

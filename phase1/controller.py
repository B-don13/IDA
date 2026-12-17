"""Thin orchestration: existing Crawl4AI, Chrome CDP and SingleFile extension."""
import asyncio
from dataclasses import asdict
from pathlib import Path
import os, re, time, tempfile, uuid
from urllib.parse import urlsplit
from lxml import html
from .metadata import extract, plan_paths
BRIDGE_ID="glicpbcdbgkdakcpgbakddnhojlhbjen"
SINGLEFILE_ID="mpiodijhokgodhhofbcjdecpffjipkle"

def browser_endpoint():
    # Chrome's user-enabled DevTools connection. No profile copying or browser launch.
    root=Path(os.environ.get("LOCALAPPDATA",""))/"Google/Chrome/User Data"
    try:
        port,path=(root/"DevToolsActivePort").read_text().splitlines()[:2]
        if not (0<int(port)<65536 and path.startswith("/devtools/browser/")):raise ValueError("invalid endpoint")
    except (OSError,ValueError) as e:
        raise RuntimeError("In your running Chrome, open chrome://inspect/#remote-debugging and enable remote debugging. Confirm the connection in Chrome when requested.") from e
    return f"ws://127.0.0.1:{port}{path}"

def default_scope(url):
    s=urlsplit(url)
    if s.scheme not in ("https","http") or not s.netloc:raise ValueError("Enter an HTTP or HTTPS page address.")
    match=re.match(r"(/learning/course/[^/]+)(?:/|$)",s.path)
    return f"{s.scheme}://{s.netloc}"+(match[1]+"/" if match else "/")

def inside(url,scope):
    u,s=urlsplit(url),urlsplit(scope)
    base=s.path.rstrip("/")
    return u.scheme==s.scheme and u.netloc==s.netloc and (not base or u.path==base or u.path.startswith(base+"/"))

async def discover_async(start,scope,endpoint,progress,stopped,max_pages=1000,max_depth=50):
    from crawl4ai import AsyncWebCrawler,BrowserConfig,CrawlerRunConfig,CacheMode
    from crawl4ai.deep_crawling import DFSDeepCrawlStrategy
    from crawl4ai.deep_crawling.filters import FilterChain,URLPatternFilter
    if not inside(start,scope): raise ValueError("Starting page must be within the scope.")
    s=scope.rstrip("/")
    pattern=r"^"+re.escape(s)+r"(?:/|\?|$)"
    strategy=DFSDeepCrawlStrategy(max_depth=max_depth,max_pages=max_pages,include_external=False,filter_chain=FilterChain([URLPatternFilter(patterns=pattern,use_glob=False)]),should_cancel=stopped)
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        browser=await pw.chromium.connect_over_cdp(endpoint,timeout=30000)
        context=browser.contexts[0]
        owned=await context.new_page()
        session=await context.new_cdp_session(owned)
        info=(await session.send("Target.getTargetInfo"))["targetInfo"]
        await session.detach()
        try:
            cfg=BrowserConfig(browser_mode="custom",cdp_url=endpoint,create_isolated_context=False,cdp_cleanup_on_close=True,verbose=False,browser_context_id=info.get("browserContextId"),target_id=info["targetId"])
            run=CrawlerRunConfig(cache_mode=CacheMode.BYPASS,deep_crawl_strategy=strategy,delay_before_return_html=.5,stream=True,semaphore_count=1,session_id="ida-"+uuid.uuid4().hex,verbose=False)
            pages={}; issues=[]
            async with AsyncWebCrawler(config=cfg) as crawler:
                async for r in await crawler.arun(url=start,config=run):
                    try:
                        final=r.redirected_url or r.url
                        if not r.success or not r.html or not inside(final,scope):
                            raise ValueError("Unavailable or redirected outside scope")
                        p=extract(r.html,final)
                        if not inside(p.url,scope):raise ValueError("Canonical URL outside scope")
                        d=html.fromstring(r.html)
                        if d.xpath('//input[@type="password"]'):raise ValueError("Login page; sign in normally and retry")
                        if not p.title and not p.heading:raise ValueError("No page title or heading")
                        pages.setdefault(p.url,p)
                        progress(f"Discovered {len(pages)} unique pages")
                    except Exception as exc:
                        issues.append(f"{r.url}: {exc}")
                        progress(f"Discovered {len(pages)} unique pages; {len(issues)} skipped")
        finally:
            if not owned.is_closed():await owned.close()
    return list(pages.values()),issues

def discover(start,scope,endpoint,progress=lambda s:None,stopped=lambda:False,**kw):
    return asyncio.run(discover_async(start,scope,endpoint,progress,stopped,**kw))

def verify(content,p):
    d=html.fromstring(content)
    captured=extract(content,p.url)
    if d.xpath('//input[@type="password"]'):raise ValueError("Capture appears to be a login page")
    if p.heading and captured.heading!=p.heading:raise ValueError("Captured heading differs from discovery")
    if p.title and captured.title!=p.title:raise ValueError("Captured title differs from discovery")
    if p.wgu:
        frame=d.xpath('string(//iframe[@id="unit-iframe"]/@srcdoc)')
        if not frame.strip():raise ValueError("Embedded lesson was not saved")
        inner=html.fromstring(frame)
        if len(inner.text_content().strip())<20 or inner.xpath('//input[@type="password"]'):
            raise ValueError("Embedded lesson is empty or a login form")
    return True

def capture(pages,paths,folder,endpoint,progress=lambda i,status:None,stopped=lambda:False,sf_id=SINGLEFILE_ID,timeout=240):
    from playwright.sync_api import sync_playwright
    results={}
    folder=Path(folder)
    with sync_playwright() as pw:
        browser=pw.chromium.connect_over_cdp(endpoint,timeout=30000)
        context=browser.contexts[0]
        bridge=context.new_page()
        try:
            bridge.goto(f"chrome-extension://{BRIDGE_ID}/bridge.html",wait_until="domcontentloaded",timeout=30000)
            if not bridge.evaluate("typeof window.idaCapture === 'function'"):
                raise RuntimeError("IDA SingleFile Connector is not installed in this Chrome profile")
            for i,(p,rel) in enumerate(zip(pages,paths)):
                if stopped():break
                dest=folder.joinpath(*rel.parts)
                page=None
                try:
                    if dest.exists():raise FileExistsError("Destination exists; choose another folder or filename")
                    progress(i,"Opening page")
                    # Playwright opens the already discovered address in the authenticated browser.
                    page=context.new_page()
                    marker="about:blank#ida-"+uuid.uuid4().hex
                    page.goto(marker)
                    tab_id=bridge.evaluate("url=>window.idaTabId(url)",marker)
                    page.goto(p.url,wait_until="domcontentloaded",timeout=45000)
                    page.wait_for_timeout(900)
                    if not inside(page.url,default_scope(p.url)):raise RuntimeError("Redirected outside course/site")
                    progress(i,"SingleFile capturing (approve permission in Chrome if prompted)")
                    bridge.evaluate("([tabId,id])=>{window.idaCapture(tabId,id);}",[tab_id,sf_id])
                    deadline=time.monotonic()+timeout
                    while time.monotonic()<deadline:
                        if bridge.evaluate("window.idaReceipt!==null"):break
                        if stopped():raise RuntimeError("Stopped")
                        bridge.wait_for_timeout(200)
                    else:raise TimeoutError("SingleFile response timed out")
                    receipt=bridge.evaluate("window.idaReceipt")
                    if not receipt["ok"]:raise RuntimeError(receipt["error"])
                    content=receipt["value"]["content"]
                    verify(content,p)
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    # Stage verified bytes, then move without overwriting any existing file.
                    fd,tmp=tempfile.mkstemp(prefix=".ida-",suffix=".tmp",dir=dest.parent)
                    try:
                        with os.fdopen(fd,"wb") as stream:stream.write(content.encode("utf-8"))
                        if os.name=="nt":os.rename(tmp,dest)
                        else:os.link(tmp,dest)
                    finally:
                        Path(tmp).unlink(missing_ok=True)
                    results[i]=(True,str(dest));progress(i,"Saved")
                except Exception as exc:
                    results[i]=(False,str(exc));progress(i,f"Failed: {exc}")
                finally:
                    if page:
                        try:page.close()
                        except Exception:pass
                    # Do not move to a new capture after timeout/cancel if the prior native capture may be running.
                    if stopped() or (i in results and "timed out" in results[i][1]):break
        finally:bridge.close()
        # Disconnect the Playwright client. Never shut down the owner's browser.
    return results

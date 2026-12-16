"""Research only: shared semantic discovery rules, actual public metadata reuse and open media.
No private accounts or protected media; research assertions kept independent.
"""
import re,json,time,hashlib,traceback,subprocess
from pathlib import Path
from urllib.parse import urlsplit,urldefrag
from threading import Thread
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from fixture_site import make_server
from advanced_probe import Server

OUT=Path("realworld-evidence").resolve();OUT.mkdir(exist_ok=True)
REPORT={"cases":[],"status":"FAIL"}
def run_case(name,fn):
    try:REPORT["cases"].append({"name":name,"pass":True,"detail":fn()})
    except Exception:REPORT["cases"].append({"name":name,"pass":False,"error":traceback.format_exc()})
def must(cond,msg):
    if not cond:raise AssertionError(msg)

def snapshot(page):
    return page.evaluate("""() => {
      const r=document.querySelector('main')||document.body;
      return {headings:[...r.querySelectorAll('h1,h2,h3')].map(x=>x.innerText),
      links:[...r.querySelectorAll('a[href]')].map(a=>a.href),
      media:[...r.querySelectorAll('video, audio')].map(m=>m.currentSrc),
      text:r.innerText.slice(0,16000)};
    }""")
def key(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
def settle(page,before):
    # Wait for observable change, then short quiet period. No network-idle dependency.
    start=time.monotonic();deadline=start+4;last=before;changed=False;quiet=start
    while time.monotonic()<deadline:
        page.wait_for_timeout(100);current=key(snapshot(page));now=time.monotonic()
        if current!=last:changed=True;quiet=now;last=current
        if changed and now-quiet>.35:return True
    return changed
def expand(page):
    root=page.locator("main") if page.locator("main").count()==1 else page.locator("body")
    used=set();actions=[]
    for _ in range(12):
        candidates=root.locator('details:not([open]) > summary, button[aria-expanded="false"][aria-controls]').all()
        candidates+=root.get_by_role("button",name=re.compile(r"^(load|show|view|see) more\b",re.I)).all()
        chosen=None
        for c in candidates:
            if not c.is_visible() or not c.is_enabled():continue
            label=c.inner_text().strip()
            if not label or label in used:continue
            chosen=(c,label);break
        if chosen is None:break
        c,label=chosen;used.add(label);before=key(snapshot(page));c.click(timeout=5000)
        actions.append({"name":label,"changed":settle(page,before)})
    return actions
def crawl(page,seed,scope):
    q=[seed];seen=set();records=[];scope=re.compile(scope);origin=urlsplit(seed).netloc
    while q and len(records)<20:
        u=q.pop(0)
        if u in seen:continue
        seen.add(u);r=page.goto(u,wait_until="load")
        if not r or not r.ok:continue
        actions=expand(page);s=snapshot(page)
        records.append({"url":page.url,"headings":s["headings"],"actions":actions})
        for raw in s["links"]:
            link=urldefrag(raw)[0];dest=urlsplit(link)
            if dest.netloc==origin and scope.search(dest.path) and link not in seen and link not in q:q.append(link)
    return records
def dynamic_fixture(browser,root):
    c=browser.new_context();page=c.new_page();page.goto(root+"/course/")
    page.get_by_label("Username").fill("ida-test");page.get_by_label("Password").fill("ida-test");page.get_by_role("button",name="Sign in").click();page.wait_for_url(root+"/course/")
    rows=crawl(page,root+"/course/",r"^/(?:course/|lesson/)")
    headings={h for r in rows for h in r["headings"]}
    must({"SELECT statement","WHERE clause","Inner joins"}.issubset(headings),"generic navigation missed lessons")
    must(any(x["changed"] for r in rows for x in r["actions"]),"no dynamic transition")
    c.close();return rows
def spa(browser,root):
    c=browser.new_context();page=c.new_page();page.goto(root+"/manual#alpha")
    results=[]
    for route in [page.url,*page.locator("a[href^='#']").evaluate_all("(els)=>els.map(e=>e.href)")]:
        if any(x["route"]==route for x in results):continue
        page.goto(route);tabs=page.get_by_role("tab").all_text_contents()
        for name in tabs:
            locator=page.get_by_role("tab",name=name,exact=True)
            if locator.count()!=1:continue
            before=key(snapshot(page));locator.click();settle(page,before);s=snapshot(page)
            results.append({"route":page.url,"action":{"role":"tab","name":name},"identity":key(s),"headings":s["headings"]})
    must(len(results)==4 and len({x["identity"] for x in results})==4,"missed distinct SPA states")
    r=results[-1];page.goto(r["route"]);page.get_by_role(r["action"]["role"],name=r["action"]["name"],exact=True).click()
    must(key(snapshot(page))==r["identity"],"recorded action failed")
    c.close();return results

def pick(page,selector):
    # Real click with generated selector candidates; test driver stands in for user.
    page.evaluate("""() => {window.idaPick=null;document.addEventListener('click',e=>{
       e.preventDefault();e.stopImmediatePropagation();let el=e.composedPath()[0];
       let tag=el.localName;let options=[];
       if(el.hasAttribute('datetime'))options.push(tag+'[datetime]');
       for(let a of el.attributes)if(a.name.startsWith('data-'))options.push(tag+'['+CSS.escape(a.name)+']');
       options.push(tag);
       for(let cl of el.classList)options.push(tag+'.'+CSS.escape(cl));
       if(el.id)options.push('#'+CSS.escape(el.id));
       window.idaPick={selector:options.find(x=>document.querySelectorAll(x).length===1)||null,tag,text:el.innerText};
    },{capture:true,once:true});}""")
    page.locator(selector).click(timeout=8000)
    return page.evaluate("window.idaPick")
def public_fields(browser):
    ctx=browser.new_context();page=ctx.new_page()
    urls=["https://developer.mozilla.org/en-US/docs/Web/HTML/Reference","https://developer.mozilla.org/en-US/docs/Web/HTML/Guides","https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/head"]
    page.goto(urls[0],wait_until="domcontentloaded",timeout=30000)
    must(page.locator("h1").count()==1 and page.locator("time[datetime]").count()==1,"expected visible heading/date on public sample")
    rules={"Subject":pick(page,"h1"),"Modified":pick(page,"time[datetime]")}
    must(all(x and x["selector"] for x in rules.values()),"visual picker failed")
    preset={k:{"selector":v["selector"],"mode":"attribute" if k=="Modified" else "text","attribute":"datetime" if k=="Modified" else None} for k,v in rules.items()}
    path=OUT/"public-preset.json";path.write_text(json.dumps(preset,indent=2));preset=json.loads(path.read_text())
    results=[]
    for url in urls:
        r=page.goto(url,wait_until="domcontentloaded",timeout=30000);must(r and r.ok,"public navigation failed")
        values={}
        for k,rule in preset.items():
            loc=page.locator(rule["selector"]);must(loc.count()==1,"ambiguous or missing rule: "+k)
            values[k]=loc.get_attribute(rule["attribute"]) if rule["mode"]=="attribute" else loc.inner_text()
        must(all(values.values()),"empty metadata")
        results.append({"url":page.url,"fields":values,"preview":values["Modified"][:10]+" - "+values["Subject"]+".html"})
    must(len({x["fields"]["Subject"] for x in results})==3,"headings did not vary")
    ctx.close();return {"preset":preset,"results":results}

def public_media(browser):
    ctx=browser.new_context();page=ctx.new_page()
    sources=["https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Audio_and_video_delivery/Adding_captions_and_subtitles_to_HTML5_video","https://iandevlin.github.io/mdn/video-player-with-captions/video-with-captions.html"]
    observed=[]
    for url in sources:
        try:
            r=page.goto(url,wait_until="domcontentloaded",timeout=30000)
            if not r or not r.ok:continue
            for frame in page.locator("iframe").all()[:10]:
                if frame.is_visible():
                    try:frame.scroll_into_view_if_needed(timeout=3000)
                    except Exception:pass
            page.wait_for_timeout(1200)
            for frame in page.frames:
                try:
                    data=frame.locator("video,audio").evaluate_all("""els=>els.map(m=>({src:m.currentSrc||m.src,sources:[...m.querySelectorAll('source[src]')].map(s=>({url:s.src,type:s.type})),tracks:[...m.querySelectorAll('track[src]')].map(t=>({url:t.src,lang:t.srclang,label:t.label}))}))""")
                    for item in data:
                        if item["tracks"] and (item["sources"] or item["src"]):observed.append({"page":page.url,"frame":frame.url,"media":item})
                except Exception:pass
            if observed:break
        except Exception:continue
    must(bool(observed),"no public embedded video with associated tracks observed")
    item=observed[0];m=item["media"];media=next((s["url"] for s in m["sources"] if s["type"]=="video/mp4" or s["url"].endswith(".mp4")),m["src"])
    must(media.startswith("https://"),"no normal HTTPS direct video")
    track=next((t for t in m["tracks"] if t["lang"]=="en"),m["tracks"][0])
    # Public open movie excerpt only; no bulk transfer. HEAD limits the research sample.
    head=ctx.request.head(media,timeout=20000);size=int(head.headers.get("content-length","0") or 0);ok=head.ok;head.dispose()
    must(ok and 0<size<40_000_000,"public sample unavailable or outside research size")
    r=ctx.request.get(media,timeout=30000);must(r.ok,"public video GET failed");raw=r.body();r.dispose()
    target=OUT/"open-movie-excerpt.mp4";target.write_bytes(raw)
    r=ctx.request.get(track["url"],timeout=20000);must(r.ok,"caption GET failed");vtt=r.body();r.dispose()
    must(vtt.decode("utf-8-sig").startswith("WEBVTT"),"invalid VTT")
    (OUT/"associated-caption.vtt").write_bytes(vtt)
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(target)]))
    kinds={x["codec_type"] for x in info["streams"]};duration=float(info["format"]["duration"])
    must({"video","audio"}.issubset(kinds) and duration>1,"not playable video/audio")
    subprocess.run(["ffmpeg","-v","error","-i",str(target),"-f","null","-"],check=True)
    ctx.close();return {"origin":item,"selected_caption":track,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"duration":duration,"streams":sorted(kinds),"attribution":"Sintel open movie excerpt, Blender Foundation, as presented in public MDN example; retain source/credit."}

def main():
    a=make_server();b=ThreadingHTTPServer(("127.0.0.1",0),Server)
    for s in [a,b]:Thread(target=s.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            run_case("generic semantic traversal of authenticated fixture",lambda:dynamic_fixture(browser,f"http://127.0.0.1:{a.server_port}"))
            run_case("shared role-based SPA action discovery and replay",lambda:spa(browser,f"http://127.0.0.1:{b.server_port}"))
            run_case("visual picker rules saved and reused on three real MDN pages",lambda:public_fields(browser))
            run_case("actual public embedded open media and associated caption",lambda:public_media(browser))
            browser.close()
    finally:
        for s in [a,b]:s.shutdown();s.server_close()
        REPORT["status"]="PASS" if len(REPORT["cases"])==4 and all(x["pass"] for x in REPORT["cases"]) else "PARTIAL"
        (OUT/"result.json").write_text(json.dumps(REPORT,indent=2),encoding="utf-8");print(json.dumps(REPORT,indent=2))
    return 0 if REPORT["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())

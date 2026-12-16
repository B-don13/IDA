"""IDA research only: prove cross-component session, dynamic discovery, metadata and acquisition seams.
Uses fictional fixture account; no production application or release.
"""
import hashlib, json, os, re, subprocess, sys, tempfile, traceback
from collections import deque
from http.cookiejar import Cookie
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit, urldefrag
import httpx
from playwright.sync_api import sync_playwright
from yt_dlp import YoutubeDL
from fixture_site import Site, BASE, html

OUT=Path("requirement-evidence").resolve()
OUT.mkdir(exist_ok=True)
REPORT={"checks":[],"status":"FAIL"}
BUNDLE=Path("research/capture.bundle.js").resolve()
def check(label,condition,detail=None):
    REPORT["checks"].append({"name":label,"pass":bool(condition),"detail":detail})
    if not condition: raise AssertionError(label)
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

# Extend existing site only where new evidence is required.
class ResearchSite(Site):
    failures=0
    def send(self,code,body=b"",mime="text/html; charset=utf-8",headers=None):
        if headers and "Set-Cookie" in headers:
            headers=dict(headers);headers["Set-Cookie"]+="; Max-Age=3600"
        return super().send(code,body,mime,headers)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/files/interrupted":
            if not self.authorized(): return self.send(302,headers={"Location":"/login"})
            data=(BASE/"notes-1.pdf").read_bytes()
            if ResearchSite.failures==0:
                ResearchSite.failures+=1
                self.send_response(200);self.send_header("Content-Type","application/pdf")
                self.send_header("Content-Length",str(len(data)));self.end_headers()
                self.wfile.write(data[:len(data)//2]);return
            return self.send(200,data,"application/pdf")
        if path=="/public/framed/":
            return self.send(200,html("Framed page","Framed example",'<iframe src="/public/reference/"></iframe>'))
        return super().do_GET()

def pick(page,selector):
    # A real click is the input; selector passed here solely by the automated test to mimic the user.
    page.evaluate("""() => {window.picked=null;document.addEventListener('click',e=>{
      e.preventDefault();e.stopImmediatePropagation();
      const el=e.composedPath()[0];const tag=el.localName;
      const candidates=[...el.attributes].filter(a=>a.name.startsWith('data-')).map(a=>tag+'['+CSS.escape(a.name)+']');
      if(el.id)candidates.push('#'+CSS.escape(el.id));
      for(const c of el.classList)candidates.push(tag+'.'+CSS.escape(c));
      candidates.push(tag);
      window.picked={selector:candidates.find(s=>document.querySelectorAll(s).length===1)||null,
        text:el.innerText,attributes:[...el.attributes].map(a=>a.name)};
    },{capture:true,once:true});}""")
    page.locator(selector).click()
    return page.evaluate("window.picked")

def discover(page,root):
    q=deque([root+"/course/"]);seen=set();rows=[];files=[]
    while q:
        url=q.popleft()
        if url in seen:continue
        seen.add(url)
        resp=page.goto(url,wait_until="load")
        if not resp or not resp.ok:raise RuntimeError("navigation failed")
        for s in page.locator("details:not([open]) > summary").all():
            if s.is_visible():s.click()
        for b in page.get_by_role("button",name=re.compile(r"^(load|show|view) more\b",re.I)).all():
            if b.is_visible():
                b.click()
                # Research fixture updates the DOM by removing the completed button.
                # Production will observe mutations and use a bounded settling policy.
                b.wait_for(state="detached",timeout=5000)
        data=page.evaluate("""() => ({title:document.title, heading:document.querySelector('h1')?.innerText,
            links:[...document.querySelectorAll('a[href]')].map(a=>({url:a.href,label:a.innerText})),
            media:[...document.querySelectorAll('video[src],audio[src],video source[src],audio source[src],track[src]')].map(e=>({url:e.src,tag:e.tagName,lang:e.srclang||''}))})""")
        rows.append({"url":page.url,"title":data["title"],"heading":data["heading"],"media":data["media"]})
        for item in data["links"]:
            u=urldefrag(item["url"])[0];p=urlsplit(u)
            # Explicit scope for this research scenario, not a universal site rule.
            if p.netloc!=urlsplit(root).netloc:continue
            if p.path.startswith(("/course/","/lesson/")):
                if u not in seen:q.append(u)
            elif p.path.startswith("/files/"):
                files.append({"url":u,"parent":page.url,"label":item["label"]})
    return rows,files

def set_cookies(jar,cookies):
    for c in cookies:
        expiry=int(c["expires"]) if c["expires"]>0 else None
        domain=c["domain"]
        jar.set_cookie(Cookie(0,c["name"],c["value"],None,False,domain,domain.startswith("."),domain.startswith("."),
            c["path"],True,c["secure"],expiry,expiry is None,None,None,{},False))

def stream(client,url,target):
    temp=target.with_suffix(target.suffix+".part")
    try:
        with client.stream("GET",url,follow_redirects=True) as r:
            r.raise_for_status()
            mime=r.headers.get("content-type","").split(";")[0]
            if mime=="text/html":raise ValueError("expected original file, got HTML")
            with temp.open("wb") as f:
                for block in r.iter_bytes(65536):f.write(block)
        if target.exists():raise FileExistsError(target)
        # Research single writer; production requires collision-safe promotion across external writers.
        temp.rename(target)
    except Exception:
        temp.unlink(missing_ok=True);raise
    return mime

def safe_name(s):
    s=re.sub(r'[\\/:*?"<>|]+',"-",s).strip(" .")
    return s or "Untitled"

def media_probe(path):
    raw=subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)])
    d=json.loads(raw);return {"streams":[x["codec_type"] for x in d["streams"]],"duration":float(d["format"]["duration"])}

def main():
    server=ThreadingHTTPServer(("127.0.0.1",0),ResearchSite)
    Thread(target=server.serve_forever,daemon=True).start();root=f"http://127.0.0.1:{server.server_port}"
    profile=None
    try:
      with tempfile.TemporaryDirectory() as tmp:
        profile=Path(tmp)/"browser-profile"
        with sync_playwright() as p:
            ctx=p.chromium.launch_persistent_context(str(profile),headless=True,accept_downloads=True)
            ctx.add_init_script(path=str(BUNDLE))
            page=ctx.pages[0];page.goto(root+"/course/")
            check("unauthenticated visit redirects normally",page.url.endswith("/login"))
            page.get_by_label("Username").fill("ida-test")
            page.get_by_label("Password").fill("ida-test")
            page.get_by_role("button",name="Sign in").click()
            page.wait_for_url(root+"/course/")
            check("ordinary browser form authentication",page.locator("h1").inner_text()=="SQL Mastery course")
            page.close();page=ctx.new_page();page.goto(root+"/lesson/select")
            check("same profile, new tab retains authentication",page.locator("h1").inner_text()=="SELECT statement")
            ctx.close()
            ctx=p.chromium.launch_persistent_context(str(profile),headless=True,accept_downloads=True)
            ctx.add_init_script(path=str(BUNDLE))
            page=ctx.pages[0];page.goto(root+"/course/")
            check("persistent cookie survives browser restart",page.locator("h1").inner_text()=="SQL Mastery course")
            rows,files=discover(page,root)
            lessons=[r for r in rows if "/lesson/" in r["url"]]
            check("recursive discovery through two sections and dynamic expansion",len(rows)==6 and len(lessons)==3,[r["heading"] for r in rows])
            check("three extensionless original resources discovered",len(files)==3)
            found=[m for r in lessons for m in r["media"]]
            check("direct video, caption and HLS discovered from DOM",len(found)==3,[m["tag"] for m in found])
            page.goto(root+"/lesson/select")
            picks={"Course":pick(page,"[data-course]"),"Section":pick(page,"[data-section-number]"),"Lesson":pick(page,"h1"),"Date":pick(page,"time")}
            page.screenshot(path=str(OUT/"metadata-page.png"))
            check("four independent metadata fields selected by actual clicks",all(x["selector"] for x in picks.values()),{k:v["selector"] for k,v in picks.items()})
            metadata={}
            for row in lessons:
                page.goto(row["url"])
                md={}
                for k,v in picks.items():
                    loc=page.locator(v["selector"])
                    if loc.count()!=1:raise RuntimeError("selector ambiguous or missing")
                    md[k]=loc.get_attribute("datetime") if k=="Date" else loc.inner_text()
                md["SectionNumber"]=page.locator("[data-section-number]").get_attribute("data-section-number")
                md["LessonNumber"]=page.locator("[data-lesson-number]").get_attribute("data-lesson-number")
                metadata[row["url"]]=md
            check("same independent field definitions match all three lessons",set(m["Lesson"] for m in metadata.values())=={"SELECT statement","WHERE clause","Inner joins"} and len({m["Date"] for m in metadata.values()})==3, list(metadata.values()))
            def folder(url):
                m=metadata[url];return OUT/safe_name(m["Course"])/safe_name(m["SectionNumber"]+" - "+m["Section"])/safe_name(m["LessonNumber"]+" - "+m["Lesson"])
            saved=[]
            for row in lessons:
                url=row["url"];page.goto(url);m=metadata[url];dest=folder(url);dest.mkdir(parents=True,exist_ok=True)
                target=dest/(safe_name("{Date} - {Lesson}".format(**m))+".html")
                target.write_text(page.evaluate("async () => (await window.idaCapture({blockScripts:true,blockVideos:true,blockAudios:true,removeFrames:false,removeHiddenElements:false})).content"),encoding="utf-8")
                offline=p.chromium.launch(headless=True)
                c=offline.new_context(offline=True);o=c.new_page();o.goto(target.as_uri())
                ok=m["Lesson"] in o.locator("body").inner_text() and o.locator("img").evaluate_all("(els)=>els.every(e=>e.complete&&e.naturalWidth>0)")
                offline.close()
                check("authenticated SingleFile offline "+m["Lesson"],ok)
                saved.append(str(target.relative_to(OUT)))
            first=next(f for f in files if f["url"].endswith("/1"))
            page.goto(first["parent"]);dest=folder(first["parent"])
            with page.expect_download() as info:page.locator('a[href="/files/notes/1"]').click()
            download=info.value;target=dest/download.suggested_filename;download.save_as(str(target))
            check("native browser download preserves original PDF bytes",sha(target)==sha(BASE/"notes-1.pdf"))
            saved.append(str(target.relative_to(OUT)))
            cookies=ctx.cookies([root+"/files/notes/2",root+"/media/hls/index.m3u8"])
            with httpx.Client(timeout=20.0) as client:
                set_cookies(client.cookies.jar,cookies)
                for f in files:
                    if f==first:continue
                    target=folder(f["parent"])/("notes.pdf" if f["url"].endswith("/2") else "practice.docx")
                    mime=stream(client,f["url"],target)
                    expected=BASE/("notes-2.pdf" if f["url"].endswith("/2") else "practice.docx")
                    check("streamed authenticated "+target.name,sha(target)==sha(expected),mime)
                    saved.append(str(target.relative_to(OUT)))
                target=dest/"interrupted.pdf"
                try:stream(client,root+"/files/interrupted",target)
                except httpx.HTTPError:pass
                check("interrupted transfer leaves no falsely completed file",not target.exists() and not target.with_suffix(".pdf.part").exists())
                stream(client,root+"/files/interrupted",target)
                check("retry writes exact complete PDF",sha(target)==sha(BASE/"notes-1.pdf"))
                orig=dest/"notes.pdf";before=sha(orig)
                try:stream(client,root+"/files/notes/2",orig)
                except FileExistsError:pass
                check("existing output is not overwritten",sha(orig)==before)
                for m in found:
                    if m["url"].endswith(".vtt"):
                        target=dest/"captions.vtt";stream(client,m["url"],target)
                        check("associated original caption bytes",sha(target)==sha(BASE/"caption.vtt"))
                    if m["url"].endswith(".mp4"):
                        target=dest/"original.mp4";stream(client,m["url"],target)
                        check("direct video exact bytes",sha(target)==sha(BASE/"lesson.mp4"))
                        info=media_probe(target);check("direct video has video/audio and duration",set(info["streams"])=={"video","audio"} and info["duration"]>3,info)
            hls=next(m["url"] for m in found if m["url"].endswith(".m3u8"))
            hlsdir=folder(root+"/lesson/where")
            opts={"quiet":True,"no_warnings":True,"noplaylist":True,"outtmpl":str(hlsdir/"assembled.%(ext)s"),"format":"best","hls_prefer_native":True,"retries":1,"fragment_retries":1}
            with YoutubeDL(opts) as ydl:
                set_cookies(ydl.cookiejar,ctx.cookies([hls]))
                ydl.download([hls])
            outputs=list(hlsdir.glob("assembled.*"))
            check("yt-dlp produced assembled authenticated HLS file",len(outputs)==1 and outputs[0].stat().st_size>0)
            info=media_probe(outputs[0]);check("assembled HLS has playable-format video/audio and duration",set(info["streams"])=={"video","audio"} and info["duration"]>3,info)
            page.goto(root+"/public/framed/")
            target=OUT/"same-origin-frame.html"
            target.write_text(page.evaluate("async () => (await window.idaCapture({removeFrames:false,blockScripts:true})).content"),encoding="utf-8")
            offline=p.chromium.launch(headless=True);c=offline.new_context(offline=True);o=c.new_page();o.goto(target.as_uri())
            text=" ".join(f.locator("body").inner_text() for f in o.frames)
            check("same-origin frame content retained offline","Query reference" in text)
            offline.close()
            ctx.close()
            REPORT["saved"]=saved
            REPORT["status"]="PASS"
    except Exception:
        REPORT["error"]=traceback.format_exc()
    finally:
        server.shutdown();server.server_close()
        (OUT/"result.json").write_text(json.dumps(REPORT,indent=2),encoding="utf-8")
        print(json.dumps(REPORT,indent=2))
    return 0 if REPORT["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())

"""Research-only delta: SPA state, browser-observed resources, cross-origin frames, DASH, and public course observation.
Independent synthetic layout, no production IDA code.
"""
import hashlib, json, os, subprocess, sys, tempfile, traceback, re, sqlite3
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookiejar import Cookie
from threading import Thread
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright
from yt_dlp import YoutubeDL
from fixture_site import BASE

OUT=Path("advanced-evidence").resolve();OUT.mkdir(exist_ok=True)
RESULT={"status":"FAIL","checks":[],"public":{}}
BUNDLE=Path("research/capture.bundle.js").resolve()
FRAMES=Path("research/frames.bundle.js").resolve()
SPA="""<!doctype html><html><head><title>Field manual</title><style>body{font-family:system-ui;background:#f1f6fa;padding:30px}main{max-width:750px;margin:auto;background:white;padding:25px}button,a{margin:5px}</style></head><body>
<nav><a href="#alpha">Chapter Alpha</a><a href="#beta">Chapter Beta</a></nav><main></main>
<script>
const main=document.querySelector('main');
function render(){
 const group=location.hash==='#beta'?'Beta':'Alpha';
 main.innerHTML='<h1>'+group+'</h1><section><button role="tab">Overview</button><button role="tab">Practice</button></section><article></article>';
 const article=main.querySelector('article');
 function lesson(name){
   article.innerHTML='<h2 data-field="lesson">'+name+'</h2><p class="chapter">'+group+'</p><p class="datum">2026-12-0'+(group==='Alpha'?'1':'2')+'</p><a href="/resource?id='+(group==='Alpha'?'1':'2')+'">Reference</a><button>Show supplementary resource</button><p class="status"></p>';
   article.querySelector('button').onclick=async()=>{let r=await fetch('/resource?id=3');let b=await r.blob();article.querySelector('.status').textContent='Supplementary document loaded: '+b.size;};
 }
 main.querySelectorAll('[role=tab]').forEach(b=>b.onclick=()=>lesson(b.innerText));lesson('Overview');
}
window.addEventListener('hashchange',render);render();
</script></body></html>"""
class Server(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def send(self,body,mime="text/html; charset=utf-8",code=200,headers=None):
        if isinstance(body,str):body=body.encode()
        self.send_response(code);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(body)))
        for k,v in (headers or {}).items():self.send_header(k,v)
        self.end_headers()
        if self.command!="HEAD":self.wfile.write(body)
    def do_HEAD(self):self.do_GET()
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/manual":return self.send(SPA)
        if path=="/resource":
            i=parse_qs(urlsplit(self.path).query).get("id",["1"])[0]
            if i not in ("1","2","3"):return self.send("missing","text/plain",404)
            return self.send((BASE/("notes-2.pdf" if i=="2" else "notes-1.pdf")).read_bytes(),"application/pdf")
        if path=="/embed":
            return self.send('<!doctype html><html><head><title>Frame shell</title></head><body><h1>Outer document</h1><iframe src="'+self.server.other_origin+'/frame" width="500" height="160"></iframe></body></html>')
        if path=="/frame":
            return self.send("<!doctype html><html><head><style>body{background:#d9edff}</style></head><body><h2>Independent origin content</h2><p>Frame evidence.</p></body></html>")
        if path=="/watch":
            return self.send("""<!doctype html><html><body><h1>Ordinary media view</h1><button>Load presentation</button><script>document.querySelector('button').onclick=async()=>{let r=await fetch('/dash/manifest.mpd');document.body.dataset.loaded=String(r.ok);};</script></body></html>""")
        if path.startswith("/dash/"):
            file=self.server.media_dir/path.rsplit("/",1)[-1]
            RESULT.setdefault("dash_requests",[]).append({"path":path,"found":file.is_file()})
            if file.is_file():
                return self.send(file.read_bytes(),"application/dash+xml" if file.suffix==".mpd" else "video/mp4")
        return self.send("missing","text/plain",404)

def check(name,cond,detail=None):
    RESULT["checks"].append({"name":name,"pass":bool(cond),"detail":detail})
    if not cond:raise AssertionError(name)
def obs(page):
    data=page.evaluate("""() => ({route:location.href,headings:[...document.querySelectorAll('main h1,main h2')].map(x=>x.innerText),links:[...document.querySelectorAll('main a[href]')].map(x=>x.href),fields:[...document.querySelectorAll('main [data-field]')].map(x=>x.innerText)})""")
    data["identity"]=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()[:16]
    return data
def ffprobe(path):
    d=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))
    return {"streams":[x["codec_type"] for x in d["streams"]],"duration":float(d["format"]["duration"])}
def public_observation(browser):
    # Only publicly accessible curriculum and page structure; no login, video transfer or private resources.
    ctx=browser.new_context();page=ctx.new_page()
    url="https://members.codewithmosh.com/p/complete-sql-mastery"
    try:
        response=page.goto(url,wait_until="domcontentloaded",timeout=30000)
        page.locator("body").wait_for(timeout=5000)
        out=page.evaluate("""() => ({title:document.title, headings:[...document.querySelectorAll('h1,h2,h3')].map(x=>x.innerText).filter(Boolean).slice(0,12), links:[...document.querySelectorAll('a[href]')].map(a=>({url:a.href,preview:/preview/i.test(a.innerText)}))})""")
        preview=[x for x in out["links"] if x["preview"]]
        RESULT["public"]={"url":page.url,"http_status":response.status if response else None,"title":out["title"],"headings":out["headings"],"links":len(out["links"]),"preview_links":len(preview),"observed":bool(response and response.ok)}
        page.screenshot(path=str(OUT/"public-course.png"))
    except Exception as e:
        RESULT["public"]={"url":url,"observed":False,"error":str(e)[:400]}
    finally:ctx.close()

def main():
  try:
    with tempfile.TemporaryDirectory() as tmp:
      tmp=Path(tmp);media=tmp/"dash";media.mkdir()
      subprocess.run(["ffmpeg","-v","error","-y","-i",str(BASE/"lesson.mp4"),"-map","0:v:0","-map","0:a:0","-c","copy","-f","dash","-seg_duration","2","-adaptation_sets","id=0,streams=v id=1,streams=a","-init_seg_name","init-$RepresentationID$.$ext$","-media_seg_name","chunk-$RepresentationID$-$Number%05d$.$ext$","manifest.mpd"],cwd=media,check=True)
      RESULT["dash_fixture_files"]=sorted(p.name for p in media.iterdir())
      (OUT/"fixture-manifest.mpd").write_bytes((media/"manifest.mpd").read_bytes())
      a=ThreadingHTTPServer(("127.0.0.1",0),Server);b=ThreadingHTTPServer(("127.0.0.1",0),Server)
      root=f"http://127.0.0.1:{a.server_port}";other=f"http://127.0.0.1:{b.server_port}"
      for srv in (a,b):
          srv.media_dir=media;srv.other_origin=other
          Thread(target=srv.serve_forever,daemon=True).start()
      try:
        with sync_playwright() as p:
          browser=p.chromium.launch(headless=True)
          ctx=browser.new_context()
          ctx.add_init_script(path=str(FRAMES))
          ctx.add_init_script(path=str(BUNDLE))
          page=ctx.new_page();page.goto(root+"/manual#alpha")
          page.get_by_role("heading",name="Overview").wait_for()
          # Scope selected by test: ordinary rendered course navigation, not arbitrary clicks.
          first=obs(page)
          page.get_by_role("tab",name="Practice").click();second=obs(page)
          check("same URL, distinct useful SPA states",first["route"]==second["route"] and first["identity"]!=second["identity"],[first,second])
          page.get_by_role("link",name="Chapter Beta").click();page.get_by_role("heading",name="Beta").wait_for()
          third=obs(page)
          check("semantic hash route retained",third["route"].endswith("#beta") and third["identity"] not in (first["identity"],second["identity"]))
          check("meaningful query values retained",first["links"][0].endswith("id=1") and third["links"][0].endswith("id=2"))
          # Explicit generic action descriptor can be replayed after reopening the route.
          replay=ctx.new_page();replay.goto(second["route"]);replay.get_by_role("tab",name="Practice").click()
          check("action trail restores same-URL state in a fresh page",obs(replay)["identity"]==second["identity"])
          with replay.expect_response(lambda r:"/resource?id=3" in r.url) as event:
              replay.get_by_role("button",name="Show supplementary resource").click()
          resp=event.value;raw=resp.body();check("network-observed extensionless PDF with no direct link",resp.headers["content-type"]=="application/pdf" and raw==(BASE/"notes-1.pdf").read_bytes())
          (OUT/"observed-supplementary.pdf").write_bytes(raw)
          # Inspect field rules across divergent page states, do not pick the first ambiguous match.
          rule="[data-field=lesson]"
          check("independent selector applies to another page state",page.locator(rule).count()==1 and replay.locator(rule).count()==1 and page.locator(rule).inner_text()!=replay.locator(rule).inner_text())
          replay.evaluate("document.querySelector('article').insertAdjacentHTML('beforeend','<h2 data-field=lesson>Duplicate</h2>')")
          check("ambiguous selector is detected instead of inventing a name",replay.locator(rule).count()==2)
          check("missing selector is explicit",replay.locator("time[datetime]").count()==0)
          # Cross-origin frame capture under normal Chromium settings, no web security overrides.
          page.goto(root+"/embed");page.frame_locator("iframe").get_by_role("heading",name="Independent origin content").wait_for()
          content=page.evaluate("async () => (await window.idaCapture({removeFrames:false,blockScripts:true})).content")
          f=OUT/"cross-origin.html";f.write_text(content,encoding="utf-8")
          oc=browser.new_context(offline=True);op=oc.new_page();op.goto(f.as_uri())
          try:
              op.frame_locator("iframe").get_by_role("heading",name="Independent origin content").wait_for(timeout=5000)
              frame_ok=True
          except Exception:frame_ok=False
          check("cross-origin frame readable offline",frame_ok)
          oc.close()
          page.goto(root+"/watch")
          with page.expect_response(lambda r:"manifest.mpd" in r.url) as e:
              page.get_by_role("button",name="Load presentation").click()
          manifest=e.value;check("DASH manifest discovered via actual browser response",manifest.ok and manifest.headers["content-type"]=="application/dash+xml")
          with YoutubeDL({"quiet":True,"no_warnings":True,"noplaylist":True,"outtmpl":str(OUT/"dash-result.%(ext)s"),"format":"bestvideo+bestaudio/best","merge_output_format":"mp4","retries":1}) as ydl:
              ydl.download([manifest.url])
          target=OUT/"dash-result.mp4"
          info=ffprobe(target);check("separate DASH audio and video assembled",set(info["streams"])=={"video","audio"} and info["duration"]>=3,info)
          subprocess.run(["ffmpeg","-v","error","-i",str(target),"-f","null","-"],check=True)
          check("assembled DASH media fully decodes",True)
          # Native file+SQLite boundary: persisted intent and exact digest allow crash recovery without reacquiring.
          db=OUT/"recovery.sqlite";artifact=OUT/"recovery-original.pdf";payload=(BASE/"notes-2.pdf").read_bytes()
          expected=hashlib.sha256(payload).hexdigest()
          conn=sqlite3.connect(db)
          conn.execute("CREATE TABLE receipt (id TEXT PRIMARY KEY, path TEXT, digest TEXT, state TEXT)")
          conn.execute("INSERT INTO receipt VALUES (?,?,?,?)",("resource-2",artifact.name,expected,"pending"));conn.commit()
          part=artifact.with_suffix(".part");part.write_bytes(payload);part.rename(artifact)
          # Stop/reopen between file promotion and completion transaction.
          conn.close();conn=sqlite3.connect(db);row=conn.execute("SELECT * FROM receipt").fetchone()
          if row[3]=="pending" and artifact.is_file() and hashlib.sha256(artifact.read_bytes()).hexdigest()==row[2]:
              conn.execute("UPDATE receipt SET state='complete' WHERE id=?",(row[0],));conn.commit()
          check("journal reopens and recognizes promoted original without another download",conn.execute("SELECT state FROM receipt").fetchone()[0]=="complete")
          conn.close()
          public_observation(browser)
          ctx.close();browser.close()
      finally:
        for srv in (a,b):srv.shutdown();srv.server_close()
    RESULT["status"]="PASS"
  except Exception:RESULT["error"]=traceback.format_exc()
  finally:
    (OUT/"result.json").write_text(json.dumps(RESULT,indent=2),encoding="utf-8")
    print(json.dumps(RESULT,indent=2))
  return 0 if RESULT["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())

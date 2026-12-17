import html, json, os, struct, threading, time, urllib.request, zipfile, io
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(os.environ["RUNNER_TEMP"])/"phase1-extension-evidence"
ROOT.mkdir(exist_ok=True)
report={}
def record(key,v):
    report[key]=v; print("EXTENSION_CASE",key,json.dumps(v),flush=True)
    (ROOT/"report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
# Official Chrome Web Store update service; unpack the unmodified signed CRX payload
# for an isolated test browser only. No production extension is modified.
url="https://clients2.google.com/service/update2/crx?response=redirect&prodversion=150.0.0.0&acceptformat=crx3&x=id%3Dmpiodijhokgodhhofbcjdecpffjipkle%26uc"
with urllib.request.urlopen(url,timeout=60) as r: crx=r.read()
assert crx[:4]==b"Cr24" and struct.unpack_from("<I",crx,4)[0]==3
header=struct.unpack_from("<I",crx,8)[0]
sf=ROOT/"singlefile"; sf.mkdir(exist_ok=True)
with zipfile.ZipFile(io.BytesIO(crx[12+header:])) as z:
    for name in z.namelist():
        if not name.startswith("_metadata/"): z.extract(name,sf)
manifest=json.loads((sf/"manifest.json").read_text(encoding="utf8"))
record("store_version",{"version":manifest["version"],"manifest_version":manifest["manifest_version"],"name":manifest["name"]})
probe=ROOT/"probe"; probe.mkdir(exist_ok=True)
(probe/"manifest.json").write_text(json.dumps({"manifest_version":3,"name":"IDA fixture-only API probe","version":"0.0.1","permissions":["tabs","management"],"background":{"service_worker":"bg.js"}}))
(probe/"bg.js").write_text("chrome.runtime.onInstalled.addListener(()=>{});")
(probe/"probe.html").write_text("<!doctype html><h1>Fixture API probe</h1>")
class H(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def send(self,status,body,typ="text/html",headers=()):
        self.send_response(status); self.send_header("Content-Type",typ)
        self.send_header("Content-Length",str(len(body.encode())))
        for k,v in headers:self.send_header(k,v)
        self.end_headers();self.wfile.write(body.encode())
    def do_GET(self):
        if self.path=="/login":return self.send(200,'<h1>Test login</h1><form method="post"><button>Sign in</button></form>')
        if self.path=="/img.svg":return self.send(200,'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect width="20" height="20" fill="green"/></svg>',"image/svg+xml")
        if "session=fixture" not in self.headers.get("Cookie",""):return self.send(302,"",headers=[("Location","/login")])
        frame=html.escape(f'<h2>Fictional frame content</h2><img src="{origin}/img.svg">',quote=True)
        self.send(200,f'<html><head><title>Section title</title><style>body{{color:rgb(12,34,56)}}</style></head><body><div class="unit"><h3>Fictional lesson heading</h3></div><iframe id="unit-iframe" srcdoc="{frame}"></iframe><img src="/img.svg"></body></html>')
    def do_POST(self):self.send(302,"",headers=[("Set-Cookie","session=fixture; Path=/; HttpOnly"),("Location","/book/lesson")])
server=ThreadingHTTPServer(("127.0.0.1",0),H); origin=f"http://127.0.0.1:{server.server_port}"
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    with sync_playwright() as pw:
        ctx=pw.chromium.launch_persistent_context(str(ROOT/"profile"),channel="chromium",headless=True,args=[f"--disable-extensions-except={sf},{probe}",f"--load-extension={sf},{probe}"])
        try:
            deadline=time.monotonic()+30
            worker=None
            while time.monotonic()<deadline:
                for w in ctx.service_workers:
                    if w.url.endswith("/bg.js"):worker=w
                if worker:break
                time.sleep(.2)
                # Playwright synchronous event delivery needs a protocol call.
                ctx.pages[0].wait_for_timeout(100)
            assert worker,"Probe extension did not load"
            probe_id=worker.url.split("/")[2]
            controller=ctx.new_page();controller.goto(f"chrome-extension://{probe_id}/probe.html")
            exts=controller.evaluate("chrome.management.getAll()")
            candidates=[e for e in exts if e["name"]=="SingleFile"]
            assert len(candidates)==1,[(e["name"],e["id"]) for e in exts]
            sf_id=candidates[0]["id"]
            lesson=ctx.new_page();lesson.goto(origin+"/book/lesson");lesson.get_by_role("button",name="Sign in").click();lesson.wait_for_url(origin+"/book/lesson")
            assert lesson.locator(".unit h3").inner_text()=="Fictional lesson heading"
            tab_id=controller.evaluate("(url)=>chrome.tabs.query({url}).then(t=>t[0].id)",lesson.url)
            controller.evaluate("""([id,tabId])=>{window.receipt=null;chrome.runtime.sendMessage(id,{method:'capture-page',tabId,displayName:'IDA fixture API probe',config:{removeFrames:false}}).then(v=>window.receipt={ok:true,value:v}).catch(e=>window.receipt={ok:false,error:String(e)});}""",[sf_id,tab_id])
            approval=None
            for _ in range(150):
                approval=next((p for p in ctx.pages if "externalCaptureRequestId" in p.url),None)
                if approval or controller.evaluate("window.receipt !== null"):break
                controller.wait_for_timeout(200)
            if approval:
                approval.locator("#externalCaptureApproveButton").click(timeout=12000)
                record("permission_ui","approved by test via native extension UI on fictional data")
            else:record("permission_ui","no permission page observed")
            for _ in range(500):
                if controller.evaluate("window.receipt !== null"): break
                controller.wait_for_timeout(200)
            assert controller.evaluate("window.receipt !== null"), "No SingleFile response in 100 seconds"
            response=controller.evaluate("window.receipt")
            if not response["ok"]:raise RuntimeError(response["error"])
            data=response["value"]; assert isinstance(data,dict) and isinstance(data.get("content"),str),str(type(data))
            dest=ROOT/"fictional-lesson.html";dest.write_text(data["content"],encoding="utf-8")
            record("capture",{"content_bytes":dest.stat().st_size,"response_fields":list(data.keys())})
            # Block network in a separate context; inspect actual captured content.
            b=pw.chromium.launch(channel="chromium",headless=True)
            off=b.new_context(offline=True);page=off.new_page();page.goto(dest.as_uri())
            record("offline",{"heading":page.locator(".unit h3").inner_text(),"frame":page.frame_locator("#unit-iframe").locator("h2").inner_text(timeout=5000),"frame_image":page.frame_locator("#unit-iframe").locator("img").evaluate("(e)=>e.complete&&e.naturalWidth>0"),"css":page.locator("body").evaluate("(e)=>getComputedStyle(e).color")})
            b.close()
        finally:ctx.close()
except Exception as e:
    record("error",{"type":type(e).__name__,"message":str(e)[:1800]});raise
finally:
    server.shutdown()

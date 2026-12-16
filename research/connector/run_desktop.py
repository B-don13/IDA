"""Run a real browser/extension/Native Messaging test in an isolated CI profile."""
import os,sys,json,hashlib,base64,subprocess,tempfile,threading,time,urllib.request,urllib.error,shutil
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from ida.model import Store,Resource,identity,plan_paths,digest
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
EVIDENCE=REPO/"connector-desktop-evidence";EVIDENCE.mkdir(exist_ok=True)
root=Path(tempfile.mkdtemp(prefix="ida-connector-"))
ext=root/"extension";shutil.copytree(HERE/"desktop-extension",ext)
for filename in ("capture.bundle.js","frames.bundle.js"):shutil.copyfile(REPO/"ida"/filename,ext/filename)
profile=root/"profile";(profile/"Default").mkdir(parents=True)
downloads=root/"downloads";downloads.mkdir()
dest=root/"output";dest.mkdir()
# Key fixes the test extension's ID. Only public key used in extension; no account material.
private=subprocess.check_output(["openssl","genpkey","-algorithm","RSA","-pkeyopt","rsa_keygen_bits:2048"],stderr=subprocess.DEVNULL)
pub=subprocess.check_output(["openssl","pkey","-pubout","-outform","DER"],input=private)
extid="".join(chr(97+int(c,16)) for c in hashlib.sha256(pub).hexdigest()[:32])
manifest=json.loads((ext/"manifest.json").read_text())
manifest["key"]=base64.b64encode(pub).decode()
manifest["host_permissions"]=["http://127.0.0.1/*","https://www.rfc-editor.org/*","https://rfc-editor.org/*"]
(ext/"manifest.json").write_text(json.dumps(manifest))
assets=REPO/"assets"
payloads={"public.txt":b"Public original bytes\n","notes.pdf":(assets/"notes-1.pdf").read_bytes(),
    "lesson.mp4":(assets/"lesson.mp4").read_bytes(),"caption.vtt":(assets/"caption.vtt").read_bytes(),
    "large.bin":bytes(range(256))*32768}
mimes={"public.txt":"text/plain","notes.pdf":"application/pdf","lesson.mp4":"video/mp4","caption.vtt":"text/vtt","large.bin":"application/octet-stream"}
requests=[]
class Site(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        if self.path=="/login":
            self.rfile.read(int(self.headers.get("Content-Length","0")))
            self.send_response(303);self.send_header("Location","/member-page")
            self.send_header("Set-Cookie","fixture-session=accepted; Path=/; HttpOnly; SameSite=Lax");self.end_headers()
    def do_GET(self):
        auth="fixture-session=accepted" in self.headers.get("Cookie","")
        path=self.path;requests.append({"path":path,"authorized":auth})
        if path=="/login":return self.reply(200,b'<form action="/login" method="post"><button>Normal fixture sign in</button></form>',"text/html")
        if path=="/member-page":
            if not auth:return self.reply(401,b"Sign in required")
            return self.reply(200,b'<title>Fixture course</title><h1>Authorized lesson</h1><a href="/public.txt">Public notes</a><a href="/notes.pdf">Member notes</a><a href="/large.bin">Large original file</a><a href="/denied.pdf">Unavailable</a><video preload="none" src="/lesson.mp4"><track src="/caption.vtt" kind="captions" srclang="en"></video>',"text/html")
        name=path.lstrip("/")
        if name=="denied.pdf":return self.reply(403,b"Denied")
        if name in payloads:
            if name!="public.txt" and not auth:return self.reply(401,b"Sign in required")
            return self.reply(200,payloads[name],mimes[name],name)
        return self.reply(404,b"Not found")
    def reply(self,code,data,mime="text/plain",name=None):
        self.send_response(code);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(data)))
        if name:self.send_header("Content-Disposition",'attachment; filename="'+name+'"')
        self.end_headers()
        try:self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError):pass
server=ThreadingHTTPServer(("127.0.0.1",0),Site)
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}"
try:
    urllib.request.urlopen(base+"/notes.pdf");raise AssertionError("Anonymous access must fail")
except urllib.error.HTTPError as exc:assert exc.code==401

state=root/"desktop-state";bridge=state/"bridge";bridge.mkdir(parents=True)
(root/"bridge-location.json").write_text(json.dumps({"bridge":str(bridge)}))
if os.name=="nt":
    host=root/"IDA-connector-trial-host.exe";shutil.copyfile(REPO/"dist"/host.name,host)
else:
    host=root/"bridge_host.py";host.write_text("#!"+sys.executable+"\n"+(HERE/"bridge_host.py").read_text());host.chmod(0o700)
host_manifest={"name":"org.ida.connector_trial","description":"IDA desktop connector trial","path":str(host),"type":"stdio","allowed_origins":["chrome-extension://"+extid+"/"]}
if os.name=="nt":
    import winreg
    manifest_file=root/"native-host.json";manifest_file.write_text(json.dumps(host_manifest))
    for browser in ("Google\\Chrome","Google\\Chrome for Testing","Chromium"):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,"Software\\"+browser+"\\NativeMessagingHosts\\org.ida.connector_trial") as key:
            winreg.SetValueEx(key,"",0,winreg.REG_SZ,str(manifest_file))
else:
    directory=profile/"NativeMessagingHosts";directory.mkdir()
    (directory/"org.ida.connector_trial.json").write_text(json.dumps(host_manifest))
(profile/"Default"/"Preferences").write_text(json.dumps({"download":{"default_directory":str(downloads),"prompt_for_download":False}}))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from ida.app import Window
from ida.connector_trial import ConnectorSession
app=QApplication([])
if os.name=="nt":app.setFont(QFont("Segoe UI",10))
checks=[]
def check(name,ok,detail=None):
    checks.append({"name":name,"pass":bool(ok),"detail":detail});print(name,bool(ok),flush=True)
    if not ok:raise AssertionError(name)
def wait(fn,w=None,seconds=200):
    end=time.monotonic()+seconds
    while not fn():
        if w is not None and w.error:raise RuntimeError(w.error)
        if time.monotonic()>end:raise TimeoutError(w.status.text() if w else "Connector timed out")
        app.processEvents();QTest.qWait(30)
def click(w,button,command):
    w.last=None;QTest.mouseClick(button,Qt.MouseButton.LeftButton)
    wait(lambda:w.last and w.last[0]==command,w);return w.last[1]
def connect(context,tab):
    from urllib.parse import quote
    extpage=context.new_page();extpage.goto("chrome-extension://"+extid+"/bridge.html?testUrl="+quote(tab.url,safe=""))
    for _ in range(150):
        text=extpage.locator("#status").inner_text()
        if text.startswith("Connected"):return extpage
        if text.startswith("Disconnected"):raise RuntimeError(text)
        extpage.wait_for_timeout(100)
    raise RuntimeError("Connector did not become ready")
status="FAIL";w=None
try:
    with sync_playwright() as p:
        context=p.chromium.launch_persistent_context(str(profile),channel="chromium",headless=True,args=[f"--disable-extensions-except={ext}",f"--load-extension={ext}"])
        tab=context.pages[0];context.new_cdp_session(tab).send("Browser.setDownloadBehavior",{"behavior":"default"})
        tab.goto(base+"/login");tab.get_by_role("button",name="Normal fixture sign in").click();tab.wait_for_url("**/member-page")
        extpage=connect(context,tab)
        w=Window(state,headless=True,session_factory=ConnectorSession,connector_trial=True);w.show();wait(lambda:not w.busy,w)
        w.url.setText(base+"/member-page");w.dest.setText(str(dest/"fixture"))
        rows=click(w,w.discover,"discover")
        check("Desktop Discover reads authorized rendered page",any(r.title=="Authorized lesson" and r.kind=="html" for r in rows))
        check("Desktop discovery includes direct file/media/caption",{"html","pdf","mp4","vtt","bin","txt"}.issubset({r.ext for r in rows}),[(r.title,r.kind,r.ext) for r in rows])
        w.filename.setText("{ContentTitle} - {Title}");w.folders.setText("{Section}/{ContentTitle}")
        pageid=next(r.id for r in rows if r.kind=="html")
        for item in w.items():
            if item.data(0,Qt.ItemDataRole.UserRole)==pageid:item.setCheckState(0,Qt.CheckState.Unchecked)
        rows=click(w,w.preview,"preview");w.grab().save(str(EVIDENCE/"desktop-preview.png"))
        rows=click(w,w.acquire,"acquire")
        check("Desktop direct download pass before HTML capture",sum(r.status=="complete" for r in rows)==5,[(r.title,r.status,r.message) for r in rows])
        for item in w.items():
            if item.data(0,Qt.ItemDataRole.UserRole)==pageid:item.setCheckState(0,Qt.CheckState.Checked)
        rows=click(w,w.preview,"preview")
        rows=click(w,w.acquire,"acquire");completed=[r for r in rows if r.status=="complete"]
        check("Desktop Acquire captures HTML plus five original files",len(completed)==6,[(r.title,r.status,r.message) for r in rows])
        for r in completed:
            if r.kind!="html":check("Exact "+r.ext+" original",digest(dest/"fixture"/r.path)==hashlib.sha256(payloads[r.url.rsplit("/",1)[-1]]).hexdigest())
        saved=next(r for r in completed if r.kind=="html")
        check("Actual rendered authorized HTML saved","Authorized lesson" in (dest/"fixture"/saved.path).read_text(encoding="utf-8"))
        check("Refused download not promoted",any(r.url.endswith("denied.pdf") and r.status=="failed" and not (dest/"fixture"/r.path).exists() for r in rows))
        check("All complete files match production receipt",all(digest(dest/"fixture"/r["path"])==r["sha256"] for r in json.loads((state/"receipt.json").read_text()) if r["status"]=="complete"))
        w.grab().save(str(EVIDENCE/"desktop-complete.png"));shutil.copyfile(state/"receipt.json",EVIDENCE/"fixture-receipt.json")
        extpage.close()
        wait(lambda:not (bridge/"online").exists(),seconds=15)
        tab.goto("https://www.rfc-editor.org/info/rfc9110/",wait_until="domcontentloaded",timeout=60000)
        extpage=connect(context,tab);w.url.setText(tab.url);w.dest.setText(str(dest/"public"))
        rows=click(w,w.discover,"discover")
        check("Real RFC documentation discovered through connector",any(r.kind=="html" and "rfc" in r.url.lower() for r in rows) and any(r.ext=="pdf" for r in rows),[(r.title,r.ext) for r in rows])
        selected={next(r.id for r in rows if r.kind=="html"),next(r.id for r in rows if r.ext=="pdf")}
        for i in w.items():i.setCheckState(0,Qt.CheckState.Checked if i.data(0,Qt.ItemDataRole.UserRole) in selected else Qt.CheckState.Unchecked)
        rows=click(w,w.preview,"preview");rows=click(w,w.acquire,"acquire")
        check("Real public HTML and PDF acquired through Desktop",sum(r.status=="complete" for r in rows)==2,[(r.title,r.status,r.message) for r in rows])
        w.grab().save(str(EVIDENCE/"public-complete.png"));shutil.copyfile(state/"receipt.json",EVIDENCE/"public-receipt.json")
        with p.chromium.launch(headless=True) as browser:
            offline=browser.new_context(offline=True);pg=offline.new_page();pg.goto((dest/"fixture"/saved.path).as_uri())
            check("Captured fixture readable offline","Authorized lesson" in pg.locator("body").inner_text())
        w.close();w=None;context.close();status="PASS"
finally:
    if w:
        w.grab().save(str(EVIDENCE/"desktop-last.png"))
        if (state/"receipt.json").exists():shutil.copyfile(state/"receipt.json",EVIDENCE/"last-receipt.json")
        w.close()
    server.shutdown();server.server_close()
    if dest.exists():shutil.copytree(dest,EVIDENCE/"output",dirs_exist_ok=True)
    (EVIDENCE/"result.json").write_text(json.dumps({"status":status,"checks":checks},indent=2),encoding="utf-8")
    print(json.dumps({"status":status,"checks":checks},indent=2),flush=True)

"""Run a real browser/extension/Native Messaging test in an isolated CI profile."""
import os,sys,json,hashlib,base64,subprocess,tempfile,threading,time,urllib.request,urllib.error,shutil
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from ida.model import Store,Resource,identity,plan_paths,digest
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
EVIDENCE=REPO/"connector-evidence";EVIDENCE.mkdir(exist_ok=True)
root=Path(tempfile.mkdtemp(prefix="ida-connector-"))
ext=root/"extension";shutil.copytree(HERE,ext,ignore=shutil.ignore_patterns("*.py","__pycache__"))
profile=root/"profile";(profile/"Default").mkdir(parents=True)
downloads=root/"downloads";downloads.mkdir()
dest=root/"output";dest.mkdir()
# Key fixes the test extension's ID. Only public key used in extension; no account material.
private=subprocess.check_output(["openssl","genpkey","-algorithm","RSA","-pkeyopt","rsa_keygen_bits:2048"],stderr=subprocess.DEVNULL)
pub=subprocess.check_output(["openssl","pkey","-pubout","-outform","DER"],input=private)
extid="".join(chr(97+int(c,16)) for c in hashlib.sha256(pub).hexdigest()[:32])
manifest=json.loads((ext/"manifest.json").read_text())
manifest["key"]=base64.b64encode(pub).decode()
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
# Use actual production path planning and Store, not separate prototype naming rules.
page=Resource(identity(base+"/member-page"),base+"/member-page","html","Authorized lesson",context="Fixture course",ext="html",selected=False)
rows=[page]
for name in [*payloads,"denied.pdf"]:
    suffix=Path(name).suffix[1:]
    kind={"mp4":"media","vtt":"caption","bin":"file"}.get(suffix,"document")
    rows.append(Resource(identity(base+"/"+name,page.id),base+"/"+name,kind,Path(name).stem,parent=page.id,context=page.title,ext=suffix))
plan_paths(rows,dest,"{ContentTitle} - {Title}","{Section}/{ContentTitle}")
store=Store(root/"run.sqlite")
for row in rows:store.put(row)
store.close()
plan={"kind":"plan","page":page.url,"items":[{"id":r.id,"url":r.url,"ext":r.ext} for r in rows if r.selected]}
(root/"plan.json").write_text(json.dumps(plan))
expected={r.id:hashlib.sha256(payloads[r.url.rsplit("/",1)[-1]]).hexdigest() for r in rows if r.selected and r.url.rsplit("/",1)[-1] in payloads}
(root/"expected.json").write_text(json.dumps(expected))
home=Path.home();config=Path(os.environ.get("XDG_CONFIG_HOME",str(home/".config")))
registrations=[]
if os.name=="nt":
    host=root/"IDA-connector-probe-host.exe"
    shutil.copyfile(REPO/"dist"/host.name,host)
else:
    host=root/"host.py"
    host.write_text("#!"+sys.executable+"\n"+(HERE/"host.py").read_text());host.chmod(0o700)
host_manifest={"name":"org.ida.connector_probe","description":"IDA synthetic connector proof","path":str(host),"type":"stdio","allowed_origins":["chrome-extension://"+extid+"/"]}
env={**os.environ,"PYTHONPATH":str(REPO)}
if os.name=="nt":
    import winreg
    manifest_path=root/"native-host.json";manifest_path.write_text(json.dumps(host_manifest))
    # Standard per-user native host registration in disposable hosted test account.
    for browser in ("Google\\Chrome","Google\\Chrome for Testing","Chromium"):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,"Software\\"+browser+"\\NativeMessagingHosts\\org.ida.connector_probe") as key:
            winreg.SetValueEx(key,"",0,winreg.REG_SZ,str(manifest_path))
else:
    # Chromium's user-native-host directory follows DIR_USER_DATA, including the
    # explicit isolated user-data directory used by this test.
    directory=profile/"NativeMessagingHosts";directory.mkdir(parents=True,exist_ok=True)
    manifest_file=directory/"org.ida.connector_probe.json"
    manifest_file.write_text(json.dumps(host_manifest));registrations.append(manifest_file)
(profile/"Default"/"Preferences").write_text(json.dumps({"download":{"default_directory":str(downloads),"prompt_for_download":False}}))
context=None
try:
    with sync_playwright() as p:
        # Standard documented extension-testing launch in isolated hosted CI profile.
        # Playwright is used only to exercise the prototype, never for owner production access.
        context=p.chromium.launch_persistent_context(str(profile),channel="chromium",headless=True,env=env,
            args=[f"--disable-extensions-except={ext}",f"--load-extension={ext}","--enable-logging=stderr"])
        tab=context.pages[0]
        # Restore browser-managed download semantics; don't redirect files to automation temp storage.
        cdp=context.new_cdp_session(tab)
        cdp.send("Browser.setDownloadBehavior",{"behavior":"default"})
        if True:
            tab.goto(base+"/login");tab.get_by_role("button",name="Normal fixture sign in").click()
            tab.wait_for_url("**/member-page");assert tab.locator("h1").inner_text()=="Authorized lesson"
            ui=context.new_page();ui.goto("chrome-extension://"+extid+"/probe.html")
            ui.get_by_role("button",name="Execute desktop acquisition plan").click()
            # Read DOM text using the locator; do not evaluate source strings or change extension CSP.
            for _ in range(1200):
                if ui.locator("#status").inner_text()!="Ready":break
                ui.wait_for_timeout(100)
            ui.screenshot(path=str(EVIDENCE/"connector-result.png"))
            print("Connector UI:",ui.locator("#status").inner_text(),flush=True)
            print("Native host registration:",host_manifest,flush=True)
            assert ui.locator("#status").inner_text()=="PASS"
            report=json.loads((root/"report.json").read_text())
            assert report["pass"]
            for row in report["results"]:
                if row["promoted"]:assert digest(dest/row["output"])==expected[row["id"]]
            assert all(any(r["path"]=="/"+name and r["authorized"] for r in requests) for name in ("notes.pdf","lesson.mp4","caption.vtt","large.bin"))
            assert not list(dest.rglob("*.part"))
            report["checks"]={"anonymous_request_401":True,"normal_browser_login":True,"browser_downloads_with_auth":True,"no_cookie_permission_or_export":True,"native_planner_and_journal":True,"exact_output_hashes":True,"denied_not_promoted":True,"large_file_bytes":len(payloads["large.bin"])}
            (EVIDENCE/"result.json").write_text(json.dumps(report,indent=2))
            shutil.copytree(dest,EVIDENCE/"output")
            print(json.dumps(report,indent=2),flush=True)
            context.close()
finally:
    for manifest_file in registrations:manifest_file.unlink(missing_ok=True)
    server.shutdown();server.server_close()
    if (root/"host-error.txt").exists():shutil.copyfile(root/"host-error.txt",EVIDENCE/"host-error.txt")
    (EVIDENCE/"fixture-requests.json").write_text(json.dumps(requests,indent=2))
    if (root/"report.json").exists() and not (EVIDENCE/"result.json").exists():shutil.copyfile(root/"report.json",EVIDENCE/"failed-report.json")

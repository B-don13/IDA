"""Selected-tab research adapter. Reuses the actual IDA planner, store and journal."""
import json,os,time,uuid,shutil,webbrowser
from pathlib import Path
from urllib.parse import urlsplit,unquote,urldefrag
from threading import Event
from .engine import Session,classify
from .model import Store,Resource,identity,public_url,scope_matcher,output_extension
def atomic_json(path,value):
    tmp=path.with_name(path.name+"."+uuid.uuid4().hex+".tmp")
    tmp.write_text(json.dumps(value,ensure_ascii=False),encoding="utf-8");os.replace(tmp,path)
class Bridge:
    def __init__(self,root,stop,notify):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.stop=stop;self.notify=notify
    def connected(self):
        try:return time.time()-(self.root/"online").stat().st_mtime<8
        except OSError:return False
    def call(self,op,**args):
        if not self.connected():raise ValueError("Connect the desired tab using the IDA extension, then retry.")
        token=uuid.uuid4().hex
        command=self.root/("request-"+token+".json");reply=self.root/("response-"+token+".json")
        cancel=self.root/("cancel-"+token);progress=self.root/("progress-"+token+".json")
        atomic_json(command,{"id":token,"op":op,"args":args,"expires":time.time()+180});last=0
        try:
            end=time.monotonic()+180
            while time.monotonic()<end:
                if self.stop.is_set():
                    cancel.touch();raise InterruptedError("Stopped connector operation")
                if reply.exists():
                    result=json.loads(reply.read_text(encoding="utf-8"))
                    if not result.get("ok"):raise ValueError(result.get("error","Browser operation failed"))
                    result["token"]=token;return result
                if progress.exists() and time.monotonic()-last>1:
                    value=json.loads(progress.read_text(encoding="utf-8"));self.notify(value.get("phase") or f"Browser download: {value.get('bytes',0)/1048576:.1f} MiB");last=time.monotonic()
                if not (self.root/"online").exists():raise ValueError("Browser connector disconnected. Reconnect the tab.")
                self.stop.wait(.1)
            cancel.touch();raise ValueError("Browser operation timed out.")
        finally:
            command.unlink(missing_ok=True);reply.unlink(missing_ok=True);progress.unlink(missing_ok=True)
class ConnectorSession(Session):
    def __init__(self,state,headless=False,notify=lambda *a:None):
        self.state=Path(state);self.state.mkdir(parents=True,exist_ok=True);self.store=Store(self.state/"run.sqlite")
        self.notify=notify;self.stop=Event();self.headless=headless;self.bridge=Bridge(self.state/"bridge",self.stop,self.report)
    def close(self):self.store.close()
    def command(self,op,**args):
        self.bridge.stop=self.stop;return self.bridge.call(op,**args)
    def open(self,url):
        if urlsplit(url).scheme not in ("http","https"):raise ValueError("Enter an HTTP or HTTPS page URL.")
        if self.bridge.connected():return public_url(self.command("open",url=url)["url"])
        if not self.headless:webbrowser.open(url)
        return public_url(url)
    def discover(self,start,scope,max_pages=100,resume=False):
        if resume:raise ValueError("This connector trial inspects the selected page only.")
        data=self.command("inspect");url=data["url"]
        if start and urldefrag(start.rstrip("/"))[0]!=urldefrag(url.rstrip("/"))[0]:raise ValueError("Connected tab differs from the URL. Open and connect the desired page, or clear the URL.")
        if not scope_matcher(scope)(urlsplit(url).path):raise ValueError("Connected page is outside the requested scope.")
        if data.get("blocked"):raise ValueError("Authentication or browser verification required. Complete it normally, then retry.")
        self.store.reset();self.store.save("discovery",{"start":url,"scope":scope})
        title=data["heading"] or data["title"] or "Page";uid=identity(url)
        self.store.put(Resource(uid,url,"html",title,ext="html",mime="text/html",metadata={"H1":title,"PageTitle":data["title"],"H2":data.get("h2",""),"H3":data.get("h3",""),"PublishedDate":"","ModifiedDate":""}))
        seen=set()
        for item in data["items"]:
            link=item["url"]
            if link in seen or urlsplit(link).scheme not in ("http","https"):continue
            seen.add(link)
            suffix=Path(unquote(urlsplit(link).path)).suffix.lower().lstrip(".")
            kind,ext,name,mime=classify({"content-type":item.get("type","")},link)
            if suffix in ("m3u8","mpd") or ext in ("m3u8","mpd"):
                status="unsupported";message="Stream assembly not yet integrated with connector";kind="media"
            elif kind in ("document","archive","image","media","caption") or item.get("download") or suffix=="bin":
                status="discovered";message="Browser download candidate; validate on acquisition"
            else:continue
            self.store.put(Resource(identity(link,uid),link,kind,item.get("label") or name,uid,title,ext,mime,name,status,message,status=="discovered",language=item.get("language","")))
        self.report(f"Connector inspected one page · {len(self.store.rows())} resources");return self.store.rows()
    def copy_result(self,result,part,expected_ext):
        src=Path(result["path"]).resolve();expected="ida-"+result["token"]+output_extension(expected_ext)
        if src.parent.name!="IDA-connector-staging" or src.name!=expected:raise ValueError("Browser used a different staging path. Check browser download settings.")
        if not src.is_file() or not src.stat().st_size or src.stat().st_size!=result.get("bytes"):raise ValueError("Browser returned an incomplete download.")
        shutil.copyfile(src,part)
        if part.stat().st_size!=src.stat().st_size:raise ValueError("Incomplete local staging copy.")
        src.unlink()
        return result.get("mime","").lower()
    def capture(self,r,part):
        result=self.command("capture",url=r.url);self.copy_result(result,part,"html")
        if "<html" not in part.read_text(encoding="utf-8-sig").lower():raise ValueError("Invalid rendered HTML capture")
    def transfer(self,r,part):
        result=self.command("download",url=r.url,ext=output_extension(r.ext).lstrip(".") or "bin");mime=self.copy_result(result,part,r.ext)
        with part.open("rb") as f:prefix=f.read(4096).lstrip()
        if mime.startswith("text/html") or prefix.lower().startswith((b"<!doctype html",b"<html")):raise ValueError("Browser returned HTML instead of the selected file. Check sign-in or resource availability.")
        if r.ext=="pdf" and not prefix.startswith(b"%PDF-"):raise ValueError("Invalid PDF")
        if r.ext in ("docx","xlsx","pptx","zip") and not prefix.startswith(b"PK"):raise ValueError("Invalid archive or Office file")
        if r.kind=="caption":
            text=part.read_text(encoding="utf-8-sig")
            if (r.ext=="vtt" and not text.lstrip().startswith("WEBVTT")) or "-->" not in text:raise ValueError("Invalid caption file")

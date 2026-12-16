"""Research only. Test native Windows Qt -> persistent browser -> mixed public resources -> preview -> selection -> restart/resume.
Also test ordinary CDP attachment to an independently launched synthetic test profile.
Not a production implementation or universal crawler.
"""
import sys,os,time,json,re,hashlib,sqlite3,tempfile,traceback,subprocess
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit,urldefrag
from queue import Queue
from PySide6.QtCore import QThread,Signal,Qt
from PySide6.QtWidgets import QApplication,QWidget,QVBoxLayout,QLineEdit,QPushButton,QTreeWidget,QTreeWidgetItem,QLabel
from PySide6.QtTest import QTest
from playwright.sync_api import sync_playwright
from fixture_site import make_server,BASE

OUT=Path(os.environ.get("IDA_EVIDENCE","completion-evidence")).resolve();OUT.mkdir(exist_ok=True)
BASE_DIR=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parents[1]))
BUNDLE=BASE_DIR/"research/capture.bundle.js"
FRAMES=BASE_DIR/"research/frames.bundle.js"
RESULT={"status":"FAIL","checks":[]}
def check(name,ok,detail=None):
    RESULT["checks"].append({"name":name,"pass":bool(ok),"detail":detail})
    if not ok:raise AssertionError(name)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def safe(s):
    s=re.sub(r'[\\/:*?"<>|\x00-\x1f]+',"-",s).strip(" .")[:100]
    if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)",s,re.I):s="_"+s
    return s or "Untitled"
def install(ctx):
    ctx.add_init_script(path=str(FRAMES));ctx.add_init_script(path=str(BUNDLE))
def attach_probe(root):
    # A separate research browser launched through normal remote debugging, not a personal profile.
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as p:
        prof=Path(tmp)/"profile"
        proc=subprocess.Popen([p.chromium.executable_path,"--headless=new","--remote-debugging-port=0","--user-data-dir="+str(prof),"about:blank"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            port=prof/"DevToolsActivePort"
            until=time.monotonic()+25
            while not port.exists() and time.monotonic()<until:time.sleep(.1)
            endpoint="http://127.0.0.1:"+port.read_text().splitlines()[0]
            b=p.chromium.connect_over_cdp(endpoint);ctx=b.contexts[0]
            page=ctx.pages[0];page.goto(root+"/course/")
            page.get_by_label("Username").fill("ida-test");page.get_by_label("Password").fill("ida-test")
            page.get_by_role("button",name="Sign in").click();page.wait_for_url(root+"/course/")
            check("externally launched browser accepts ordinary login",page.locator("h1").inner_text()=="SQL Mastery course")
            b.close()
            check("disconnect leaves external browser process running",proc.poll() is None)
            b=p.chromium.connect_over_cdp(endpoint);ctx=b.contexts[0];page=ctx.new_page();page.goto(root+"/lesson/select")
            check("reattach reuses existing signed-in browser session",page.locator("h1").inner_text()=="SELECT statement")
            install(ctx);page.reload()
            content=page.evaluate("async () => (await window.idaCapture({removeFrames:false,blockScripts:true,blockVideos:true,blockAudios:true})).content")
            f=OUT/"attached.html";f.write_text(content,encoding="utf-8")
            with page.expect_download() as event:page.get_by_role("link",name="Exercise notes").click()
            target=OUT/"attached.pdf";event.value.save_as(str(target))
            check("attached browser native download exact bytes",digest(target)==digest(BASE/"notes-1.pdf"))
            offline=b.new_context(offline=True);o=offline.new_page();o.goto(f.as_uri());check("attached browser offline HTML", "SELECT statement" in o.locator("body").inner_text())
            offline.close();b.close()
        finally:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()

class Worker(QThread):
    result=Signal(str,object)
    failed=Signal(str)
    def __init__(self,folder,commands):
        super().__init__();self.folder=Path(folder);self.commands=commands
    def run(self):
        try:
            self.folder.mkdir(parents=True,exist_ok=True)
            with sync_playwright() as p:
                ctx=p.chromium.launch_persistent_context(str(self.folder/"profile"),headless=True)
                install(ctx);page=ctx.pages[0]
                db=sqlite3.connect(self.folder/"run.sqlite")
                db.execute("CREATE TABLE IF NOT EXISTS item (id TEXT PRIMARY KEY,url TEXT,kind TEXT,heading TEXT,parent TEXT,path TEXT,selected INTEGER,status TEXT,digest TEXT)")
                db.commit()
                while True:
                    cmd,arg=self.commands.get()
                    if cmd=="close":break
                    if cmd=="discover":
                        start,scope=arg
                        scope=re.compile(scope)
                        origin=urlsplit(start).netloc
                        frontier=[(start,"",0)];seen=set();items=[]
                        # User-chosen research scope and finite sample. No target-specific selectors.
                        while frontier and len(items)<12:
                            url,parent,depth=frontier.pop(0)
                            if url in seen:continue
                            seen.add(url)
                            if depth>2:continue
                            ext=Path(urlsplit(url).path).suffix.lower()
                            if ext in (".pdf",".txt",".csv",".zip",".docx"):
                                r=ctx.request.head(url,timeout=25000)
                                mime=r.headers.get("content-type","").split(";")[0]
                                ok=r.ok;r.dispose()
                                if not ok:continue
                                heading=Path(urlsplit(url).path).stem;kind=ext[1:]
                            else:
                                response=page.goto(url,wait_until="domcontentloaded",timeout=30000)
                                if not response or not response.ok:continue
                                mime=response.headers.get("content-type","")
                                if "html" not in mime:continue
                                heading=page.locator("h1").first.inner_text(timeout=8000);kind="html"
                                links=page.locator("a[href]").evaluate_all("(els)=>els.map(e=>e.href)")
                                for raw in links:
                                    u=urldefrag(raw)[0];parts=urlsplit(u)
                                    if parts.scheme in ("http","https") and parts.netloc==origin and scope.search(parts.path) and u not in seen:
                                        if u not in [x[0] for x in frontier]:frontier.append((u,heading,depth+1))
                            uid=hashlib.sha256(url.encode()).hexdigest()[:20]
                            row=(uid,url,kind,heading,parent,"",0,"pending","")
                            db.execute("INSERT OR IGNORE INTO item VALUES (?,?,?,?,?,?,?,?,?)",row);items.append(row)
                        db.commit();self.result.emit("discover",items)
                    elif cmd=="preview":
                        preset=arg
                        (self.folder/"preset.json").write_text(json.dumps(preset),encoding="utf-8")
                        rows=db.execute("SELECT id,kind,heading,parent FROM item").fetchall()
                        used=set()
                        for uid,kind,heading,parent in rows:
                            fields={"Title":safe(heading),"Parent":safe(parent or heading),"Type":kind}
                            rel=Path(preset["folder"].format(**fields))/(preset["filename"].format(**fields)+"."+kind)
                            path=str(rel)
                            if path.casefold() in used:path=str(rel.with_stem(rel.stem+" - "+uid[:6]))
                            used.add(path.casefold())
                            db.execute("UPDATE item SET path=? WHERE id=?",(path,uid))
                        db.commit();self.result.emit("preview",db.execute("SELECT * FROM item").fetchall())
                    elif cmd=="acquire":
                        ids,limit=arg
                        if ids is not None:
                            db.execute("UPDATE item SET selected=0")
                            db.executemany("UPDATE item SET selected=1 WHERE id=?",[(x,) for x in ids]);db.commit()
                        count=0;requests=[]
                        for uid,url,kind,heading,parent,rel,selected,status,oldhash in db.execute("SELECT * FROM item WHERE selected=1").fetchall():
                            target=self.folder/"files"/rel
                            if status=="complete" and target.exists() and digest(target)==oldhash:continue
                            if limit is not None and count>=limit:break
                            target.parent.mkdir(parents=True,exist_ok=True)
                            part=target.with_suffix(target.suffix+".part")
                            if kind=="html":
                                r=page.goto(url,wait_until="load",timeout=30000)
                                if not r or not r.ok:raise RuntimeError("HTML navigation failed")
                                part.write_text(page.evaluate("async () => (await window.idaCapture({removeFrames:false,blockScripts:true,blockVideos:true,blockAudios:true})).content"),encoding="utf-8")
                                offline=ctx.browser # persistent context has no browser object
                            else:
                                r=ctx.request.get(url,timeout=30000)
                                if not r.ok:raise RuntimeError("file acquisition failed")
                                payload=r.body()
                                if kind=="pdf" and not payload.startswith(b"%PDF-"):raise RuntimeError("Not a PDF")
                                part.write_bytes(payload);r.dispose()
                            h=digest(part)
                            if target.exists():raise FileExistsError(target)
                            part.rename(target)
                            db.execute("UPDATE item SET status='complete',digest=? WHERE id=?",(h,uid));db.commit()
                            count+=1;requests.append(uid)
                        self.result.emit("acquire",{"rows":db.execute("SELECT * FROM item").fetchall(),"acquired":requests})
                    elif cmd=="load":
                        self.result.emit("load",{"rows":db.execute("SELECT * FROM item").fetchall(),"preset":json.loads((self.folder/"preset.json").read_text())})
                db.close();ctx.close()
        except Exception:self.failed.emit(traceback.format_exc())

class Window(QWidget):
    def __init__(self,folder):
        super().__init__();self.setWindowTitle("IDA research: discover / preview / acquire");self.resize(1050,620)
        v=QVBoxLayout(self);self.url=QLineEdit();self.scope=QLineEdit();self.template=QLineEdit("{Title} - {Type}");self.folders=QLineEdit("{Parent}")
        for label,w in [("Website",self.url),("Research scope",self.scope),("Filename",self.template),("Folder",self.folders)]:v.addWidget(QLabel(label));v.addWidget(w)
        self.discover=QPushButton("Discover");self.preview=QPushButton("Preview");self.acquire=QPushButton("Acquire selected");self.reload=QPushButton("Reopen run")
        for w in [self.discover,self.preview,self.acquire,self.reload]:v.addWidget(w)
        self.tree=QTreeWidget();self.tree.setHeaderLabels(["Resource","Type","Proposed path","Status"]);v.addWidget(self.tree)
        self.status=QLabel("Ready");v.addWidget(self.status)
        self.commands=Queue();self.worker=Worker(folder,self.commands);self.worker.result.connect(self.complete);self.worker.failed.connect(self.failure);self.worker.start()
        self.value=None;self.error=None;self.kind=None;self.limit=None;self.resume=False
        self.discover.clicked.connect(lambda:self.submit("discover",(self.url.text(),self.scope.text())))
        self.preview.clicked.connect(lambda:self.submit("preview",{"filename":self.template.text(),"folder":self.folders.text()}))
        self.acquire.clicked.connect(lambda:self.submit("acquire",(None if self.resume else [self.tree.topLevelItem(i).data(0,Qt.ItemDataRole.UserRole) for i in range(self.tree.topLevelItemCount()) if self.tree.topLevelItem(i).checkState(0)==Qt.CheckState.Checked],self.limit)))
        self.reload.clicked.connect(lambda:self.submit("load",None))
    def submit(self,k,a):self.value=None;self.kind=None;self.status.setText("Working");self.commands.put((k,a))
    def failure(self,s):self.error=s;self.status.setText("Failed")
    def complete(self,kind,value):
        self.kind=kind;self.value=value;rows=value["rows"] if isinstance(value,dict) else value
        if kind=="load":
            self.template.setText(value["preset"]["filename"]);self.folders.setText(value["preset"]["folder"])
        self.tree.clear()
        for uid,url,typ,heading,parent,path,selected,status,h in rows:
            item=QTreeWidgetItem([heading,typ,path,status]);item.setData(0,Qt.ItemDataRole.UserRole,uid);item.setCheckState(0,Qt.CheckState.Checked if selected else Qt.CheckState.Unchecked);self.tree.addTopLevelItem(item)
        self.tree.resizeColumnToContents(0);self.status.setText("Ready: "+kind)
    def stop(self):
        self.commands.put(("close",None))
        if not self.worker.wait(45000):raise RuntimeError("worker did not stop")
        self.close()

def click(app,w,button,kind):
    QTest.mouseClick(button,Qt.MouseButton.LeftButton)
    end=time.monotonic()+120
    while w.kind!=kind and not w.error and time.monotonic()<end:app.processEvents();QTest.qWait(25)
    if w.error:raise RuntimeError(w.error)
    if w.kind!=kind:raise TimeoutError(kind)
    return w.value

def public_ui(app):
    folder=OUT/"public-run"
    # A user-selected RFC family, not a hard-coded extraction routine.
    w=Window(folder);w.show();w.url.setText("https://www.rfc-editor.org/info/rfc9110/")
    w.scope.setText(r"^/(?:info/rfc911[01]/?|rfc/rfc911[01]\.(?:html|pdf|txt))$")
    try:
        rows=click(app,w,w.discover,"discover")
        check("real public mixed-site discovery",len(rows)>=3 and {"html","pdf","txt"}.issubset({r[2] for r in rows}),[{"kind":r[2],"url":r[1],"parent":r[4]} for r in rows])
        check("resource origin preserved from real anchor",any(r[2]=="pdf" and r[4] for r in rows))
        preview=click(app,w,w.preview,"preview")
        check("actual UI shows independently composed output paths",all(r[5] and (" - "+r[2]) in r[5] for r in preview))
        selected=[]
        for typ in ("html","pdf","txt"):
            row=next(r for r in preview if r[2]==typ);selected.append(row[0])
        for i in range(w.tree.topLevelItemCount()):
            item=w.tree.topLevelItem(i)
            if item.data(0,Qt.ItemDataRole.UserRole) in selected:item.setCheckState(0,Qt.CheckState.Checked)
        w.grab().save(str(OUT/"public-preview.png"))
        w.limit=1
        v=click(app,w,w.acquire,"acquire");complete=[r for r in v["rows"] if r[7]=="complete"]
        check("actual UI acquired one selected item then paused",len(complete)==1 and len(v["acquired"])==1)
        first=complete[0];original=digest(folder/"files"/first[5])
    finally:w.stop()
    w=Window(folder);w.show()
    try:
        data=click(app,w,w.reload,"load")
        check("new UI and browser worker restore preset and selection",w.template.text()=="{Title} - {Type}" and sum(r[6] for r in data["rows"])==3)
        w.resume=True
        v=click(app,w,w.acquire,"acquire")
        check("resume acquires remaining two only",len(v["acquired"])==2 and first[0] not in v["acquired"] and sum(r[7]=="complete" for r in v["rows"])==3)
        check("original successful file untouched",digest(folder/"files"/first[5])==original)
        check("unselected resources not acquired",all(r[7]!="complete" for r in v["rows"] if not r[6]))
        receipt=[{"source":r[1],"type":r[2],"path":r[5],"sha256":r[8],"status":r[7]} for r in v["rows"] if r[6]]
        (OUT/"public-receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
        check("complete receipt maps all selected sources",len(receipt)==3 and all(r["sha256"] for r in receipt))
        w.grab().save(str(OUT/"public-complete.png"))
    finally:w.stop()
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True);c=b.new_context(offline=True);page=c.new_page()
        for row in receipt:
            if row["type"]=="html":
                page.goto((folder/"files"/row["path"]).as_uri(),wait_until="load")
                check("real public HTML reopens offline","HTTP Semantics" in page.locator("body").inner_text())
        b.close()

def main():
    app=QApplication(sys.argv)
    server=make_server();Thread(target=server.serve_forever,daemon=True).start()
    try:
        attach_probe(f"http://127.0.0.1:{server.server_port}")
        public_ui(app)
        RESULT["status"]="PASS"
    except Exception:RESULT["error"]=traceback.format_exc()
    finally:
        server.shutdown();server.server_close()
        # Remove ephemeral browser profile from artifact; preserve user-facing files and receipt.
        import shutil
        shutil.rmtree(OUT/"public-run/profile",ignore_errors=True)
        (OUT/"result.json").write_text(json.dumps(RESULT,indent=2),encoding="utf-8");print(json.dumps(RESULT,indent=2))
    return 0 if RESULT["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())

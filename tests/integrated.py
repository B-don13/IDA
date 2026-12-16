"""Real production widgets and engine; test-only fixture sign-in on browser worker."""
import os,sys,time,json,hashlib
from pathlib import Path
from threading import Thread
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from ida.app import Window
from ida.model import digest
from fixture_site import make_server,BASE
from playwright.sync_api import sync_playwright
OUT=Path("ida-evidence").resolve();OUT.mkdir(exist_ok=True)
checks=[]
def check(label,ok,detail=None):
    checks.append({"name":label,"pass":bool(ok),"detail":detail})
    if not ok:raise AssertionError(label)
def wait(app,fn,w,timeout=150):
    until=time.monotonic()+timeout
    while not fn() and not w.error and time.monotonic()<until:app.processEvents();QTest.qWait(25)
    if w.error:raise RuntimeError(w.error)
    if not fn():raise TimeoutError(w.status.text())
def click(app,w,button,cmd):
    w.last=None;QTest.mouseClick(button,Qt.MouseButton.LeftButton)
    wait(app,lambda:w.last is not None and w.last[0]==cmd,w)
    return w.last[1]
def login(s):
    s.page.get_by_label("Username").fill("ida-test");s.page.get_by_label("Password").fill("ida-test");s.page.get_by_role("button",name="Sign in").click();s.page.wait_for_url("**/course/")
    return s.page.locator("h1").inner_text()
def test(app,label,url,scope,auth=False):
    w=Window(OUT/(label+"-state"),headless=True);w.show();wait(app,lambda:not w.busy,w)
    try:
        w.url.setText(url);w.scope.setText(scope);w.dest.setText(str(OUT/label))
        click(app,w,w.open,"open")
        if auth:
            w.submit("test",login);wait(app,lambda:w.last and w.last[0]=="test",w);check("normal fixture browser login",w.last[1]=="SQL Mastery course")
        w.limit.setValue(2)
        rows=click(app,w,w.discover,"discover")
        check(label+" bounded discovery pass",len(rows)<=2)
        w.limit.setValue(100)
        rows=click(app,w,w.resume,"discover")
        if auth:
            check("all three dynamic lessons discovered",{"SELECT statement","WHERE clause","Inner joins"}.issubset({r.title for r in rows}),[(r.title,r.kind,r.status) for r in rows])
            check("extensionless files classified",sum(r.ext=="pdf" for r in rows)==2 and sum(r.ext=="docx" for r in rows)==1)
            check("embedded stream visible, not mislabeled",any(r.ext=="m3u8" and r.status=="unsupported" for r in rows))
            chosen=[r.id for r in rows if r.ext in ("pdf","docx") or r.title in ("SELECT statement","WHERE clause","Inner joins")]
        else:
            check("real RFC mixed discovery",{"html","pdf","txt"}.issubset({r.ext for r in rows}),[(r.title,r.ext) for r in rows])
            chosen=[next(r.id for r in rows if r.ext==ext) for ext in ("html","pdf","txt")]
        for i in w.items():i.setCheckState(0,Qt.CheckState.Checked if i.data(0,Qt.ItemDataRole.UserRole) in chosen else Qt.CheckState.Unchecked)
        w.filename.setText("{Title} - {Type}")
        w.folders.setText("{Parent}")
        rows=click(app,w,w.preview,"preview");check(label+" preview selected paths",all(r.path for r in rows if r.selected))
        w.grab().save(str(OUT/(label+"-preview.png")))
        rows=click(app,w,w.acquire,"acquire")
        completed=[r for r in rows if r.status=="complete"]
        check(label+" selected acquisition",len(completed)==len(chosen),[(r.title,r.status,r.message) for r in rows])
        check(label+" unselected not acquired",all(r.id in chosen for r in completed))
        if auth:
            actual={digest(OUT/label/r.path) for r in completed if r.ext in ("pdf","docx")}
            expected={digest(BASE/x) for x in ("notes-1.pdf","notes-2.pdf","practice.docx")}
            check("all original file digests exact",actual==expected)
        first={r.path:digest(OUT/label/r.path) for r in completed}
        rows=click(app,w,w.acquire,"acquire")
        check(label+" retry preserves successful bytes",first=={r.path:digest(OUT/label/r.path) for r in rows if r.status=="complete"})
        w.grab().save(str(OUT/(label+"-complete.png")))
    finally:w.close();app.processEvents()
    w=Window(OUT/(label+"-state"),headless=True);w.show();wait(app,lambda:not w.busy,w)
    try:
        check(label+" reopened run configuration",Path(w.dest.text())==OUT/label and w.filename.text()=="{Title} - {Type}" and w.url.text()==url)
        check(label+" reopened selected outputs",set(w.selected())==set(chosen))
        rows=click(app,w,w.acquire,"acquire")
        check(label+" reopened retry preserves all completed outputs",first=={r.path:digest(OUT/label/r.path) for r in rows if r.status=="complete"})
    finally:w.close();app.processEvents()
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True);ctx=b.new_context(offline=True);page=ctx.new_page()
        for r in completed:
            if r.ext=="html":
                page.goto((OUT/label/r.path).as_uri())
                check(label+" offline "+r.title,r.title in page.locator("body").inner_text())
        b.close()
def main():
    app=QApplication(sys.argv)
    if sys.platform=="win32":app.setFont(QFont("Segoe UI",10))
    server=make_server();Thread(target=server.serve_forever,daemon=True).start();status="FAIL"
    try:
        test(app,"fixture",f"http://127.0.0.1:{server.server_port}/course/",r"^/(?:course/|lesson/|files/|media/)",True)
        test(app,"public","https://www.rfc-editor.org/info/rfc9110/",r"^/(?:info/rfc9110/?|rfc/rfc9110\.(?:html|pdf|txt))$")
        status="PASS"
    finally:
        import shutil
        server.shutdown();server.server_close()
        for label in ("fixture","public"):shutil.rmtree(OUT/(label+"-state")/"profile",ignore_errors=True)
        (OUT/"result.json").write_text(json.dumps({"status":status,"checks":checks},indent=2),encoding="utf-8")
        print(json.dumps({"status":status,"checks":checks},indent=2))
    return 0
if __name__=="__main__":raise SystemExit(main())

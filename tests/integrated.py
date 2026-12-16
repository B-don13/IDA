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
        if auth:
            w.advanced.setChecked(True);app.processEvents()
            representative=next(r.id for r in rows if r.title=="SELECT statement")
            w.submit("test",lambda s:s.pick_field(representative,"LessonName","text","","Unknown","h1"))
            wait(app,lambda:w.last and w.last[0]=="test",w);check("actual browser click defines reusable heading",w.last[1]["rule"]["selector"]=="h1")
            w.submit("test",lambda s:s.pick_field(representative,"LessonDate","attribute","datetime","Undated","time"))
            wait(app,lambda:w.last and w.last[0]=="test",w);check("actual browser click defines reusable date",w.last[1]["rule"]["selector"]=="time[datetime]")
            rows=click(app,w,w.evaluate,"apply_fields")
            lesson_rows=[r for r in rows if r.title in ("SELECT statement","WHERE clause","Inner joins")]
            check("independent heading and date fields reused",len({r.metadata["LessonDate"] for r in lesson_rows})==3 and all(r.metadata["LessonName"]==r.title for r in lesson_rows))
            check("document context inherits actual lesson metadata",all(r.metadata["LessonName"]==r.context for r in rows if r.ext in ("pdf","docx")))
            check("missing metadata explicit",any(r.issues and r.issues.get("LessonDate")=="Missing" for r in rows))
            preset=OUT/"fixture-preset.json"
            scope_value=w.scope.text()
            w.submit("test",lambda s:s.export_preset(str(preset),scope_value,"{LessonDate} - {Title}","{Section}/{ContentTitle}"))
            wait(app,lambda:w.last and w.last[0]=="test",w)
            w.submit("test",lambda s:s.import_preset(str(preset)))
            wait(app,lambda:w.last and w.last[0]=="test",w);check("preset roundtrip retains independent field definitions",len(w.last[1]["fields"])==2)
        check(label+" selection retained through configuration",set(w.selected())==set(chosen))
        if auth:
            w.type_panel.setChecked(True);w.type_kind.setCurrentText("document")
            w.type_filename.setText("{LessonDate} - {Title} - original");w.type_folders.setText("{Section}/{ContentTitle}")
            click(app,w,w.type_save,"set_type_rule")
            w.type_panel.setChecked(False);w.advanced.setChecked(False);app.processEvents()
        filename_rule="{LessonDate} - {Title} - {Type}" if auth else "{Title} - {Type}"
        w.filename.setText(filename_rule)
        w.folders.setText("{Section}/{ContentTitle}")
        rows=click(app,w,w.preview,"preview");check(label+" preview selected paths",all(r.path for r in rows if r.selected))
        if auth:
            check("actual compound path contains independently extracted date",all(Path(r.path).name.startswith(r.metadata["LessonDate"]+" - ") for r in rows if r.selected))
            check("per-type override applied only to documents",all(Path(r.path).stem.endswith(" - original") for r in rows if r.ext in ("pdf","docx")) and all(not Path(r.path).stem.endswith(" - original") for r in rows if r.kind=="html"))
            lookup={r.id:r for r in rows}
            check("lesson and its selected documents share actual proposed folder",all(Path(r.path).parent==Path(lookup[r.parent].path).parent for r in rows if r.ext in ("pdf","docx")))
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
        if auth:
            itemmap={i.data(0,Qt.ItemDataRole.UserRole):i for i in w.items()}
            check("resource tree preserves media and document parents after acquisition",all(itemmap[r.id].parent() is not None and itemmap[r.id].parent().data(0,Qt.ItemDataRole.UserRole)==r.parent for r in rows if r.parent and r.parent in itemmap))
        w.grab().save(str(OUT/(label+"-complete.png")))
    finally:w.close();app.processEvents()
    w=Window(OUT/(label+"-state"),headless=True);w.show();wait(app,lambda:not w.busy,w)
    try:
        check(label+" reopened run configuration",Path(w.dest.text())==OUT/label and w.filename.text()==filename_rule and w.url.text()==url)
        check(label+" reopened selected outputs",set(w.selected())==set(chosen))
        if auth:check("per-type rule restored after restart",w.type_rules["document"]["filename"].endswith(" - original"))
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
def state_test(app,root):
    label="states";w=Window(OUT/(label+"-state"),headless=True);w.show();wait(app,lambda:not w.busy,w)
    try:
        w.url.setText(root+"/state/");w.scope.setText(r"^/state/");w.dest.setText(str(OUT/label))
        rows=click(app,w,w.discover,"discover")
        page=next(r for r in rows if r.action=="Exercises")
        doc=next(r for r in rows if r.ext=="pdf")
        check("same-URL tab discovered as separate page identity",len([r for r in rows if r.kind=="html"])==2 and page.parent)
        check("network-only PDF discovered and associated with tab",doc.parent==page.id and doc.observed)
        chosen={page.id,doc.id}
        for i in w.items():i.setCheckState(0,Qt.CheckState.Checked if i.data(0,Qt.ItemDataRole.UserRole) in chosen else Qt.CheckState.Unchecked)
        rows=click(app,w,w.preview,"preview")
        rows=click(app,w,w.acquire,"acquire")
        done=[r for r in rows if r.status=="complete"]
        check("selected tab and network resource acquired",len(done)==2)
        saved=next(r for r in done if r.ext=="html")
        check("network document exact bytes",digest(OUT/label/next(r.path for r in done if r.ext=="pdf"))==digest(BASE/"notes-1.pdf"))
    finally:w.close();app.processEvents()
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True);c=b.new_context(offline=True);pge=c.new_page();pge.goto((OUT/label/saved.path).as_uri())
        check("offline capture replays selected SPA tab", "Exercises content ready" in pge.locator("body").inner_text());b.close()
def main():
    app=QApplication(sys.argv)
    if sys.platform=="win32":app.setFont(QFont("Segoe UI",10))
    server=make_server();Thread(target=server.serve_forever,daemon=True).start();status="FAIL"
    try:
        test(app,"fixture",f"http://127.0.0.1:{server.server_port}/course/",r"^/(?:course/|lesson/|files/|media/)",True)
        test(app,"public","https://www.rfc-editor.org/info/rfc9110/",r"^/(?:info/rfc9110/?|rfc/rfc9110\.(?:html|pdf|txt))$")
        state_test(app,f"http://127.0.0.1:{server.server_port}")
        status="PASS"
    finally:
        import shutil
        server.shutdown();server.server_close()
        for label in ("fixture","public","states"):shutil.rmtree(OUT/(label+"-state")/"profile",ignore_errors=True)
        (OUT/"result.json").write_text(json.dumps({"status":status,"checks":checks},indent=2),encoding="utf-8")
        print(json.dumps({"status":status,"checks":checks},indent=2))
    return 0
if __name__=="__main__":raise SystemExit(main())

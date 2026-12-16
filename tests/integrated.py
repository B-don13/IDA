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
def wait(app,fn,w,timeout=240):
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
            check("embedded stream visible with assembled output format",any(r.stream=="m3u8" and r.ext=="mp4" and r.status=="discovered" for r in rows))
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
        if auth:
            w.submit("test",lambda s:(s.page.goto(url),s.page.locator("h1").inner_text())[1])
            wait(app,lambda:w.last and w.last[0]=="test",w)
            check("persistent browser login survives application restart",w.last[1]=="SQL Mastery course")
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
def media_test(app,root,auth=False):
    label="media-fixture" if auth else "media-public"
    w=Window(OUT/(label+"-state"),headless=True);w.show();wait(app,lambda:not w.busy,w)
    try:
        w.url.setText(root+"/media-test/" if auth else root)
        w.scope.setText(r"^/media-test/$" if auth else r"^/mdn/video-player-with-captions/video-with-captions\.html$")
        w.dest.setText(str(OUT/label))
        click(app,w,w.open,"open")
        if auth:
            w.submit("test",login);wait(app,lambda:w.last and w.last[0]=="test",w)
        rows=click(app,w,w.discover,"discover")
        if auth:
            check("authenticated direct HLS DASH and captions discovered",{"m3u8","mpd"}=={r.stream for r in rows if r.stream} and any(r.ext=="vtt" for r in rows) and any(r.kind=="media" and not r.stream for r in rows),[(r.title,r.ext,r.stream,r.status) for r in rows])
            chosen={r.id for r in rows if r.kind in ("media","caption") and r.status=="discovered" and r.language!="es"}
            check("multiple caption languages visible for selection",{"en","es"}.issubset({r.language for r in rows if r.kind=="caption"}))
        else:
            mp4=next(r for r in rows if r.kind=="media" and r.ext=="mp4")
            caption=next(r for r in rows if r.kind=="caption" and (r.language=="en" or "English" in r.title))
            chosen={mp4.id,caption.id}
            check("public embedded source and English captions discovered",mp4.parent==caption.parent and mp4.media_group==caption.media_group and bool(mp4.media_group))
        for item in w.items():item.setCheckState(0,Qt.CheckState.Checked if item.data(0,Qt.ItemDataRole.UserRole) in chosen else Qt.CheckState.Unchecked)
        rows=click(app,w,w.preview,"preview")
        rows=click(app,w,w.acquire,"acquire")
        done=[r for r in rows if r.status=="complete"]
        check(label+" selected playable outputs complete",len(done)==len(chosen),[(r.title,r.stream,r.status,r.message) for r in rows])
        check(label+" all media decode and include expected tracks",all(r.media_info and ("video" in r.media_info["tracks"] or r.mime.startswith("audio/")) and "audio" in r.media_info["tracks"] and r.media_info["duration"]>0 for r in done if r.kind=="media"))
        if auth:
            check("direct media original hash preserved",digest(OUT/label/next(r.path for r in done if r.kind=="media" and not r.stream and r.ext=="mp4" and not r.mime.startswith("audio/")))==digest(BASE/"lesson.mp4"))
            check("audio-only original acquired and validated",any(r.mime.startswith("audio/") and r.media_info["tracks"]==["audio"] for r in done if r.kind=="media"))
            check("unselected Spanish captions not acquired",not any(r.language=="es" for r in done))
            check("both segmented representations assembled",sum(bool(r.media_info and r.media_info["assembled"]) for r in done)==2)
            check("caption original hash preserved",digest(OUT/label/next(r.path for r in done if r.ext=="vtt"))==digest(BASE/"caption.vtt"))
        else:check("real open media duration verified",abs(next(r.media_info["duration"] for r in done if r.kind=="media")-120)<1)
        w.grab().save(str(OUT/(label+"-complete.png")))
    finally:w.close();app.processEvents()
def recovery_test(app,root):
    label="recovery";w=Window(OUT/(label+"-state"),headless=True);w.show();wait(app,lambda:not w.busy,w)
    try:
        w.url.setText(root+"/recovery/");w.scope.setText(r"^/recovery/");w.dest.setText(str(OUT/label))
        rows=click(app,w,w.discover,"discover")
        quick=next(r for r in rows if r.url.endswith("/quick.txt"));slow=next(r for r in rows if r.ext=="bin")
        w.kind_filter.setCurrentText("document");w.filter.setText("Quick file");w.clear.click();w.selectall.click()
        check("visible selection respects type and text filters",quick.id in w.selected())
        w.filter.clear();w.kind_filter.setCurrentText("All types")
        w.filename.clear();w.variable.setCurrentText("{H1}");w.insert_filename.click()
        check("built-in metadata can be inserted without typing template syntax",w.filename.text()=="{H1}")
        w.filename.setText("{Title}")
        for i in w.items():i.setCheckState(0,Qt.CheckState.Checked if i.data(0,Qt.ItemDataRole.UserRole)==quick.id else Qt.CheckState.Unchecked)
        rows=click(app,w,w.preview,"preview");rows=click(app,w,w.acquire,"acquire")
        quick=next(r for r in rows if r.id==quick.id);slow=next(r for r in rows if r.id==slow.id)
        qpath=OUT/label/quick.path;original=digest(qpath)
        check("recovery baseline file acquired",quick.status=="complete")
        for i in w.items():i.setCheckState(0,Qt.CheckState.Checked if i.data(0,Qt.ItemDataRole.UserRole) in (quick.id,slow.id) else Qt.CheckState.Unchecked)
        QTest.mouseClick(w.acquire,Qt.MouseButton.LeftButton)
        target=OUT/label/slow.path;part=target.with_name("."+target.name+"."+slow.id+".part")
        wait(app,lambda:part.exists() and part.stat().st_size>0,w)
        check("stream transfer demonstrably active before Stop",part.stat().st_size>0 and not target.exists())
        QTest.mouseClick(w.cancel,Qt.MouseButton.LeftButton);wait(app,lambda:w.last and w.last[0]=="acquire",w)
        rows=w.last[1]
        check("mid-transfer cancellation leaves no misleading completed file",next(r for r in rows if r.id==slow.id).status=="cancelled" and not target.exists() and not part.exists())
        check("successful file survives cancellation",digest(qpath)==original)
        rows=click(app,w,w.acquire,"acquire")
        check("retry completes interrupted resource",next(r for r in rows if r.id==slow.id).status=="complete" and target.read_bytes()==b'IDA recovery test\n'*65536)
        check("retry preserves successful resource",digest(qpath)==original)
        exported=OUT/"portable-receipt.json"
        w.submit("export_receipt",str(exported));wait(app,lambda:w.last and w.last[0]=="export_receipt",w)
        check("portable receipt actual file hashes",all(digest(OUT/label/r["path"])==r["sha256"] for r in json.loads(exported.read_text()) if r["status"]=="complete"))
    finally:w.close();app.processEvents()
def metadata_public_test(app):
    label="metadata-public";w=Window(OUT/(label+"-state"),headless=True);w.show();wait(app,lambda:not w.busy,w)
    try:
        w.url.setText("https://developer.mozilla.org/en-US/docs/Web/HTML/Reference")
        w.scope.setText(r"^/en-US/docs/Web/HTML(?:/?|/Reference/?|/Guides/?|/Reference/Elements/?|/Reference/Elements/head/?)$")
        w.dest.setText(str(OUT/label))
        rows=click(app,w,w.discover,"discover")
        pages=[r for r in rows if r.kind=="html"]
        check("real MDN discovery reaches multiple actual pages",len(pages)>=2,[(r.title,r.url,r.status) for r in rows])
        representative=next(r for r in pages if r.url.rstrip("/").endswith("/Reference"))
        w.submit("test",lambda s:s.pick_field(representative.id,"Subject","text","","Unknown","h1"))
        wait(app,lambda:w.last and w.last[0]=="test",w)
        check("real site visually picked heading",w.last[1]["rule"]["selector"]=="h1")
        w.submit("test",lambda s:s.pick_field(representative.id,"Modified","attribute","datetime","Undated","time[datetime]"))
        wait(app,lambda:w.last and w.last[0]=="test",w)
        check("real site visually picked modified date attribute",w.last[1]["rule"]["selector"]=="time[datetime]")
        w.advanced.setChecked(True);app.processEvents()
        rows=click(app,w,w.evaluate,"apply_fields")
        good=[r for r in rows if r.kind=="html" and not r.issues and r.metadata.get("Modified") and r.metadata.get("Subject")]
        check("independent real-site metadata fields evaluated on multiple pages",len(good)>=2 and len({r.metadata["Subject"] for r in good})>=2,[(r.title,r.metadata,r.issues) for r in rows])
        chosen=good[:2]
        for item in w.items():item.setCheckState(0,Qt.CheckState.Checked if item.data(0,Qt.ItemDataRole.UserRole) in {r.id for r in chosen} else Qt.CheckState.Unchecked)
        w.advanced.setChecked(False);w.filename.setText("{Modified} - {Subject}");w.folders.setText("")
        rows=click(app,w,w.preview,"preview")
        one=next(r for r in rows if r.id==chosen[0].id)
        existing=OUT/label/one.path;existing.parent.mkdir(parents=True,exist_ok=True);existing.write_bytes(b"Existing owner file")
        rows=click(app,w,w.preview,"preview");new=next(r for r in rows if r.id==one.id)
        check("real compound name collision resolved in actual preview",new.path!=one.path and "(2)" in new.path)
        paths={r.id:r.path for r in rows if r.selected}
        rows=click(app,w,w.acquire,"acquire")
        completed=[r for r in rows if r.status=="complete"]
        check("real metadata-derived output matches preview",len(completed)==2 and all(paths[r.id]==r.path and (OUT/label/r.path).exists() for r in completed))
        check("unrelated existing file never overwritten",existing.read_bytes()==b"Existing owner file")
        w.grab().save(str(OUT/(label+"-complete.png")))
    finally:w.close();app.processEvents()
def reauth_test(app,root):
    label="reauth";w=Window(OUT/(label+"-state"),headless=True);w.show();wait(app,lambda:not w.busy,w)
    try:
        w.url.setText(root+"/course/");w.scope.setText("/course/; /lesson/; /files/; /media/")
        w.dest.setText(str(OUT/label))
        click(app,w,w.open,"open");w.submit("test",login);wait(app,lambda:w.last and w.last[0]=="test",w)
        rows=click(app,w,w.discover,"discover")
        doc=next(r for r in rows if r.ext=="pdf")
        for item in w.items():item.setCheckState(0,Qt.CheckState.Checked if item.data(0,Qt.ItemDataRole.UserRole)==doc.id else Qt.CheckState.Unchecked)
        rows=click(app,w,w.preview,"preview")
        w.submit("test",lambda s:(s.page.goto(root+"/logout"),s.page.locator("h1").inner_text())[1])
        wait(app,lambda:w.last and w.last[0]=="test",w)
        check("ordinary logout invalidates authenticated session",w.last[1]=="Member sign in")
        rows=click(app,w,w.acquire,"acquire")
        failed=next(r for r in rows if r.id==doc.id)
        check("expired session never saves login HTML as PDF",failed.status=="failed" and not (OUT/label/failed.path).exists() and "sign in" in failed.message)
        click(app,w,w.open,"open");w.submit("test",login);wait(app,lambda:w.last and w.last[0]=="test",w)
        rows=click(app,w,w.acquire,"acquire");done=next(r for r in rows if r.id==doc.id)
        check("normal reauthentication retries same selected document",done.status=="complete" and digest(OUT/label/done.path) in {digest(BASE/"notes-1.pdf"),digest(BASE/"notes-2.pdf")})
    finally:w.close();app.processEvents()
def journal_test(app,root):
    label="journal";state=OUT/(label+"-state")
    w=Window(state,headless=True);w.show();wait(app,lambda:not w.busy,w)
    expected={"staged.txt":b"Validated staging file","promoted.txt":b"Validated promoted file"}
    try:
        w.url.setText(root+"/recovery/");w.scope.setText("/recovery/");w.dest.setText(str(OUT/label))
        rows=click(app,w,w.discover,"discover")
        chosen={r.id for r in rows if r.url.rsplit("/",1)[-1] in expected}
        for i in w.items():i.setCheckState(0,Qt.CheckState.Checked if i.data(0,Qt.ItemDataRole.UserRole) in chosen else Qt.CheckState.Unchecked)
        rows=click(app,w,w.preview,"preview")
        def inject(s):
            for r in s.store.rows():
                if r.id not in chosen:continue
                name=r.url.rsplit("/",1)[-1];target=OUT/label/r.path
                target.parent.mkdir(parents=True,exist_ok=True)
                part=target.with_name("."+target.name+"."+r.id+".part")
                # Simulate two durable interruption boundaries, not a real process crash.
                (part if name=="staged.txt" else target).write_bytes(expected[name])
                r.digest=hashlib.sha256(expected[name]).hexdigest();r.status="staged";s.store.put(r)
            return True
        w.submit("test",inject);wait(app,lambda:w.last and w.last[0]=="test",w)
    finally:w.close();app.processEvents()
    w=Window(state,headless=True);w.show();wait(app,lambda:not w.busy,w)
    try:
        check("reopened journal retains both staged intent records",sum(r.status=="staged" for r in w.rows)==2)
        def disable_transfer(s):
            def fail(*args):raise RuntimeError("Unexpected network reacquisition")
            s.transfer=fail
            return True
        w.submit("test",disable_transfer);wait(app,lambda:w.last and w.last[0]=="test",w)
        rows=click(app,w,w.acquire,"acquire")
        done=[r for r in rows if r.id in chosen]
        check("staged and already promoted files reconcile without reacquisition",all(r.status=="complete" and (OUT/label/r.path).read_bytes()==expected[r.url.rsplit("/",1)[-1]] for r in done) and len(done)==2)
        check("journal recovery leaves no staging residue",not list((OUT/label).rglob("*.part")))
        w.grab().save(str(OUT/(label+"-complete.png")))
    finally:w.close();app.processEvents()
def mixed_test(app,root):
    label="mixed";w=Window(OUT/(label+"-state"),headless=True);w.show();wait(app,lambda:not w.busy,w)
    try:
        w.url.setText(root+"/mixed/");w.scope.setText("/mixed/");w.dest.setText(str(OUT/label))
        rows=click(app,w,w.discover,"discover")
        check("distinct query pages and redirect alias deduplicated",sorted(r.title for r in rows if r.kind=="html")==["Resource examples","Topic 1","Topic 2"])
        check("embedded image, frame PDF and extensionless external-scope Office file discovered",{"image","document","archive"}.issubset({r.kind for r in rows}) and {"svg","pdf","docx","zip"}.issubset({r.ext for r in rows}))
        archive=next(r for r in rows if r.kind=="archive")
        check("file redirect alias deduplicated within source page",sum(r.kind=="archive" for r in rows)==1 and len(archive.aliases or [])==1)
        check("missing resource is visible with HTTP status",any(r.status=="unreachable" and "404" in r.message for r in rows))
        chosen={r.id for r in rows if r.kind in ("image","document","archive")}
        for item in w.items():item.setCheckState(0,Qt.CheckState.Checked if item.data(0,Qt.ItemDataRole.UserRole) in chosen else Qt.CheckState.Unchecked)
        w.folders.setText("")
        rows=click(app,w,w.preview,"preview");rows=click(app,w,w.acquire,"acquire")
        done=[r for r in rows if r.status=="complete"]
        check("mixed categories acquired into flat ordinary output",len(done)==4 and all(Path(r.path).parent==Path(".") for r in done))
        expected={"svg":"diagram.svg","pdf":"notes-1.pdf","docx":"practice.docx"}
        check("mixed original asset bytes preserved",all(digest(OUT/label/r.path)==digest(BASE/expected[r.ext]) for r in done if r.ext in expected))
        import zipfile
        with zipfile.ZipFile(OUT/label/next(r.path for r in done if r.ext=="zip")) as z:
            check("actual acquired archive opens with expected bytes",z.read("readme.txt")==b"Fixture archive contents")
        w.grab().save(str(OUT/(label+"-complete.png")))
    finally:w.close();app.processEvents()
def main():
    app=QApplication(sys.argv)
    if sys.platform=="win32":app.setFont(QFont("Segoe UI",10))
    import tempfile,subprocess
    from ida.media import executable
    ffmpeg=executable("ffmpeg")
    if not ffmpeg:raise RuntimeError("Bundled or system FFmpeg missing")
    dash=tempfile.TemporaryDirectory();server=make_server();server.dash_dir=dash.name
    subprocess.run([ffmpeg,"-v","error","-y","-i",str(BASE/"lesson.mp4"),"-map","0:v:0","-map","0:a:0","-c","copy","-f","dash","-seg_duration","2","-adaptation_sets","id=0,streams=v id=1,streams=a","-init_seg_name","init-$RepresentationID$.$ext$","-media_seg_name","chunk-$RepresentationID$-$Number%05d$.$ext$","manifest.mpd"],cwd=dash.name,check=True)
    subprocess.run([ffmpeg,"-v","error","-y","-i",str(BASE/"lesson.mp4"),"-map","0:a:0","-c:a","copy",str(Path(dash.name)/"audio.m4a")],check=True)
    Thread(target=server.serve_forever,daemon=True).start();status="FAIL"
    try:
        test(app,"fixture",f"http://127.0.0.1:{server.server_port}/course/","/course/; /lesson/; /files/; /media/",True)
        test(app,"public","https://www.rfc-editor.org/info/rfc9110/",r"^/(?:info/rfc9110/?|rfc/rfc9110\.(?:html|pdf|txt))$")
        state_test(app,f"http://127.0.0.1:{server.server_port}")
        media_test(app,f"http://127.0.0.1:{server.server_port}",True)
        media_test(app,"https://iandevlin.github.io/mdn/video-player-with-captions/video-with-captions.html")
        recovery_test(app,f"http://127.0.0.1:{server.server_port}")
        metadata_public_test(app)
        reauth_test(app,f"http://127.0.0.1:{server.server_port}")
        journal_test(app,f"http://127.0.0.1:{server.server_port}")
        mixed_test(app,f"http://127.0.0.1:{server.server_port}")
        status="PASS"
    finally:
        import shutil
        server.shutdown();server.server_close();dash.cleanup()
        for label in ("fixture","public","states","media-fixture","media-public","recovery","metadata-public","reauth","journal","mixed"):shutil.rmtree(OUT/(label+"-state")/"profile",ignore_errors=True)
        (OUT/"result.json").write_text(json.dumps({"status":status,"checks":checks},indent=2),encoding="utf-8")
        print(json.dumps({"status":status,"checks":checks},indent=2))
    return 0
if __name__=="__main__":raise SystemExit(main())

"""Disposable IDA feasibility probe: Qt UI -> actual Playwright -> SingleFile -> disk.
Not a production crawler or final UI. Deliberately tiny crawl to compare technologies.
"""
import json, sys, time, re, traceback
from pathlib import Path
from urllib.parse import urlsplit, urljoin, urldefrag
from threading import Thread
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QTreeWidget, QTreeWidgetItem, QLabel
from PySide6.QtTest import QTest
from playwright.sync_api import sync_playwright
from fixture_site import make_server

OUT=Path("ui-evidence").resolve()
OUT.mkdir(exist_ok=True)
BUNDLE=Path("research/capture.bundle.js").resolve()

def name(text):
    return re.sub(r'[\\/:*?"<>|]+','-',text).strip(" .")[:100] or "Untitled"

class Worker(QThread):
    result=Signal(object)
    failure=Signal(str)
    def __init__(self,url,folder):
        super().__init__()
        self.url=url
        self.folder=Path(folder)
    def run(self):
        try:
            root=urlsplit(self.url)
            queue=[self.url]; seen=set(); rows=[]
            self.folder.mkdir(parents=True,exist_ok=True)
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=True)
                context=browser.new_context()
                context.add_init_script(path=str(BUNDLE))
                page=context.new_page()
                while queue and len(rows)<3:
                    url=queue.pop(0)
                    if url in seen: continue
                    seen.add(url)
                    response=page.goto(url,wait_until="domcontentloaded",timeout=20000)
                    if not response or not response.ok: raise RuntimeError(f"Navigation failed: {url} status={response.status if response else None} final={page.url}")
                    heading=page.locator("h1").first.inner_text(timeout=5000)
                    title=page.title()
                    links=page.locator("a[href]").evaluate_all("(els)=>els.map(e=>e.href)")
                    for link in links:
                        link=urldefrag(link)[0]
                        dest=urlsplit(link)
                        if dest.scheme==root.scheme and dest.netloc==root.netloc and dest.path.startswith(root.path) and link not in seen and link not in queue:
                            queue.append(link)
                    page.wait_for_load_state("load",timeout=15000)
                    html=page.evaluate("async () => (await window.idaCapture({blockScripts:true,blockVideos:true,blockAudios:true,removeFrames:true,removeHiddenElements:false})).content")
                    filename=f"{len(rows)+1:02d} - {name(title)} - {name(heading)}.html"
                    target=self.folder/filename
                    target.write_text(html,encoding="utf-8")
                    # Verify actual offline reopening without network.
                    offline=browser.new_context(offline=True)
                    reopened=offline.new_page()
                    reopened.goto(target.as_uri(),wait_until="load",timeout=15000)
                    text=reopened.locator("body").inner_text()
                    styles=reopened.locator("style").count()
                    img_count=reopened.locator("img").count()
                    images_loaded=reopened.locator("img").evaluate_all("(els)=>els.filter(e=>e.complete && e.naturalWidth>0).length")
                    offline.close()
                    if heading not in text: raise RuntimeError("Offline heading missing")
                    rows.append(dict(url=page.url,title=title,heading=heading,path=str(target.relative_to(OUT)),bytes=target.stat().st_size,offline_heading=True,inline_styles=styles,images=img_count,loaded_images=images_loaded))
                browser.close()
            self.result.emit(rows)
        except Exception:
            self.failure.emit(traceback.format_exc())

class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IDA – research prototype")
        self.resize(960,560)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("Enter URL → discover up to three pages → capture offline HTML"))
        self.url=QLineEdit(); layout.addWidget(self.url)
        self.dest=QLineEdit(); layout.addWidget(self.dest)
        self.button=QPushButton("Discover and acquire"); layout.addWidget(self.button)
        self.tree=QTreeWidget(); self.tree.setHeaderLabels(["Page","Saved file","Bytes"]); layout.addWidget(self.tree)
        self.status=QLabel("Ready"); layout.addWidget(self.status)
        self.button.clicked.connect(self.start)
        self.rows=None; self.error=None
    def start(self):
        self.rows=None; self.error=None; self.tree.clear(); self.button.setEnabled(False)
        self.status.setText("Acquiring…")
        self.worker=Worker(self.url.text(),self.dest.text())
        self.worker.result.connect(self.complete)
        self.worker.failure.connect(self.failed)
        self.worker.finished.connect(lambda: self.button.setEnabled(True))
        self.worker.start()
    def complete(self,rows):
        self.rows=rows
        for row in rows:
            self.tree.addTopLevelItem(QTreeWidgetItem([row["heading"],row["path"],str(row["bytes"])]))
        self.status.setText(f"Saved {len(rows)} pages")
    def failed(self,error):
        self.error=error; self.status.setText("Failed; see evidence")

def main():
    app=QApplication(sys.argv); window=Window(); window.show()
    server=make_server(); Thread(target=server.serve_forever,daemon=True).start()
    report={"status":"FAIL","cases":[]}
    try:
        targets=[("public","https://docs.python.org/3/tutorial/")]
        for label,url in targets:
            window.url.setText(url); window.dest.setText(str(OUT/label))
            QTest.mouseClick(window.button,Qt.MouseButton.LeftButton)
            deadline=time.monotonic()+100
            while window.rows is None and window.error is None and time.monotonic()<deadline:
                app.processEvents(); QTest.qWait(30)
            if window.worker.isRunning(): window.worker.wait(10000)
            app.processEvents()
            item={"case":label,"rows":window.rows,"error":window.error,"gui_rows":window.tree.topLevelItemCount()}
            report["cases"].append(item)
            window.grab().save(str(OUT/f"{label}-ui.png"))
            assert window.error is None,window.error
            assert window.rows and len(window.rows)>=2,"Expected multiple pages discovered"
            assert window.tree.topLevelItemCount()==len(window.rows),"UI results missing"
            assert all(row["offline_heading"] and row["inline_styles"]>0 for row in window.rows),"Offline rendering/style absent"
        report["status"]="PASS"
    except Exception:
        report["error"]=traceback.format_exc()
    finally:
        server.shutdown(); server.server_close()
        (OUT/"result.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        print(json.dumps(report,indent=2))
    return 0 if report["status"]=="PASS" else 1

if __name__=="__main__": raise SystemExit(main())

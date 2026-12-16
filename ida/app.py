"""Native application entry point, also used by integration tests."""
import sys,os
from pathlib import Path
from queue import Queue
from threading import Event
from PySide6.QtCore import QThread,Signal,Qt,QTimer
from PySide6.QtGui import QFont,QColor
from PySide6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QGridLayout,QLineEdit,QProgressBar,QPushButton,QTreeWidget,QTreeWidgetItem,QLabel,QFileDialog,QSpinBox,QCheckBox,QComboBox,QGroupBox)
from .engine import Session
class Worker(QThread):
    ready=Signal(object);done=Signal(str,object);failed=Signal(str);progress=Signal(str,object)
    def __init__(self,state,headless,session_factory=Session):
        super().__init__();self.state=state;self.headless=headless;self.session_factory=session_factory;self.queue=Queue();self.cancel=Event()
    def run(self):
        session=None
        try:
            session=self.session_factory(self.state,self.headless,lambda text,rows:self.progress.emit(text,rows))
            session.stop=self.cancel
            self.ready.emit(session.restore())
            while True:
                cmd,args=self.queue.get()
                if cmd=="close":break
                try:
                    if cmd=="test" and self.headless:result=args[0](session)
                    else:result=getattr(session,cmd)(*args)
                    self.done.emit(cmd,result)
                except Exception as e:self.failed.emit(type(e).__name__+": "+str(e) if isinstance(e,ValueError) else type(e).__name__+": operation failed")
        except Exception as e:self.failed.emit("Browser could not start: "+type(e).__name__)
        finally:
            if session:session.close()

class Window(QWidget):
    def __init__(self,state,headless=False,session_factory=Session,connector_trial=False):
        super().__init__();self.connector_trial=connector_trial;self.setWindowTitle("IDA | Information Discovery & Acquisition");self.resize(1180,760)
        self.state=Path(state);self.rows=[];self.busy=False;self.last=None;self.error=None;self.keep_selection=None;self.fields=[]
        v=QVBoxLayout(self);v.setContentsMargins(22,18,22,18);v.setSpacing(12)
        title=QLabel("Information Discovery & Acquisition");title.setObjectName("heading");v.addWidget(title)
        v.addWidget(QLabel("Discover resources, select what matters, and save organized local files."))
        self.url=QLineEdit();self.url.setPlaceholderText("https://…")
        self.open=QPushButton("Open browser / sign in");self.discover=QPushButton("Discover");self.resume=QPushButton("Resume discovery")
        r=QHBoxLayout();r.addWidget(self.url,1);r.addWidget(self.open);r.addWidget(self.discover);r.addWidget(self.resume);v.addLayout(r)
        self.scope=QLineEdit("*");self.scope.setToolTip("Use * for the site or enter path prefixes, e.g. /course/; /lesson/. Advanced: regex:pattern.");self.limit=QSpinBox();self.limit.setRange(1,10000);self.limit.setValue(100)
        scope=QHBoxLayout();scope.addWidget(QLabel("Scope"));scope.addWidget(self.scope,1);scope.addWidget(QLabel("Items per pass"));scope.addWidget(self.limit);v.addLayout(scope)
        self.dest=QLineEdit(str(Path.home()/"Downloads"/"IDA"));browse=QPushButton("Browse…");self.browse=browse
        browse.clicked.connect(lambda:self.choose());r=QHBoxLayout();r.addWidget(QLabel("Destination"));r.addWidget(self.dest,1);r.addWidget(browse);v.addLayout(r)
        f=QFormLayout();self.filename=QLineEdit("{Title}");self.folders=QLineEdit("{Section}/{ContentTitle}");f.addRow("Filename",self.filename);f.addRow("Folder",self.folders);v.addLayout(f)
        row=QHBoxLayout();row.addWidget(QLabel("Insert variable"));self.variable=QComboBox();row.addWidget(self.variable,1)
        self.insert_filename=QPushButton("Into filename");self.insert_folder=QPushButton("Into folder");row.addWidget(self.insert_filename);row.addWidget(self.insert_folder);v.addLayout(row)
        self.insert_filename.clicked.connect(lambda:self.filename.insert(self.variable.currentText()))
        self.insert_folder.clicked.connect(lambda:self.folders.insert(self.variable.currentText()))
        self.show_fields([])
        self.advanced=QGroupBox("Metadata fields and presets");self.advanced.setCheckable(True);self.advanced.setChecked(False);av=QVBoxLayout(self.advanced)
        self.field_panel=QWidget();af=QGridLayout(self.field_panel);self.field_name=QLineEdit();self.field_selector=QLineEdit();self.field_mode=QComboBox();self.field_mode.addItems(["text","attribute"]);self.field_attribute=QLineEdit();self.field_fallback=QLineEdit("Unknown")
        af.addWidget(QLabel("Variable"),0,0);af.addWidget(self.field_name,0,1);af.addWidget(QLabel("Selector"),0,2);af.addWidget(self.field_selector,0,3)
        af.addWidget(QLabel("Extract"),1,0);af.addWidget(self.field_mode,1,1);af.addWidget(QLabel("Attribute"),1,2);af.addWidget(self.field_attribute,1,3)
        af.addWidget(QLabel("Missing value"),2,0);af.addWidget(self.field_fallback,2,1,1,3)
        row=QHBoxLayout();self.pick=QPushButton("Pick in browser");self.savefield=QPushButton("Save field");self.evaluate=QPushButton("Evaluate fields")
        self.savepreset=QPushButton("Save preset");self.loadpreset=QPushButton("Load preset")
        for button in (self.pick,self.savefield,self.evaluate,self.savepreset,self.loadpreset):row.addWidget(button)
        af.addLayout(row,3,0,1,4);self.field_status=QLabel("No custom fields");af.addWidget(self.field_status,4,0,1,4);av.addWidget(self.field_panel);self.field_panel.hide();self.advanced.toggled.connect(self.field_panel.setVisible);v.addWidget(self.advanced)
        self.type_panel=QGroupBox("Optional resource-type naming");self.type_panel.setCheckable(True);self.type_panel.setChecked(False)
        tl=QVBoxLayout(self.type_panel);self.type_body=QWidget();tf=QGridLayout(self.type_body)
        self.type_kind=QComboBox();self.type_kind.addItems(["html","document","image","media","caption","archive","file"])
        self.type_filename=QLineEdit();self.type_filename.setPlaceholderText("Blank removes override")
        self.type_folders=QLineEdit();self.type_folders.setPlaceholderText("Blank saves flat")
        self.type_save=QPushButton("Save override")
        for i,(label,widget) in enumerate((("Type",self.type_kind),("Filename",self.type_filename),("Folder",self.type_folders))):
            tf.addWidget(QLabel(label),0,i);tf.addWidget(widget,1,i)
        tf.addWidget(self.type_save,1,3);tl.addWidget(self.type_body);self.type_body.hide();self.type_panel.toggled.connect(self.type_body.setVisible);v.addWidget(self.type_panel)
        self.type_rules={};self.type_kind.currentTextChanged.connect(self.show_type_rule)
        self.type_save.clicked.connect(lambda:self.submit("set_type_rule",self.type_kind.currentText(),self.type_filename.text(),self.type_folders.text()))
        q=QHBoxLayout();q.addWidget(QLabel("Stream quality"));self.quality=QComboBox();self.quality.addItems(["best","720p","480p"]);q.addWidget(self.quality);q.addStretch(1);v.addLayout(q)
        r=QHBoxLayout();self.preview=QPushButton("Preview paths");self.selectall=QPushButton("Select visible");self.clear=QPushButton("Clear visible");self.filter=QLineEdit();self.filter.setPlaceholderText("Filter resources…")
        for w in (self.preview,self.selectall,self.clear):r.addWidget(w)
        r.addWidget(self.filter,1);self.kind_filter=QComboBox();self.kind_filter.addItems(["All types","html","document","image","media","caption","archive","file","unknown"]);r.addWidget(self.kind_filter);v.addLayout(r)
        self.tree=QTreeWidget();self.tree.setHeaderLabels(["Resource","Type","Output path","Status"]);self.tree.setAlternatingRowColors(True);self.tree.setMinimumHeight(240);self.tree.setColumnWidth(0,310);self.tree.setColumnWidth(1,95);self.tree.setColumnWidth(2,490);v.addWidget(self.tree,1)
        self.selection_summary=QLabel("0 selected");v.addWidget(self.selection_summary)
        self.activity=QProgressBar();self.activity.setRange(0,0);self.activity.setTextVisible(False);self.activity.setMaximumHeight(7);v.addWidget(self.activity)
        r=QHBoxLayout();self.status=QLabel("Starting browser…");self.status.setWordWrap(True);self.cancel=QPushButton("Stop");self.acquire=QPushButton("Acquire selected");self.receipt=QPushButton("Export receipt");r.addWidget(self.status,1);r.addWidget(self.receipt);r.addWidget(self.cancel);r.addWidget(self.acquire);v.addLayout(r)
        self.setStyleSheet("QWidget{font-size:13px} QLabel#heading{font-size:23px;font-weight:600} QPushButton{padding:8px 12px} QLineEdit{padding:6px} QTreeWidget{padding:3px} QHeaderView::section{padding:7px;font-weight:600}")
        self.worker=Worker(state,headless,session_factory);self.worker.ready.connect(self.started);self.worker.done.connect(self.finished);self.worker.failed.connect(self.failed);self.worker.progress.connect(self.progress);self.worker.start()
        self.open.clicked.connect(lambda:self.submit("open",self.url.text()))
        self.discover.clicked.connect(lambda:self.submit("discover",self.url.text(),self.scope.text(),self.limit.value(),False))
        self.resume.clicked.connect(lambda:self.submit("discover",self.url.text(),self.scope.text(),self.limit.value(),True))
        self.preview.clicked.connect(lambda:self.submit("preview",self.dest.text(),self.filename.text(),self.folders.text(),self.selected()))
        self.acquire.clicked.connect(self.start_acquire)
        self.pick.clicked.connect(self.start_pick)
        self.savefield.clicked.connect(lambda:self.submit("define_field",self.field_name.text(),self.field_selector.text(),self.field_mode.currentText(),self.field_attribute.text(),self.field_fallback.text()))
        self.evaluate.clicked.connect(lambda:self.submit("apply_fields"))
        self.savepreset.clicked.connect(self.save_preset)
        self.loadpreset.clicked.connect(self.load_preset)
        self.quality.currentTextChanged.connect(lambda value:self.submit("set_media_quality",value) if not self.busy else None)
        self.receipt.clicked.connect(self.save_receipt)
        self.cancel.clicked.connect(self.worker.cancel.set)
        self.selectall.clicked.connect(lambda:self.set_checks(True));self.clear.clicked.connect(lambda:self.set_checks(False));self.filter.textChanged.connect(self.apply_filter);self.kind_filter.currentTextChanged.connect(lambda _:self.apply_filter(self.filter.text()));self.tree.itemChanged.connect(lambda *_:self.update_summary())
        if connector_trial:
            self.setWindowTitle("IDA — Browser connector trial");self.open.setText("Open in connected browser");self.url.setPlaceholderText("Leave blank to use connected tab")
        self.controls(False)
    def show_type_rule(self,*args):
        rule=self.type_rules.get(self.type_kind.currentText(),{})
        self.type_filename.setText(rule.get("filename",""));self.type_folders.setText(rule.get("folders",""))
    def show_fields(self,fields):
        self.fields=fields
        names=["Title","Section","ContentTitle","ParentTitle","H1","H2","H3","PageTitle","PublishedDate","ModifiedDate","AcquisitionDate","Sequence","Type","Extension","ResourceName","LinkText","Language","MediaGroup"]+[x["name"] for x in fields]
        current=self.variable.currentText();self.variable.clear();self.variable.addItems(["{"+x+"}" for x in names])
        if current:self.variable.setCurrentText(current)
        if hasattr(self,"field_status"):self.field_status.setText("Available variables: "+", ".join("{"+x["name"]+"}" for x in fields) if fields else "No custom fields")
    def start_pick(self):
        item=self.tree.currentItem()
        if not item:self.status.setText("Select a representative webpage in the tree.");return
        self.submit("pick_field",item.data(0,Qt.ItemDataRole.UserRole),self.field_name.text(),self.field_mode.currentText(),self.field_attribute.text(),self.field_fallback.text())
    def save_receipt(self):
        path,_=QFileDialog.getSaveFileName(self,"Save acquisition receipt",str(Path(self.dest.text())/"IDA-receipt.json"),"JSON receipt (*.json)")
        if path:self.submit("export_receipt",path)
    def save_preset(self):
        path,_=QFileDialog.getSaveFileName(self,"Save website preset","","IDA preset (*.json)")
        if path:self.submit("export_preset",path,self.scope.text(),self.filename.text(),self.folders.text())
    def load_preset(self):
        path,_=QFileDialog.getOpenFileName(self,"Open website preset","","IDA preset (*.json)")
        if path:self.submit("import_preset",path)
    def choose(self):
        path=QFileDialog.getExistingDirectory(self,"Select output folder",self.dest.text())
        if path:self.dest.setText(path)
    def controls(self,enabled):
        self.busy=not enabled
        for w in (self.open,self.discover,self.resume,self.preview,self.acquire,self.selectall,self.clear,self.pick,self.savefield,self.evaluate,self.savepreset,self.loadpreset,self.type_save,self.receipt):w.setEnabled(enabled)
        self.cancel.setEnabled(not enabled);self.quality.setEnabled(enabled)
        for w in (self.url,self.scope,self.limit,self.dest,self.browse,self.filename,self.folders,self.advanced,self.type_panel,self.tree,self.variable,self.insert_filename,self.insert_folder,self.filter,self.kind_filter):w.setEnabled(enabled)
        self.activity.setVisible(not enabled)
        if self.connector_trial:
            for w in (self.resume,self.pick,self.evaluate,self.savefield,self.savepreset,self.loadpreset,self.quality,self.limit):w.setEnabled(False)
    def started(self,data):
        self.display(data["rows"]);self.show_fields(data.get("fields",[]));self.type_rules=data.get("type_rules",{});self.show_type_rule()
        settings=data["discovery"]
        if settings:self.url.setText(settings["start"]);self.scope.setText(settings["scope"])
        if data["destination"]:self.dest.setText(data["destination"])
        if data["templates"]:self.filename.setText(data["templates"]["filename"]);self.folders.setText(data["templates"]["folders"])
        self.preview_config=(self.dest.text(),self.filename.text(),self.folders.text()) if data["destination"] else None
        self.quality.blockSignals(True);self.quality.setCurrentText(data.get("media_quality","best"));self.quality.blockSignals(False)
        self.controls(True);self.status.setText("Connector trial · connect a browser tab, then Discover" if self.connector_trial else "Browser ready · "+str(data["pending"])+" pending")
    def start_acquire(self):
        if getattr(self,"preview_config",None)!=(self.dest.text(),self.filename.text(),self.folders.text()):
            self.status.setText("Preview the current destination and naming rules first.")
            return
        self.submit("acquire",self.selected())
    def submit(self,cmd,*args):
        if self.busy:return
        if cmd=="preview":self.submitted_preview=tuple(args[:3])
        self.keep_selection=set(self.selected()) if cmd in ("define_field","pick_field","apply_fields","import_preset","export_preset","set_type_rule","set_media_quality","test") else None
        if cmd=="discover" and not args[-1]:self.preview_config=None
        self.last=None;self.error=None;self.worker.cancel.clear();self.controls(False);self.status.setText("Working: "+cmd);self.worker.queue.put((cmd,args))
    def finished(self,cmd,value):
        self.last=(cmd,value)
        if isinstance(value,list):self.display(value)
        if cmd in ("define_field","pick_field","apply_fields","import_preset","set_type_rule"):self.preview_config=None
        if isinstance(value,dict) and "type_rules" in value:self.type_rules=value["type_rules"];self.show_type_rule()
        if isinstance(value,dict) and "media_quality" in value:
            self.quality.blockSignals(True);self.quality.setCurrentText(value["media_quality"]);self.quality.blockSignals(False)
        if isinstance(value,dict) and "fields" in value:self.show_fields(value["fields"])
        if cmd=="pick_field":
            self.field_selector.setText(value["rule"]["selector"])
            self.field_selector.setToolTip("Sample: "+value.get("sample","")[:300]+"\nAttributes: "+", ".join(value.get("attributes",[])))
        if cmd=="import_preset":
            p=value["preset"];self.scope.setText(p["scope"]);self.filename.setText(p["filename"]);self.folders.setText(p["folders"])
        if cmd=="preview":self.preview_config=self.submitted_preview
        if cmd=="export_receipt":self.status.setText("Receipt exported")
        elif cmd not in ("discover","acquire"):self.status.setText("Ready · "+str(len(self.rows))+" resources" if cmd!="open" else "Browser open · sign in if needed")
        self.keep_selection=None;self.controls(True)
    def failed(self,msg):
        self.keep_selection=None;self.error=msg;self.status.setText(msg);self.controls(True)
    def progress(self,msg,rows):
        self.status.setText(msg);self.display(rows)
    def display(self,rows):
        self.rows=rows;self.tree.blockSignals(True);self.tree.clear();items={}
        for r in rows:
            item=QTreeWidgetItem([r.title,r.kind,r.path,r.status]);item.setData(0,Qt.ItemDataRole.UserRole,r.id)
            item.setToolTip(2,r.path);item.setToolTip(3,r.message or r.status);item.setToolTip(0,(r.message or r.title)+("\n"+r.media_group if r.media_group else "")+("\nAssembled from "+r.stream.upper() if r.stream else "")+("\nLanguage: "+r.language if r.language else "")+("\nMetadata: "+", ".join(k+": "+v for k,v in r.issues.items()) if r.issues else ""));item.setCheckState(0,Qt.CheckState.Checked if (r.id in self.keep_selection if self.keep_selection is not None else r.selected) else Qt.CheckState.Unchecked)
            if r.status in ("unsupported","unreachable"):item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            if r.status=="complete":item.setForeground(3,QColor("#168046"))
            elif r.status in ("failed","unreachable"):item.setForeground(3,QColor("#b42318"))
            items[r.id]=item
        for r in rows:
            item=items[r.id]
            if r.parent in items:items[r.parent].addChild(item)
            else:self.tree.addTopLevelItem(item)
        self.tree.expandAll();self.tree.blockSignals(False);self.apply_filter(self.filter.text());self.update_summary()
    def items(self):
        def walk(item):
            yield item
            for j in range(item.childCount()):yield from walk(item.child(j))
        for j in range(self.tree.topLevelItemCount()):yield from walk(self.tree.topLevelItem(j))
    def selected(self):return [i.data(0,Qt.ItemDataRole.UserRole) for i in self.items() if i.checkState(0)==Qt.CheckState.Checked]
    def set_checks(self,on):
        self.tree.blockSignals(True)
        for i in self.items():
            if not i.isHidden() and self.matches(i) and i.flags()&Qt.ItemFlag.ItemIsUserCheckable:i.setCheckState(0,Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        self.tree.blockSignals(False);self.update_summary()
    def matches(self,item):
        value=self.filter.text().casefold();kind=self.kind_filter.currentText()
        return (kind=="All types" or item.text(1)==kind) and (not value or value in " ".join(item.text(j) for j in range(4)).casefold())
    def apply_filter(self,value):
        for i in reversed(list(self.items())):
            i.setHidden(not(self.matches(i) or any(not i.child(j).isHidden() for j in range(i.childCount()))))
        self.update_summary()
    def update_summary(self):
        if hasattr(self,"selection_summary"):
            chosen=set(self.selected());done=sum(r.id in chosen and r.status=="complete" for r in self.rows)
            visible=sum(not i.isHidden() and self.matches(i) for i in self.items())
            self.selection_summary.setText(f"{len(chosen)} selected · {done} complete · {visible} matching / {len(self.rows)} resources")
    def closeEvent(self,event):
        self.worker.cancel.set();self.worker.queue.put(("close",()))
        if self.worker.wait(45000):event.accept()
        else:self.status.setText("Waiting for browser operation to finish");event.ignore()
def main():
    app=QApplication(sys.argv)
    if sys.platform=="win32":app.setFont(QFont("Segoe UI",10))
    state=Path(os.environ.get("LOCALAPPDATA",Path.home()/".local"/"share"))/"IDA"
    from . import __version__
    smoke=None
    if "--smoke" in sys.argv:
        smoke=Path(sys.argv[sys.argv.index("--smoke")+1]).resolve()
        smoke.mkdir(parents=True,exist_ok=True)
        state=smoke/"state"
    w=Window(state);w.setWindowTitle("IDA "+__version__+" | Information Discovery & Acquisition");w.show()
    if smoke:
        import time,json
        started=time.monotonic()
        def inspect():
            if w.busy and not w.error and time.monotonic()-started<90:
                QTimer.singleShot(100,inspect);return
            ok=not w.busy and not w.error and w.status.text().startswith("Browser ready")
            w.grab().save(str(smoke/"native-startup.png"))
            (smoke/"startup.json").write_text(json.dumps({"pass":bool(ok),"version":__version__,"status":w.status.text()},indent=2),encoding="utf-8")
            w.close();app.exit(0 if ok else 1)
        QTimer.singleShot(100,inspect)
    return app.exec()

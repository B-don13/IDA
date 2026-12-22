"""Opt-in textbook workspace reusing the website application's inventory and capture UI."""
from dataclasses import replace
from pathlib import Path
from tkinter import ttk, filedialog, messagebox, simpledialog
import tkinter as tk
import json
from .app import App
from . import __version__
from .controller import browser_endpoint, discover
from .scope import default_scope, inside, scope_pattern
from .textbook import inspect_book, preview, export_book
from .metadata import Page

class TextbookApp(App):
    is_textbook=True
    def __init__(self, root):
        self.book=None; self.exploration={}; self._ready=False
        super().__init__(root)
        root.title(f"IDA {__version__} — HTML textbook acquisition")
        self.destination.set(str(Path.home()/"Documents"/"IDA-Textbook-Acquisition"))
        self.max_depth.set("1");self.max_pages.set("100")
        self.url_entry.configure(state="readonly")
        form=self.url_entry.master
        for w in form.winfo_children():
            if isinstance(w,ttk.Label):
                if w.cget("text")=="Website address":w.configure(text="HTML textbook")
                if w.cget("text")=="Scope (blank = automatic)":w.configure(text="URL prefix (optional)")
            if isinstance(w,ttk.Button) and w.cget("text")=="Scope help":w.configure(command=self.show_scope_help)
        self.discover_btn.configure(text="Scan textbook")
        self.auto_btn.configure(text="Clear URL prefix")
        self.file_btn=ttk.Button(form,text="Open HTML…",command=self.choose_file)
        self.file_btn.grid(row=0,column=3,sticky="ew",padx=(4,0))
        self.folder_btn=ttk.Button(form,text="Open folder…",command=self.choose_folder)
        self.folder_btn.grid(row=0,column=4,sticky="ew",padx=(4,0))
        self.additional_btn.configure(text="Explore linked page…",command=self.explore)
        self.retry_discover_btn.configure(text="Rescan / merge",command=lambda:self.start_discover(True))
        self.export_book_btn=ttk.Button(self.header,text="Portable textbook…",command=self.export_dialog)
        self.export_book_btn.pack(side="right",padx=6)
        self.references_btn=ttk.Button(self.header,text="Link details",command=self.reference_dialog)
        self.references_btn.pack(side="right",padx=6)
        self.pick_btn.configure(text="Website-only metadata")
        self.image_check.configure(text="Images included in scan")
        self.include_images.set(True)
        self._ready=True;self.inputs_changed();self.refresh()
        self.status.set("Choose an HTML file or folder. Scan locally first; select remote resources to acquire.")

    def show_scope_help(self):
        messagebox.showinfo("Textbook scope","Blank: all explicit remote references in the local textbook, without navigating websites.\n\nOptional HTTP(S) URL prefix limits the candidates offered. Explore linked page explicitly traverses one selected page within its chosen URL scope and crawl limits. Existing local references are preserved.",parent=self.root)

    def choose_file(self):
        path=filedialog.askopenfilename(parent=self.root,filetypes=[("HTML documents","*.html *.htm *.xhtml")])
        if path:self.choose_source(path)
    def choose_folder(self):
        path=filedialog.askdirectory(parent=self.root,title="Choose textbook folder and its supporting files")
        if path:self.choose_source(path)
    def choose_source(self,path):
        if self.book and self.pages:
            if not messagebox.askyesno("Switch textbooks","Save the current inventory and switch to a different textbook? Existing downloaded files will be retained.",parent=self.root):return
            self.save_session()
        self.book=None; self.exploration={};self.pages=[];self.done=set();self.selected=set();self.row_status={};self.locked_paths=None;self.inventory_key=None;self.discovered_input_key=None
        self.url.set(str(Path(path).resolve()))
        # Keep each textbook's acquisition session independent by default.
        from .metadata import clean
        self.destination.set(str(Path.home()/"Documents"/"IDA-Textbook-Acquisition"/clean(Path(path).stem)))
        self.refresh()
    def input_key(self):
        return (self.url.get().strip(),self.scope.get().strip(),self.max_pages.get().strip(), self.max_depth.get().strip(),self.exclude_terms.get().strip(),True)
    def lesson_coverage(self):return None
    def report_data(self):
        data=super().report_data()
        data["mode"]="textbook"
        data["textbook"]=self.book
        data["exploration"]=self.exploration
        return data
    def inputs_changed(self,*args):
        if not hasattr(self,"scope_display"):return
        self.scope_display.set("Scan explicit links only"+(" — URL prefix: "+self.scope.get() if self.scope.get().strip() else " — all referenced sites"))
        if self._ready:self.refresh()
    def save_session(self):
        if not self.book:return
        super().save_session()
    def load_session(self,from_path=None):
        super().load_session(from_path)
        self.refresh()
    def refresh(self):
        super().refresh()
        if not self._ready:return
        self.pick_btn.state(["disabled"])
        self.image_check.state(["disabled"])
        self.file_btn.state(["disabled"] if self.active else ["!disabled"])
        self.folder_btn.state(["disabled"] if self.active else ["!disabled"])
        self.url_entry.state(["readonly"])
        self.retry_discover_btn.state(["!disabled"] if self.book and not self.active else ["disabled"])
        self.additional_btn.state(["!disabled"] if self.book and not self.active and self.compatible_inventory() else ["disabled"])
        for w in (self.export_book_btn,self.references_btn):
            w.state(["!disabled"] if self.book and not self.active else ["disabled"])
    def start_discover(self,retry=False,extra_seeds=()):
        if self.active:return
        source=self.url.get().strip(); scope=self.scope.get().strip()
        if not source:self.status.set("Choose an HTML file or folder first.");return
        try:
            if scope:scope_pattern(scope)
            _,_,excluded=self.crawl_settings()
            if Path(self.destination.get()).resolve().is_relative_to(Path(source).resolve() if Path(source).is_dir() else Path(source).resolve().parent):raise ValueError("Choose an acquisition folder outside the textbook source folder.")
        except Exception as exc:self.status.set(str(exc));return
        if self.book and source!=self.book.get("source"):self.status.set("Use Open HTML or Open folder to switch sources.");return
        key=self.input_key()
        self.status.set("Scanning HTML references locally…")
        def work():
            book,pages=inspect_book(source,scope,excluded,self.stop_event.is_set)
            self.events.put(("textbook_scanned",book,pages,key))
        self.launch(work)

    def poll(self):
        # Dispatch textbook-only events through the shared Tk event loop.
        super().poll()
    def handle_textbook_event(self,event):
        kind=event[0]
        if kind=="textbook_scanned":
            _,book,pages,key=event
            self.book=book;self.inventory_key=key;self.discovered_input_key=key
            # Scope changes hide out-of-scope candidate rows; saved resources remain
            # available for reuse, but are not silently selected for a new transfer.
            if self.pages:
                self.apply_recovery(pages,[],set())
                allowed={p.url for p in pages}
                self.selected={i for i in self.selected if self.pages[i].url in allowed or self.pages[i].url in self.exploration}
                for i,p in enumerate(self.pages):
                    if i not in self.done and p.url not in allowed and p.url not in self.exploration:self.row_status[i]="No longer referenced / outside scope"
                    elif self.row_status.get(i)=="No longer referenced / outside scope":self.row_status[i]="Ready"
            else:
                from .controller import sort_pages
                self.pages=sort_pages(pages);self.done=set();self.selected=set();self.row_status={};self.locked_paths=None
            self.status.set(f"{len(book['documents'])} HTML documents; {len(book['references'])} references; {len(self.pages)} unique resources in inventory. Select resources to acquire.")
            self.refresh();self.save_session()
        elif kind=="textbook_explored":
            _,pages,issues,seed=event
            for p in pages:self.exploration[p.url]=seed
            self.apply_recovery(pages,issues,set())
            self.save_session()
        elif kind=="textbook_exported":
            self.status.set(f"Portable textbook exported: {event[2]} localized references. {event[1]}")
            messagebox.showinfo("Portable textbook",self.status.get(),parent=self.root)

    def explore(self):
        if self.active or not self.book:return
        choices=[(i,p) for i,p in enumerate(self.pages) if i in self.selected and p.kind=="html"]
        if len(choices)!=1:
            messagebox.showinfo("Explore linked page","Check exactly one web page for additional discovery. This uses normal website discovery, with explicit scope and limits.",parent=self.root);return
        _,p=choices[0]
        try:
            scope=simpledialog.askstring("Explore scope","Only navigate pages within this URL prefix:",initialvalue=self.scope.get().strip() or default_scope(p.url),parent=self.root)
            if not scope:return
            if not inside(p.url,scope):raise ValueError("Linked page must be inside the chosen scope.")
            outer=self.scope.get().strip()
            if outer and not inside(scope,outer):raise ValueError("Exploration scope must remain inside the textbook URL prefix.")
            max_pages,max_depth,excluded=self.crawl_settings()
            if max_depth==0:raise ValueError("Choose a positive bounded link depth (Crawl limits).")
            ep=self.endpoint_override or browser_endpoint()
        except Exception as exc:self.status.set(str(exc));return
        self.status.set("Exploring selected linked page…")
        def work():
            pages,issues=discover(p.url,scope,ep,lambda s:self.events.put(("status",s)),self.stop_event.is_set,
                max_pages=max_pages,max_depth=max_depth,exclude_terms=excluded,include_images=True,diagnostic=lambda d:self.events.put(("diagnostic",d)))
            # Keep the original explicit URL identity/metadata as a candidate;
            # additional resources retain actual browser-observed source page.
            pages=[replace(q,course=p.course,section=p.section) for q in pages]
            self.events.put(("textbook_explored",pages,issues,p.url))
        self.launch(work)
    def start_capture(self,retry=False):
        # Never acquire old unsaved rows outside the chosen current prefix.
        scope=self.scope.get().strip()
        try:_,_,excluded=self.crawl_settings()
        except ValueError as exc:self.status.set(str(exc));return
        explicit={r["target"] for r in (self.book or {}).get("references",[]) if r["status"]=="candidate"}
        eligible=lambda p:(p.url in explicit or p.url in self.exploration) and (not scope or inside(p.url,scope) or (p.url in self.exploration and inside(self.exploration[p.url],scope))) and not any(x.casefold() in p.url.casefold() for x in excluded)
        # Unchecked references outside the current filter may remain in saved history.
        blocked=[i for i,p in enumerate(self.pages) if not eligible(p) and ((i in self.selected and i not in self.done) or (retry and self.row_status.get(i,"").startswith("Failed")))]
        if blocked:self.status.set("Some unsaved checked/failed resources are outside the current URL prefix. Clear the filter or deselect them.");return
        if self.book:
            root=Path(self.book["root"]).resolve()
            if Path(self.destination.get()).resolve().is_relative_to(root):
                self.status.set("Choose an acquisition folder outside the source textbook folder.");return
        super().start_capture(retry)
    def reference_dialog(self):
        if not self.book:return
        dialog=tk.Toplevel(self.root);dialog.title("Textbook references and provenance");dialog.geometry("900x480")
        tree=ttk.Treeview(dialog,columns=("doc","chapter","label","status"),show="headings")
        for key,label in zip(tree["columns"],("HTML document","Chapter / section","Reference","Status")):
            tree.heading(key,text=label);tree.column(key,width=200)
        scroll=ttk.Scrollbar(dialog,orient="vertical",command=tree.yview);tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y");tree.pack(fill="both",expand=True)
        for r in self.book["references"]:tree.insert("","end",values=(r["document"],r["chapter"],r["title"] or r["tag"],r["status"]))
        dialog.transient(self.root)
    def export_dialog(self):
        if not self.book or self.active:return
        try:rows=preview(self.book,self.pages,self.paths,self.destination.get())
        except (OSError,ValueError) as exc:messagebox.showerror("Export preview",str(exc),parent=self.root);return
        dialog=tk.Toplevel(self.root);dialog.title("Portable textbook — link preview");dialog.geometry("950x500")
        count=sum(r["status"]=="local replacement" for r in rows)
        ttk.Label(dialog,text=f"{count} verified local link replacements / {len(rows)} references. Original files and unresolved links are preserved.").pack(padx=8,pady=8)
        frame=ttk.Frame(dialog);frame.pack(fill="both",expand=True)
        tree=ttk.Treeview(frame,columns=("doc","label","status","output"),show="headings")
        for col,label in zip(tree["columns"],("HTML document","Reference","Result","Local path")):
            tree.heading(col,text=label);tree.column(col,width=220)
        scroll=ttk.Scrollbar(frame,orient="vertical",command=tree.yview);tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y");tree.pack(fill="both",expand=True)
        for r in rows:tree.insert("","end",values=(r["document"],r["label"],r["status"],r["path"]))
        def begin():
            parent=filedialog.askdirectory(parent=dialog,title="Choose parent directory for a new portable textbook")
            if not parent:return
            name=simpledialog.askstring("Package name","New package folder name:",initialvalue=Path(self.book["source"]).stem+" - Offline",parent=dialog)
            if not name:return
            if Path(name).name!=name or name in (".",".."):messagebox.showerror("Package name","Choose a single folder name.",parent=dialog);return
            out=Path(parent)/name
            book=self.book;pages=list(self.pages);paths=list(self.paths);acq=self.destination.get()
            dialog.destroy();self.status.set("Building portable textbook from verified files…")
            def work():
                path,n=export_book(book,pages,paths,acq,out,self.stop_event.is_set)
                self.events.put(("textbook_exported",path,n))
            self.launch(work)
        ttk.Button(dialog,text="Export new package…",command=begin).pack(side="right",padx=10,pady=8)
        ttk.Button(dialog,text="Close",command=dialog.destroy).pack(side="right",pady=8)
        dialog.transient(self.root)

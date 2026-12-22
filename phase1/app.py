"""IDA desktop controller. Discovery and HTML capture are external engines."""
import queue, threading, tkinter as tk, json, re
from dataclasses import asdict
from . import __version__
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path,PurePosixPath
from .controller import browser_endpoint,default_scope,discover,capture,sort_pages
from .identity import logical_url
from .scope import inside
from .link_policy import excluded_action
from .locator_refresh import stable_locator
from .session import store as store_session,restore as restore_session,NAME as SESSION_NAME
from .metadata import Page, plan_paths, render_template, BUILTIN_FIELDS
from .picker import choose_element
from .presets import read_presets,save_preset,default_path as presets_path
from .reporting import redact,issue_counts
from .inventory_view import FILTER_TYPES,resource_type,visible_indexes,natural_key,inventory_group,display_name
from .media_kind import caption_playlist
from .media_plan import selected_plan,preference_groups
from .file_output import provisional_file_type
from .curriculum import course_coverage

class App:
    def __init__(self,root):
        self.root=root;root.title(f"IDA {__version__} — Website acquisition");root.geometry(f"{min(1380,root.winfo_screenwidth()-60)}x{min(780,root.winfo_screenheight()-125)}+20+20");root.minsize(950,560)
        self.pages=[];self.paths=[];self.selected=set();self.done=set();self.events=queue.Queue()
        self.stop_event=threading.Event();self.active=False;self.endpoint_override=None
        self.inventory_key=None;self.discovered_input_key=None;self.visited_requests=set();self.crawl_summaries=[];self.lecture_aliases=set();self.advertised_lesson_ids=set();self.diagnostics=[];self.operation_errors=[];self.config_controls=[];self.locked_paths=None
        self.url=tk.StringVar();self.scope=tk.StringVar();self.destination=tk.StringVar(value=str(Path.home()/"Downloads"/"IDA"))
        self.name_mode=tk.StringVar(value="Heading");self.section_folders=tk.BooleanVar(value=True)
        self.name_template=tk.StringVar();self.folder_template=tk.StringVar()
        self.max_pages=tk.StringVar(value="1000");self.max_depth=tk.StringVar(value="50");self.exclude_terms=tk.StringVar()
        self.include_images=tk.BooleanVar(value=False)
        self.prefer_one_video=tk.BooleanVar(value=True)
        self.search_text=tk.StringVar()
        self.type_filter=tk.StringVar(value="All types")
        self.selected_only=tk.BooleanVar(value=False)
        self.group_only=tk.BooleanVar(value=False)
        self.selection_summary=tk.StringVar(value="Showing 0 of 0 | Selected 0 | Saved 0")
        self.sort_field=""
        self.sort_descending=False
        self.visible_rows=[];self.related_source=None
        self.custom_selectors={};self.type_templates={};self.preset_name=tk.StringVar()
        self.status=tk.StringVar(value="Enter a website address. For signed-in sites, open the site in Chrome first.")
        style=ttk.Style(root)
        try:style.theme_use("clam")
        except tk.TclError:pass
        style.configure("TFrame",background="#eef2f7")
        style.configure("TLabel",background="#eef2f7",foreground="#17253a",font=("Segoe UI",10))
        style.configure("Heading.TLabel",font=("Segoe UI",19,"bold"))
        style.configure("Treeview",rowheight=28,font=("Segoe UI",10))
        style.configure("Treeview.Heading",font=("Segoe UI",10,"bold"))
        style.configure("Primary.TButton",font=("Segoe UI",10,"bold"))
        body=ttk.Frame(root,padding=18);body.pack(fill="both",expand=True)
        self.settings_visible=True
        self.header=ttk.Frame(body);self.header.pack(fill="x",pady=(0,9))
        ttk.Label(self.header,text="Information Discovery & Acquisition",style="Heading.TLabel").pack(side="left")
        self.settings_button=ttk.Button(self.header,text="Hide settings",command=self.toggle_settings)
        self.settings_button.pack(side="right")
        if not getattr(self,"is_textbook",False):
            ttk.Button(self.header,text="HTML textbook…",command=self.open_textbook).pack(side="right",padx=6)
        ttk.Button(self.header,text="Naming preview",command=self.show_template_help).pack(side="right",padx=6)
        self.setup=ttk.Frame(body);self.setup.pack(fill="x",after=self.header)
        form=ttk.Frame(self.setup);form.pack(fill="x");form.columnconfigure(1,weight=1)
        ttk.Label(form,text="Website address").grid(row=0,column=0,sticky="w",pady=4)
        self.url_entry=ttk.Entry(form,textvariable=self.url);self.url_entry.grid(row=0,column=1,sticky="ew",padx=8)
        self.discover_btn=ttk.Button(form,text="Discover pages",style="Primary.TButton",command=self.start_discover);self.discover_btn.grid(row=0,column=2,sticky="ew")
        ttk.Label(form,text="Scope (blank = automatic)").grid(row=1,column=0,sticky="w",pady=4)
        self.scope_entry=ttk.Entry(form,textvariable=self.scope);self.scope_entry.grid(row=1,column=1,sticky="ew",padx=8)
        self.auto_btn=ttk.Button(form,text="Automatic scope",command=lambda:self.scope.set(""));self.auto_btn.grid(row=1,column=2,sticky="ew")
        ttk.Button(form,text="Scope help",command=self.show_scope_help).grid(row=1,column=3,sticky="ew",padx=(4,0))
        self.scope_display=tk.StringVar(value="Automatic scope is calculated from the starting address.")
        ttk.Label(form,textvariable=self.scope_display,wraplength=680).grid(row=5,column=1,columnspan=3,sticky="w",padx=8,pady=(2,0))
        ttk.Label(form,text="Save to folder").grid(row=2,column=0,sticky="w",pady=4)
        self.dest_entry=ttk.Entry(form,textvariable=self.destination);self.dest_entry.grid(row=2,column=1,sticky="ew",padx=8)
        self.browse_btn=ttk.Button(form,text="Browse…",command=self.choose_dir);self.browse_btn.grid(row=2,column=2,sticky="ew")
        ttk.Label(form,text="File name template (optional)").grid(row=3,column=0,sticky="w",pady=4)
        self.filename_entry=ttk.Entry(form,textvariable=self.name_template);self.filename_entry.grid(row=3,column=1,sticky="ew",padx=8)
        ttk.Label(form,text="Folder template (optional)").grid(row=4,column=0,sticky="w",pady=4)
        self.folder_entry=ttk.Entry(form,textvariable=self.folder_template);self.folder_entry.grid(row=4,column=1,sticky="ew",padx=8)
        ttk.Button(form,text="Naming help / preview",command=self.show_template_help).grid(row=3,column=2,rowspan=2,sticky="ew")
        options=ttk.Frame(self.setup);options.pack(fill="x",pady=(8,6))
        ttk.Label(options,text="File name:").pack(side="left")
        name=ttk.Combobox(options,textvariable=self.name_mode,values=["Heading","Title"],width=10,state="readonly");name.pack(side="left",padx=6);name.bind("<<ComboboxSelected>>",lambda e:self.refresh())
        self.section_check=ttk.Checkbutton(options,text="Section folders",variable=self.section_folders,command=self.refresh);self.section_check.pack(side="left",padx=8)
        self.config_controls=[name,self.section_check,self.dest_entry,self.browse_btn,self.filename_entry,self.folder_entry]
        settings=ttk.Frame(self.setup);settings.pack(fill="x",pady=(0,7))
        ttk.Label(settings,text="Website settings:").pack(side="left")
        self.preset_box=ttk.Combobox(settings,textvariable=self.preset_name,width=20)
        self.preset_box.pack(side="left",padx=5)
        ttk.Button(settings,text="Load preset",command=self.load_preset).pack(side="left",padx=4)
        ttk.Button(settings,text="Save preset",command=self.save_preset).pack(side="left",padx=4)
        self.pick_btn=ttk.Button(settings,text="Pick metadata from page",command=self.pick_field)
        self.pick_btn.pack(side="right",padx=4)
        ttk.Button(settings,text="Edit metadata rules",command=self.edit_field).pack(side="right",padx=4)
        self.reload_presets()
        actions=ttk.Frame(body);actions.pack(fill="x",pady=(0,8))
        ttk.Button(actions,text="Select visible",command=lambda:self.select(True)).pack(side="right")
        ttk.Button(actions,text="Clear selection",command=lambda:self.select(False)).pack(side="right",padx=6)
        self.crawl_btn=ttk.Button(options,text="Crawl limits…",command=self.crawl_options);self.crawl_btn.pack(side="right",padx=4)
        self.image_check=ttk.Checkbutton(options,text="Individual images",variable=self.include_images)
        self.image_check.pack(side="right",padx=5)
        group_strip=ttk.Frame(body);group_strip.pack(fill="x",pady=(0,8),before=actions)
        ttk.Label(group_strip,text="Course / section group:").pack(side="left",padx=(0,8))
        self.group=tk.StringVar()
        self.group_box=ttk.Combobox(group_strip,textvariable=self.group,width=62,height=25,state="readonly")
        self.group_box.pack(side="left",padx=5,fill="x",expand=True)
        self.group_box.bind("<<ComboboxSelected>>",lambda e:self.refresh())
        ttk.Button(group_strip,text="Browse groups…",command=self.browse_groups).pack(side="left",padx=5)
        self.group_btn=ttk.Button(group_strip,text="Select only group",command=self.select_group)
        self.group_btn.pack(side="left")
        self.retry_discover_btn=ttk.Button(actions,text="Continue / retry pending",command=lambda:self.start_discover(True));self.retry_discover_btn.pack(side="left",padx=4)
        self.additional_btn=ttk.Button(actions,text="Add URLs…",command=self.add_urls);self.additional_btn.pack(side="left",padx=4)
        ttk.Button(actions,text="Resume inventory…",command=self.load_session).pack(side="left",padx=4)
        ttk.Button(actions,text="Export report…",command=self.export_report).pack(side="right",padx=4)
        ttk.Button(actions,text="Discovery / errors",command=self.show_issues).pack(side="right",padx=4)
        filters=ttk.Frame(body);filters.pack(fill="x",pady=(0,7))
        ttk.Label(filters,text="Find:").pack(side="left")
        self.search_entry=ttk.Entry(filters,textvariable=self.search_text,width=26)
        self.search_entry.pack(side="left",padx=(6,10))
        ttk.Label(filters,text="Type:").pack(side="left")
        self.type_box=ttk.Combobox(filters,textvariable=self.type_filter,values=FILTER_TYPES,
                                   state="readonly",width=13)
        self.type_box.pack(side="left",padx=(6,8))
        self.type_box.bind("<<ComboboxSelected>>",lambda e:self.refresh())
        ttk.Button(filters,text="Choose types…",command=self.choose_types).pack(side="left",padx=(0,4))
        ttk.Checkbutton(filters,text="Selected only",variable=self.selected_only,
                        command=self.refresh).pack(side="left",padx=4)
        ttk.Checkbutton(filters,text="Group only",variable=self.group_only,
                        command=self.refresh).pack(side="left",padx=4)
        ttk.Button(filters,text="Clear filters",command=self.clear_filters).pack(side="left",padx=6)
        metrics=ttk.Frame(body);metrics.pack(fill="x",pady=(0,5))
        ttk.Label(metrics,text="Check Save to select. Double-click a name for details.").pack(side="left")
        ttk.Label(metrics,textvariable=self.selection_summary).pack(side="right")
        self.media_preference=ttk.Checkbutton(metrics,text="Prefer one video per player",variable=self.prefer_one_video,command=self.preference_changed)
        self.media_preference.pack(side="left",padx=10)
        grid=ttk.Frame(body);grid.pack(fill="both",expand=True)
        self.inventory_grid=grid
        self.coverage_label=ttk.Label(body)
        self.tree=ttk.Treeview(grid,columns=("selected","type","heading","path","status"),show="tree headings",displaycolumns=("type","heading","path","status"),selectmode="browse")
        self.columns=[("selected","Save",60),("type","Type",95),("heading","Page / resource",245),
                      ("path","Output file (preview)",340),("status","Status",140)]
        self.checkbox_images={}
        for checked in (False,True):
            icon=tk.PhotoImage(master=root,width=18,height=18)
            icon.put("#60758a",to=(1,1,17,17));icon.put("#ffffff",to=(2,2,16,16))
            if checked:
                icon.put("#1769aa",to=(2,2,16,16))
                for x,y in [(4,8),(5,9),(6,10),(7,11),(8,10),(9,9),(10,8),(11,7),(12,6),(13,5)]:
                    icon.put("#ffffff",to=(x,y,x+2,y+2))
            self.checkbox_images[checked]=icon
        for col,label,width in self.columns:
            display_col="#0" if col=="selected" else col
            self.tree.heading(display_col,text=label,command=lambda col=col:self.sort_by(col))
            self.tree.column(display_col,width=width,minwidth=55 if col=="selected" else 90,
                             stretch=col in ("heading","path"))
        v=ttk.Scrollbar(grid,orient="vertical",command=self.tree.yview);self.tree.configure(yscrollcommand=v.set)
        h=ttk.Scrollbar(grid,orient="horizontal",command=self.tree.xview);self.tree.configure(xscrollcommand=h.set)
        h.pack(side="bottom",fill="x");v.pack(side="right",fill="y");self.tree.pack(side="left",fill="both",expand=True)
        self.tree.bind("<Button-1>",self.toggle)
        self.tree.bind("<Double-1>",self.detail)
        self.tree.bind("<space>",lambda e:self.toggle_index(self.tree.focus()))
        self.row_status={};self.discovery_issues=[]
        footer=ttk.Frame(body);footer.pack(side="bottom",fill="x",pady=(12,0),before=grid)
        self.acquire_btn=ttk.Button(footer,text="Acquire selected",style="Primary.TButton",command=self.start_capture);self.acquire_btn.pack(side="right")
        self.retry_btn=ttk.Button(footer,text="Retry failed",command=lambda:self.start_capture(True));self.retry_btn.pack(side="right",padx=6)
        self.stop_btn=ttk.Button(footer,text="Stop",command=self.request_stop);self.stop_btn.pack(side="right",padx=6)
        ttk.Label(footer,textvariable=self.status,wraplength=390).pack(side="left",fill="x",expand=True)
        self.url.trace_add("write",self.inputs_changed);self.scope.trace_add("write",self.inputs_changed)
        self.max_pages.trace_add("write",self.inputs_changed);self.max_depth.trace_add("write",self.inputs_changed)
        self.exclude_terms.trace_add("write",self.inputs_changed)
        self.include_images.trace_add("write",self.inputs_changed)
        self.name_template.trace_add("write",self.naming_changed);self.folder_template.trace_add("write",self.naming_changed)
        self.search_text.trace_add("write",lambda *_:self.refresh())
        self.root.protocol("WM_DELETE_WINDOW",self.close_window)
        self.poll_id=self.root.after(100,self.poll);self.root.bind("<Destroy>",self.cancel_poll,add="+");self.refresh()
    def open_textbook(self,from_path=None):
        if self.active:return
        from .textbook_app import TextbookApp
        window=tk.Toplevel(self.root);book=TextbookApp(window);self._textbook_window=window;window.transient(self.root);window.update_idletasks();window.grab_set()
        if from_path:book.load_session(from_path)
        return book
    def toggle_settings(self):
        self.set_settings_visible(not self.settings_visible)
    def set_settings_visible(self,visible):
        self.settings_visible=bool(visible)
        if self.settings_visible:
            self.setup.pack(fill="x",after=self.header)
            self.settings_button.configure(text="Hide settings")
        else:
            self.setup.pack_forget()
            self.settings_button.configure(text="Show settings")
    def cancel_poll(self,event):
        if event.widget is self.root:
            try:self.root.after_cancel(self.poll_id)
            except tk.TclError:pass
    def naming_changed(self,*args):
        # Recovery preserves old names by default, but nothing saved should
        # prevent a deliberate owner change to filename/folder rules.
        if self.locked_paths is not None and not self.done:self.locked_paths=None
        self.refresh()
    def reload_presets(self):
        try:self.preset_box.configure(values=sorted(read_presets()))
        except (OSError,ValueError) as exc:self.operation_errors.append("Presets: "+str(exc))
    def save_preset(self):
        if self.active:return
        name=self.preset_name.get().strip() or simpledialog.askstring("Save preset","Preset name:",parent=self.root)
        if not name:return
        try:
            save_preset(name,{"name_mode":self.name_mode.get(),"section_folders":self.section_folders.get(),
                "file_template":self.name_template.get(),"folder_template":self.folder_template.get(),
                "custom_selectors":self.custom_selectors,"type_templates":self.type_templates,"max_pages":self.max_pages.get(),
                "max_depth":self.max_depth.get(),"exclude_terms":self.exclude_terms.get(),
                "include_images":self.include_images.get(),"prefer_one_video":self.prefer_one_video.get()})
            self.preset_name.set(name);self.reload_presets();self.status.set("Saved website preset: "+name)
        except (OSError,ValueError) as exc:messagebox.showerror("Preset",str(exc))
    def load_preset(self):
        if self.active or self.done:return
        name=self.preset_name.get().strip()
        try:cfg=read_presets().get(name)
        except (OSError,ValueError) as exc:messagebox.showerror("Preset",str(exc));return
        if not cfg:messagebox.showinfo("Preset","Choose an existing preset.");return
        self.type_templates=dict(cfg.get("type_templates",{}))
        self.name_mode.set(cfg.get("name_mode","Heading"))
        self.section_folders.set(cfg.get("section_folders",True))
        self.name_template.set(cfg.get("file_template",""))
        self.folder_template.set(cfg.get("folder_template",""))
        self.custom_selectors=dict(cfg.get("custom_selectors",{}))
        self.max_pages.set(str(cfg.get("max_pages","1000")))
        self.max_depth.set(str(cfg.get("max_depth","50")))
        self.exclude_terms.set(str(cfg.get("exclude_terms","")))
        self.include_images.set(bool(cfg.get("include_images",False)))
        self.prefer_one_video.set(bool(cfg.get("prefer_one_video",True)))
        self.invalidate_metadata()
        self.status.set("Loaded preset "+name+"; discover pages to apply metadata selectors.")
    def invalidate_metadata(self):
        if self.pages:self.inventory_key=None
        self.refresh()
    def edit_field(self):
        if self.active or self.done:return
        summary="Configured: "+(", ".join(f"{k} = {v}" for k,v in self.custom_selectors.items()) or "none")
        name=simpledialog.askstring("Metadata rules",summary+"\n\nField name (CamelCase, e.g. ModuleName):",parent=self.root)
        if not name:return
        if not re.fullmatch(r"[A-Z][A-Za-z0-9]*",name):messagebox.showerror("Metadata","Use a CamelCase field name, letters/numbers only.");return
        if name in BUILTIN_FIELDS:
            messagebox.showerror("Metadata","This name is reserved for a built-in field.");return
        prior=self.custom_selectors.get(name,"")
        selector=simpledialog.askstring("Metadata CSS selector","CSS selector for "+name+" (leave blank to remove field):",initialvalue=prior.get("selector","") if isinstance(prior,dict) else prior,parent=self.root)
        if selector is None:return
        if selector.strip():
            attribute=simpledialog.askstring("Metadata value","Attribute name (e.g. datetime, data-id, href), or leave blank for visible element text:",initialvalue=prior.get("attribute","") if isinstance(prior,dict) else "",parent=self.root)
            if attribute is None:return
            attribute=attribute.strip()
            if attribute and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]*",attribute):messagebox.showerror("Metadata","Invalid HTML attribute name.");return
            self.custom_selectors[name]={"selector":selector.strip(),"attribute":attribute}
        else:self.custom_selectors.pop(name,None)
        self.invalidate_metadata();self.status.set("Metadata rules updated; rediscover before acquisition.")
    def pick_field(self):
        if self.active or self.done:return
        url=self.url.get().strip()
        if not url:self.status.set("Enter a website address before picking a field.");return
        try:endpoint=self.endpoint_override or browser_endpoint()
        except Exception as exc:self.status.set(str(exc));return
        self.status.set("Chrome: hover and click the desired heading/text; Escape cancels.")
        def work():
            choice=choose_element(url,endpoint)
            self.events.put(("metadata_picked",choice))
        self.launch(work)
    def apply_picked_field(self,choice):
        if not choice or choice.get("cancelled"):self.status.set("Metadata selection cancelled.");return
        name=simpledialog.askstring("Name metadata field",f"Selected text: {choice.get('sample','')}\nCSS: {choice.get('selector','')}\n\nName this field (e.g. Topic):",parent=self.root)
        if not name:return
        if not re.fullmatch(r"[A-Z][A-Za-z0-9]*",name):messagebox.showerror("Metadata","Use a CamelCase field name.");return
        if name in BUILTIN_FIELDS:
            messagebox.showerror("Metadata","Reserved field name.");return
        attrs=choice.get("attributes",{})
        examples="\n".join(f"{k}: {v}" for k,v in attrs.items())
        attribute=simpledialog.askstring("Choose metadata value","Leave blank for the selected element's text, or enter an attribute name from this element:\n"+(examples or "(No attributes)")[:900],parent=self.root)
        if attribute is None:return
        attribute=attribute.strip()
        if attribute and attribute not in attrs:messagebox.showerror("Metadata","Choose an attribute on the selected element.");return
        self.custom_selectors[name]={"selector":choice["selector"],"attribute":attribute}
        self.invalidate_metadata()
        self.status.set(f"Created {{{name}}}; insert it in a filename/folder template and rediscover.")
    def show_scope_help(self):
        messagebox.showinfo(
            "What does discovery scope mean?",
            "The starting website address is where IDA begins. Scope limits which "
            "page URLs IDA is allowed to follow while discovering.\n\n"
            "Leave Scope blank for automatic scope. Recognized course and textbook "
            "addresses are limited to that course, including enrolled landing pages "
            "and lesson addresses, including alternate lesson routes proven by the curriculum. Other sites default to the entire host.\n\n"
            "Enter the website root (https://example.com/) to discover the whole site, "
            "or a specific folder address (https://example.com/guides/) to limit "
            "discovery to that section. Course identification is based on recognized "
            "URL layouts; other sites may need a manual scope.\n\n"
            "IDA also tries clearly labelled Load more controls that reveal additional links. Unresolved or ambiguous controls are reported rather than assumed complete.\n\n"
            "The maximum pages/depth and exclusions are under Crawl limits. Changing "
            "discovery scope requires discovery; changing type, search, group, "
            "selection, filename or folder templates works on the existing inventory.",
            parent=self.root)

    def edit_type_templates(self,parent,on_change):
        if self.active or self.done:return
        dialog=tk.Toplevel(parent);dialog.title("File and folder rules by type");dialog.transient(parent)
        frame=ttk.Frame(dialog,padding=16);frame.pack(fill="both",expand=True)
        ttk.Label(frame,text="Optional type-specific naming",style="Heading.TLabel").pack(anchor="w",pady=(0,8))
        ttk.Label(frame,wraplength=560,text="A blank override inherits the main template. For example, name Documents using {ParentHeading} - {Title}, while Web pages use {Heading}.").pack(anchor="w",pady=(0,10))
        kind=tk.StringVar(value="Document");name=tk.StringVar();folder=tk.StringVar()
        ttk.Label(frame,text="Resource type").pack(anchor="w")
        box=ttk.Combobox(frame,name="type_rule_kind",textvariable=kind,values=FILTER_TYPES[1:],state="readonly");box.pack(fill="x",pady=(3,8))
        ttk.Label(frame,text="File name override").pack(anchor="w")
        name_entry=ttk.Entry(frame,name="type_rule_name",textvariable=name,width=70);name_entry.pack(fill="x",pady=(3,8))
        ttk.Label(frame,text="Folder override").pack(anchor="w")
        folder_entry=ttk.Entry(frame,name="type_rule_folder",textvariable=folder,width=70);folder_entry.pack(fill="x",pady=(3,8))
        field_bar=ttk.Frame(frame);field_bar.pack(fill="x",pady=(0,8))
        field=ttk.Combobox(field_bar,values=(*BUILTIN_FIELDS,*self.custom_selectors),state="readonly",width=22);field.current(0);field.pack(side="left")
        def insert(target):target.insert("insert","{"+field.get()+"}")
        ttk.Button(field_bar,text="Insert into name",command=lambda:insert(name_entry)).pack(side="left",padx=6)
        ttk.Button(field_bar,text="Insert into folder",command=lambda:insert(folder_entry)).pack(side="left")
        feedback=tk.StringVar();ttk.Label(frame,textvariable=feedback,wraplength=560).pack(anchor="w",pady=(2,8))
        def read_rule(*_):
            rule=self.type_templates.get(kind.get(),{})
            name.set(rule.get("filename",""));folder.set(rule.get("folder",""))
            feedback.set("Existing override" if rule else "Uses main naming templates")
        def apply(clear=False):
            rule={k:v.strip() for k,v in (("filename",name.get()),("folder",folder.get())) if v.strip()}
            if clear or not rule:self.type_templates.pop(kind.get(),None)
            else:self.type_templates[kind.get()]=rule
            self.naming_changed();on_change();read_rule();feedback.set("Rule updated; the naming preview uses the selected resource's effective templates.")
        def close():
            dialog.destroy()
            if parent.winfo_exists():parent.grab_set()
        box.bind("<<ComboboxSelected>>",read_rule);read_rule()
        buttons=ttk.Frame(frame);buttons.pack(fill="x",pady=(3,0))
        ttk.Button(buttons,name="save_type_rule",text="Save rule",command=apply).pack(side="left")
        ttk.Button(buttons,text="Remove override",command=lambda:apply(True)).pack(side="left",padx=8)
        ttk.Button(buttons,name="close_type_rules",text="Close",command=close).pack(side="right")
        dialog.protocol("WM_DELETE_WINDOW",close);dialog.grab_set();dialog.focus_set()

    def show_template_help(self):
        dialog=tk.Toplevel(self.root)
        dialog.title("File names and folders — examples and live preview")
        dialog.transient(self.root)
        width=min(830,self.root.winfo_screenwidth()-36)
        height=min(660,self.root.winfo_screenheight()-92)
        dialog.geometry(f"{width}x{height}+{max(0,(self.root.winfo_screenwidth()-width)//2)}+{max(0,(self.root.winfo_screenheight()-height)//2-20)}")
        dialog.minsize(690,520)
        frame=ttk.Frame(dialog,padding=12)
        frame.pack(fill="both",expand=True)
        # Reserve the persistent preview and controls before allocating space to
        # the expanding field table. A packed table must never hide the output.
        footer=ttk.Frame(frame);footer.pack(side="bottom",fill="x",pady=(6,0))
        insert_bar=ttk.Frame(footer);insert_bar.pack(fill="x",pady=(0,5))
        ttk.Button(insert_bar,name="close_preview",text="Close",command=dialog.destroy).pack(side="right")
        preview=tk.StringVar()
        preview_label=ttk.Label(footer);preview_label.pack(anchor="w")
        preview_entry=ttk.Entry(footer,name="output_preview",textvariable=preview,state="readonly")
        preview_entry.pack(fill="x",pady=(3,0))
        preview_scroll=ttk.Scrollbar(footer,orient="horizontal",command=preview_entry.xview)
        preview_scroll.pack(fill="x")
        preview_entry.configure(xscrollcommand=preview_scroll.set)
        ttk.Label(frame,text="Naming the acquired files",style="Heading.TLabel").pack(anchor="w",pady=(0,6))
        ttk.Label(frame,wraplength=640,justify="left",text=(
            "Leave templates blank for IDA's default names and section folders. "
            "Edit templates to preview paths without rediscovery; saved files keep their names."
        )).pack(anchor="w",pady=(0,8))
        ttk.Label(frame,text="File name pattern (extension added automatically):").pack(anchor="w")
        name=ttk.Entry(frame,textvariable=self.name_template)
        name.pack(fill="x",pady=(3,8))
        ttk.Label(frame,text="Folder pattern (use / between folders):").pack(anchor="w")
        folder=ttk.Entry(frame,textvariable=self.folder_template)
        folder.pack(fill="x",pady=(3,8))
        example=ttk.Frame(frame);example.pack(fill="x",pady=(3,7))
        examples=[
            ttk.Button(example,text="Use {Heading}",command=lambda:self.name_template.set("{Heading}")),
            ttk.Button(example,text="Title – Heading",command=lambda:self.name_template.set("{Title} - {Heading}")),
            ttk.Button(example,text="Course / Section",command=lambda:self.folder_template.set("{Course}/{Section}")),
            ttk.Button(example,text="Restore defaults",command=lambda:(self.name_template.set(""),self.folder_template.set("")))]
        for button in examples:button.pack(side="left",padx=(0,7))
        ttk.Label(frame,wraplength=640,justify="left",text=(
            "Select a field below to insert its placeholder. Missing metadata stays empty. "
            "New CSS-extracted fields in Metadata rules require rediscovery."
        )).pack(anchor="w",pady=(0,6))
        sample=ttk.Combobox(frame,state="readonly",width=80)
        sample.pack(fill="x",pady=(0,8))
        sample_rows=[i for i in range(len(self.pages)) if i in self.selected] or list(range(len(self.pages)))
        if sample_rows:
            sample.configure(values=[f"{resource_type(self.pages[i])}: {self.pages[i].heading or self.pages[i].title}" for i in sample_rows])
        else:sample.configure(values=["Illustrative example — no website discovered yet"])
        sample.current(0)
        preview_label.configure(text="Actual output preview:" if sample_rows else "Illustrative output preview:")
        example_page=Page("https://example.com/course/lesson-2","Lesson 2 | Example Course","Variables",
                          "Section 1","Example Course",False,site="example.com",h1="Variables",
                          h2="Python Basics",h3="Practice",published="2026-01-01",modified="2026-02-01",
                          custom={k:"Example value" for k in self.custom_selectors})
        descriptions={"Heading":"Main page or resource name","Title":"Page title (browser tab)",
            "Course":"Identified course name","Section":"Chapter or section name","Site":"Website name",
            "ResourceType":"HTML, original file or media","H1":"First H1 heading","H2":"First H2 heading",
            "H3":"First H3 heading","LinkText":"Label of a discovered link","PublishedDate":"Published date, when present",
            "ModifiedDate":"Modified date, when present","AcquisitionDate":"Today's acquisition date",
            "SourcePage":"Parent page of a resource","ParentTitle":"Parent page's browser title",
            "ParentHeading":"Parent page's main heading","FileType":"Displayed resource type",
            "Extension":"File extension, added automatically","Sequence":"Inventory order, e.g. 001"}
        field_frame=ttk.Frame(frame);field_frame.pack(fill="both",expand=True)
        fields=ttk.Treeview(field_frame,columns=("field","meaning","value"),show="headings",height=6)
        for col,label,col_width in (("field","Available field",135),("meaning","Meaning",235),
              ("value","Discovered value" if sample_rows else "Illustrative value",330)):
            fields.heading(col,text=label)
            fields.column(col,width=col_width,stretch=col=="value")
        scrollbar=ttk.Scrollbar(field_frame,orient="vertical",command=fields.yview)
        fields.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right",fill="y")
        fields.pack(side="left",fill="both",expand=True)
        def update_preview(*_):
            fields.delete(*fields.get_children())
            i=sample_rows[max(0,sample.current())] if sample_rows else 0
            p=self.pages[i] if sample_rows else example_page
            keys=(*descriptions,*p.custom)
            for key in keys:
                value=render_template(p,"{"+key+"}",sequence=i+1)
                fields.insert("","end",iid=key,values=("{"+key+"}",descriptions.get(key,"Custom metadata"),
                    value or (p.custom_status.get(key,"(not found on this resource)") if sample_rows else "(not in this example)")))
            try:
                planned=plan_paths(self.pages if sample_rows else [example_page],
                    section_folders=self.section_folders.get(),use_heading=self.name_mode.get()=="Heading",
                    filename_template=self.name_template.get(),folder_template=self.folder_template.get(),type_templates=self.type_templates)
                preview.set(str(self.locked_paths.get(p.url,planned[i]) if sample_rows and self.locked_paths else planned[i]))
            except ValueError as error:preview.set(str(error))
            override=self.type_templates.get(resource_type(p),{})
            preview_label.configure(text=("Actual output preview:" if sample_rows else "Illustrative output preview:")+(f" ({resource_type(p)} rule)" if override else ""))
            preview_entry.xview_moveto(0)
        sample.bind("<<ComboboxSelected>>",update_preview)
        def insert_field(target):
            chosen=fields.selection()
            if chosen:target.insert("insert","{"+chosen[0]+"}")
        insert_buttons=[ttk.Button(insert_bar,text="Insert into file name",command=lambda:insert_field(name)),
                        ttk.Button(insert_bar,text="Insert into folder",command=lambda:insert_field(folder)),
                        ttk.Button(insert_bar,name="type_rules",text="Type-specific rules…",command=lambda:self.edit_type_templates(dialog,update_preview))]
        for button in insert_buttons:button.pack(side="left",padx=(0,6))
        pending_update=None
        def refresh_preview():
            nonlocal pending_update
            pending_update=None
            update_preview()
        def schedule_preview(*_):
            nonlocal pending_update
            if pending_update is None:pending_update=dialog.after_idle(refresh_preview)
        traces=[(v,v.trace_add("write",schedule_preview)) for v in (self.name_template,self.folder_template)]
        def clean_traces(event):
            if event.widget is dialog:
                if pending_update is not None:dialog.after_cancel(pending_update)
                for var,trace in traces:var.trace_remove("write",trace)
        dialog.bind("<Destroy>",clean_traces,add="+")
        if self.done or self.active:
            name.state(["disabled"]);folder.state(["disabled"])
            for button in examples+insert_buttons:button.state(["disabled"])
        update_preview()
        dialog.grab_set()
        dialog.focus_set()

    def crawl_settings(self):
        try:
            max_pages=int(self.max_pages.get().strip())
            max_depth=int(self.max_depth.get().strip())
            if not 1<=max_pages<=100000 or not 0<=max_depth<=500:raise ValueError()
        except ValueError:
            raise ValueError("Crawl limits: pages must be 1–100,000 and depth 0–500 (0 = unlimited).")
        excluded=[term.strip() for term in re.split(r"[\n,;]+",self.exclude_terms.get()) if term.strip()]
        if len(excluded)>100 or any(len(term)>120 for term in excluded):
            raise ValueError("Use at most 100 exclusion terms, each no more than 120 characters.")
        return max_pages,max_depth,excluded

    def crawl_options(self):
        if self.active:return
        dialog=tk.Toplevel(self.root);dialog.title("Discovery limits and exclusions");dialog.transient(self.root)
        frame=ttk.Frame(dialog,padding=16);frame.pack(fill="both",expand=True)
        rows=[("Maximum visited pages per pass",self.max_pages.get()),
              ("Maximum link depth (0 = unlimited)",self.max_depth.get()),
              ("Exclude links containing (comma separated)",self.exclude_terms.get())]
        vars=[]
        for i,(label,value) in enumerate(rows):
            ttk.Label(frame,text=label).grid(row=i,column=0,sticky="w",padx=(0,8),pady=6)
            v=tk.StringVar(value=value);vars.append(v)
            ttk.Entry(frame,textvariable=v,width=44).grid(row=i,column=1,sticky="ew",pady=6)
        frame.columnconfigure(1,weight=1)
        def apply():
            try:
                a,b,c=vars
                max_pages=int(a.get());max_depth=int(b.get())
                excluded=[x.strip() for x in re.split(r"[\n,;]+",c.get()) if x.strip()]
                if not 1<=max_pages<=100000 or not 0<=max_depth<=500:raise ValueError()
                if len(excluded)>100 or any(len(x)>120 for x in excluded):raise ValueError()
            except ValueError:
                messagebox.showerror("Crawl limits","Maximum pages: 1–100,000; depth: 0–500. Maximum 100 URL exclusion terms, each 120 characters.",parent=dialog)
                return
            self.max_pages.set(str(max_pages));self.max_depth.set(str(max_depth))
            self.exclude_terms.set(", ".join(excluded))
            dialog.destroy()
            self.status.set("Limits updated. Continue pending discovery to use them." if self.compatible_inventory() else "Discovery settings updated; new scope or exclusions require a new discovery.")
        buttons=ttk.Frame(frame);buttons.grid(row=3,column=0,columnspan=2,sticky="e",pady=(12,0))
        ttk.Button(buttons,text="Cancel",command=dialog.destroy).pack(side="right")
        ttk.Button(buttons,text="Apply",command=apply).pack(side="right",padx=6)
        dialog.grab_set();dialog.focus_set()

    def close_window(self):
        child=getattr(self,"_textbook_window",None)
        if child is not None and child.winfo_exists():
            messagebox.showinfo("IDA","Close the textbook workspace before closing IDA.",parent=child);return
        if self.active:
            self.request_stop()
            self.root.after(250,self.close_window)
        else:
            self.save_session()
            self.root.destroy()
    def request_stop(self):
        self.stop_event.set();self.status.set("Stopping; finishing current operation…")
    def set_scope(self):
        try:self.scope.set(default_scope(self.url.get().strip()))
        except ValueError as e:messagebox.showerror("Address",str(e))
    def input_key(self):
        url=self.url.get().strip()
        try:scope=self.scope.get().strip() or default_scope(url)
        except ValueError:scope=""
        return (url,scope,self.max_pages.get().strip(),self.max_depth.get().strip(),self.exclude_terms.get().strip(),self.include_images.get())
    def compatible_inventory(self):
        key=self.input_key()
        old=self.inventory_key
        return bool(old and old[:2]==key[:2] and old[4:]==key[4:])
    def inputs_changed(self,*args):
        resolved=self.input_key()[1]
        suffix=f"  •  {len(self.lecture_aliases)} curriculum lesson routes" if self.discovered_input_key==self.input_key() and self.lecture_aliases else ""
        self.scope_display.set(("Effective scope: "+resolved+suffix) if resolved else "Enter a website address to calculate automatic scope.")
        if self.pages:
            if not self.compatible_inventory():self.status.set("Address, scope or exclusions changed. Start a new discovery for those settings.")
            elif self.inventory_key!=self.input_key():self.status.set("Limits changed. Continue pending discovery; existing resources remain available.")
            else:self.status.set(f"{len(self.pages)} pages found; {len(self.done)} saved. Review and select pages.")
            self.refresh()
    def lesson_coverage(self):
        scope=self.discovered_input_key[1] if self.discovered_input_key else ""
        return course_coverage(scope,self.pages,self.advertised_lesson_ids,self.lecture_aliases,self.done)
    def coverage_text(self):
        coverage=self.lesson_coverage()
        if coverage is None:return ""
        if coverage["advertised_count"] is None:
            return f"Course outline total unknown — {coverage['discovered_lesson_count']} lessons discovered"
        return (f"Observed outline: {coverage['discovered_advertised_count']} / {coverage['advertised_count']} "
                f"lessons discovered · {coverage['saved_advertised_count']} saved")
    def report_data(self):
        keys=("address","scope","max_pages","max_depth","excluded_url_fragments","include_images")
        discovered_with=dict(zip(keys,self.discovered_input_key)) if self.discovered_input_key else None
        return {"version":__version__,"discovered_with":discovered_with,"course_coverage":self.lesson_coverage(),"crawl_summaries":self.crawl_summaries,"address":self.url.get(),"max_pages":self.max_pages.get(),"max_depth":self.max_depth.get(),"excluded_url_fragments":self.exclude_terms.get(),"include_images":self.include_images.get(),"prefer_one_video":self.prefer_one_video.get(),"file_template":self.name_template.get(),"folder_template":self.folder_template.get(),"custom_selectors":self.custom_selectors,"type_templates":self.type_templates,"scope":self.input_key()[1],"inventory_matches_input":self.inventory_key is not None and self.discovered_input_key==self.input_key(),"status":self.status.get(),"issues":self.discovery_issues,"errors":self.operation_errors,"events":self.diagnostics,"pages":[{**asdict(p),"path":str(self.paths[i]),"status":self.row_status.get(i,"Ready"),"saved":i in self.done} for i,p in enumerate(self.pages)]}
    def export_report(self):
        p=filedialog.asksaveasfilename(defaultextension=".json",initialfile="IDA-diagnostic-report.json",filetypes=[("JSON report","*.json")])
        if p:
            try:
                data=json.dumps(redact(self.report_data()),ensure_ascii=False,indent=2)
                Path(p).write_text(data,encoding="utf-8")
            except OSError as e:messagebox.showerror("Report",str(e))
    def save_session(self):
        if (not self.pages and not self.discovery_issues and not getattr(self,"book",None)) or not self.compatible_inventory():return
        folder=self.destination.get().strip()
        if not folder:return
        data={"address":self.url.get().strip(),"scope_value":self.scope.get().strip(),
              "scope_resolved":self.inventory_key[1],"lecture_aliases":sorted(self.lecture_aliases),"advertised_lesson_ids":sorted(self.advertised_lesson_ids,key=int),"name_mode":self.name_mode.get(),
              "section_folders":self.section_folders.get(),"file_template":self.name_template.get(),
              "folder_template":self.folder_template.get(),"custom_selectors":self.custom_selectors,"type_templates":self.type_templates,
              "max_pages":self.max_pages.get(),"max_depth":self.max_depth.get(),"exclude_terms":self.exclude_terms.get(),"include_images":self.include_images.get(),"prefer_one_video":self.prefer_one_video.get(),"issues":self.discovery_issues,
              "discovered_input_key":list(self.discovered_input_key or self.inventory_key),"visited_requests":sorted(self.visited_requests),"crawl_summaries":self.crawl_summaries,
              "rows":[{"page":asdict(p),"path":str(self.paths[i]),
                       "selected":i in self.selected} for i,p in enumerate(self.pages)]}
        if getattr(self,"is_textbook",False):data.update(mode="textbook",book=self.book,exploration=self.exploration)
        try:store_session(folder,data)
        except OSError as exc:self.operation_errors.append("Could not save discovery inventory: "+str(exc))
    def load_session(self,from_path=None):
        if self.active:return
        self.related_source=None
        path=from_path or filedialog.askopenfilename(title="Resume IDA discovery inventory",initialdir=self.destination.get(),filetypes=[("IDA discovery state",SESSION_NAME),("JSON","*.json")])
        if not path:return
        try:data,rows=restore_session(path)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            messagebox.showerror("Resume inventory",str(exc));return
        if data.get("mode")=="textbook" and not getattr(self,"is_textbook",False):
            self.open_textbook(path);return
        if getattr(self,"is_textbook",False):
            if data.get("mode")!="textbook":messagebox.showerror("Resume textbook","Choose a textbook inventory, or resume the website inventory in the main window.");return
            self.book=data.get("book");self.exploration=data.get("exploration",{})
        self.pages=[p for p,rel,sel,done in rows]
        self.url.set(data["address"])
        prior_scope=data.get("scope_resolved")
        scope_value=data.get("scope_value","")
        if not getattr(self,"is_textbook",False) and not scope_value and prior_scope and prior_scope!=default_scope(data["address"]):
            # Older automatic scope may have meant the whole domain.
            # Keep the actual discovery scope of this restored inventory.
            scope_value=prior_scope
        self.scope.set(scope_value)
        self.destination.set(str(Path(path).parent))
        self.type_templates=dict(data.get("type_templates",{}))
        self.name_mode.set(data.get("name_mode","Heading"))
        self.section_folders.set(data.get("section_folders",True))
        self.name_template.set(data.get("file_template",""))
        self.folder_template.set(data.get("folder_template",""))
        self.custom_selectors=dict(data.get("custom_selectors",{}))
        self.max_pages.set(str(data.get("max_pages","1000")))
        self.max_depth.set(str(data.get("max_depth","50")))
        self.exclude_terms.set(str(data.get("exclude_terms","")))
        self.include_images.set(bool(data.get("include_images",False)))
        self.prefer_one_video.set(bool(data.get("prefer_one_video",True)))
        self.inventory_key=self.input_key()
        self.discovered_input_key=tuple(data.get("discovered_input_key",self.inventory_key))
        self.inventory_key=self.discovered_input_key
        self.visited_requests=set(data.get("visited_requests",[]))
        self.crawl_summaries=list(data.get("crawl_summaries",[]))
        self.lecture_aliases=set(data.get("lecture_aliases",[]))
        self.advertised_lesson_ids={str(v) for v in data.get("advertised_lesson_ids",[]) if str(v).isdigit()}
        self.locked_paths={p.url:PurePosixPath(rel.as_posix()) for p,rel,sel,done in rows}
        self.selected={i for i,(p,rel,sel,done) in enumerate(rows) if sel}
        self.done={i for i,(p,rel,sel,done) in enumerate(rows) if done}
        self.row_status={i:("Already saved (receipt verified)" if i in self.done else "Ready") for i in range(len(rows))}
        self.discovery_issues=data.get("issues",[])
        self.diagnostics=[{"event":"inventory_resumed","rows":len(rows),"verified_saved":len(self.done)}]
        self.operation_errors=[]
        self.status.set(f"Inventory resumed: {len(self.pages)} resources, {len(self.done)} existing files verified. No website recrawl.")
        if self.pages:self.set_settings_visible(False)
        self.refresh()
    def choose_dir(self):
        p=filedialog.askdirectory(initialdir=self.destination.get())
        if p:self.destination.set(p)
    def select(self,yes):
        if self.active:return
        # Select only the displayed filtered rows, never invisible resources.
        self.selected=set(self.visible_rows) if yes else set()
        self.refresh()
        self.status.set(f"Selected {len(self.selected)} of {len(self.pages)} discovered resources.")
        self.save_session()
    def select_group(self):
        if self.active:return
        group=self.group.get()
        if not group:return
        self.selected={i for i,p in enumerate(self.pages) if inventory_group(p)==group}
        self.related_source=None
        self.search_text.set("")
        self.type_filter.set("All types")
        self.selected_only.set(False)
        self.group_only.set(True)
        self.refresh()
        self.tree.yview_moveto(0)
        self.status.set(f"Selected only {len(self.selected)} resources in: {group}")
        self.save_session()
    def browse_groups(self):
        if not self.pages:return
        dialog=tk.Toplevel(self.root)
        dialog.title("Find a course or section")
        dialog.transient(self.root)
        dialog.geometry("930x520")
        container=ttk.Frame(dialog,padding=12)
        container.pack(fill="both",expand=True)
        ttk.Label(container,text="Search the complete group name:").pack(anchor="w")
        query=tk.StringVar()
        entry=ttk.Entry(container,textvariable=query)
        entry.pack(fill="x",pady=(4,8))
        box_frame=ttk.Frame(container)
        box_frame.pack(fill="both",expand=True)
        choices=tk.Listbox(box_frame,selectmode="browse",font=("Segoe UI",10),
                           exportselection=False)
        vertical=ttk.Scrollbar(box_frame,orient="vertical",command=choices.yview)
        horizontal=ttk.Scrollbar(box_frame,orient="horizontal",command=choices.xview)
        choices.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
        horizontal.pack(side="bottom",fill="x")
        vertical.pack(side="right",fill="y")
        choices.pack(side="left",fill="both",expand=True)
        all_groups=sorted({inventory_group(p) for p in self.pages},key=natural_key)
        current=[]
        def filter_groups(*_):
            nonlocal current
            text=" ".join(query.get().casefold().split())
            current=[g for g in all_groups if text in g.casefold()]
            choices.delete(0,"end")
            for g in current:choices.insert("end",g)
            if current:choices.selection_set(0);choices.see(0)
        def choose(select=False):
            choice=choices.curselection()
            if not choice:return
            self.group.set(current[choice[0]])
            if select:self.select_group()
            else:
                self.group_only.set(True)
                self.refresh()
                self.tree.yview_moveto(0)
                self.status.set("Showing group: "+self.group.get())
            dialog.destroy()
        query.trace_add("write",filter_groups)
        bar=ttk.Frame(container);bar.pack(fill="x",pady=(9,0))
        ttk.Button(bar,text="Show group",command=lambda:choose(False)).pack(side="left")
        ttk.Button(bar,text="Select only this group",command=lambda:choose(True)).pack(side="left",padx=8)
        ttk.Button(bar,text="Close",command=dialog.destroy).pack(side="right")
        choices.bind("<Double-1>",lambda e:choose(True))
        filter_groups()
        entry.focus_set()
        dialog.grab_set()

    def choose_types(self):
        dialog=tk.Toplevel(self.root);dialog.title("Show resource types")
        dialog.transient(self.root)
        frame=ttk.Frame(dialog,padding=16);frame.pack(fill="both",expand=True)
        ttk.Label(frame,text="Select the file types to display:").pack(anchor="w",pady=(0,8))
        current=set(self.type_filter.get().split(", "))
        choices={label:tk.BooleanVar(value=("All types" in current or label in current)) for label in FILTER_TYPES[1:]}
        for label,var in choices.items():
            ttk.Checkbutton(frame,text=label,variable=var).pack(anchor="w",pady=2)
        def apply():
            selected=[label for label,var in choices.items() if var.get()]
            self.type_filter.set("All types" if len(selected)==len(choices) else ", ".join(selected) or "None")
            self.refresh()
            dialog.destroy()
        buttons=ttk.Frame(frame);buttons.pack(fill="x",pady=(10,0))
        ttk.Button(buttons,text="Apply",command=apply).pack(side="right")
        ttk.Button(buttons,text="Cancel",command=dialog.destroy).pack(side="right",padx=6)
        dialog.grab_set()
    def clear_filters(self):
        self.related_source=None
        self.search_text.set("")
        self.type_filter.set("All types")
        self.selected_only.set(False)
        self.group_only.set(False)
        self.refresh()
    def sort_by(self,col):
        if self.sort_field==col:
            self.sort_descending=not self.sort_descending
        else:
            self.sort_field=col
            self.sort_descending=False
        self.refresh()
    def show_issues(self):
        failed,deferred=issue_counts(self.discovery_issues)
        scope=self.discovered_input_key[1] if self.discovered_input_key else "(no completed discovery)"
        coverage=self.coverage_text()
        summary=f"{len(self.pages)} discovered, {len(self.done)} saved; {failed} failures, {deferred} deferred. Inventory scope: {scope}\n"
        if coverage:summary+=coverage+". Counts reflect the observed outline only, not proof of a complete course.\n"
        if self.discovered_input_key and self.discovered_input_key!=self.input_key():summary+="Current discovery settings differ from this inventory.\n"
        if self.crawl_summaries:
            recent=self.crawl_summaries[-1]
            summary+=f"Last pass: {recent.get('reason','unknown')}; deepest observed request: {recent.get('max_depth_observed','unknown')}; depth-filtered link proposals: {recent.get('depth_ignored',0)} (may include duplicates, not a count of missing pages).\n"
        summary+=f"Eligible continuation URLs with current limits: {len(self.failure_seeds())}. Page budget applies to each pass; deferred URLs retain their original link depth. Increase depth to make deeper URLs eligible. A new explicit starting URL begins at depth 0.\n"
        summary+="Unresolved issues are listed below. Recovered attempts, duplicate aliases and navigation-only pages are recorded separately in the exported report. No unresolved issues does not establish full coverage.\n\n"
        win=tk.Toplevel(self.root);win.title("Discovery details");win.geometry("760x420")
        field=tk.Text(win,wrap="word");field.pack(fill="both",expand=True,padx=8,pady=8)
        field.insert("1.0",summary+"\n\n".join(self.discovery_issues+self.operation_errors+[f"{self.pages[i].heading}: {s}" for i,s in self.row_status.items() if s.startswith("Failed")]));field.configure(state="disabled")
    def toggle_index(self,i):
        if self.active or not i or not self.tree.exists(i):return "break"
        index=int(i)
        if index in self.selected:self.selected.remove(index)
        else:self.selected.add(index)
        self.refresh()
        self.save_session()
        if self.tree.exists(i):
            self.tree.focus(i);self.tree.selection_set(i)
        return "break"
    def toggle(self,e):
        i=self.tree.identify_row(e.y)
        if i and self.tree.identify_column(e.x)=="#0":
            self.tree.focus_set()
            return self.toggle_index(i)
    def detail(self,e):
        i=self.tree.identify_row(e.y)
        if i and self.tree.identify_column(e.x)!="#0":
            index=int(i)
            p=self.pages[index]
            dialog=tk.Toplevel(self.root);dialog.title("Resource details")
            dialog.transient(self.root);dialog.geometry("760x420")
            frame=ttk.Frame(dialog,padding=12);frame.pack(fill="both",expand=True)
            text=tk.Text(frame,wrap="word",font=("Segoe UI",11))
            scrollbar=ttk.Scrollbar(frame,orient="vertical",command=text.yview)
            text.configure(yscrollcommand=scrollbar.set)
            scrollbar.pack(side="right",fill="y");text.pack(side="left",fill="both",expand=True)
            text.insert("1.0","\n\n".join([f"Name: {p.heading or p.title}",
                f"Title: {p.title}",f"Type: {resource_type(p)}",
                f"Course: {p.course or '(not identified)'}",f"Section: {p.section or '(not identified)'}",
                f"Address: {p.url}",f"Source page: {p.source_page or p.url}",
                f"Output: {self.paths[index]}",f"Status: {self.row_status.get(index,'Ready')}"]))
            related=[(j,r) for j,r in enumerate(self.pages) if j!=index and (r.source_page or r.url)==(p.source_page or p.url)]
            groups=preference_groups(self.pages)
            grouped=next((g for g in groups if index in g),None)
            if grouped:
                text.insert("end","\n\nRecognized player alternatives (direct preferred; resolution/language may differ):\n"+"\n".join(f"{resource_type(self.pages[j])}: {self.pages[j].heading}" for j in grouped))
            if related:
                text.insert("end","\n\nRelated resources from this page (not necessarily equivalent):\n"+"\n".join(f"{resource_type(r)}: {r.heading or r.title}" for j,r in related))
            text.configure(state="disabled")
            if related:
                def show_related():
                    self.clear_filters()
                    self.related_source=p.source_page or p.url
                    self.refresh()
                    self.status.set("Showing resources from the same source page. Clear filters to return to all results.")
                    dialog.destroy()
                ttk.Button(dialog,text="Show related resources",command=show_related).pack(side="left",padx=12,pady=(0,12))
            ttk.Button(dialog,text="Close",command=dialog.destroy).pack(side="right",padx=12,pady=(0,12))
    def refresh(self):
        naming_error=None
        try:
            planned=plan_paths(self.pages,section_folders=self.section_folders.get(),use_heading=self.name_mode.get()=="Heading",filename_template=self.name_template.get(),folder_template=self.folder_template.get(),type_templates=self.type_templates)
        except ValueError as exc:
            naming_error=str(exc)
            self.status.set(naming_error+"; rediscover after configuring the metadata field.")
            planned=plan_paths(self.pages,section_folders=self.section_folders.get(),use_heading=self.name_mode.get()=="Heading")
        self.paths=[self.locked_paths.get(p.url,planned[i]) if self.locked_paths is not None else planned[i] for i,p in enumerate(self.pages)]
        # Migrate unsaved legacy caption paths to their true .vtt format;
        # preserve already verified receipt paths, and never collide with
        # any other locked or planned output.
        used={path.as_posix().casefold() for path in self.paths}
        for i,p in enumerate(self.pages):
            if i not in self.done and caption_playlist(p) and self.paths[i].suffix.lower()!=".vtt":
                used.discard(self.paths[i].as_posix().casefold())
                base=planned[i];actual=base;n=2
                while actual.as_posix().casefold() in used:
                    actual=base.with_name(f"{base.stem} ({n}){base.suffix}");n+=1
                used.add(actual.as_posix().casefold());self.paths[i]=actual
                if self.locked_paths is not None:self.locked_paths[p.url]=actual
        if hasattr(self,"group_box"):
            groups=sorted({inventory_group(p) for p in self.pages},key=natural_key)
            self.group_box.configure(values=groups)
            if self.group.get() not in groups:self.group.set(groups[0] if groups else "")
        old_scroll=self.tree.yview()[0] if self.tree.get_children() else 0.0
        self.visible_rows=visible_indexes(
            self.pages,self.paths,self.selected,type_filter=self.type_filter.get(),
            search=self.search_text.get(),selected_only=self.selected_only.get(),
            group=self.group.get() if self.group_only.get() else None,
            sort_field=self.sort_field,descending=self.sort_descending,statuses=self.row_status,related_source=self.related_source)
        self.selection_summary.set(
            f"Showing {len(self.visible_rows)} / {len(self.pages)}  |  "
            f"Selected {len(self.selected)}  |  Saved {len(self.done)}")
        coverage=self.coverage_text()
        if coverage:
            self.coverage_label.configure(text=coverage)
            if not self.coverage_label.winfo_manager():self.coverage_label.pack(fill="x",before=self.inventory_grid,pady=(0,4))
        else:self.coverage_label.pack_forget()
        for col,label,width in self.columns:
            suffix=(" ↓" if self.sort_descending else " ↑") if col==self.sort_field else ""
            self.tree.heading("#0" if col=="selected" else col,text=label+suffix)
        focused=self.tree.focus()
        self.tree.delete(*self.tree.get_children())
        for i in self.visible_rows:
            p=self.pages[i];path=self.paths[i]
            self.tree.insert("","end",iid=str(i),image=self.checkbox_images[i in self.selected],values=(
                "Yes" if i in self.selected else "No",resource_type(p),
                display_name(p),str(path),self.row_status.get(i,"Type confirmed on acquisition" if provisional_file_type(p,path) else "Ready")))
        if self.visible_rows:self.tree.yview_moveto(old_scroll)
        if focused and self.tree.exists(focused):self.tree.focus(focused);self.tree.selection_set(focused)
        self.discover_btn.state(["disabled"] if self.active else ["!disabled"])
        fresh=self.compatible_inventory()
        self.acquire_btn.state(["!disabled"] if fresh and not self.active and not naming_error and self.selected-self.done else ["disabled"])
        for widget in (self.url_entry,self.scope_entry,self.auto_btn):widget.state(["disabled"] if self.active else ["!disabled"])
        for widget in self.config_controls:widget.state(["disabled"] if self.active or self.done else ["!disabled"])
        self.retry_discover_btn.state(["!disabled"] if fresh and not self.active and self.failure_seeds() else ["disabled"])
        self.additional_btn.state(["!disabled"] if fresh and not self.active else ["disabled"])
        self.pick_btn.state(["disabled"] if self.active or self.done else ["!disabled"])
        self.retry_btn.state(["!disabled"] if fresh and not self.active and any(v.startswith("Failed") for v in self.row_status.values()) else ["disabled"])
        self.stop_btn.state(["!disabled"] if self.active else ["disabled"])
        self.crawl_btn.state(["disabled"] if self.active else ["!disabled"])
        self.image_check.state(["disabled"] if self.active else ["!disabled"])
        self.media_preference.state(["disabled"] if self.active else ["!disabled"])
    def launch(self,work):
        self.active=True;self.stop_event.clear();self.refresh()
        def run():
            try:work()
            except Exception as e:self.events.put(("error",str(e)))
            finally:self.events.put(("finished",))
        threading.Thread(target=run,daemon=True).start()
    def frontier(self):
        result={}
        known_downloads={p.url for p in self.pages if p.kind in ("file","media")}
        try:_,limit,excluded=self.crawl_settings()
        except ValueError:return result
        for issue in self.discovery_issues:
            try:
                data=json.loads(issue)
                url=logical_url(data["url"])
                depth=int(data.get("depth",0))
                if url in known_downloads or (limit and depth>limit):continue
                if not inside(url,self.input_key()[1],self.lecture_aliases) or any(x.casefold() in url.casefold() for x in excluded):continue
                result[url]=min(result.get(url,depth),depth)
            except (ValueError,TypeError,KeyError,AttributeError):pass
        return result
    def failure_seeds(self):
        return list(self.frontier())
    def add_urls(self):
        if self.active or not self.compatible_inventory():return
        raw=simpledialog.askstring("Add starting URLs","Enter URLs separated by spaces. Each must be within the existing scope. New explicit starting URLs begin at depth 0.",parent=self.root)
        if raw:self.start_discover(True,extra_seeds=raw.split())
    def start_discover(self,retry=False,extra_seeds=()):
        if self.active:return
        try:
            url=self.url.get().strip();scope=self.scope.get().strip() or default_scope(url)
            max_pages,max_depth,excluded=self.crawl_settings()
            include_images=self.include_images.get()  # read Tk variable on UI thread
            ep=self.endpoint_override or browser_endpoint()
        except Exception as e:self.status.set(str(e));return
        if retry:
            if not self.compatible_inventory():self.status.set("Address, scope or exclusions changed; start a new discovery.");return
            try:
                valid=all(inside(u,scope,self.lecture_aliases) and not excluded_action(u) and not any(x.casefold() in u.casefold() for x in excluded) for u in extra_seeds)
            except (ValueError,TypeError):valid=False
            if not valid:
                self.status.set("Additional URLs must be valid, inside the existing scope and not excluded.");return
            depths=self.frontier()
            depths.update({logical_url(u):0 for u in extra_seeds})
            seeds=list(depths)
            if not seeds:self.status.set("No eligible continuation URLs. Increase depth or use Add URLs.");return
            known=list({p.url for p in self.pages}|self.visited_requests)
            key=self.input_key()
            selectors=dict(self.custom_selectors)
            aliases=set(self.lecture_aliases)
            self.status.set(f"Continuing discovery from {len(seeds)} addresses using Scrapy…")
            def work():
                accepted=set()
                def record(d):
                    if d.get("event")=="accepted_request":accepted.add(logical_url(d["requested_url"]))
                    self.events.put(("diagnostic",d))
                pages,issues=discover(url,scope,ep,lambda s:self.events.put(("status",s)),self.stop_event.is_set,diagnostic=record,seeds=seeds,known=known,seed_depths=depths,selectors=selectors,max_pages=max_pages,max_depth=max_depth,exclude_terms=excluded,include_images=include_images,lecture_aliases=aliases)
                self.events.put(("discovery_retried",pages,issues,accepted,key))
            self.launch(work)
            return
        if self.compatible_inventory() and self.done and not messagebox.askyesno("Start a new inventory?","This starts a fresh discovery inventory instead of continuing it. Existing downloaded files will not be deleted, but the current selection and inventory may be replaced. Continue / retry pending preserves them.",parent=self.root):return
        self.related_source=None
        self.status.set("Discovering pages with Scrapy…");self.pages=[];self.done=set();self.selected=set();self.row_status={};self.discovery_issues=[];self.diagnostics=[];self.operation_errors=[];self.locked_paths=None;self.inventory_key=self.input_key();self.discovered_input_key=self.inventory_key;self.lecture_aliases=set();self.advertised_lesson_ids=set();self.visited_requests=set();self.crawl_summaries=[]
        def work():
            pages,issues=discover(url,scope,ep,lambda s:self.events.put(("status",s)),self.stop_event.is_set,diagnostic=lambda d:self.events.put(("diagnostic",d)),selectors=dict(self.custom_selectors),max_pages=max_pages,max_depth=max_depth,exclude_terms=excluded,include_images=include_images)
            self.events.put(("discovered",pages,issues))
        self.launch(work)
    def apply_recovery(self,new_pages,new_issues,accepted):
        old={p.url:(p,self.paths[i],i in self.selected,i in self.done,self.row_status.get(i,"Ready")) for i,p in enumerate(self.pages)}
        merged={p.url:p for p in self.pages}
        # Rotating signatures do not create a second row for the same verified source and asset.
        def signed_identity(p):
            key=stable_locator(p.url) if p.kind in ("file","media") else None
            return (p.kind,p.source_page,key) if key and p.source_page else None
        seen={k for p in merged.values() if (k:=signed_identity(p))}
        for p in new_pages:
            key=signed_identity(p)
            if p.url not in merged and (key is None or key not in seen):
                merged[p.url]=p
                if key:seen.add(key)
        from .associations import associate_courses
        self.pages=sort_pages(associate_courses(merged.values()))
        try:
            paths=plan_paths(self.pages,section_folders=self.section_folders.get(),use_heading=self.name_mode.get()=="Heading",filename_template=self.name_template.get(),folder_template=self.folder_template.get(),type_templates=self.type_templates)
        except ValueError as exc:
            self.operation_errors.append("Continuation naming preview: "+str(exc))
            paths=plan_paths(self.pages,section_folders=self.section_folders.get(),use_heading=self.name_mode.get()=="Heading")
        used={x[1].as_posix().casefold() for x in old.values()};new_fixed={url:PurePosixPath(v[1].as_posix()) for url,v in old.items()}
        for p,candidate in zip(self.pages,paths):
            if p.url in new_fixed:continue
            target=candidate;n=2
            while target.as_posix().casefold() in used:
                target=candidate.with_name(f"{candidate.stem} ({n}){candidate.suffix}");n+=1
            new_fixed[p.url]=target;used.add(target.as_posix().casefold())
        self.locked_paths=new_fixed
        self.done={i for i,p in enumerate(self.pages) if p.url in old and old[p.url][3]}
        # Recovery must not silently select newly found resources.
        self.selected={i for i,p in enumerate(self.pages) if p.url in old and old[p.url][2]}
        self.row_status={i:old[p.url][4] for i,p in enumerate(self.pages) if p.url in old}
        def unresolved(issue):
            try:
                d=json.loads(issue)
                if isinstance(d,dict) and d.get("url"):
                    u=logical_url(d["url"])
                    return u not in accepted and u not in {p.url for p in self.pages if p.kind in ("file","media")}
                if isinstance(d,dict) and d.get("status")=="deferred":return False
                return True
            except (ValueError,TypeError):return True
        by_url={}
        for issue in [s for s in self.discovery_issues if unresolved(s)]+new_issues:
            try:identity=json.loads(issue).get("url") or issue
            except (ValueError,TypeError,AttributeError):identity=issue
            by_url[identity]=issue
        self.discovery_issues=list(by_url.values())
        failed,deferred=issue_counts(self.discovery_issues)
        self.status.set(f"Continuation complete: {len(self.pages)} resources; {failed} failures, {deferred} deferred records; {len(self.done)} previously saved.")
        self.refresh();self.save_session()
    def preference_changed(self):
        self.status.set("Prefer one selected video per recognized player: direct, primary, then alternate. Disable to acquire all checked variants." if self.prefer_one_video.get() else "Acquire each checked resource separately, including video alternatives.")
        self.save_session()
        self.refresh()
    def start_capture(self,retry=False):
        if self.active or not self.compatible_inventory():return
        try:ep=self.endpoint_override or browser_endpoint()
        except Exception as e:self.status.set(str(e));return
        if retry:
            ids=sorted(i for i in range(len(self.pages)) if i not in self.done and self.row_status.get(i,"").startswith("Failed"))
            groups=[]
        else:
            ids,groups=selected_plan(self.pages,self.selected,self.done,self.prefer_one_video.get())
        if not ids:return
        remap={row:i for i,row in enumerate(ids)}
        indexed_groups=[tuple(remap[i] for i in group) for group in groups]
        potential_savings=sum(len(g)-1 for g in groups)
        try:
            plan_paths(self.pages,filename_template=self.name_template.get(),folder_template=self.folder_template.get(),type_templates=self.type_templates)
        except ValueError as exc:self.status.set(str(exc));return
        folder=self.destination.get().strip()
        if not folder:self.status.set("Choose a destination folder.");return
        if len(ids)>30:
            from collections import Counter
            types=Counter(resource_type(self.pages[i]) for i in ids)
            summary=", ".join(f"{kind}: {count}" for kind,count in sorted(types.items()))
            if not messagebox.askyesno(
                    "Confirm large acquisition",
                    f"Process {len(ids)} selected resources?\n\n{summary}\n\n"
                    +(f"Prefer one video for {len(groups)} recognized player groups (up to {potential_savings} redundant acquisitions avoided). Only checked alternatives are eligible as fallbacks; uncheck Prefer one video to acquire each separately.\n\n" if groups else "")+
                    "This can consume substantial disk space and download time. "
                    "Only explicitly selected resources will be acquired.",
                    parent=self.root):
                self.status.set("Large acquisition cancelled; selection preserved.")
                return
        pages=[self.pages[i] for i in ids];paths=[self.paths[i] for i in ids]
        self.status.set(f"Acquiring {len(ids)} selected resources ({len(groups)} preferred video groups)…")
        def work():
            r=capture(pages,paths,folder,ep,lambda i,s:self.events.put(("row",ids[i],s)),self.stop_event.is_set,sf_id=getattr(self,"sf_id_override",None) or "mpiodijhokgodhhofbcjdecpffjipkle",diagnostic=lambda d:self.events.put(("diagnostic",d)),alternative_groups=indexed_groups)
            self.events.put(("captured",ids,r))
        self.launch(work)
    def poll(self):
        try:
            while True:
                e=self.events.get_nowait();kind=e[0]
                if kind=="status":self.status.set(e[1])
                elif kind=="discovered":
                    self.pages=e[1];self.selected=set();self.discovery_issues=e[2]
                    failed,deferred=issue_counts(e[2])
                    detail=(f"; {failed} failures" if failed else "")+(f"; {deferred} deferred" if deferred else "")
                    self.status.set(f"{len(self.pages)} resources found"+detail+(". Stopped." if self.stop_event.is_set() else ". Review and select resources."))
                    if self.lecture_aliases:
                        self.scope_display.set(f"Effective scope: {self.inventory_key[1]}  •  {len(self.lecture_aliases)} curriculum lesson routes")
                    if self.pages:self.set_settings_visible(False)
                    self.refresh();self.save_session()
                elif kind=="discovery_retried":
                    self.inventory_key=e[4];self.discovered_input_key=e[4]
                    self.apply_recovery(e[1],e[2],e[3])
                elif kind=="row":
                    self.row_status[e[1]]=e[2];self.status.set(e[2])
                    # Progress can arrive many times per video fragment. Update
                    # only the affected displayed row; full sort/refresh at finish.
                    iid=str(e[1])
                    if self.tree.exists(iid):self.tree.set(iid,"status",e[2])
                elif kind=="captured":
                    for i,(ok,msg) in e[2].items():
                        if ok:
                            row=e[1][i]
                            self.done.add(row)
                            actual=PurePosixPath(Path(msg).relative_to(Path(self.destination.get().strip())).as_posix())
                            if actual!=self.paths[row]:
                                if self.locked_paths is None:self.locked_paths={p.url:self.paths[k] for k,p in enumerate(self.pages)}
                                self.locked_paths[self.pages[row].url]=actual
                                self.paths[row]=actual
                    failures=sum(v.startswith("Failed") for v in self.row_status.values())
                    omitted=sum(i not in self.done and v.startswith("Alternative ") for i,v in self.row_status.items())
                    self.status.set(f"{len(self.done)} of {len(self.pages)} saved; {omitted} alternatives not acquired; {failures} failed; {len(self.pages)-len(self.done)-failures-omitted} pending.")
                    self.save_session()
                elif kind.startswith("textbook_") and getattr(self,"is_textbook",False):self.handle_textbook_event(e)
                elif kind=="metadata_picked":self.apply_picked_field(e[1])
                elif kind=="diagnostic":
                    self.diagnostics.append(e[1])
                    if e[1].get("event")=="crawler_summary":
                        stats=e[1].get("stats",{})
                        self.crawl_summaries.append({"reason":e[1].get("reason"),"max_pages":self.max_pages.get(),"max_depth":self.max_depth.get(),"max_depth_observed":stats.get("request_depth_max"),"depth_ignored":stats.get("depth/request_ignored_count",0),"unique_frontier":len(e[1].get("frontier",[]))})
                    if e[1].get("event")=="accepted_request":
                        self.visited_requests.update(logical_url(e[1][k]) for k in ("requested_url","identity") if e[1].get(k))
                    if e[1].get("event")=="curriculum_scope":
                        self.lecture_aliases.update(e[1].get("aliases",[]))
                        self.advertised_lesson_ids.update(str(v) for v in e[1].get("lesson_ids",[]) if str(v).isdigit())
                elif kind=="error":self.operation_errors.append(e[1]);self.status.set(e[1])
                elif kind=="finished":self.active=False;self.refresh()
        except queue.Empty:pass
        self.poll_id=self.root.after(100,self.poll)

if __name__=="__main__":
    root=tk.Tk();App(root);root.mainloop()


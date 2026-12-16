"""One browser-owned session; shared discovery, capture and file transfer."""
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit,urldefrag,unquote
from email.message import Message
import os,re,mimetypes,json,hashlib,time
from http.cookiejar import Cookie
from threading import Event
import httpx
from playwright.sync_api import sync_playwright
from .model import Resource,Store,identity,public_url,plan_paths,digest

CAPTURE=Path(__file__).resolve().parent/"capture.bundle.js"
FRAMES=Path(__file__).resolve().parent/"frames.bundle.js"
MIMES={"application/pdf":"pdf","application/vnd.openxmlformats-officedocument.wordprocessingml.document":"docx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":"xlsx","application/vnd.openxmlformats-officedocument.presentationml.presentation":"pptx","application/msword":"doc","application/zip":"zip","text/plain":"txt","text/csv":"csv","text/vtt":"vtt","application/x-subrip":"srt","application/vnd.apple.mpegurl":"m3u8","application/dash+xml":"mpd","application/x-mpegurl":"m3u8"}
def classify(headers,url):
    mime=headers.get("content-type","").split(";")[0].lower()
    cd=Message();cd["content-disposition"]=headers.get("content-disposition","")
    name=cd.get_filename() or unquote(urlsplit(url).path.rsplit("/",1)[-1]) or "Resource"
    ext=Path(name).suffix.lower().lstrip(".")
    if mime in ("text/html","application/xhtml+xml") and cd.get_content_disposition()!="attachment":return "html","html",name,mime
    ext=MIMES.get(mime) or ext or (mimetypes.guess_extension(mime) or "").lstrip(".") or "bin"
    kind="media" if mime.startswith(("audio/","video/")) or ext in ("mp4","webm","mp3","m4a","m3u8","mpd","wav") else "caption" if ext in ("vtt","srt") else "image" if mime.startswith("image/") else "document" if ext in ("pdf","doc","docx","xlsx","xls","pptx","ppt","txt","csv") else "archive" if ext in ("zip","7z","rar","gz","tar") else "file"
    return kind,ext,name,mime

class Session:
    def __init__(self,state,headless=False,notify=lambda *a:None):
        self.state=Path(state);self.state.mkdir(parents=True,exist_ok=True)
        self.notify=notify;self.stop=Event();self.headless=headless
        self.store=Store(self.state/"run.sqlite")
        if not CAPTURE.exists() or not FRAMES.exists():raise RuntimeError("Capture bundle missing. Run npm run build:capture.")
        self.p=sync_playwright().start()
        self.ctx=self.p.chromium.launch_persistent_context(str(self.state/"profile"),headless=headless,accept_downloads=True)
        self.ctx.add_init_script(path=str(FRAMES));self.ctx.add_init_script(path=str(CAPTURE))
        self.page=self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page()
        self.useragent=self.page.evaluate("navigator.userAgent")
    def close(self):
        self.ctx.close();self.p.stop();self.store.close()
    def restore(self):
        return {"rows":self.store.rows(),"discovery":self.store.get("discovery",{}),"destination":self.store.get("destination"),"templates":self.store.get("templates",{}),"pending":len(self.store.get("frontier",[])),"fields":self.store.get("fields",[])}
    def open(self,url):
        self.page.goto(url,wait_until="domcontentloaded",timeout=30000)
        return public_url(self.page.url)
    def client(self,url,referer=None):
        c=httpx.Client(follow_redirects=True,timeout=httpx.Timeout(35,connect=15),headers={"User-Agent":self.useragent,**({"Referer":referer} if referer else {})})
        for cookie in self.ctx.cookies([url]):
            domain=cookie["domain"];expiry=int(cookie["expires"]) if cookie["expires"]>0 else None
            c.cookies.jar.set_cookie(Cookie(0,cookie["name"],cookie["value"],None,False,domain,domain.startswith("."),domain.startswith("."),cookie["path"],True,cookie["secure"],expiry,expiry is None,None,None,{},False))
        return c
    def headers(self,url,referer=None):
        with self.client(url,referer) as c:
            r=c.head(url)
            if r.status_code in (400,403,405,501) or not r.headers.get("content-type"):
                with c.stream("GET",url) as r:
                    return r.status_code,dict(r.headers),str(r.url)
            return r.status_code,dict(r.headers),str(r.url)
    def report(self,text):
        self.notify(text,self.store.rows())
    def expand(self):
        used=set()
        for _ in range(12):
            if self.stop.is_set():break
            candidates=self.page.locator("details:not([open]) > summary, button[aria-expanded='false'][aria-controls]").all()
            candidates+=self.page.get_by_role("button",name=re.compile(r"^(load|show|view|see) more\b",re.I)).all()
            chosen=None
            for x in candidates:
                if x.is_visible() and x.is_enabled():
                    label=x.inner_text().strip()
                    if label and label not in used:chosen=(x,label);break
            if not chosen:break
            x,label=chosen;used.add(label)
            before=self.page.locator("a[href]").count()
            try:
                x.click(timeout=3000)
                for _ in range(15):
                    self.page.wait_for_timeout(100)
                    if self.page.locator("a[href]").count()!=before:break
            except Exception:continue
    def page_data(self):
        return self.page.evaluate("""() => ({
           title:document.title, h1:document.querySelector('h1')?.innerText||document.title,
           h2:document.querySelector('h2')?.innerText||'',h3:document.querySelector('h3')?.innerText||'',
           links:[...document.querySelectorAll('a[href]')].map(a=>({url:a.href,label:a.innerText.trim(),media:false})),
           embedded:[...document.querySelectorAll('video[src],audio[src],video source[src],audio source[src],track[src]')].map(e=>({url:e.src,label:e.label||e.srclang||e.tagName,media:true}))
        })""")
    def discover(self,start,scope,max_pages=100,resume=False):
        rule=re.compile(scope or ".*")
        origin=urlsplit(start).netloc
        if not origin or urlsplit(start).scheme not in ("http","https"):raise ValueError("Enter an HTTP or HTTPS website URL.")
        config={"start":start,"scope":scope}
        if resume and self.store.get("discovery")!=config:raise ValueError("Resume requires the original URL and scope. Use Discover for a new run.")
        if resume:
            queue=deque(self.store.get("frontier",[]));seen=set(self.store.get("seen",[]))
        else:
            self.store.reset();queue=deque([(start,"","","",False)]);seen=set()
            self.store.save("discovery",config)
        def checkpoint():
            self.store.save("frontier",list(queue));self.store.save("seen",list(seen))
        count=0
        while queue and count<max_pages and not self.stop.is_set():
            url,parent,context,label,embedded=queue[0]
            # Retain per-parent file occurrences, but visit each page once.
            key=(url,parent if parent else "")
            if json.dumps(key) in seen:queue.popleft();continue
            count+=1
            try:
                code,headers,final=self.headers(url,self.page.url)
                if code>=400:
                    raise RuntimeError("HTTP "+str(code))
                kind,ext,name,mime=classify(headers,final)
                if kind=="html":
                    if json.dumps((final,"page")) in seen:
                        seen.add(json.dumps(key));queue.popleft();checkpoint();continue
                    response=self.page.goto(url,wait_until="domcontentloaded",timeout=30000)
                    if not response or not response.ok:raise RuntimeError("Page navigation failed")
                    if self.page.locator('input[type=password]').count() and self.page.url!=url:
                        self.report("Sign in in the browser, then resume discovery.")
                        checkpoint();return self.store.rows()
                    self.page.wait_for_load_state("load",timeout=20000)
                    self.expand()
                    final=self.page.url
                    if json.dumps((final,"page")) not in seen:
                        data=self.page_data()
                        uid=identity(final)
                        row=Resource(uid,final,"html",data["h1"] or name,parent,context,"html",mime,name,metadata={"PageTitle":data["title"],"H1":data["h1"],"H2":data["h2"],"H3":data["h3"]})
                        self.store.put(row)
                        seen.add(json.dumps((final,"page")))
                        for item in data["links"]+data["embedded"]:
                            dest=urldefrag(item["url"])[0];p=urlsplit(dest)
                            if p.scheme not in ("http","https") or dest==final:continue
                            if not item["media"] and (p.netloc!=origin or not rule.search(p.path)):continue
                            if json.dumps((dest,"page")) in seen:continue
                            entry=(dest,uid,row.title,item["label"],item["media"])
                            if json.dumps((dest,uid)) not in seen and list(entry) not in queue and entry not in queue:queue.append(entry)
                else:
                    uid=identity(url,parent)
                    # Segmented media are visible but not falsely offered as playable files in P1.
                    unsupported=ext in ("m3u8","mpd")
                    self.store.put(Resource(uid,url,kind,label or name,parent,context,ext,mime,name,"unsupported" if unsupported else "discovered","Stream assembly is pending P3" if unsupported else "",not unsupported))
            except Exception as e:
                uid=identity(url,parent)
                self.store.put(Resource(uid,url,"unknown",label or "Unavailable resource",parent,context,status="unreachable",message=type(e).__name__+": discovery failed",selected=False))
            seen.add(json.dumps(key));queue.popleft();checkpoint()
            self.report("Discovered "+str(len(self.store.rows()))+" resources; "+str(len(queue))+" pending")
        checkpoint()
        self.report("Discovery paused: "+str(len(queue))+" pending" if queue else "Discovery complete · "+str(len(self.store.rows()))+" resources")
        return self.store.rows()
    def preview(self,dest,filename,folders,selected=None):
        if not dest.strip():raise ValueError("Choose a destination folder.")
        rows=self.store.rows()
        if selected is not None:
            for r in rows:r.selected=r.id in selected
        old=self.store.get("destination")
        if old and str(Path(dest).resolve())!=old and any(r.status in ("complete","staged") for r in rows):
            raise ValueError("This run already contains acquired files. Start a new discovery for a different destination.")
        plan_paths(rows,dest,filename,folders)
        for r in rows:self.store.put(r)
        self.store.save("destination",str(Path(dest).resolve()))
        self.store.save("templates",{"filename":filename,"folders":folders})
        return rows
    def define_field(self,name,selector,mode,attribute,fallback):
        name=name.strip();selector=selector.strip();attribute=attribute.strip()
        reserved={"Title","Parent","ParentTitle","ContentTitle","Section","Type","Extension","LinkText","PageTitle","H1","H2","H3"}
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",name) or name in reserved:raise ValueError("Use a new variable name (letters, digits, underscore).")
        if not selector or mode not in ("text","attribute") or (mode=="attribute" and not attribute):raise ValueError("Choose a selector and, for attribute mode, its attribute name.")
        rule={"name":name,"selector":selector,"mode":mode,"attribute":attribute,"fallback":fallback.strip() or "Unknown"}
        fields=[r for r in self.store.get("fields",[]) if r["name"]!=name]+[rule]
        self.store.save("fields",fields)
        return {"fields":fields,"rule":rule}
    def pick_field(self,rid,name,mode,attribute,fallback,auto_selector=None):
        rows=self.store.rows();byid={r.id:r for r in rows}
        r=byid.get(rid)
        if r and r.kind!="html":r=byid.get(r.parent)
        if not r or r.kind!="html":raise ValueError("Select a discovered webpage first.")
        resp=self.page.goto(r.url,wait_until="load",timeout=30000)
        if not resp or not resp.ok:raise ValueError("Representative page is not available.")
        self.expand()
        self.page.evaluate("""() => {
          window.idaPicked=null;
          let old=null, outline='';
          const restore=()=>{if(old){old.style.outline=outline;old=null;}};
          const over=e=>{restore();let x=e.composedPath()[0];if(x instanceof HTMLElement){old=x;outline=x.style.outline;x.style.outline='2px solid #2684ff';}};
          const cleanup=()=>{restore();document.removeEventListener('mouseover',over,true);document.removeEventListener('click',click,true);document.removeEventListener('keydown',key,true);};
          const key=e=>{if(e.key==='Escape'){e.preventDefault();window.idaPicked={cancelled:true};cleanup();}};
          const click=e=>{e.preventDefault();e.stopImmediatePropagation();const el=e.composedPath()[0];const tag=el.localName;
            if(!tag){window.idaPicked={cancelled:true};cleanup();return;}
            const opts=[];
            if(el.hasAttribute('datetime'))opts.push(tag+'[datetime]');
            for(const a of el.attributes)if(a.name.startsWith('data-'))opts.push(tag+'['+CSS.escape(a.name)+']');
            opts.push(tag);
            for(const c of el.classList)opts.push(tag+'.'+CSS.escape(c));
            if(el.id)opts.push('#'+CSS.escape(el.id));
            const path=[];let node=el;
            while(node&&node.nodeType===1){let s=node.localName;if(node.id){path.unshift('#'+CSS.escape(node.id));break;}if(node.parentElement){const peers=[...node.parentElement.children].filter(x=>x.localName===s);if(peers.length>1)s+=':nth-of-type('+(peers.indexOf(node)+1)+')';}path.unshift(s);node=node.parentElement;}
            opts.push(path.join(' > '));
            const selector=opts.find(s=>{try{return document.querySelectorAll(s).length===1&&document.querySelector(s)===el;}catch{return false;}});
            window.idaPicked={selector:selector||null,text:el.innerText||'',attributes:[...el.attributes].map(a=>a.name)};cleanup();
          };
          window.idaPickerCleanup=cleanup;document.addEventListener('mouseover',over,true);document.addEventListener('click',click,true);document.addEventListener('keydown',key,true);
        }""")
        try:
            self.page.bring_to_front()
            self.notify("Click a field in the browser; Escape or Stop cancels.",rows)
            if auto_selector and self.headless:self.page.locator(auto_selector).click()
            end=time.monotonic()+180
            picked=None
            while not picked and not self.stop.is_set() and time.monotonic()<end:
                picked=self.page.evaluate("window.idaPicked");self.page.wait_for_timeout(100)
            if not picked or picked.get("cancelled"):raise ValueError("Field selection cancelled.")
            if not picked.get("selector"):raise ValueError("No reusable selector found; enter a selector manually.")
            result=self.define_field(name,picked["selector"],mode,attribute,fallback)
            result["sample"]=picked["text"];result["attributes"]=picked["attributes"]
            return result
        finally:
            try:self.page.evaluate("window.idaPickerCleanup?.()")
            except Exception:pass
    def apply_fields(self):
        rules=self.store.get("fields",[])
        if not rules:raise ValueError("Define a metadata field first.")
        rows=self.store.rows();byid={r.id:r for r in rows};cache={}
        for r in rows:
            if self.stop.is_set():break
            if r.kind!="html" or r.status=="unreachable":continue
            values={};issues={}
            try:
                resp=self.page.goto(r.url,wait_until="load",timeout=30000)
                if not resp or not resp.ok or self.page.locator("input[type=password]").count():raise RuntimeError("Page unavailable")
                self.expand()
                for rule in rules:
                    name=rule["name"];loc=self.page.locator(rule["selector"])
                    try:
                        count=loc.count()
                        if count!=1:raise ValueError("Missing" if count==0 else "Ambiguous")
                        value=loc.inner_text() if rule["mode"]=="text" else loc.get_attribute(rule["attribute"])
                        if not value or not value.strip():raise ValueError("Empty")
                        values[name]=value.strip()
                    except Exception as e:
                        values[name]=rule["fallback"];issues[name]=str(e) if isinstance(e,ValueError) else "Selector failed"
            except Exception:
                for rule in rules:values[rule["name"]]=rule["fallback"];issues[rule["name"]]="Page unavailable"
            r.metadata={**(r.metadata or {}),**values};r.issues=issues;cache[r.id]=(values,issues);self.store.put(r)
            self.report("Metadata: "+r.title)
        for r in rows:
            if r.kind=="html":continue
            values,issues=cache.get(r.parent,({x["name"]:x["fallback"] for x in rules},{x["name"]:"Parent not evaluated" for x in rules}))
            r.metadata={**(r.metadata or {}),**values};r.issues=issues;self.store.put(r)
        self.report("Metadata evaluated. Preview output paths.")
        return self.store.rows()
    def export_preset(self,path,scope,filename,folders):
        payload={"version":1,"scope":scope,"filename":filename,"folders":folders,"fields":self.store.get("fields",[])}
        with Path(path).open("x",encoding="utf-8") as f:json.dump(payload,f,indent=2,ensure_ascii=False)
        return {"preset":payload}
    def import_preset(self,path):
        payload=json.loads(Path(path).read_text(encoding="utf-8"))
        if payload.get("version")!=1 or not all(isinstance(payload.get(x),str) for x in ("scope","filename","folders")) or not isinstance(payload.get("fields"),list):raise ValueError("Invalid IDA preset.")
        old=self.store.get("fields",[])
        self.store.save("fields",[])
        try:
            for rule in payload["fields"]:self.define_field(rule["name"],rule["selector"],rule["mode"],rule["attribute"],rule["fallback"])
        except Exception:
            self.store.save("fields",old);raise ValueError("Invalid metadata rule in preset.")
        return {"preset":payload,"fields":self.store.get("fields",[])}
    def capture(self,r,part):
        res=self.page.goto(r.url,wait_until="load",timeout=35000)
        if not res or not res.ok or self.page.locator("input[type=password]").count():raise RuntimeError("Sign in again or page unavailable")
        self.expand()
        content=self.page.evaluate("async () => (await window.idaCapture({removeFrames:false,blockScripts:true,blockVideos:true,blockAudios:true,removeHiddenElements:false})).content")
        if not content or "<html" not in content.lower():raise RuntimeError("Empty or invalid capture")
        part.write_text(content,encoding="utf-8")
    def transfer(self,r,part):
        # Native browser download for attachment/browser-dependent resources is available as fallback.
        try:
            with self.client(r.url,self.page.url) as c:
                with c.stream("GET",r.url) as res:
                    res.raise_for_status()
                    kind,ext,_,_=classify(res.headers,str(res.url))
                    if kind=="html" or (r.ext!="bin" and ext!=r.ext):
                        raise RuntimeError("Unexpected resource type; sign in again or rediscover")
                    with part.open("wb") as f:
                        for chunk in res.iter_bytes(65536):
                            if self.stop.is_set():raise InterruptedError("Cancelled")
                            f.write(chunk)
                    if res.headers.get("content-length") and not res.headers.get("content-encoding"):
                        if part.stat().st_size!=int(res.headers["content-length"]):raise RuntimeError("Incomplete transfer")
        except (httpx.HTTPStatusError,httpx.TransportError):
            part.unlink(missing_ok=True)
            with self.page.expect_download(timeout=15000) as ev:
                try:self.page.goto(r.url,timeout=15000)
                except Exception:pass
            ev.value.save_as(str(part))
        if not part.is_file() or not part.stat().st_size:raise RuntimeError("Empty file")
        if r.ext=="pdf":
            with part.open("rb") as f:
                if f.read(5)!=b"%PDF-":raise RuntimeError("Invalid PDF")
    def acquire(self,ids):
        dest=Path(self.store.get("destination",""))
        if not self.store.get("destination"):raise ValueError("Preview output paths first.")
        dest.mkdir(parents=True,exist_ok=True)
        rows=self.store.rows()
        if not ids:raise ValueError("Select at least one resource.")
        if any(r.id in ids and r.status not in ("unsupported","unreachable") and not r.path for r in rows):raise ValueError("Preview paths before acquiring newly selected resources.")
        for r in rows:r.selected=r.id in ids;self.store.put(r)
        for r in rows:
            if self.stop.is_set():break
            if not r.selected or not r.path or r.status in ("unsupported","unreachable"):continue
            target=dest/r.path;part=target.with_name("."+target.name+"."+r.id+".part")
            if r.status=="complete" and target.is_file() and digest(target)==r.digest:continue
            try:
                target.parent.mkdir(parents=True,exist_ok=True)
                if r.status=="staged" and target.is_file() and digest(target)==r.digest:
                    r.status="complete";part.unlink(missing_ok=True);self.store.put(r);continue
                if target.exists():raise FileExistsError("Output already exists; choose a different path")
                if not(r.status=="staged" and part.is_file() and digest(part)==r.digest):
                    part.unlink(missing_ok=True)
                    if r.kind=="html":self.capture(r,part)
                    else:self.transfer(r,part)
                    if self.stop.is_set():raise InterruptedError("Cancelled")
                    r.digest=digest(part);r.status="staged";self.store.put(r)
                # Atomic non-overwrite promotion on NTFS or normal POSIX hard-link filesystem.
                if os.name=="nt":os.rename(part,target)
                else:os.link(part,target);part.unlink()
                r.status="complete";r.message="";self.store.put(r)
            except Exception as e:
                if r.status!="staged":part.unlink(missing_ok=True)
                r.status="cancelled" if isinstance(e,InterruptedError) else "failed"
                r.message=str(e) if isinstance(e,(FileExistsError,InterruptedError)) else "Acquisition failed ("+type(e).__name__+"); check session and retry"
                self.store.put(r)
            self.report(r.title+": "+r.status)
        receipt=[{"source":public_url(r.url),"id":r.id,"parent":r.parent,"type":r.kind,"path":r.path,"status":r.status,"sha256":r.digest if r.status=="complete" else ""} for r in self.store.rows() if r.selected]
        self.store.save("receipt",receipt)
        # Keep run receipt in app state; never overwrite a user file in destination.
        (self.state/"receipt.json").write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding="utf-8")
        return self.store.rows()

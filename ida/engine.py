"""One browser-owned session; shared discovery, capture and file transfer."""
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit,urldefrag,unquote
from email.message import Message
import os,re,mimetypes,json,hashlib,time
from http.cookiejar import Cookie
from threading import Event
from datetime import date,datetime,timezone
import httpx
from playwright.sync_api import sync_playwright
from .model import Resource,Store,identity,public_url,plan_paths,digest,scope_matcher
from . import media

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
    kind="media" if mime.startswith(("audio/","video/")) or ext in ("mp4","webm","mp3","m4a","m3u8","mpd","wav") else "caption" if ext in ("vtt","srt") else "image" if (mime.startswith("image/") or ext in ("png","jpg","jpeg","gif","webp","svg","bmp","tiff","ico","avif")) else "document" if ext in ("pdf","doc","docx","xlsx","xls","pptx","ppt","txt","csv") else "archive" if ext in ("zip","7z","rar","gz","tar") else "file"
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
        self.observed={};self.collecting=False
        self.page.on("response",self.observe_response)
    def observe_response(self,response):
        if not self.collecting:return
        try:
            if response.status not in (200,206) or response.request.method!="GET":return
            h=response.headers;kind,ext,name,mime=classify(h,response.url)
            if kind not in ("document","archive","media","caption") and "attachment" not in h.get("content-disposition",""):return
            if ext in ("ts","m4s") or mime=="video/mp2t":return
            self.observed[response.url]={"url":response.url,"label":name,"media":True,"observed":True,"classification":[kind,ext,name,mime]}
        except Exception:pass
    def navigate_state(self,url,action="",observe=False):
        self.observed={};self.collecting=observe
        try:
            # Force a fresh document even when replaying another state at the same URL.
            if self.page.url==url:res=self.page.reload(wait_until="domcontentloaded",timeout=30000)
            else:res=self.page.goto(url,wait_until="domcontentloaded",timeout=30000)
            if res is not None and not res.ok:raise RuntimeError("Page navigation failed")
            self.page.wait_for_load_state("load",timeout=20000)
            if self.page.locator("input[type=password]").count():return False
            self.expand()
            if action:
                loc=self.page.get_by_role("tab",name=action,exact=True)
                if loc.count()!=1 or not loc.is_visible():raise RuntimeError("Navigation action unavailable")
                loc.click(timeout=5000)
            self.page.wait_for_timeout(500)
            return True
        finally:self.collecting=False
    def close(self):
        self.ctx.close();self.p.stop();self.store.close()
    def set_media_quality(self,quality):
        if quality not in ("best","720p","480p"):raise ValueError("Choose a supported quality")
        self.store.save("media_quality",quality)
        return {"media_quality":quality}
    def restore(self):
        return {"rows":self.store.rows(),"discovery":self.store.get("discovery",{}),"destination":self.store.get("destination"),"templates":self.store.get("templates",{}),"pending":len(self.store.get("frontier",[])),"fields":self.store.get("fields",[]),"type_rules":self.store.get("type_rules",{}),"media_quality":self.store.get("media_quality","best")}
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
        data=self.page.evaluate("""() => ({
           title:document.title, h1:document.querySelector('h1')?.innerText||document.title,
           h2:document.querySelector('h2')?.innerText||'',h3:document.querySelector('h3')?.innerText||'',
           published:document.querySelector('meta[property="article:published_time"],meta[itemprop="datePublished"]')?.content||document.querySelector('time[itemprop="datePublished"]')?.getAttribute("datetime")||"",
           modified:document.querySelector('meta[property="article:modified_time"],meta[itemprop="dateModified"]')?.content||document.querySelector('time[itemprop="dateModified"]')?.getAttribute("datetime")||"",
           links:[...document.querySelectorAll('a[href]')].map(a=>({url:a.href,label:a.innerText.trim(),media:false,download:a.hasAttribute("download")})),
           embedded:[...document.querySelectorAll('video[src],audio[src],video source[src],audio source[src],track[src]')].map(e=>{
               const player=e.closest('video,audio');const index=[...document.querySelectorAll('video,audio')].indexOf(player);
               const group=player?(player.tagName==='AUDIO'?'Audio ':'Video ')+(index+1):'';
               const raw=(e.getAttribute('type')||e.src.split('?')[0].split('.').pop()).toLowerCase();
               const format=raw.includes('mpegurl')||raw==='m3u8'?'HLS':raw.includes('dash+xml')||raw==='mpd'?'DASH':raw.replace(/^(video|audio)\//,'').toUpperCase();
               return {url:e.src,label:e.tagName==='TRACK'?(e.label||e.srclang||'Captions'):(group||'Media')+' - '+format,
                   media:true,language:e.srclang||"",group:group,duration:player&&Number.isFinite(player.duration)&&player.duration>0?player.duration:null};
           })
        })""")
        # Include content images and ordinary browser-embedded documents.
        data["embedded"]+=self.page.evaluate("""() => [...document.querySelectorAll('main img[src],article img[src], [role=main] img[src],object[data],embed[src]')].map(e=>({url:e.currentSrc||e.src||e.data,label:e.alt||e.title||e.getAttribute('aria-label')||e.tagName,media:true}))""")
        for frame in self.page.frames:
            if frame==self.page.main_frame:continue
            try:
                extra=frame.evaluate("""() => [...document.querySelectorAll('a[href],video[src],audio[src],source[src],track[src],img[src]')].map(e=>({url:e.href||e.src,label:e.innerText||e.alt||e.label||e.tagName,media:e.tagName!=='A',download:e.hasAttribute("download"),language:e.srclang||""}))""")
                for item in extra:data["embedded" if item["media"] else "links"].append(item)
            except Exception:pass
        # Only rendered semantic controls, not arbitrary buttons.
        data["tabs"]=[]
        for tab in self.page.get_by_role("tab").all():
            if tab.is_visible() and tab.is_enabled():
                label=tab.inner_text().strip()
                if label and tab.get_attribute("aria-selected")!="true" and self.page.get_by_role("tab",name=label,exact=True).count()==1:data["tabs"].append(label)
        return data
    def discover(self,start,scope,max_pages=100,resume=False):
        rule=scope_matcher(scope)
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
            url,parent,context,label,embedded,*extra=queue[0]
            action=extra[0] if extra else ""
            observed=bool(extra[1]) if len(extra)>1 else False
            language=extra[2] if len(extra)>2 else ""
            group=extra[3] if len(extra)>3 else ""
            duration=extra[4] if len(extra)>4 else None
            resource_only=bool(extra[5]) if len(extra)>5 else False
            observation=extra[6] if len(extra)>6 else None
            # Retain per-parent file occurrences, but visit each page once.
            key=(url,parent if parent else "",action)
            if json.dumps(key) in seen:queue.popleft();continue
            count+=1
            try:
                if observation:
                    kind,ext,name,mime=observation;final=url
                else:
                    code,headers,final=self.headers(url,self.page.url)
                    if code>=400:raise RuntimeError("HTTP "+str(code))
                    kind,ext,name,mime=classify(headers,final)
                if kind=="html" and resource_only:
                    self.store.put(Resource(identity(url,parent),url,"unknown",label or name,parent,context,status="unsupported",message="Related link returned an HTML page outside discovery scope; widen scope or sign in if needed.",selected=False))
                elif kind=="html":
                    page_key=json.dumps((url if urlsplit(url).fragment else final,"page",action))
                    if page_key in seen:
                        seen.add(json.dumps(key));queue.popleft();checkpoint();continue
                    if not self.navigate_state(url,action,True):
                        self.report("Sign in in the browser, then resume discovery.")
                        checkpoint();return self.store.rows()
                    final=self.page.url
                    page_key=json.dumps((final,"page",action))
                    if page_key not in seen:
                        data=self.page_data()
                        uid=identity(final,state=action)
                        title=data["h1"] or name
                        if action:title+=" — "+action
                        row=Resource(uid,final,"html",title,parent,context,"html",mime,name,metadata={"PageTitle":data["title"],"H1":data["h1"],"H2":data["h2"],"H3":data["h3"],"PublishedDate":data["published"],"ModifiedDate":data["modified"]},action=action)
                        self.store.put(row)
                        seen.add(page_key)
                        if not action:
                            for tab in data["tabs"]:
                                entry=(final,uid,row.title,tab,False,tab,False)
                                queue.append(entry)
                        candidates=data["links"]+data["embedded"]+list(self.observed.values())
                        added=set()
                        for item in candidates:
                            dest=item["url"];p=urlsplit(dest)
                            # Retain conventional SPA hash routes, drop ordinary anchor fragments.
                            if p.fragment and not p.fragment.startswith(("/","!")):dest=urldefrag(dest)[0];p=urlsplit(dest)
                            if p.scheme not in ("http","https") or dest==final:continue
                            in_scope=p.netloc==origin and rule(p.path)
                            # Explicit file links can reside outside the page's recursive scope.
                            file_hint=bool(item.get("download") or re.search(r"\.(?:pdf|docx?|xlsx?|pptx?|csv|txt|zip|7z|rar|gz|tar|png|jpe?g|gif|svg|webp|mp4|webm|mp3|m4a|wav|vtt|srt|mpd|m3u8)$",p.path,re.I))
                            if not item["media"] and not in_scope and not file_hint:continue
                            if json.dumps((dest,"page","")) in seen or dest in added:continue
                            added.add(dest)
                            entry=(dest,uid,row.title,item["label"],item["media"],"",bool(item.get("observed")),item.get("language",""),item.get("group",""),item.get("duration"),bool(not in_scope),item.get("classification"))
                            if json.dumps((dest,uid,"")) not in seen and list(entry) not in queue and entry not in queue:queue.append(entry)
                else:
                    uid=identity(final,parent)
                    existing=self.store.by_id(uid)
                    if existing:
                        if url!=existing.url and url not in (existing.aliases or []):
                            existing.aliases=[*(existing.aliases or []),url];self.store.put(existing)
                        seen.add(json.dumps(key));queue.popleft();checkpoint();continue
                    stream=ext if ext in ("m3u8","mpd") else ""
                    unsupported=bool(stream and not media.tools_available())
                    self.store.put(Resource(uid,url,kind,label or name,parent,context,"mp4" if stream else ext,mime,name,"unsupported" if unsupported else "discovered","FFmpeg runtime missing" if unsupported else ("Assembled MP4" if stream else ""),not unsupported,observed=observed,stream=stream,language=language,media_group=group,expected_duration=duration))
            except Exception as e:
                uid=identity(url,parent)
                self.store.put(Resource(uid,url,"unknown",label or "Unavailable resource",parent,context,status="unreachable",message=(str(e) if isinstance(e,RuntimeError) and str(e).startswith("HTTP ") else type(e).__name__)+": discovery failed",selected=False))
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
        for r in rows:
            if r.status not in ("complete","staged"):r.metadata={**(r.metadata or {}),"AcquisitionDate":date.today().isoformat()}
        plan_paths(rows,dest,filename,folders,self.store.get("type_rules",{}))
        for r in rows:self.store.put(r)
        self.store.save("destination",str(Path(dest).resolve()))
        self.store.save("templates",{"filename":filename,"folders":folders})
        return rows
    def set_type_rule(self,kind,filename,folders):
        if kind not in ("html","document","image","media","caption","archive","file"):raise ValueError("Choose a resource type.")
        rules=self.store.get("type_rules",{})
        if filename.strip():rules[kind]={"filename":filename.strip(),"folders":folders.strip()}
        else:rules.pop(kind,None)
        self.store.save("type_rules",rules)
        return {"type_rules":rules}
    def define_field(self,name,selector,mode,attribute,fallback):
        name=name.strip();selector=selector.strip();attribute=attribute.strip()
        reserved={"Title","Parent","ParentTitle","ContentTitle","Section","Type","Extension","LinkText","PageTitle","H1","H2","H3","Sequence","ResourceName","AcquisitionDate","Language","MediaGroup","PublishedDate","ModifiedDate"}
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
        if not self.navigate_state(r.url,r.action):raise ValueError("Representative page is not available.")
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
                if not self.navigate_state(r.url,r.action):raise RuntimeError("Page unavailable")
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
        payload={"version":1,"scope":scope,"filename":filename,"folders":folders,"fields":self.store.get("fields",[]),"type_rules":self.store.get("type_rules",{}),"media_quality":self.store.get("media_quality","best")}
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
        rules=payload.get("type_rules",{})
        if not isinstance(rules,dict) or any(k not in ("html","document","image","media","caption","archive","file") or not isinstance(v,dict) or not isinstance(v.get("filename"),str) or not isinstance(v.get("folders"),str) for k,v in rules.items()):
            self.store.save("fields",old);raise ValueError("Invalid resource type rules.")
        self.store.save("type_rules",rules)
        quality=payload.get("media_quality","best")
        if quality not in ("best","720p","480p"):quality="best"
        self.store.save("media_quality",quality)
        return {"preset":payload,"fields":self.store.get("fields",[]),"type_rules":rules,"media_quality":quality}
    def export_receipt(self,path):
        receipt=self.store.get("receipt",[])
        if not receipt:raise ValueError("Acquire at least one resource first.")
        with Path(path).open("x",encoding="utf-8") as f:json.dump(receipt,f,indent=2,ensure_ascii=False)
        return {"exported":str(path)}
    def capture(self,r,part):
        if not self.navigate_state(r.url,r.action):raise RuntimeError("Sign in again or page unavailable")
        content=self.page.evaluate("async () => (await window.idaCapture({removeFrames:false,blockScripts:true,blockVideos:true,blockAudios:true,removeHiddenElements:false})).content")
        if not content or "<html" not in content.lower():raise RuntimeError("Empty or invalid capture")
        part.write_text(content,encoding="utf-8")
    def transfer(self,r,part):
        parent=next((p for p in self.store.rows() if p.id==r.parent),None)
        referer=parent.url if parent else self.page.url
        # Native browser download for attachment/browser-dependent resources is available as fallback.
        try:
            with self.client(r.url,referer) as c:
                with c.stream("GET",r.url) as res:
                    res.raise_for_status()
                    kind,ext,_,_=classify(res.headers,str(res.url))
                    if kind=="html" or (r.ext!="bin" and ext!=r.ext):
                        raise ValueError("Unexpected response type. Open the browser, sign in if needed, then retry.")
                    total=int(res.headers.get("content-length") or 0) if not res.headers.get("content-encoding") else 0
                    received=0;last=time.monotonic()
                    with part.open("wb") as f:
                        for chunk in res.iter_bytes(65536):
                            if self.stop.is_set():raise InterruptedError("Cancelled")
                            f.write(chunk);received+=len(chunk)
                            if time.monotonic()-last>=.75:
                                self.report(f"Downloading {r.title}: {received/1048576:.1f} MiB"+(f" / {total/1048576:.1f} MiB" if total else ""))
                                last=time.monotonic()
                    if res.headers.get("content-length") and not res.headers.get("content-encoding"):
                        if part.stat().st_size!=int(res.headers["content-length"]):raise RuntimeError("Incomplete transfer")
        except (httpx.HTTPStatusError,httpx.TransportError):
            part.unlink(missing_ok=True)
            with self.page.expect_download(timeout=15000) as ev:
                try:self.page.goto(r.url,timeout=15000)
                except Exception:pass
            ev.value.save_as(str(part))
        if not part.is_file() or not part.stat().st_size:raise RuntimeError("Empty file")
        if r.kind=="caption":
            text=part.read_text(encoding="utf-8-sig")
            if (r.ext=="vtt" and not text.lstrip().startswith("WEBVTT")) or "-->" not in text:raise RuntimeError("Invalid or empty caption track")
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
                self.report("Acquiring "+r.title)
                target.parent.mkdir(parents=True,exist_ok=True)
                if r.status=="staged" and target.is_file() and digest(target)==r.digest:
                    r.status="complete";r.acquired_at=r.acquired_at or datetime.now(timezone.utc).isoformat();part.unlink(missing_ok=True);self.store.put(r);continue
                if target.exists():raise FileExistsError("Output already exists; choose a different path")
                if not(r.status=="staged" and part.is_file() and digest(part)==r.digest):
                    part.unlink(missing_ok=True)
                    if r.kind=="html":self.capture(r,part)
                    elif r.stream:
                        parent=next((p for p in rows if p.id==r.parent),None)
                        referer=parent.url if parent else self.page.url
                        r.media_info=media.assemble(r.url,part,self.ctx.cookies([r.url]),referer,self.useragent,self.stop,self.store.get("media_quality","best"),lambda elapsed:self.report(f"Assembling {r.title}: {elapsed:.0f}s"))
                    else:
                        self.transfer(r,part)
                        if r.kind=="media":
                            self.report("Validating playback: "+r.title)
                            r.media_info=media.validate(part,self.stop,"audio" if r.mime.startswith("audio/") else "video",r.expected_duration)
                    if self.stop.is_set():raise InterruptedError("Cancelled")
                    r.digest=digest(part);r.status="staged";self.store.put(r)
                # Atomic non-overwrite promotion on NTFS or normal POSIX hard-link filesystem.
                if os.name=="nt":os.rename(part,target)
                else:os.link(part,target);part.unlink()
                r.status="complete";r.acquired_at=datetime.now(timezone.utc).isoformat();r.message="";self.store.put(r)
            except Exception as e:
                if r.status!="staged":
                    part.unlink(missing_ok=True)
                    r.status="cancelled" if isinstance(e,InterruptedError) else "failed"
                r.message=str(e) if isinstance(e,(FileExistsError,InterruptedError,ValueError)) else "Acquisition failed ("+type(e).__name__+"); check session and retry"
                self.store.put(r)
            self.report(r.title+": "+r.status)
        receipt=[{"source":public_url(r.url),"aliases":[public_url(x) for x in (r.aliases or [])],"action":r.action,"id":r.id,"parent":r.parent,"type":r.kind,"representation":"assembled" if r.stream else "original" if r.kind!="html" else "rendered","media":r.media_info,"language":r.language,"media_group":r.media_group,"acquired_at":r.acquired_at,"path":r.path,"status":r.status,"sha256":r.digest if r.status=="complete" else ""} for r in self.store.rows() if r.selected]
        self.report("Acquisition stopped" if self.stop.is_set() else "Acquisition finished · "+str(sum(x["status"]=="complete" for x in receipt))+" complete, "+str(sum(x["status"]!="complete" for x in receipt))+" remaining")
        self.store.save("receipt",receipt)
        receipt_path=self.state/"receipt.json";tmp=receipt_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding="utf-8");os.replace(tmp,receipt_path)
        return self.store.rows()

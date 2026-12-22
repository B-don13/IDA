import html, json, os, struct, threading, time, urllib.request, zipfile, io, tempfile, subprocess, tkinter as tk
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
import imageio_ffmpeg
from phase1.app import App
from phase1.controller import BRIDGE_ID
from phase1.session import NAME as SESSION_NAME
from phase1.picker import PICK_SCRIPT
from research.ida_document_fixtures import PDF_BYTES, DOCX_BYTES
from research.ida_dynamic_fixture import PAGES as DYNAMIC_PAGES
# Fictional lesson pages: nested paths, aliases, repeated tab titles, actual h3,
# runtime-inserted links and a srcdoc frame. No WGU data or real login.
N=8
fail_six=False
transient_fault=False
block_course_test=False
route_download_requests=0
foreign_course_requests=0
extensionless_requests=0
signed_generation="old"
signed_requests=0
dynamic_forbidden_requests=0
continuation_requests={}
edge_fresh=False
def section_path(i): return f"/learning/course/fictional/block-v1:Fictional+Course+v01+type@sequential+block@section-{i}"
def path(i): return section_path((i-1)//2+1)+f"/block-v1:Fictional+Course+v01+type@vertical+block@unit-{i}"
EXPECTED={path(i):i for i in range(1,N+1)}
PDF_PATH=path(1)+"/handout.pdf"
TOTAL=N+1
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,status,body,typ="text/html",headers=()):
        body=body.encode("utf-8") if isinstance(body,str) else body
        self.send_response(status)
        self.send_header("Content-Type",typ)
        self.send_header("Content-Length",str(len(body)))
        for k,v in headers: self.send_header(k,v)
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        global transient_fault,block_course_test
        p=urlsplit(self.path).path
        if p in DYNAMIC_PAGES:
            if "fixture_session=authorized" not in self.headers.get("Cookie",""):
                return self.send(302,"",headers=(("Location","/signin"),))
            return self.send(200,DYNAMIC_PAGES[p])
        if p in ("/dynamic/forbidden","/outside/forbidden"):
            global dynamic_forbidden_requests
            dynamic_forbidden_requests+=1
            return self.send(403,"Unrelated dynamic control or outside scope")
        # Separate course landing/lesson route families plus a link to many
        # unrelated pages. This stands in for an ordinary enrolled course.
        if p=="/courses/enrolled/417695":
            if "fixture_session=authorized" not in self.headers.get("Cookie",""):
                return self.send(302,"",headers=(("Location","/signin"),))
            links='<a href="/courses/417696/lectures/1">Another course</a><a href="/courses/foreign-course/lectures/55">Recommendation</a>'
            outline=''.join(f'<a href="/courses/example-curriculum/lectures/{i}">Lesson {i}</a>' for i in range(1,7))
            return self.send(200,'<html><title>Example Curriculum</title><h1>Example Curriculum</h1>'+links+'<div class="slim-section"><div class="lectures">'+outline+'</div></div></html>')
        if p.startswith("/courses/example-curriculum/lectures/"):
            return self.send(302,"",headers=(("Location","/courses/417695/lectures/"+p.rsplit("/",1)[1]),))
        if p.startswith(("/courses/417696/","/courses/foreign-course/")):
            global foreign_course_requests
            foreign_course_requests+=1
            return self.send(200,"<title>Other course</title><h1>Other course</h1>")
        if p.startswith("/courses/417695/lectures/"):
            if "fixture_session=authorized" not in self.headers.get("Cookie",""):
                return self.send(302,"",headers=(("Location","/signin"),))
            i=int(p.rsplit("/",1)[1])
            outline='<div class="course-sidebar"><h2>Example Curriculum</h2>'
            for section in (1,2):
                outline+=f'<div class="course-section"><div class="section-title">Section {section}</div><ul class="section-list">'
                for lesson in range(1 if section==1 else 4,4 if section==1 else 7):
                    outline+=f'<li><a href="/courses/example-curriculum/lectures/{lesson}" data-ss-course-id="417695" data-ss-lecture-id="{lesson}"><span class="lecture-name">Lesson {lesson} (1:00)</span></a></li>'
                outline+='</ul></div>'
            outline+='</div>'
            return self.send(200,f'<html><title>Lesson {i}</title><h1>Lesson {i}</h1>'+outline+f'<h2 class="section-title">Lesson {i}</h2><p>Lesson content</p><a href="/courses/enrolled/417695">Curriculum</a><a href="/courses/417696/lectures/1">Another course</a></html>')
        if p.startswith("/continue/"):
            continuation_requests[p]=continuation_requests.get(p,0)+1
            links={"/continue/start":"/continue/one","/continue/one":"/continue/two","/continue/two":"/continue/three","/continue/three":"/continue/start","/continue/extra":"/continue/three","/continue/0-collision":"/continue/start"}
            if p not in links:return self.send(404,"Unknown")
            name={"/continue/start":"Lesson 1","/continue/one":"Lesson 2","/continue/two":"Lesson 10","/continue/three":"Lesson 11","/continue/extra":"Lesson 20","/continue/0-collision":"Lesson 2"}[p]
            return self.send(200,f'<title>{name}</title><h1>{name}</h1><a href="{links[p]}">Next lesson</a>')
        if p in ("/public/edge-source","/public/edge-variant-source"):
            if "fixture_session=authorized" not in self.headers.get("Cookie",""):
                return self.send(302,"",headers=(("Location","/signin"),))
            from urllib.parse import urlencode
            expiry=int(time.time())+3600 if edge_fresh else 10
            signature=("b" if edge_fresh else "a")*64
            variant=p.endswith("variant-source")
            token=f"exp={expiry}~acl=/public/hls/*~data=hdntl~hmac={signature}" if variant else f"st=1~exp={expiry}~hmac={signature}"
            address=origin+"/public/hls/edge.m3u8?"+urlencode({"app":"fixture","hdntl" if variant else "hdnts":token})
            iframe='<iframe src="/public/edge-variant-player"></iframe>' if variant and edge_fresh else ''
            return self.send(200,'<title>Signed stream</title><h1>Signed stream</h1><a href="'+html.escape(address)+'" download>Stream</a>'+iframe)
        if p=="/public/edge-variant-player":
            if "fixture_session=authorized" not in self.headers.get("Cookie",""):return self.send(403,"Unauthorized")
            from urllib.parse import urlencode
            # Synchronize with the source fixture's current issued locator via
            # the URL from its DOM. This is ordinary embedded-player behavior.
            return self.send(200,'<title>Embedded Player</title><script>fetch(parent.document.querySelector("a[download]").href)</script>')
        if p=="/public/hls/edge.m3u8":
            from phase1.locator_refresh import locator_expired
            from urllib.parse import parse_qs
            if locator_expired(origin+self.path):return self.send(403,"Expired")
            if "hdntl" in parse_qs(urlsplit(self.path).query):
                if "fixture_session=authorized" not in self.headers.get("Cookie","") or self.headers.get("Referer")!=origin+"/public/edge-variant-player":
                    return self.send(403,"Missing authorized embedded player context")
            return self.send(200,(ROOT/"media-fixture"/"hls"/"index.m3u8").read_bytes(),"application/vnd.apple.mpegurl")
        if p=="/public/signed-source":
            from html import escape
            url=origin+"/public/signed.pdf?part=one&X-Amz-Credential=fixture&X-Amz-Signature="+signed_generation+"&X-Amz-Expires=30"
            return self.send(200,'<title>Signed original</title><h1>Signed original</h1><a download href="'+escape(url)+'">Signed PDF</a>')
        if p=="/public/signed.pdf":
            from urllib.parse import parse_qs
            global signed_requests
            signed_requests+=1
            signature=parse_qs(urlsplit(self.path).query).get("X-Amz-Signature",[])
            if signature!=[signed_generation]:return self.send(403,"Expired")
            return self.send(200,PDF_BYTES,"application/pdf")
        if p=="/public/extensionless-start":
            return self.send(200,'<html><title>Certificate page</title><h1>Certificate page</h1><a href="/public/certificate/export/one" download>Download file</a></html>')
        if p=="/public/certificate/export/one":
            global extensionless_requests
            extensionless_requests+=1
            return self.send(200,PDF_BYTES,"application/pdf")
        if p=="/public/marked-download":
            return self.send(200,'''<html><title>Example Lesson</title>
                <h1>Example Lesson</h1>
                <a href="/public/video_download_link/opaque">Download this video</a></html>''')
        if p=="/public/video_download_link/opaque":
            global route_download_requests
            route_download_requests+=1
            return self.send(302,"",headers=(("Location","/public/video-from-link.mp4"),))
        if p=="/public/video-from-link.mp4":
            return self.send(200,(ROOT/"media-fixture"/"lesson.mp4").read_bytes(),"video/mp4",
                headers=(("Content-Disposition",'attachment; filename="video-from-link.mp4"'),))
        if p=="/public/index":
            return self.send(200,'''<html><title>Public Resource Index</title>
              <h1>Public Resource Index</h1>
              <a href="/public/part2">Public second page</a>
              <a href="/public/facts.pdf">Public facts PDF</a><a href="/public/large.bin" download>Large original</a>
              <audio><source src="/public/hls/index.m3u8"></audio>
              <video src="/public/lesson.mp4"></video>
              <track src="/public/captions.vtt" kind="captions" srclang="en">
              <a href="/public/caption-hls/textstream_eng=1000.m3u8">English subtitle playlist</a>
              <main aria-busy="true">Fetching embedded document</main>
              <script>
              setTimeout(()=>Promise.all([
                fetch('/public/opaque-document').then(r=>r.arrayBuffer()),
                fetch('/public/fileattachment').then(r=>r.arrayBuffer())
              ]).then(()=>document.querySelector('main').setAttribute('aria-busy','false')),350);
              </script></html>''')
        if p=="/public/part2":
            return self.send(200,'''<html><title>Part Two</title><h1>Another public document</h1>
                <nav aria-label="Breadcrumb"><ol><li>Home</li><li>Guides</li><li>Part Two</li></ol></nav>
                <p>Independent generic site content.</p></html>''')
        if p=="/public/facts.pdf":return self.send(200,PDF_BYTES,"application/pdf")
        if p=="/public/large.bin":
            size=70*1024*1024
            self.send_response(200);self.send_header("Content-Type","application/octet-stream")
            self.send_header("Content-Length",str(size));self.end_headers()
            block=b"IDA-native-streaming"*32768
            left=size
            try:
                while left:
                    data=block[:min(left,len(block))]
                    self.wfile.write(data);left-=len(data)
            except (BrokenPipeError,ConnectionResetError):pass
            return
        if p=="/public/opaque-document":return self.send(200,PDF_BYTES,"application/pdf")
        if p=="/public/fileattachment":
            return self.send(200,DOCX_BYTES,"application/octet-stream",
                headers=(("Content-Disposition","attachment; filename*=UTF-8''Unit%20Instructions.docx"),))
        if p=="/public/captions.vtt":return self.send(200,"WEBVTT\n\n00:00:00.000 --> 00:00:01.800\nSynthetic caption.\n","text/vtt")
        if p=="/public/caption-hls/textstream_eng=1000.m3u8":
            return self.send(200,"#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:2\n#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:2.0,\none.vtt\n#EXTINF:2.0,\ntwo.vtt\n#EXT-X-ENDLIST\n","application/x-mpegurl")
        if p=="/public/caption-hls/one.vtt":
            return self.send(200,"WEBVTT\nX-TIMESTAMP-MAP=LOCAL:00:00:00.000,MPEGTS:0\n\n00:00:00.200 --> 00:00:00.900\nAlpha\n\n00:00:01.500 --> 00:00:02.500\nSpanning\n\n","text/vtt")
        if p=="/public/caption-hls/two.vtt":
            return self.send(200,"WEBVTT\nX-TIMESTAMP-MAP=LOCAL:00:00:01.000,MPEGTS:180000\n\n00:00:00.500 --> 00:00:01.500\nSpanning\n\n00:00:01.600 --> 00:00:02.000\nBeta\n\n","text/vtt")
        if p=="/public/lesson.mp4":return self.send(200,(ROOT/"media-fixture"/"lesson.mp4").read_bytes(),"video/mp4")
        if p.startswith("/public/hls/"):
            file=(ROOT/"media-fixture"/"hls"/Path(p).name)
            if not file.exists():return self.send(404,"Missing")
            return self.send(200,file.read_bytes(),"application/vnd.apple.mpegurl" if file.suffix==".m3u8" else "video/mp2t")
        if p=="/signin":
            return self.send(200,'<h1>Sign in</h1><form method="post"><button>Sign in</button></form>')
        if p=="/unrelated":
            return self.send(200,"<h1>Outside book</h1>")
        if p=="/inline-hidden.svg":
            return self.send(200,'<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14"><rect width="14" height="14" fill="green"/></svg>',"image/svg+xml")
        if p=="/image.svg":
            return self.send(200,'<svg xmlns="http://www.w3.org/2000/svg" width="30" height="20"><rect width="30" height="20" fill="blue"/></svg>',"image/svg+xml")
        if "fixture_session=authorized" not in self.headers.get("Cookie",""):
            return self.send(302,"",headers=[("Location","/signin")])
        observed_alias=None
        if p.endswith(("/first","/last")):
            for sec in range(1,5):
                if p.rsplit("/",1)[0]==section_path(sec):
                    target=path(2*sec-1 if p.endswith("/first") else 2*sec)
                    # Model both SPA alias styles: late URL redirect and in-place
                    # route with the actual lesson canonical address.
                    if sec==3 and p.endswith("/first"):
                        observed_alias=p;p=target;break
                    return self.send(200,f'<title>Course navigation</title><h1>Loading section</h1><script>setTimeout(()=>location.replace({json.dumps(target+"#unit-content")}),1600)</script>')
        if p==PDF_PATH:return self.send(200,PDF_BYTES,"application/pdf")
        if p not in EXPECTED: return self.send(404,"<h1>Missing</h1>")
        i=EXPECTED[p]; sec=(i-1)//2+1
        if i==8 and block_course_test:return self.send(302,'',headers=[('Location','/signin')])
        prev_url=(section_path(sec-1)+"/last" if i%2 else path(i-1)) if i>1 else ""
        next_url=(section_path(sec+1)+"/first" if not i%2 else path(i+1)) if i<N else ""
        prev=f'<a class="previous-button" href="{prev_url}">Previous</a>' if prev_url else '<button class="previous-button" disabled>Previous</button>'
        nxt=f'<a class="next-button" href="{next_url}">Next</a>' if next_url else '<button class="next-button" disabled>Next</button>'
        # A realistic shell: title, metadata, navigation and frame are loaded
        # at distinct times, all slower than the old 500/900ms fixed waits.
        frame=html.escape(f'<html><body><h2>Offline lesson {i}</h2><img src="{origin}/image.svg"><p>Frame content {i}</p></body></html>',quote=True)
        heading=f'Unit {i} - Actual heading'+(" changed" if i==6 and fail_six else "")
        canonical=p
        if i==5 and transient_fault:
            transient_fault=False;canonical=path(6)
        group=('Course Introduction' if i==7 else 'Course Practice Test' if i==8 else f'Section {sec}: Synthetic Section {sec}')
        title=f'Intro | {group} | Fictional Course | WGU-CGP-OEX'
        unit=f'<div class="unit"><h3>{heading}</h3><span class="section">Section {sec}</span><time class="fixture-date" datetime="2026-01-{i:02d}">January {i}</time></div>'
        sibling=path(i+1 if i%2 else i-1)
        direct_file=f'<a href="{PDF_PATH}" download>Lesson 1 handout</a>' if i==1 else ""
        navigation=f'<ol id="outline-sidebar-outline"><li class="bg-info-100"><a href="{p}#unit-content">Current</a></li><li><a href="{sibling}">Sibling</a></li></ol><div class="unit-navigation">{prev}{nxt}</div>{direct_file}<a href="/unrelated">Unrelated</a>'
        return self.send(200,f'''<!doctype html><html><head><title>Course |</title>
        <link rel="canonical" href="{origin}{canonical}#unit-content"><style>body{{color:rgb(12,34,56)}}</style></head>
        <body><div id="unit"></div><div id="nav"></div><div id="frame"></div>
        <img src="/image.svg"><script>
        setTimeout(()=>fetch("/inline-hidden.svg").then(r=>r.text()),1000);
        setTimeout(()=>{{document.title={json.dumps(title)};document.querySelector("#unit").innerHTML={json.dumps(unit)};}},1300);
        setTimeout(()=>{{document.querySelector("#nav").innerHTML={json.dumps(f'<ol id="outline-sidebar-outline"><li class="bg-info-100"><a href="{p}#unit-content">Current</a></li></ol>')};}},2100);
        setTimeout(()=>{{document.querySelector("#nav").innerHTML={json.dumps(navigation)};}},3500);
        setTimeout(()=>{{document.querySelector("#frame").innerHTML={json.dumps('<iframe id="unit-iframe" srcdoc="'+frame+'"></iframe>')};}},2800);
        </script></body></html>''')
    def do_POST(self):
        self.send(302,"",headers=[("Set-Cookie","fixture_session=authorized; Path=/; HttpOnly"),("Location",path(3))])
server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
origin=f"http://127.0.0.1:{server.server_port}"
threading.Thread(target=server.serve_forever,daemon=True).start()

ROOT=Path(os.environ["RUNNER_TEMP"])/"phase1-ui-evidence";ROOT.mkdir(exist_ok=True)
ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
media_site=ROOT/"media-fixture";media_site.mkdir(exist_ok=True)
(media_site/"hls").mkdir(exist_ok=True)
def make_media(*args):
    r=subprocess.run([ffmpeg,"-hide_banner","-nostdin","-y",*map(str,args)],capture_output=True,text=True)
    assert r.returncode==0,r.stderr[-2000:]
make_media("-f","lavfi","-i","color=c=blue:s=160x90:r=10","-f","lavfi","-i","sine=frequency=440:sample_rate=44100","-t","2","-c:v","mpeg4","-q:v","5","-c:a","aac","-shortest",media_site/"lesson.mp4")
make_media("-f","lavfi","-i","sine=frequency=880:sample_rate=44100","-t","3","-c:a","aac","-f","hls","-hls_time","1","-hls_list_size","0","-hls_playlist_type","vod","-hls_segment_filename",media_site/"hls"/"segment-%03d.ts",media_site/"hls"/"index.m3u8")
make_media("-i",media_site/"lesson.mp4","-c:v","libx264","-c:a","copy","-f","hls","-hls_time","1","-hls_list_size","0","-hls_playlist_type","vod","-hls_segment_filename",media_site/"hls"/"video-segment-%03d.ts",media_site/"hls"/"video-index.m3u8")
report={}
def record(k,v):
    report[k]=v;print("UI_CASE",k,json.dumps(v),flush=True)
    (ROOT/"report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
url="https://clients2.google.com/service/update2/crx?response=redirect&prodversion=150.0.0.0&acceptformat=crx3&x=id%3Dmpiodijhokgodhhofbcjdecpffjipkle%26uc"
with urllib.request.urlopen(url,timeout=60) as r: crx=r.read()
assert crx[:4]==b"Cr24" and struct.unpack_from("<I",crx,4)[0]==3
sf=ROOT/"singlefile";sf.mkdir(exist_ok=True)
with zipfile.ZipFile(io.BytesIO(crx[12+struct.unpack_from("<I",crx,8)[0]:])) as z:
    for name in z.namelist():
        if not name.startswith("_metadata/"):z.extract(name,sf)
record("singlefile_version",json.loads((sf/"manifest.json").read_text(encoding="utf8"))["version"])
connector=Path("phase1/bridge").resolve()
profile=Path(tempfile.mkdtemp())/"chrome"
proc=None;root=None
try:
    with sync_playwright() as pw:
        proc=subprocess.Popen([pw.chromium.executable_path,"--headless=new",f"--user-data-dir={profile}","--remote-debugging-port=0","--no-first-run",f"--disable-extensions-except={sf},{connector}",f"--load-extension={sf},{connector}","about:blank"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(100):
            if (profile/"DevToolsActivePort").exists():break
            if proc.poll() is not None:raise RuntimeError("Chrome exited")
            time.sleep(.2)
        port,devpath=(profile/"DevToolsActivePort").read_text().splitlines()[:2]
        ep=f"ws://127.0.0.1:{port}{devpath}"
        b=pw.chromium.connect_over_cdp(ep);ctx=b.contexts[0]
        sf_id=None
        for _ in range(150):
            for w in ctx.service_workers:
                try:
                    if w.evaluate("chrome.runtime.getManifest().name")=="SingleFile":sf_id=w.url.split("/")[2]
                except Exception:pass
            if sf_id:break
            ctx.pages[0].wait_for_timeout(200)
        assert sf_id,"SingleFile service worker missing"
        page=ctx.new_page();page.goto(origin+path(3));page.get_by_role("button",name="Sign in").click();page.wait_for_url(origin+path(3))
        page.locator(".unit h3").wait_for(timeout=10000)
        page.frame_locator("#unit-iframe").locator("h2").wait_for(timeout=10000)
        assert page.locator(".unit h3").inner_text()=="Unit 3 - Actual heading"
        # Invoke the actual desktop controls; only browser connection and unpacked
        # test extension ID differ from production. No test doubles.
        sentinel=ctx.pages[0];sentinel.goto("about:blank#preserve-original-tab")
        probe=ctx.new_page()
        probe.goto(f"chrome-extension://{BRIDGE_ID}/bridge.html",wait_until="domcontentloaded",timeout=15000)
        record("bridge_loaded",probe.evaluate("typeof window.idaCapture"))
        assert report["bridge_loaded"]=="function"
        tabid=probe.evaluate("url=>window.idaTabId(url)",page.url)
        probe.evaluate("([n,id])=>{window.idaCapture(n,id);}",[tabid,sf_id])
        for _ in range(300):
            for p in ctx.pages:
                if "externalCaptureRequestId" in p.url:
                    approval=p.locator("#externalCaptureApproveButton")
                    if approval.is_visible():approval.click(timeout=5000)
            if probe.evaluate("window.idaReceipt!==null"):break
            probe.wait_for_timeout(200)
        receipt=probe.evaluate("window.idaReceipt")
        record("preflight_capture",{"ok":bool(receipt and receipt.get("ok")),"error":receipt.get("error") if receipt else "timeout"})
        assert receipt and receipt["ok"]
        probe.close()
        b.close()
        assert proc.poll() is None
        root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(origin+path(3));app.destination.set(str(ROOT/"outputs"))
        root.update()
        # Explain and preview built-in naming fields before any discovery.
        from tkinter import ttk
        app.show_template_help();root.update()
        preview_window=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)
        def assert_preview_visible(window):
            output=next(w for w in descendants(window) if w.winfo_name()=="output_preview")
            close=next(w for w in descendants(window) if w.winfo_name()=="close_preview")
            table=next(w for w in descendants(window) if isinstance(w,ttk.Treeview))
            # Widget creation alone did not catch the previous clipped live
            # preview. Verify actual geometry at the supported minimum size.
            for widget in (output,close,table):
                assert widget.winfo_viewable() and widget.winfo_height()>12,widget
                assert window.winfo_rooty()<=widget.winfo_rooty(),widget
                assert widget.winfo_rooty()+widget.winfo_height()<=window.winfo_rooty()+window.winfo_height(),widget
            assert table.winfo_height()>=45,table.winfo_height()
            return output
        field_table=next(w for w in descendants(preview_window) if isinstance(w,ttk.Treeview))
        assert "Heading" in field_table.get_children() and "Course" in field_table.get_children()
        assert field_table.item("Heading","values")[2]=="Variables"
        assert_preview_visible(preview_window)
        preview_window.geometry("690x520");root.update()
        example_output=assert_preview_visible(preview_window)
        original_templates=(app.name_template.get(),app.folder_template.get())
        app.name_template.set("{Heading} - {Site}");app.folder_template.set("{Course}/{Section}");root.update()
        assert "Variables - example.com.html" in example_output.get(),example_output.get()
        assert "Example Course" in example_output.get(),example_output.get()
        app.name_template.set(original_templates[0]);app.folder_template.set(original_templates[1]);root.update()
        preview_window.destroy();root.update()
        record("pre_discovery_naming_examples",True)
        record("visible_naming_preview_minimum_size",True)
        def pump(maxwait):
            until=time.monotonic()+maxwait
            while app.active and time.monotonic()<until:
                root.update()
                time.sleep(.1)
            root.update()
            if app.active:raise TimeoutError(app.status.get())
        app.discover_btn.invoke();root.after(1400,app.request_stop);pump(120)
        record("stop_discovery",{"status":app.status.get(),"issues":app.discovery_issues})
        assert "Stopped" in app.status.get()
        assert len(app.pages)<N, "Stop did not stop traversal"
        assert not any("did not stop cooperatively" in s for s in app.discovery_issues)
        assert any(e["event"]=="worker_stop_received" for e in app.diagnostics)
        transient_fault=True
        block_course_test=True
        app.discover_btn.invoke();pump(180)
        assert app.scope.get()==""
        assert any(e["event"]=="native_retry" for e in app.diagnostics)
        assert any(e["event"]=="recovered_issue" for e in app.diagnostics)
        record("native_retry_recovered",True)
        assert len(app.pages)==TOTAL-1 and len(app.failure_seeds())>=1
        unchanged=[(p.url,str(path)) for p,path in zip(app.pages,app.paths)]
        record("discovery_before_recovery",{"pages":len(app.pages),"unresolved":app.failure_seeds()})
        block_course_test=False
        assert app.retry_discover_btn.instate(["!disabled"])
        app.retry_discover_btn.invoke();pump(120)
        expected={origin+p for p in EXPECTED}|{origin+PDF_PATH}
        assert {p.url for p in app.pages}==expected and len(app.pages)==TOTAL and not app.discovery_issues
        assert all((url,path) in [(p.url,str(rel)) for p,rel in zip(app.pages,app.paths)] for url,path in unchanged)
        assert any(e["event"]=="accepted_request" and e["requested_url"]==origin+path(8) for e in app.diagnostics)
        record("targeted_discovery_recovery",{"count":len(app.pages),"retained":len(unchanged),"issues":len(app.discovery_issues)})
        first_inventory=[(p.url,str(path)) for p,path in zip(app.pages,app.paths)]
        record("first_full_discovery",first_inventory)

        # Inventory UX: selection is empty by default, filters never recrawl,
        # group selection is exclusive and visible, sorting preserves row IDs.
        assert not app.selected
        assert len(app.visible_rows)==TOTAL
        initial_ids={p.url for p in app.pages}
        app.type_filter.set("Document");app.refresh()
        documents=list(app.visible_rows)
        assert len(documents)==1 and app.pages[documents[0]].kind=="file"
        app.select(True)
        assert app.selected==set(documents)
        app.selected_only.set(True);app.refresh()
        assert app.visible_rows==documents
        app.sort_by("heading");assert set(app.visible_rows)==set(documents)
        app.sort_by("heading");assert set(app.visible_rows)==set(documents)
        app.clear_filters();app.select(False)
        assert not app.selected and len(app.visible_rows)==TOTAL
        from phase1.inventory_view import inventory_group, resource_type
        target_group=inventory_group(app.pages[0])
        app.group.set(target_group)
        app.select_group()
        group_ids={i for i,p in enumerate(app.pages) if inventory_group(p)==target_group}
        assert app.selected==group_ids
        assert app.group_only.get() and set(app.visible_rows)==app.selected
        # Section selection is source-based even if the owner chooses an
        # entirely different destination folder structure after discovery.
        app.folder_template.set("All resources");root.update()
        assert all(str(rel.parent)=="All resources" for rel in app.paths)
        assert app.group.get()==target_group and set(app.visible_rows)==group_ids
        app.select_group();assert app.selected==group_ids
        app.folder_template.set("");root.update()
        app.clear_filters();app.select(False)
        app.search_text.set("Unit 3");root.update()
        assert app.visible_rows and all("unit 3" in (app.pages[i].heading+" "+app.pages[i].title+" "+str(app.paths[i])).lower() for i in app.visible_rows)
        app.clear_filters()
        assert [(p.url,str(path)) for p,path in zip(app.pages,app.paths)]==first_inventory
        assert {p.url for p in app.pages}==initial_ids
        app.sort_field="";app.sort_descending=False
        record("inventory_ui_controls",{"type_document_rows":len(documents),
            "exclusive_group_selection":True,"sort_preserved_indexes":True,
            "live_search_no_recrawl":True,"default_selection_empty":True})


        app.custom_selectors={"Topic":".unit h3"}
        app.name_template.set("{Topic} - {Heading}")
        app.folder_template.set("{Course}/{Section}")
        assert len(app.paths)==TOTAL and "Unknown metadata field: Topic" in app.status.get()
        assert app.acquire_btn.instate(["disabled"])
        selected=app.pages[0]
        assert selected.custom=={}  # Config update requires a new discovery, not stale metadata.
        record("template_requires_rediscovery",{"acquire_disabled":True,"status":app.status.get()})
        app.name_template.set("");app.folder_template.set("");app.custom_selectors={};root.update()
        assert [(p.url,str(path)) for p,path in zip(app.pages,app.paths)]==first_inventory
        app.scope.set(origin+section_path(2)+"/")
        root.update()
        assert app.acquire_btn.instate(["disabled"])
        app.discover_btn.invoke();pump(120)
        assert {EXPECTED[urlsplit(p.url).path] for p in app.pages}=={3,4}
        app.scope.set("");root.update()
        assert app.acquire_btn.instate(["disabled"])
        app.discover_btn.invoke();pump(180)
        record("discovery",{"status":app.status.get(),"pages":len(app.pages),"urls":[p.url for p in app.pages],"paths":[str(p) for p in app.paths],"issues":app.discovery_issues})
        expected={origin+p for p in EXPECTED}|{origin+PDF_PATH}
        b=pw.chromium.connect_over_cdp(ep);ctx=b.contexts[0]
        record("original_tabs",{"sentinel_preserved":any(p.url=="about:blank#preserve-original-tab" for p in ctx.pages),"lesson_preserved":any(p.url==origin+path(3) and p.locator(".unit h3").inner_text(timeout=3000)=="Unit 3 - Actual heading" for p in ctx.pages)})
        b.close()
        assert {p.url for p in app.pages}==expected and len(app.pages)==TOTAL and not app.discovery_issues
        assert [(p.url,str(path)) for p,path in zip(app.pages,app.paths)]==first_inventory
        record("repeatable_discovery",{"identical":True,"unique":len(app.pages),"unresolved":len(app.discovery_issues),"aliases":sum(e["event"]=="duplicate_alias" for e in app.diagnostics)})
        assert report["original_tabs"]["sentinel_preserved"] and report["original_tabs"]["lesson_preserved"]
        app.selected={i for i,p in enumerate(app.pages) if p.kind=="html" and EXPECTED[urlsplit(p.url).path] in (1,3,6)}
        app.refresh()
        # Force a mismatch on one selected lesson. Actual SingleFile capture must
        # reject it; retry after restoring it must not overwrite earlier successes.
        fail_six=True
        app.acquire_btn.invoke();pump(140)
        record("first_acquisition",{"status":app.status.get(),"rows":app.row_status,"saved":len(app.done)})
        assert len(app.done)==2
        fail_six=False
        app.retry_btn.invoke();pump(100)
        record("retry",{"status":app.status.get(),"rows":app.row_status,"saved":len(app.done)})
        assert len(app.done)==3
        assert len(list((ROOT/"outputs").rglob("*.html")))==3
        app.select(True)
        app.acquire_btn.invoke();pump(140)
        record("remaining_acquisition",{"status":app.status.get(),"saved":len(app.done)})
        assert (ROOT/"outputs"/SESSION_NAME).exists()
        retrieved=list((ROOT/"outputs").rglob("*.pdf"))
        assert len(retrieved)==1 and retrieved[0].read_bytes()==PDF_BYTES
        record("original_file",{"path":str(retrieved[0].relative_to(ROOT)),"bytes":len(retrieved[0].read_bytes()),"exact":True})
        assert len(app.done)==TOTAL
        assert len(list((ROOT/"outputs").rglob("*.html")))==N
        # Actual Scrapy retry after files have been saved must not mutate old
        # rows/paths or overwrite existing acquisition receipts.
        app.discovery_issues=[json.dumps({"url":origin+path(8),"error":"synthetic transient issue"})]
        app.refresh()
        before=[(p.url,str(rel),i in app.done) for i,(p,rel) in enumerate(zip(app.pages,app.paths))]
        app.retry_discover_btn.invoke();pump(120)
        assert len(app.done)==TOTAL and not app.discovery_issues
        assert before==[(p.url,str(rel),i in app.done) for i,(p,rel) in enumerate(zip(app.pages,app.paths))]
        record("recovery_preserves_saved",True)
        b=pw.chromium.connect_over_cdp(ep);ctx=b.contexts[0];offline=b.new_context(offline=True);checks=[]
        for saved in (ROOT/"outputs").rglob("*.html"):
            q=offline.new_page();q.goto(saved.as_uri())
            h=q.locator(".unit h3").inner_text()
            f=q.frame_locator("#unit-iframe")
            checks.append({"file":str(saved.relative_to(ROOT)),"heading":h,"frame":f.locator("h2").inner_text(timeout=5000),"image":f.locator("img").evaluate("(i)=>i.complete&&i.naturalWidth>0"),"css":q.locator("body").evaluate("(e)=>getComputedStyle(e).color")})
            q.close()
        offline.close();record("offline",checks)
        assert all(x["image"] and x["css"]=="rgb(12, 34, 56)" and x["frame"].startswith("Offline lesson") for x in checks)
        page=ctx.new_page();page.goto(origin+path(3));record("session_alive",page.locator(".unit h3").inner_text()=="Unit 3 - Actual heading")
        page.locator(".unit h3").wait_for(timeout=10000)
        page.evaluate(PICK_SCRIPT)
        page.locator(".unit h3").click(force=True)
        picked=page.evaluate("window.__idaPicked")
        assert picked and not picked.get("cancelled") and "Unit 3 - Actual heading" in picked["sample"]
        assert page.locator(picked["selector"]).first.inner_text()=="Unit 3 - Actual heading"
        record("visual_selector",{"functional":True,"selector":picked["selector"],"sample":picked["sample"]})
        page.evaluate(PICK_SCRIPT)
        page.locator("time.fixture-date").click(force=True)
        picked_date=page.evaluate("window.__idaPicked")
        assert picked_date["attributes"]["datetime"]=="2026-01-03"
        from phase1.metadata import extract
        dated=extract(page.content(),page.url,{"LessonDate":{"selector":picked_date["selector"],"attribute":"datetime"}})
        assert dated.custom["LessonDate"]=="2026-01-03" and dated.custom_status["LessonDate"]=="Matched"
        record("visual_date_attribute",{"value":dated.custom["LessonDate"],"status":dated.custom_status["LessonDate"]})
        page.close();b.close()
        assert proc.poll() is None
        root.update_idletasks()
        assert app.acquire_btn.winfo_height()>=20 and app.acquire_btn.winfo_rooty()+app.acquire_btn.winfo_height() <= root.winfo_rooty()+root.winfo_height(), "Acquisition footer is clipped"
        record("footer_visible",True)
        try:
            from PIL import ImageGrab
            root.update_idletasks()
            x,y=root.winfo_rootx(),root.winfo_rooty()
            ImageGrab.grab(bbox=(x,y,x+root.winfo_width(),y+root.winfo_height())).save(ROOT/"desktop.png")
        except Exception as exc:record("screenshot_unavailable",str(exc))
        diagnostic=app.report_data()
        assert any(e["event"]=="singlefile_returned" for e in diagnostic["events"])
        assert all(p["saved"] for p in diagnostic["pages"])
        (ROOT/"diagnostics.json").write_text(json.dumps(diagnostic,indent=2),encoding="utf8")
        # Reopen the real controller and repeat discovery, then verify that the
        # prior output receipt skips a file without calling SingleFile again.
        first=next((ROOT/"outputs").rglob("*.html"))
        # Real restart restores resource inventory without Scrapy or Chrome.
        root.destroy();root=tk.Tk();app=App(root)
        app.load_session(str(ROOT/"outputs"/SESSION_NAME))
        assert len(app.pages)==TOTAL and len(app.done)==TOTAL and len(app.paths)==TOTAL
        assert "No website recrawl" in app.status.get()
        record("resume_without_recrawl",{"rows":len(app.pages),"verified_files":len(app.done)})
        before=first.stat().st_mtime_ns,first.read_bytes()
        # Destroy the old desktop cleanly, keeping the actual browser process.
        # Do not leave another Playwright debugging client attached during restart.
        root.destroy();root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(origin+path(3));app.destination.set(str(ROOT/"outputs"));root.update()
        app.discover_btn.invoke();pump(180)
        assert {p.url for p in app.pages}==expected and [(p.url,str(path)) for p,path in zip(app.pages,app.paths)]==first_inventory
        rel=first.relative_to(ROOT/"outputs").as_posix()
        app.selected={i for i,p in enumerate(app.paths) if p.as_posix()==rel}
        assert len(app.selected)==1
        app.refresh();app.acquire_btn.invoke();pump(60)
        assert len(app.done)==1 and (first.stat().st_mtime_ns,first.read_bytes())==before
        assert any(e["event"]=="existing_file_verified" for e in app.diagnostics)
        assert not any(e["event"]=="singlefile_returned" for e in app.diagnostics)
        record("restart_receipt",{"status":app.status.get(),"unchanged":True,"singlefile_not_called":True})
        # Separate public website structure, generic H1/title metadata and an
        # original PDF without sign-in; same actual Scrapy/Playwright/SingleFile.
        root.destroy();root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(origin+"/public/index");app.scope.set(origin+"/public/")
        app.destination.set(str(ROOT/"public_outputs"));root.update()
        app.discover_btn.invoke();pump(120)
        assert len(app.pages)==10 and {p.kind for p in app.pages}=={"html","file","media"}
        assert any(p.url.endswith("/public/part2") and p.section=="Guides" for p in app.pages)
        assert any(p.url.endswith("/public/fileattachment") and p.download_name=="Unit Instructions.docx" for p in app.pages)
        assert resource_type(next(p for p in app.pages if p.url.endswith("/public/fileattachment")))=="Document"
        assert any(p.url.endswith("/public/opaque-document") and p.mime_type=="application/pdf" and p.source_page.endswith("/public/index") for p in app.pages)
        assert not app.discovery_issues
        assert not app.selected and app.acquire_btn.instate(["disabled"])
        before_rules={p.url:str(path) for p,path in zip(app.pages,app.paths)}
        app.show_template_help();root.update()
        naming_window=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
        next(w for w in descendants(naming_window) if w.winfo_name()=="type_rules").invoke();root.update()
        type_window=next(w for w in naming_window.winfo_children() if isinstance(w,tk.Toplevel))
        folder_control=next(w for w in descendants(type_window) if w.winfo_name()=="type_rule_folder")
        folder_control.insert(0,"Documents")
        next(w for w in descendants(type_window) if w.winfo_name()=="save_type_rule").invoke();root.update()
        assert app.type_templates=={"Document":{"folder":"Documents"}}
        for row,planned in zip(app.pages,app.paths):
            if resource_type(row)=="Document":assert planned.parts[0]=="Documents",planned
            else:assert str(planned)==before_rules[row.url],planned
        next(w for w in descendants(type_window) if w.winfo_name()=="close_type_rules").invoke()
        naming_window.destroy();root.update()
        record("type_specific_naming",{"cached_inventory":True,"document_folder":"Documents","other_paths_unchanged":True})
        app.select(True)
        assert len(app.selected)==10
        app.acquire_btn.invoke();pump(120)
        assert len(app.done)==10
        assert len(list((ROOT/"public_outputs").rglob("*.html")))==2
        assert (ROOT/"public_outputs"/"Guides"/"Another public document.html").exists()
        attachments=list((ROOT/"public_outputs").rglob("*.docx"))
        assert len(attachments)==1 and attachments[0].name=="Unit Instructions.docx"
        assert attachments[0].read_bytes()==DOCX_BYTES
        large=list((ROOT/"public_outputs").rglob("*.bin"))
        assert len(large)==1 and large[0].stat().st_size==70*1024*1024
        pdf=list((ROOT/"public_outputs").rglob("*.pdf"))
        assert len(pdf)==2 and all(x.read_bytes()==PDF_BYTES for x in pdf)
        assert any(x.name=="opaque-document.pdf" for x in pdf)
        record("valid_document_fixture_bytes",{"pdf":len(PDF_BYTES),"docx":len(DOCX_BYTES),"exact_original_files":3})
        tracks=list((ROOT/"public_outputs").rglob("*.vtt"))
        assert len(tracks)==2 and all(x.read_text(encoding="utf8").startswith("WEBVTT") for x in tracks)
        direct=next(x for x in tracks if x.name=="Public Resource Index - en subtitles.vtt")
        assert "Synthetic caption." in direct.read_text(encoding="utf8")
        assembled=next(x for x in tracks if x!=direct)
        cues=assembled.read_text(encoding="utf8")
        assert cues.count("WEBVTT")==1 and cues.count("Spanning")==1
        assert "00:00:02.600 --> 00:00:03.000\nBeta" in cues
        assert any(e["event"]=="caption_playlist_acquired" and e["cue_count"]==3 for e in app.diagnostics)
        record("native_segmented_caption",{"exact_expected_cues":3,"deduplicated_overlap":True,"format":"vtt","path":assembled.name})
        media=list((ROOT/"public_outputs").rglob("*.mp4"))
        assert len(media)==2
        inspected=[]
        for saved in media:
            r=subprocess.run([ffmpeg,"-hide_banner","-nostdin","-i",str(saved),"-f","null",os.devnull],capture_output=True,text=True)
            assert r.returncode==0 and "Audio:" in r.stderr and "Duration:" in r.stderr
            inspected.append({"name":saved.name,"video":"Video:" in r.stderr,"audio":True,"bytes":saved.stat().st_size})
        assert any(x["video"] for x in inspected)
        for saved in (ROOT/"public_outputs").rglob("*.html"):
            assert "<html" in saved.read_text(encoding="utf-8").lower()
        record("public_website",{"discovered":10,"html":2,"files":6,"media":2,"caption":True,"streamed_large":True,"attachment_headers":True,"generic_breadcrumb_section":True,"extensionless_network_resource":True,"media_decode":inspected,"verified":True})
        # The PDF adapter must run independently of an installed SingleFile bridge.
        # The source/extension metadata comes from native Playwright observations.
        import phase1.controller as app_controller
        from phase1.metadata import plan_paths
        file_only=next(p for p in app.pages if p.url.endswith("/public/opaque-document"))
        invalid_bridge=app_controller.BRIDGE_ID
        app_controller.BRIDGE_ID="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        try:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=1) as executor:
                file_results=executor.submit(app_controller.capture,[file_only],plan_paths([file_only]),ROOT/"original_only",ep).result(timeout=90)
        finally:app_controller.BRIDGE_ID=invalid_bridge
        exact=list((ROOT/"original_only").rglob("*.pdf"))
        assert len(exact)==1 and exact[0].read_bytes()==PDF_BYTES
        assert file_results[0][0] is True
        record("file_only_without_singlefile",{"exact":True,"bytes":len(exact[0].read_bytes())})
        # Individual original images are opt-in; retain the ordinary 9-row
        # textbook inventory with the default off.
        root.destroy();root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(origin+path(3));app.include_images.set(True)
        app.max_pages.set("1");app.max_depth.set("2")
        app.destination.set(str(ROOT/"images"));root.update()
        app.discover_btn.invoke();pump(120)
        assert any(p.kind=="html" for p in app.pages)
        image_rows={i for i,p in enumerate(app.pages) if p.kind=="file" and p.url.endswith(".svg")}
        assert len(image_rows)==2,[(p.url,p.mime_type) for p in app.pages]
        assert {app.pages[i].url.split("/")[-1] for i in image_rows}=={"image.svg","inline-hidden.svg"}
        app.selected=image_rows;app.refresh()
        app.acquire_btn.invoke();pump(90)
        assert all(i in app.done for i in image_rows)
        originals=list((ROOT/"images").rglob("*.svg"))
        assert len(originals)==2 and all(b"<svg " in f.read_bytes() for f in originals)
        assert not list((ROOT/"images").rglob("*.html"))
        record("individual_images",{"opt_in":True,"image_count":2,"saved":len(originals),
                                    "dom_and_network":True,"standalone_original_bytes":True})

        # A marked file is inventoried without triggering Chrome's downloader.
        # Only the explicit Acquire phase is permitted to request its bytes.
        root.destroy();root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(origin+"/public/marked-download");app.scope.set(origin+"/public/")
        app.destination.set(str(ROOT/"download-routing"));root.update()
        app.discover_btn.invoke();pump(120)
        assert route_download_requests==0,"Discovery triggered a real media download"
        assert len(app.pages)==2 and not app.discovery_issues,[(p.url,p.kind) for p in app.pages]
        candidate_rows={i for i,p in enumerate(app.pages) if p.kind=="file"}
        assert len(candidate_rows)==1
        file_row=app.pages[next(iter(candidate_rows))]
        assert file_row.extension_hint==".mp4"
        assert file_row.source_page==origin+"/public/marked-download"
        assert "Example Lesson - Video" in file_row.heading
        assert file_row.mime_type==""
        app.selected=candidate_rows;app.refresh()
        app.acquire_btn.invoke();pump(90)
        assert len(app.done)==1 and route_download_requests>=1
        saved=list((ROOT/"download-routing").rglob("*.mp4"))
        assert len(saved)==1 and saved[0].read_bytes()==(ROOT/"media-fixture"/"lesson.mp4").read_bytes()
        decode=subprocess.run([ffmpeg,"-hide_banner","-nostdin","-i",str(saved[0]),
            "-f","null",os.devnull],capture_output=True,text=True)
        assert decode.returncode==0 and "Video:" in decode.stderr
        record("download_route_guard",{"no_unselected_downloads":True,
            "resource_discovered":True,"source_associated":True,
            "original_mp4_verified":True,"decoded":True})

        # Explicitly selected extensionless PDF: extension is corrected at
        # acquisition, and the actual path propagates to GUI, receipt and resume.
        root.destroy();root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(origin+"/public/extensionless-start");app.scope.set(origin+"/public/")
        app.destination.set(str(ROOT/"extensionless"));root.update()
        app.discover_btn.invoke();pump(120)
        assert extensionless_requests==0
        row=next(i for i,p in enumerate(app.pages) if p.kind=="file")
        assert app.paths[row].suffix==".bin"
        original=app.paths[row];source=app.pages[row]
        app.selected={row};app.refresh();app.acquire_btn.invoke();pump(90)
        assert row in app.done and app.paths[row].suffix==".pdf"
        actual=ROOT/"extensionless"/app.paths[row]
        assert actual.read_bytes()==PDF_BYTES
        before_requests=extensionless_requests
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as executor:
            repeated=executor.submit(app_controller.capture,[source],[original],ROOT/"extensionless",ep).result(timeout=90)
        assert repeated[0][0] and extensionless_requests==before_requests
        app.load_session(ROOT/"extensionless"/SESSION_NAME)
        assert row in app.done and app.paths[row].suffix==".pdf"
        record("extensionless_output_type",{"actual_pdf":True,"receipt_reused":True,"no_discovery_download":True,"resumed":True})

        # Expire a selected signed original after discovery. Acquisition must
        # reopen its exact source page, observe the fresh address, preserve the
        # original receipt identity and acquire the actual bytes.
        root.destroy();root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(origin+"/public/signed-source");app.scope.set(origin+"/public/")
        app.destination.set(str(ROOT/"signed-renewal"));root.update()
        app.discover_btn.invoke();pump(120)
        assert signed_requests==0 and len(app.pages)==2
        row=next(i for i,p in enumerate(app.pages) if p.kind=="file")
        source=app.pages[row];original=app.paths[row]
        assert "X-Amz-Signature=old" in source.url
        signed_generation="fresh"
        app.selected={row};app.refresh();app.acquire_btn.invoke();pump(90)
        assert row in app.done,app.row_status
        assert (ROOT/"signed-renewal"/app.paths[row]).read_bytes()==PDF_BYTES
        assert any(e["event"]=="resource_locator_refreshed" for e in app.diagnostics)
        assert signed_requests==2
        before_requests=signed_requests
        with ThreadPoolExecutor(max_workers=1) as executor:
            repeated=executor.submit(app_controller.capture,[source],[original],ROOT/"signed-renewal",ep).result(timeout=90)
        assert repeated[0][0] and signed_requests==before_requests
        record("signed_locator_refresh",{"expired_original_denied":True,"source_revisited":True,
            "exact_pdf":True,"receipt_reused":True,"original_inventory_retained":True})

        # Course-scoped real browser discovery; the enrolled alias and lesson
        # directory differ. A cap must be visible as deferred coverage.
        root.destroy();root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(origin+"/courses/enrolled/417695")
        app.destination.set(str(ROOT/"course_scope"));app.max_pages.set("2")
        root.update();app.discover_btn.invoke();pump(120)
        from phase1.reporting import issue_counts
        failed,deferred=issue_counts(app.discovery_issues)
        assert failed==0 and deferred>0 and len(app.pages)<7
        assert foreign_course_requests==0
        assert app.report_data()["discovered_with"]["scope"]==origin+"/courses/417695/"
        assert len(app.lecture_aliases)==6
        capped_coverage=app.report_data()["course_coverage"]
        assert capped_coverage["advertised_count"]==6 and capped_coverage["discovered_advertised_count"]<6
        assert len(capped_coverage["unvisited_lesson_ids"])==6-capped_coverage["discovered_advertised_count"]
        assert app.coverage_label.winfo_viewable() and "/ 6 lessons discovered" in app.coverage_label.cget("text")
        capped=app.report_data()["discovered_with"]["max_pages"]
        app.max_pages.set("100");root.update()
        assert app.report_data()["discovered_with"]["max_pages"]==capped
        assert not app.report_data()["inventory_matches_input"]
        assert app.report_data()["course_coverage"]==capped_coverage
        # Continue from the existing cap frontier with a sufficient budget.
        old_inventory={p.url:str(rel) for p,rel in zip(app.pages,app.paths)}
        app.retry_discover_btn.invoke();pump(120)
        assert all(old_inventory[p.url]==str(rel) for p,rel in zip(app.pages,app.paths) if p.url in old_inventory)
        assert len(app.pages)==7 and app.report_data()["discovered_with"]["max_pages"]=="100"
        assert {p.url for p in app.pages}=={origin+"/courses/enrolled/417695"}|{origin+f"/courses/417695/lectures/{i}" for i in range(1,7)}
        assert all(p.course=="Example Curriculum" for p in app.pages)
        assert all(p.section==f"Section {1 if int(p.url.rsplit('/',1)[1])<=3 else 2}" for p in app.pages if "/lectures/" in p.url)
        assert all(p.heading==f"Lesson {p.url.rsplit('/',1)[1]}" for p in app.pages if "/lectures/" in p.url)
        assert not app.discovery_issues and foreign_course_requests==0
        assert not app.selected
        full_coverage=app.report_data()["course_coverage"]
        assert full_coverage["advertised_count"]==6 and full_coverage["discovered_advertised_count"]==6
        assert full_coverage["saved_advertised_count"]==0 and not full_coverage["unvisited_lesson_ids"]
        assert "6 / 6 lessons discovered" in app.coverage_label.cget("text")
        # Persist the actual outline denominator and recompute from the verified
        # resumed inventory, not the current form or the number of resources.
        app.load_session(str(ROOT/"course_scope"/SESSION_NAME));root.update()
        assert app.report_data()["course_coverage"]==full_coverage
        assert "6 / 6 lessons discovered" in app.coverage_label.cget("text")
        record("observed_course_lesson_coverage",{"capped":capped_coverage,"full":full_coverage,"resume_preserved":True})
        # Built-in field edits must update cached paths with no new navigation.
        previous_events=len(app.diagnostics)
        app.name_template.set("{Heading} - {Site}")
        app.folder_template.set("{Course}/{Section}")
        root.update()
        assert len(app.diagnostics)==previous_events and len(app.paths)==7
        assert all("Example Curriculum" in str(path) for path in app.paths)
        record("course_scope_and_cap",{"expected":7,"observed":len(app.pages),
            "foreign_course_requests":foreign_course_requests,"page_cap_deferred":deferred,
            "curriculum_aliases":len(app.lecture_aliases),"cached_naming":True,"actual_run_settings":True})
        root.update()
        assert not app.settings_visible and app.tree.winfo_height()>=230
        app.set_settings_visible(True);root.update()
        assert app.url_entry.winfo_viewable()
        app.set_settings_visible(False);root.update()
        assert not app.url_entry.winfo_viewable()
        try:
            from PIL import ImageGrab
            x,y=root.winfo_rootx(),root.winfo_rooty()
            ImageGrab.grab(bbox=(x,y,x+root.winfo_width(),y+root.winfo_height())).save(ROOT/"course_inventory.png")
        except Exception as exc:record("course_screenshot_unavailable",str(exc))
        app.show_template_help();root.update()
        window=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
        actual_output=assert_preview_visible(window)
        assert "Example Curriculum" in actual_output.get(),actual_output.get()
        assert "127.0.0.1.html" in actual_output.get(),actual_output.get()
        record("actual_naming_preview_visible",True)
        try:
            from PIL import ImageGrab
            window.lift();root.update();time.sleep(.3);root.update()
            x,y=window.winfo_rootx(),window.winfo_rooty()
            ImageGrab.grab(bbox=(x,y,x+window.winfo_width(),y+window.winfo_height())).save(ROOT/"naming_preview.png")
        except Exception as exc:record("naming_screenshot_unavailable",str(exc))
        finally:window.destroy();root.update()
        record("expanded_inventory",{"table_height":app.tree.winfo_height(),"settings_toggle":True})
        # Native depth frontier, absolute-depth continuation, retained checked
        # selection, a genuinely saved receipt, additional explicit in-scope seed.
        root.destroy();root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(origin+"/continue/start");app.scope.set(origin+"/continue/")
        app.destination.set(str(ROOT/"continuation"));app.max_depth.set("1")
        root.update();app.discover_btn.invoke();pump(120)
        assert {p.heading for p in app.pages}=={"Lesson 1","Lesson 2"}
        assert any(json.loads(x).get("depth")==2 for x in app.discovery_issues)
        assert not app.failure_seeds()
        row=next(i for i,p in enumerate(app.pages) if p.heading=="Lesson 1")
        root.update()
        box=app.tree.bbox(str(row),"#0");assert box
        x,y,w,h=box;app.tree.event_generate("<Button-1>",x=x+10,y=y+h//2);root.update()
        assert app.selected=={row} and app.tree.item(str(row),"image")
        app.acquire_btn.invoke();pump(90)
        assert row in app.done
        old_file=ROOT/"continuation"/app.paths[row];old_bytes=old_file.read_bytes()
        receipt=(ROOT/"continuation"/"IDA-acquisition-receipt.json").read_bytes()
        app.max_depth.set("2");root.update()
        assert app.failure_seeds()==[origin+"/continue/two"]
        prior_requests=continuation_requests.copy()
        app.retry_discover_btn.invoke();pump(120)
        assert {p.heading for p in app.pages}=={"Lesson 1","Lesson 2","Lesson 10"}
        assert continuation_requests["/continue/start"]==prior_requests["/continue/start"]
        assert continuation_requests["/continue/one"]==prior_requests["/continue/one"]
        assert any(json.loads(x).get("depth")==3 for x in app.discovery_issues)
        assert len(app.selected)==1 and len(app.done)==1
        assert old_file.read_bytes()==old_bytes and (ROOT/"continuation"/"IDA-acquisition-receipt.json").read_bytes()==receipt
        app.load_session(ROOT/"continuation"/SESSION_NAME)
        assert len(app.done)==1 and len(app.selected)==1
        app.max_depth.set("3");root.update()
        app.retry_discover_btn.invoke();pump(120)
        assert [p.heading for p in app.pages]==["Lesson 1","Lesson 2","Lesson 10","Lesson 11"]
        assert not app.discovery_issues
        app.start_discover(True,extra_seeds=[origin+"/outside/forbidden"])
        assert not app.active
        app.start_discover(True,extra_seeds=[origin+"/continue/extra"]);pump(120)
        assert [p.heading for p in app.pages]==["Lesson 1","Lesson 2","Lesson 10","Lesson 11","Lesson 20"]
        assert len(app.selected)==len(app.done)==1
        assert old_file.read_bytes()==old_bytes
        # Reopening a Windows inventory with duplicate planned titles must
        # allocate a distinct path even if the new URL sorts before the old row.
        app.load_session(ROOT/"continuation"/SESSION_NAME);root.update()
        prior_paths={p.url:rel.as_posix() for p,rel in zip(app.pages,app.paths)}
        app.start_discover(True,extra_seeds=[origin+"/continue/0-collision"]);pump(120)
        assert len(app.pages)==6
        assert all(prior_paths[p.url]==rel.as_posix() for p,rel in zip(app.pages,app.paths) if p.url in prior_paths)
        assert len({rel.as_posix().casefold() for rel in app.paths})==6
        assert old_file.read_bytes()==old_bytes and (ROOT/"continuation"/"IDA-acquisition-receipt.json").read_bytes()==receipt
        record("restored_path_collision",{"new_duplicate_heading_distinct_path":True,"old_paths_and_receipt_retained":True})
        record("depth_continuation",{"absolute_depth":True,"saved_and_checked_rows_retained":True,"saved_receipt_unchanged":True,"additional_seed":True,"scope_rejected":True,"numeric_order":True,"no_old_page_recrawl":True})
        try:
            from PIL import ImageGrab
            root.update();x,y=root.winfo_rootx(),root.winfo_rooty()
            ImageGrab.grab(bbox=(x,y,x+root.winfo_width(),y+root.winfo_height())).save(ROOT/"continuation_checkboxes.png")
        except Exception as exc:record("continuation_screenshot_unavailable",str(exc))
        # Provider-issued edge token renewal plus actual native assembly and decode.
        root.destroy();root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(origin+"/public/edge-source");app.scope.set(origin+"/public/edge-source")
        app.destination.set(str(ROOT/"edge-stream"));root.update()
        app.discover_btn.invoke();pump(120)
        row=next(i for i,p in enumerate(app.pages) if p.kind=="media")
        old_url=app.pages[row].url
        edge_fresh=True
        app.selected={row};app.refresh();app.acquire_btn.invoke();pump(120)
        assert row in app.done,app.row_status
        assert app.pages[row].url==old_url
        assert any(e["event"]=="resource_locator_expired" for e in app.diagnostics)
        assert any(e["event"]=="resource_locator_refreshed" for e in app.diagnostics)
        saved=ROOT/"edge-stream"/app.paths[row]
        decoded=subprocess.run([ffmpeg,"-hide_banner","-nostdin","-i",str(saved),"-f","null",os.devnull],capture_output=True,text=True)
        assert saved.stat().st_size>100 and decoded.returncode==0 and "Audio:" in decoded.stderr
        record("edge_signed_stream",{"renewed_from_original_source":True,"original_receipt_identity":True,"decoded":True,"bytes":saved.stat().st_size})
        # The secondary provider-style envelope uses hdntl rather than hdnts.
        root.destroy();root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        edge_fresh=False
        app.url.set(origin+"/public/edge-variant-source");app.scope.set(origin+"/public/edge-variant-source")
        app.destination.set(str(ROOT/"edge-variant"));root.update()
        app.discover_btn.invoke();pump(120)
        row=next(i for i,p in enumerate(app.pages) if p.kind=="media")
        old_url=app.pages[row].url
        assert "hdntl=" in old_url
        edge_fresh=True
        app.selected={row};app.refresh();app.acquire_btn.invoke();pump(120)
        assert row in app.done and app.pages[row].url==old_url,app.row_status
        assert any(e["event"]=="resource_locator_refreshed" and e.get("evidence")=="browser_response" and e.get("browser_response_status")==200 and e.get("observed_referer_available") for e in app.diagnostics),app.diagnostics
        from phase1.receipt import Receipt
        assert Receipt(ROOT/"edge-variant").matches(app.paths[row],app.pages[row])
        saved=ROOT/"edge-variant"/app.paths[row]
        decoded=subprocess.run([ffmpeg,"-hide_banner","-nostdin","-xerror","-i",str(saved),"-f","null",os.devnull],capture_output=True,text=True)
        assert saved.stat().st_size>100 and decoded.returncode==0 and "Audio:" in decoded.stderr
        record("secondary_signed_stream",{"renewed":True,"browser_observed_request_context":True,"receipt_verified":True,"decoded":True,"bytes":saved.stat().st_size})

        # Local native controller integration for the separately pure-tested
        # grouping policy. Use public local media (no provider credentials)
        # to verify actual direct bytes, receipt, omission and selected fallback.
        from phase1.metadata import Page
        from phase1.controller import capture
        from pathlib import PurePosixPath
        results={};events=[];statuses={}
        direct=Page(origin+"/public/lesson.mp4","Lesson video","Lesson video","Section","Course",False,kind="file",source_page=origin+"/public/",extension_hint=".mp4")
        alt=Page(origin+"/public/hls/video-index.m3u8","Stream","Stream","Section","Course",False,kind="media",source_page=origin+"/public/")
        def capture_case(rows,folder):
            result_box={}
            def work():
                try:result_box["result"]=capture(rows,[PurePosixPath("direct.mp4"),PurePosixPath("stream.mp4")],ROOT/folder,ep,lambda i,s:statuses.update({i:s}),diagnostic=events.append,alternative_groups=[(0,1)])
                except Exception as exc:result_box["error"]=exc
            thread=threading.Thread(target=work);thread.start()
            thread.join(timeout=120)
            assert not thread.is_alive() and "error" not in result_box,result_box
            return result_box["result"]
        results=capture_case([direct,alt],"preferred-media")
        assert results[0][0] is True and results[1][0] is None
        output=ROOT/"preferred-media"
        assert (output/"direct.mp4").read_bytes()==(media_site/"lesson.mp4").read_bytes()
        assert not (output/"stream.mp4").exists() and Receipt(output).matches(PurePosixPath("direct.mp4"),direct)
        before=(output/"IDA-acquisition-receipt.json").read_bytes()
        results=capture_case([direct,alt],"preferred-media")
        assert results[0][0] is True and results[1][0] is None and before==(output/"IDA-acquisition-receipt.json").read_bytes()
        from dataclasses import replace
        missing=replace(direct,url=origin+"/public/not-present.mp4")
        results=capture_case([missing,alt],"fallback-media")
        assert results[0][0] is None and results[1][0] is True,results
        output=ROOT/"fallback-media"
        assert not (output/"direct.mp4").exists() and Receipt(output).matches(PurePosixPath("stream.mp4"),alt)
        decoded=subprocess.run([ffmpeg,"-hide_banner","-nostdin","-xerror","-i",str(output/"stream.mp4"),"-f","null",os.devnull],capture_output=True,text=True)
        assert decoded.returncode==0 and "Audio:" in decoded.stderr and "Video:" in decoded.stderr
        assert any(e.get("event")=="media_alternative_fallback_saved" for e in events)
        record("preferred_media",{"exact_direct_bytes":True,"no_duplicate_output":True,"verified_receipt_reuse":True,"selected_fallback_decoded":True,"alternate_distinct_status":True})
        # Capture a native screen including the real preference checkbox.
        try:
            from PIL import ImageGrab
            root.update();x,y=root.winfo_rootx(),root.winfo_rooty()
            ImageGrab.grab(bbox=(x,y,x+root.winfo_width(),y+root.winfo_height())).save(ROOT/"media_preference.png")
        except Exception as exc:record("media_preference_screenshot_unavailable",str(exc))
        # Validate selected SPA-state captures and the reproduced additive
        # disclosure with the actual native SingleFile extension, not HTML mocks.
        root.destroy();root=tk.Tk();app=App(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(origin+"/dynamic/index");app.scope.set(origin+"/dynamic/")
        app.destination.set(str(ROOT/"dynamic_outputs"));root.update()
        app.discover_btn.invoke();pump(120)
        expected_dynamic={origin+"/dynamic/"+p for p in ("index","index#/first","index#/second","guide","last")}
        assert {p.url for p in app.pages}==expected_dynamic,[(p.url,p.heading) for p in app.pages]
        assert not app.discovery_issues,app.discovery_issues
        assert dynamic_forbidden_requests==0
        dynamic_index=next(i for i,p in enumerate(app.pages) if p.url==origin+"/dynamic/index")
        assert app.pages[dynamic_index].navigation_actions==["Load more","Load more"]
        app.select(True);app.acquire_btn.invoke();pump(180)
        assert len(app.done)==5,app.row_status
        from lxml import html as parsed_html
        actual_dynamic={}
        for p,rel in zip(app.pages,app.paths):
            saved=ROOT/"dynamic_outputs"/rel
            parsed=parsed_html.fromstring(saved.read_bytes())
            assert parsed.xpath("string(//h1)").strip()==p.heading
            if p.url.endswith("/dynamic/index"):
                assert "Second SPA lesson" in parsed.text_content() and "Disclosed guide" in parsed.text_content()
            actual_dynamic[p.url]=str(rel)
        assert any(e.get("event")=="dynamic_navigation_replayed" for e in app.diagnostics)
        assert dynamic_forbidden_requests==0
        record("dynamic_navigation_and_offline_capture",{"expected":5,"saved":len(app.done),"actual":actual_dynamic,"disclosure_replayed":True})
        # Actual textbook workspace, browser-authenticated original and rendered
        # link whose label differs from its destination heading, portable export.
        from phase1.textbook_app import TextbookApp
        from phase1.textbook import export_book
        from phase1.session import NAME as STATE_NAME
        from shutil import move
        bookroot=ROOT/"textbook-source";bookroot.mkdir(exist_ok=True)
        bookfile=bookroot/"index.html"
        bookfile.write_text(f"""<!doctype html><title>Generated textbook</title><h1>Chapter 1</h1>
        <a id="pdf" href="{origin+PDF_PATH}">Source handout</a>
        <h2>Chapter 2</h2><a href="{origin+PDF_PATH}">Repeated handout</a>
        <a id="page" href="{origin}/dynamic/guide">Different link label</a>
        <a id="missing" href="{origin}/missing.pdf">Unavailable</a>
        <button id="show" onclick="document.getElementById('answer').hidden=false">Reveal</button>
        <p id="answer" hidden>Interactive textbook answer</p>""",encoding="utf-8")
        original=bookfile.read_bytes()
        root.destroy();root=tk.Tk();app=TextbookApp(root)
        app.endpoint_override=ep;app.sf_id_override=sf_id
        app.url.set(str(bookfile));app.destination.set(str(ROOT/"textbook-acquired"));root.update()
        app.discover_btn.invoke();pump(40)
        assert len(app.pages)==3 and len(app.book["references"])==4,app.status.get()
        app.selected={i for i,p in enumerate(app.pages) if not p.url.endswith("missing.pdf")}
        app.refresh();app.acquire_btn.invoke();pump(180)
        assert len(app.done)==2,app.row_status
        pdfrow=next(i for i,p in enumerate(app.pages) if p.url.endswith("handout.pdf"))
        assert (ROOT/"textbook-acquired"/app.paths[pdfrow]).read_bytes()==PDF_BYTES
        assert any(e.get("event")=="textbook_link_rendered" for e in app.diagnostics)
        saved_before={p.url:str(app.paths[i]) for i,p in enumerate(app.pages) if i in app.done}
        app.load_session(ROOT/"textbook-acquired"/STATE_NAME);root.update()
        assert len(app.done)==2 and saved_before=={p.url:str(app.paths[i]) for i,p in enumerate(app.pages) if i in app.done}
        app.start_discover(True);pump(40)
        assert len(app.done)==2
        pack,count=export_book(app.book,app.pages,app.paths,ROOT/"textbook-acquired",ROOT/"textbook-package")
        assert count==3 and bookfile.read_bytes()==original
        relocated=ROOT/"textbook-relocated";move(str(pack),str(relocated))
        # The earlier offline regression intentionally disconnected its CDP
        # client. Connect anew instead of reusing that disposed context.
        b=pw.chromium.connect_over_cdp(ep);offline_ctx=b.new_context(offline=True)
        try:
            offline=offline_ctx.new_page();offline.goto((relocated/"Textbook/index.html").resolve().as_uri())
            offline.locator("#show").click();assert offline.locator("#answer").is_visible()
            href=offline.locator("#page").get_attribute("href");assert href.startswith("../Resources/")
            offline.locator("#page").click()
            offline.locator("h1").wait_for(timeout=15000)
            assert offline.url.startswith("file:") and offline.locator("h1").inner_text().strip()=="Disclosed guide"
        finally:
            offline_ctx.close();b.close()
        record("textbook_acquisition_offline",{"unique_resources":3,"references":4,"authenticated_pdf_exact":True,"rendered_link":True,"local_replacements":count,"receipt_resume":True,"rescan_preserved":True,"relocated_interaction":True,"original_unchanged":True})
        record("result","PASS eight HTML lessons and native authenticated original PDF bytes; resource inventory, targeted discovery retry, cumulative preserved receipt, repeat full discovery, actual SingleFile capture, offline fixture, restart")
except Exception as e:
    record("error",{"type":type(e).__name__,"message":str(e)[:2000]});raise
finally:
    if root:root.destroy()
    if proc:
        proc.terminate()
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
    server.shutdown()


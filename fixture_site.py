"""IDA synthetic development website. Local-only by default; all content fictional."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from html import escape
import argparse,json,mimetypes
BASE=Path(__file__).resolve().parent/'assets'
LOGIN='ida-fixture-session=1'
LESSONS={
 'select': ('01','01','Retrieving data','SELECT statement','2026-12-01'),
 'where': ('01','02','Retrieving data','WHERE clause','2026-12-02'),
 'joins': ('02','01','Relationships','Inner joins','2026-12-03'),
}
CSS='''body{font:16px/1.55 system-ui,sans-serif;background:#f4f7fb;color:#17283b;margin:0}header{background:#173b65;color:white;padding:18px 5%}header a{color:white}main{max-width:900px;margin:30px auto;padding:25px;background:white;border:1px solid #dce5ed;border-radius:12px}a{color:#145da0}li{margin:9px 0}button,input{font:inherit;padding:7px 10px}video{max-width:100%;background:#111}small{color:#506275}.label{font-size:13px;color:#526a82;text-transform:uppercase;letter-spacing:.08em}'''
def html(title,heading,body):
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{escape(title)}</title><link rel="stylesheet" href="/style.css"></head><body><header><strong>IDA Academy</strong> · Synthetic development website · <a href="/">Home</a></header><main><h1>{escape(heading)}</h1>{body}</main></body></html>'
def lesson(key):
    sec,num,group,heading,date=LESSONS[key]
    links={'select':'<a href="/files/notes/1">Exercise notes</a>', 'where':'<a href="/files/notes/2">Exercise notes</a>', 'joins':'<a href="/files/practice">Practice exercise</a>'}[key]
    media=''
    if key=='select': media='<h2>Embedded video</h2><video controls preload="metadata" width="320" src="/media/lesson.mp4"><track kind="captions" srclang="en" label="English" src="/media/caption.vtt" default></video>'
    if key=='where': media='''<h2>Segmented media fixture</h2><p>Click to load the ordinary HLS manifest. This page exposes a manifest, not an HLS player library.</p><video id="segmented" controls width="320"><source src="/media/hls/index.m3u8" type="application/vnd.apple.mpegurl"></video><button id="load-stream" onclick="fetch('/media/hls/index.m3u8').then(r=>r.text()).then(t=>{document.querySelector('#manifest-status').textContent='Manifest loaded';})">Load stream</button><p id="manifest-status"></p>'''
    return html('SQL Mastery',heading,f'<p class="label" data-course="SQL Mastery">SQL Mastery</p><p data-section-number="{sec}" class="section">{group}</p><p data-lesson-number="{num}">Lesson {num}</p><time datetime="{date}">{date}</time><h2>Lesson material</h2><p>Original fixture content for {heading}.</p><img src="/diagram.svg" alt="SQL result diagram" width="340"> <p>{links}</p>{media}<p><a href="/course/">Back to course</a></p>')
class Site(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,code,body=b'',mime='text/html; charset=utf-8',headers=None):
        if isinstance(body,str): body=body.encode('utf-8')
        self.send_response(code);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)))
        for k,v in (headers or {}).items(): self.send_header(k,v)
        self.end_headers(); self.wfile.write(body)
    def authorized(self): return LOGIN in self.headers.get('Cookie','').split('; ')
    def do_POST(self):
        if urlsplit(self.path).path!='/login': return self.send(404,'Not found')
        form=parse_qs(self.rfile.read(int(self.headers.get('Content-Length','0'))).decode())
        if form.get('username')==['ida-test'] and form.get('password')==['ida-test']:
            return self.send(303,headers={'Location':'/course/','Set-Cookie':LOGIN+'; Path=/; HttpOnly; SameSite=Lax; Max-Age=3600'})
        self.send(401,html('Login','Login failed','<a href="/login">Try again</a>'))
    def do_GET(self):
        path=urlsplit(self.path).path
        if path.startswith(('/course/','/lesson/','/files/','/media/','/api/','/media-test/','/dash/')) and not self.authorized():
            return self.send(302,headers={'Location':'/login'})
        if path=='/': return self.send(200,html('IDA Academy','Development home','<p>All data and accounts are synthetic.</p><ul><li><a href="/public/">Public resources</a></li><li><a href="/course/">SQL Mastery member course</a></li></ul>'))
        if path=='/public/': return self.send(200,html('Public resources','Public documentation','<p><a href="/public/reference/">Reference page</a></p>'))
        if path=='/public/reference/': return self.send(200,html('Reference','Query reference','<time datetime="2026-12-01">December 1, 2026</time><p>Public sample. <a href="/public/">Back</a></p>'))
        if path=='/logout':return self.send(303,headers={'Location':'/login','Set-Cookie':'ida-fixture-session=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax'})
        if path=='/login': return self.send(200,html('Login','Member sign in','<form method="post" action="/login"><p><label>Username <input name="username" autocomplete="username"></label></p><p><label>Password <input name="password" type="password"></label></p><button>Sign in</button></form><small>Test-only account: ida-test / ida-test</small>'))
        if path=='/course/': return self.send(200,html('SQL Mastery','SQL Mastery course','<ul><li><a href="/course/retrieval/">01 - Retrieving data</a></li><li><a href="/course/relationships/">02 - Relationships</a></li></ul>'))
        if path=='/course/retrieval/': return self.send(200,html('SQL Mastery','Retrieving data','<ul id="lessons"><li><a href="/lesson/select">01 - SELECT statement</a></li></ul><button id="more" onclick="fetch(\'/api/more\').then(r=>r.json()).then(x=>{const a=document.createElement(\'a\');a.href=x.href;a.textContent=x.title;const li=document.createElement(\'li\');li.append(a);document.querySelector(\'#lessons\').append(li);this.remove()})">Load more lessons</button>'))
        if path=='/api/more': return self.send(200,json.dumps({'href':'/lesson/where','title':'02 - WHERE clause'}),'application/json')
        if path=='/course/relationships/': return self.send(200,html('SQL Mastery','Relationships','<details><summary>Show lessons</summary><a href="/lesson/joins">01 - Inner joins</a></details>'))
        if path.startswith('/lesson/') and path.split('/')[-1] in LESSONS: return self.send(200,lesson(path.split('/')[-1]))
        if path=='/recovery/':return self.send(200,html("Recovery tests","Recovery tests",'<a href="/recovery/quick.txt">Quick file</a><a href="/recovery/slow.bin">Slow file</a><a href="/recovery/staged.txt">Staging recovery</a><a href="/recovery/promoted.txt">Promotion recovery</a>'))
        if path=='/recovery/quick.txt':return self.send(200,b'Known good original file','text/plain')
        if path=='/recovery/staged.txt':return self.send(200,b'Validated staging file','text/plain')
        if path=='/recovery/promoted.txt':return self.send(200,b'Validated promoted file','text/plain')
        if path=='/recovery/slow.bin':
            import time
            payload=b'IDA recovery test\n'*65536
            self.send_response(200);self.send_header('Content-Type','application/octet-stream');self.send_header('Content-Length',str(len(payload)));self.end_headers()
            try:
                for offset in range(0,len(payload),8192):
                    self.wfile.write(payload[offset:offset+8192]);self.wfile.flush();time.sleep(.02)
            except (BrokenPipeError,ConnectionResetError):pass
            return
        if path=='/media-test/':return self.send(200,html("Media tests","Media tests",'''<video src="/media/lesson.mp4" controls><track kind="captions" srclang="en" label="English" src="/media/caption.vtt"><track kind="captions" srclang="es" label="Spanish" src="/media/spanish.vtt"></video><video controls><source src="/media/hls/index.m3u8" type="application/vnd.apple.mpegurl"></video><video controls><source src="/dash/manifest.mpd" type="application/dash+xml"></video><audio controls src="/media/audio.m4a"></audio>'''))
        if path=='/media/spanish.vtt':return self.send(200,"WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nEjemplo de prueba.\n","text/vtt")
        if path=='/media/audio.m4a':return self.send(200,(Path(self.server.dash_dir)/"audio.m4a").read_bytes(),"audio/mp4")
        if path.startswith('/dash/'):
            name=path.rsplit('/',1)[-1]
            file=Path(self.server.dash_dir)/name
            if file.is_file():return self.send(200,file.read_bytes(),'application/dash+xml' if name.endswith('.mpd') else 'video/mp4')
            return self.send(404,'Not found','text/plain')
        if path=='/mixed/':
            return self.send(200,html("Resource examples","Resource examples",'''<a href="/mixed/topic?part=1">Part 1</a><a href="/mixed/topic?part=2">Part 2</a><a href="/mixed/alias">Alias of part 1</a><a href="/related/archive.zip">Archive</a><a href="/related/download" download>Office file</a><a href="/related/alias.zip">Archive alias</a><a href="/mixed/missing">Missing resource</a><img src="/diagram.svg" alt="Resource diagram"><iframe src="/related/frame"></iframe>'''))
        if path=='/mixed/topic':
            part=parse_qs(urlsplit(self.path).query).get("part",["1"])[0]
            return self.send(200,html("Topic "+part,"Topic "+part,"<p>Query-specific content.</p>"))
        if path=='/mixed/alias':return self.send(302,headers={"Location":"/mixed/topic?part=1"})
        if path=='/related/frame':return self.send(200,html("Frame content","Frame content",'<p>Embedded frame text</p><a href="/related/frame-note.pdf">Frame PDF</a>'))
        if path=='/related/frame-note.pdf':return self.send(200,(BASE/'notes-1.pdf').read_bytes(),"application/pdf")
        if path=='/related/download':return self.send(200,(BASE/'practice.docx').read_bytes(),"application/vnd.openxmlformats-officedocument.wordprocessingml.document",{"Content-Disposition":"attachment; filename=practice.docx"})
        if path=='/related/archive.zip':
            import io,zipfile
            data=io.BytesIO()
            with zipfile.ZipFile(data,"w") as z:z.writestr(zipfile.ZipInfo("readme.txt",(2026,12,1,0,0,0)),b"Fixture archive contents")
            return self.send(200,data.getvalue(),"application/zip")
        if path=='/related/alias.zip':return self.send(302,headers={"Location":"/related/archive.zip"})
        if path=='/state/':return self.send(200,html("Interactive manual","Interactive manual",'''<div role="tablist"><button role="tab" aria-selected="true" onclick="change(this,'Overview')">Overview</button><button role="tab" aria-selected="false" onclick="change(this,'Exercises')">Exercises</button></div><p id="panel">Overview content</p><script>function change(b,n){document.querySelectorAll('[role=tab]').forEach(x=>x.setAttribute('aria-selected',x===b?'true':'false'));document.querySelector('#panel').textContent=n+' content';if(n==='Exercises')fetch('/state/hidden-document').then(r=>r.arrayBuffer()).then(()=>document.querySelector('#panel').textContent+=' ready')}</script>'''))
        if path=='/state/hidden-document':return self.send(200,(BASE/'notes-1.pdf').read_bytes(),'application/pdf',{'Content-Disposition':'attachment; filename="hidden-document.pdf"'})
        if path=='/style.css': return self.send(200,CSS,'text/css')
        if path=='/diagram.svg': return self.send(200,(BASE/'diagram.svg').read_bytes(),'image/svg+xml')
        if path in ['/files/notes/1','/files/notes/2']:
            return self.send(200,(BASE/('notes-'+path[-1]+'.pdf')).read_bytes(),'application/pdf',{'Content-Disposition':'attachment; filename="notes.pdf"'})
        if path=='/files/practice': return self.send(200,(BASE/'practice.docx').read_bytes(),'application/vnd.openxmlformats-officedocument.wordprocessingml.document',{'Content-Disposition':'attachment; filename="practice.docx"'})
        if path in ['/media/lesson.mp4','/media/caption.vtt','/media/hls/index.m3u8','/media/hls/part00.ts','/media/hls/part01.ts']:
            f=BASE/path.removeprefix('/media/'); typ={'.mp4':'video/mp4','.vtt':'text/vtt','.m3u8':'application/vnd.apple.mpegurl','.ts':'video/mp2t'}[f.suffix]; return self.send(200,f.read_bytes(),typ)
        return self.send(404,'Not found','text/plain')
def make_server(port=0): return ThreadingHTTPServer(('127.0.0.1',port),Site)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);args=p.parse_args();server=make_server(args.port);print(f'IDA fixture: http://127.0.0.1:{server.server_port}',flush=True);server.serve_forever()

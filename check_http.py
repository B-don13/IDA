"""Verify the fixture itself, using normal HTTP, cookies and exact resource bytes."""
from fixture_site import make_server, BASE
from threading import Thread
from urllib.request import build_opener, HTTPCookieProcessor, Request
from http.cookiejar import CookieJar
from urllib.parse import urlencode
from pathlib import Path
import hashlib,json

def run():
    server=make_server(); Thread(target=server.serve_forever,daemon=True).start(); url=f'http://127.0.0.1:{server.server_port}'; client=build_opener(HTTPCookieProcessor(CookieJar())); checks=[]
    def get(path):
        with client.open(url+path,timeout=10) as r: return r.geturl(),r.headers,r.read()
    def check(name,condition):
        checks.append({'name':name,'pass':bool(condition)}); assert condition,name
    try:
        check('public recursive links', b'/public/reference/' in get('/public/')[2] and b'Query reference' in get('/public/reference/')[2])
        check('member resource redirects before login', get('/files/notes/1')[0].endswith('/login'))
        with client.open(Request(url+'/login',data=urlencode({'username':'ida-test','password':'ida-test'}).encode()),timeout=10) as r: check('login/session',r.geturl().endswith('/course/') and b'Retrieving data' in r.read())
        check('session reused and nested lesson',b'SELECT statement' in get('/lesson/select')[2])
        check('dynamic endpoint',json.loads(get('/api/more')[2])['href']=='/lesson/where')
        check('collapsed lesson navigation',b'<details>' in get('/course/relationships/')[2])
        assets={'/files/notes/1':'notes-1.pdf','/files/notes/2':'notes-2.pdf','/files/practice':'practice.docx','/media/lesson.mp4':'lesson.mp4','/media/caption.vtt':'caption.vtt','/media/hls/index.m3u8':'hls/index.m3u8','/media/hls/part00.ts':'hls/part00.ts','/media/hls/part01.ts':'hls/part01.ts','/diagram.svg':'diagram.svg'}
        for route,filename in assets.items():
            _,headers,raw=get(route); check('exact bytes: '+route,raw==(BASE/filename).read_bytes())
            if 'notes' in route: check('extensionless PDF, repeated filename: '+route,headers.get_content_type()=='application/pdf' and headers['Content-Disposition']=='attachment; filename="notes.pdf"')
        return {'status':'PASS','checks':checks}
    finally: server.shutdown(); server.server_close()
if __name__=='__main__': print(json.dumps(run(),indent=2))

"""Real local HTTP + browser test of exact-source signed locator renewal."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from urllib.request import urlopen
from urllib.error import HTTPError
from threading import Thread
from html import escape
from dataclasses import replace
from pathlib import Path
import os, time
from playwright.sync_api import sync_playwright
from phase1.metadata import Page
from phase1.locator_refresh import stable_locator,choose_fresh_url,authorization_failure,refresh_from_browser,locator_expired,refresh_evidence,safe_observed_referer,authorization_status

PAYLOAD=b"%PDF-1.4\nSigned original fixture\n%%EOF"
def signed(path,signature,part="one"):
    return origin+path+"?part="+part+"&X-Amz-Credential=fixture&X-Amz-Signature="+signature+"&X-Amz-Expires=30"
def edge(path,expiry,hmac="a"*64,app="fixture",acl="/stream/*"):
    from urllib.parse import urlencode
    return origin+path+"?"+urlencode({"app":app,"hdnts":f"st=1~exp={expiry}~acl={acl}~hmac={hmac}"})
def edge_variant(path,expiry,hmac="a"*64,app="fixture",acl="/stream/*"):
    from urllib.parse import urlencode
    return origin+path+"?"+urlencode({"app":app,"hdntl":f"exp={expiry}~acl={acl}~data=hdntl~hmac={hmac}"})
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        path=urlsplit(self.path).path
        query=parse_qs(urlsplit(self.path).query)
        status=200;ctype="text/html"
        if path=="/course/lesson":
            if "authorized=yes" not in self.headers.get("Cookie",""):
                self.send_response(302);self.send_header("Location","/signin");self.end_headers();return
            # A fresh signed address and a similarly named, DIFFERENT selected part.
            body='<title>Lesson</title><h1>Lesson</h1><a download href="'+escape(signed("/document.pdf","fresh"))+'">PDF</a><a download href="'+escape(signed("/document.pdf","different","two"))+'">Other part</a>'
        elif path=="/course/player":
            # Observed media only: no static direct href. Real fetch executes
            # during the bounded source-page revisit.
            import json
            body='<title>Player</title><h1>Player</h1><script>setTimeout(()=>fetch('+json.dumps(signed("/stream.m3u8","fresh"))+'),150)</script>'
        elif path=="/course/edge-variant":
            body='<title>Edge stream</title><h1>Edge stream</h1><iframe src="/course/embedded-player"></iframe>'
        elif path=="/course/denied-variant":
            import json
            url=edge_variant("/stream/denied.m3u8",int(time.time())+3600,"b"*64)
            body='<title>Denied stream</title><h1>Denied stream</h1><a href="'+escape(url)+'">Stream</a><script>fetch('+json.dumps(url)+')</script>'
        elif path=="/stream/denied.m3u8":
            status=403;body=b"Denied"
        elif path in ("/course/edge","/course/embedded-player"):
            import json
            locator=edge_variant if path.endswith("embedded-player") else edge
            body='<title>Edge stream</title><h1>Edge stream</h1><script>setTimeout(()=>fetch('+json.dumps(locator("/stream/edge.m3u8",int(time.time())+3600,"b"*64))+'),150)</script>' 
        elif path=="/stream/edge.m3u8":
            address=origin+self.path
            if locator_expired(address):status=403;body=b"Denied"
            else:body=b"#EXTM3U\n#EXT-X-ENDLIST\n";ctype="application/x-mpegurl"
        elif path=="/course/ambiguous":
            body='<title>Lesson</title><h1>Lesson</h1>'+''.join('<a href="'+escape(signed("/document.pdf",x))+'">PDF</a>' for x in ("fresh","alsofresh"))
        elif path=="/signin":
            body='<title>Sign in</title><h1>Sign in</h1>'
        elif path=="/document.pdf":
            if query.get("X-Amz-Signature")!=["fresh"]:status=403;body=b"Denied"
            else:body=PAYLOAD;ctype="application/pdf"
        elif path=="/stream.m3u8":
            if query.get("X-Amz-Signature")!=["fresh"]:status=403;body=b"Denied"
            else:body=b"#EXTM3U\n#EXT-X-ENDLIST\n";ctype="application/x-mpegurl"
        else:status=404;body="Not found"
        if isinstance(body,str):body=body.encode()
        self.send_response(status);self.send_header("Content-Type",ctype)
        self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
origin=f"http://127.0.0.1:{server.server_port}"
Thread(target=server.serve_forever,daemon=True).start()
try:
    old=signed("/document.pdf","expired")
    fresh=signed("/document.pdf","fresh")
    assert stable_locator(old)==stable_locator(fresh)
    assert choose_fresh_url(old,[fresh,signed("/document.pdf","different","two")])==fresh
    assert choose_fresh_url(old,[fresh,signed("/document.pdf","alsofresh")]) is None
    assert choose_fresh_url(old,[old]) is None
    assert choose_fresh_url(old,[fresh.replace("document.pdf","other.pdf")]) is None
    assert stable_locator(origin+"/document.pdf?token=other&id=1") is None
    assert not authorization_failure(RuntimeError("FFmpeg failed to decode"))
    assert authorization_status(RuntimeError("HTTP Error 403: Forbidden"))==403
    assert safe_observed_referer(origin+"/player")==origin+"/player"
    for unsafe in (origin+"/player?token=secret",origin+"/player#token","https://a:b@example.com","file:///tmp/player","http://example.com\r\nX:yes"):
        assert safe_observed_referer(unsafe) is None
    matched=refresh_evidence(old,[fresh],[{"url":fresh,"status":200,"referer":origin+"/player"}])
    assert matched.evidence=="browser_response" and matched.response_status==200 and matched.referer==origin+"/player"
    assert refresh_evidence(old,[fresh],[{"url":fresh,"status":403}]).evidence=="browser_denied"
    assert refresh_evidence(old,[fresh],[]).evidence=="rendered_link"
    assert refresh_evidence(old,[fresh],[{"url":fresh,"status":200,"referer":origin+"/player"},{"url":fresh,"status":200,"referer":origin+"/other"}]).referer is None
    expired_edge=edge("/stream/edge.m3u8",10)
    fresh_edge=edge("/stream/edge.m3u8",int(time.time())+3600,"b"*64)
    assert locator_expired(expired_edge) and not locator_expired(fresh_edge)
    assert stable_locator(expired_edge)==stable_locator(fresh_edge)
    expired_variant=edge_variant("/stream/edge.m3u8",10)
    fresh_variant=edge_variant("/stream/edge.m3u8",int(time.time())+3600,"b"*64)
    assert locator_expired(expired_variant) and not locator_expired(fresh_variant)
    assert stable_locator(expired_variant)==stable_locator(fresh_variant)
    assert stable_locator(expired_variant)!=stable_locator(expired_edge)
    assert choose_fresh_url(expired_variant,[fresh_variant,fresh_edge])==fresh_variant
    assert choose_fresh_url(expired_variant,[fresh_variant.replace("data%3Dhdntl","data%3Dother")]) is None
    assert choose_fresh_url(expired_variant,[fresh_variant.replace("app=fixture","app=wrong")]) is None
    assert choose_fresh_url(expired_variant,[edge_variant("/stream/edge.m3u8",int(time.time())+3600,"b"*64,acl="/other/*")]) is None
    assert choose_fresh_url(expired_edge,[fresh_edge])==fresh_edge
    assert choose_fresh_url(expired_edge,[edge("/stream/edge.m3u8",20,"c"*64)]) is None
    assert choose_fresh_url(expired_edge,[fresh_edge.replace("app=fixture","app=other")]) is None
    assert choose_fresh_url(expired_edge,[edge("/stream/edge.m3u8",int(time.time())+3600,"b"*64,acl="/different/*")]) is None
    assert stable_locator(expired_edge.replace("hmac%3D"+"a"*64,"hmac%3Dinvalid")) is None
    try:urlopen(expired_edge)
    except HTTPError as exc:assert exc.code==403
    else:raise AssertionError("Expired edge fixture was accepted")
    assert urlopen(fresh_edge).read().startswith(b"#EXTM3U")
    try:urlopen(old)
    except HTTPError as exc:assert authorization_failure(exc)
    else:raise AssertionError("Expired fixture was accepted")
    print("PASS: real HTTP denial fixture and conservative signed locator identity contracts")
    if os.environ.get("IDA_LOCATOR_CONTRACT_HTTP_ONLY")=="1":
        assert urlopen(fresh).read()==PAYLOAD
        print("PASS: real HTTP fresh locator returned exact original PDF bytes; browser portion not run")
        raise SystemExit(0)
    with sync_playwright() as pw:
        executable=os.environ.get("IDA_TEST_BROWSER_EXECUTABLE")
        launch={"headless":True}
        if executable:launch["executable_path"]=executable
        browser=pw.chromium.launch(**launch)
        try:
            context=browser.new_context()
            row=Page(old,"PDF","PDF","","",False,kind="file",source_page=origin+"/course/lesson")
            assert refresh_from_browser(context,row,wait_ms=250) is None
            context.add_cookies([{"name":"authorized","value":"yes","url":origin}])
            got=refresh_from_browser(context,row,wait_ms=250)
            assert got==fresh
            assert urlopen(got).read()==PAYLOAD
            assert not context.pages
            assert refresh_from_browser(context,replace(row,source_page=origin+"/course/ambiguous"),wait_ms=250) is None
            stream=replace(row,url=signed("/stream.m3u8","expired"),kind="media",source_page=origin+"/course/player")
            assert refresh_from_browser(context,stream,wait_ms=1500)==signed("/stream.m3u8","fresh")
            assert not context.pages
            edge_row=replace(stream,url=expired_edge,source_page=origin+"/course/edge")
            observed=refresh_from_browser(context,edge_row,wait_ms=1500)
            assert observed and stable_locator(observed)==stable_locator(expired_edge) and not locator_expired(observed)
            assert urlopen(observed).read().startswith(b"#EXTM3U")
            variant_row=replace(stream,url=expired_variant,source_page=origin+"/course/edge-variant")
            evidence=refresh_from_browser(context,variant_row,wait_ms=1500,details=True)
            assert evidence and stable_locator(evidence.url)==stable_locator(expired_variant)
            assert evidence.evidence=="browser_response" and evidence.response_status==200
            assert evidence.referer==origin+"/course/embedded-player",evidence
            assert not locator_expired(evidence.url) and urlopen(evidence.url).read().startswith(b"#EXTM3U")
            denied_row=replace(variant_row,url=edge_variant("/stream/denied.m3u8",10),source_page=origin+"/course/denied-variant")
            denied=refresh_from_browser(context,denied_row,wait_ms=1500,details=True)
            assert denied and denied.evidence=="browser_denied" and denied.response_status==403
            assert refresh_from_browser(context,denied_row,wait_ms=1500) is None
            assert not context.pages
            assert refresh_from_browser(context,row,stopped=lambda:True) is None
        finally:browser.close()
    print("PASS: real 403, refreshed same-source signed PDF exact bytes, authenticated page, observed media, ambiguity and logout rejection")
finally:
    server.shutdown();server.server_close()

"""Exercise production Scrapy and Playwright on a real, session-gated JS site."""
import json,os,subprocess,tempfile,threading,time,socket,urllib.request
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from research.ida_dynamic_fixture import PAGES
from phase1.controller import discover
from phase1.dynamic_navigation import replay_sync
from phase1.readiness import wait_sync
from phase1.scrapy_discovery import RouteFingerprinter
from scrapy import Request
from phase1.metadata import extract
from phase1.scope import access_problem

def main():
    assert "HTTP 403" in access_problem("https://a.test/course","https://a.test/course",403)
    assert "unavailable" in access_problem("https://a.test/course","https://a.test/course",404)
    assert "sign-in" in access_problem("https://a.test/course","https://a.test/signin",200)
    assert "sign-in" in access_problem("https://a.test/course","https://a.test/course",200,True)
    assert not access_problem("https://a.test/course","https://a.test/account",200)
    fp=RouteFingerprinter()
    assert fp.fingerprint(Request("http://example.test/#/one"))!=fp.fingerprint(Request("http://example.test/#/two"))
    assert fp.fingerprint(Request("http://example.test/#one"))==fp.fingerprint(Request("http://example.test/#two"))
    requests=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            path=urlsplit(self.path).path
            authorized="fixture_session=authorized" in self.headers.get("Cookie","")
            requests.append((path,authorized))
            if path=="/signin":
                self.send_response(200);self.send_header("Set-Cookie","fixture_session=authorized; Path=/")
                body=b"<title>Signed in</title><h1>Signed in</h1>"
            elif path in PAGES and authorized:
                self.send_response(200);body=PAGES[path].encode()
            else:
                self.send_response(403);body=b"Forbidden"
            self.send_header("Content-Type","text/html");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    origin=f"http://127.0.0.1:{server.server_port}"
    try:
        with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
            with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
            proc=subprocess.Popen([pw.chromium.executable_path,"--headless=new","--no-sandbox","--disable-dev-shm-usage",
                f"--remote-debugging-port={port}",f"--user-data-dir={tmp}","about:blank"],
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version",timeout=1) as r:ep=json.load(r)["webSocketDebuggerUrl"]
                        break
                    except Exception:time.sleep(.1)
                else:raise RuntimeError("Chromium CDP unavailable")
                browser=pw.chromium.connect_over_cdp(ep);context=browser.contexts[0]
                page=context.new_page();page.goto(origin+"/signin")
                assert any(c["name"]=="fixture_session" for c in context.cookies())
                events=[]
                rows,issues=discover(origin+"/dynamic/index",origin+"/dynamic/",ep,diagnostic=events.append,max_pages=20,max_depth=5)
                actual={p.url:p for p in rows}
                expected={origin+"/dynamic/"+p for p in ("index","index#/first","index#/second","guide","last")}
                output=Path(os.environ.get("IDA_DYNAMIC_PROOF_OUTPUT","ida-dynamic-proof"));output.mkdir(parents=True,exist_ok=True)
                (output/"discovery.json").write_text(json.dumps({"expected":sorted(expected),"actual":sorted(actual),"issues":issues,"events":events,"requests":requests},indent=2),encoding="utf-8")
                assert set(actual)==expected,(set(actual),expected,issues,events[-10:])
                assert not issues,issues
                assert sum(p=="/dynamic/index" for p,_ in requests)==3,requests
                root=actual[origin+"/dynamic/index"]
                assert root.navigation_actions==["Load more","Load more"],root.navigation_actions
                assert actual[origin+"/dynamic/index#/first"].heading=="First SPA lesson"
                assert actual[origin+"/dynamic/index#/second"].heading=="Second SPA lesson"
                assert len([e for e in events if e.get("event")=="dynamic_navigation" and e["status"]=="expanded"])==2
                page.goto(root.url);wait_sync(page,root.url)
                replayed=replay_sync(page,root.navigation_actions)
                assert "Disclosed guide" in replayed and "Second SPA lesson" in replayed
                assert extract(replayed,root.url).heading==root.heading
                assert not any("forbidden" in p for p,_ in requests),requests
                assert all(ok for p,ok in requests if p in PAGES),requests
                output=Path(os.environ.get("IDA_DYNAMIC_PROOF_OUTPUT","ida-dynamic-proof"));output.mkdir(parents=True,exist_ok=True)
                (output/"replayed.html").write_text(replayed,encoding="utf-8")
                report={"passed":True,"actual":[{"url":p.url,"heading":p.heading,"actions":p.navigation_actions} for p in rows],
                        "issues":issues,"requests":requests,"events":events}
                (output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
                print("IDA_DYNAMIC_NAVIGATION_PASS",json.dumps(report,default=str),flush=True)
                browser.close()
            finally:
                proc.terminate();proc.wait(timeout=20)
    finally:server.shutdown();server.server_close();thread.join(timeout=4)

if __name__=="__main__":main()

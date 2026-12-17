"""Real Requests streaming with browser-shaped cookies; no mocks or browser engine."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
from phase1.streaming import stream_original
DATA=b"%PDF-1.4\n"+bytes(range(256))*16384+b"\n%%EOF\n"
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=="/secure/blob" and "session=allowed" not in self.headers.get("Cookie",""):
            self.send_response(403);self.end_headers();return
        if self.path=="/login":
            data=b"<html>Unauthorized</html>";kind="text/html"
        else:
            data=DATA;kind="application/pdf"
        self.send_response(200);self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(data)));self.end_headers()
        for i in range(0,len(data),65536):self.wfile.write(data[i:i+65536])
server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
origin=f"http://127.0.0.1:{server.server_port}"
cookies=[{"name":"session","value":"allowed","domain":"127.0.0.1","path":"/secure",
          "secure":False,"expires":-1,"httpOnly":True}]
try:
    with TemporaryDirectory() as root:
        p=Path(root)/"document.pdf"
        try:stream_original(origin+"/secure/blob",p)
        except Exception:pass
        else:raise AssertionError("Protected file was accessible without browser session cookie")
        assert not p.exists() and not list(Path(root).glob("*.partial"))
        result=stream_original(origin+"/secure/blob",p,cookies,origin+"/learn")
        assert result["bytes"]==len(DATA) and p.read_bytes()==DATA
        assert sha256(p.read_bytes()).digest()==sha256(DATA).digest()
        assert not list(Path(root).glob("*.partial"))
        q=Path(root)/"invalid.pdf"
        try:stream_original(origin+"/login",q)
        except ValueError as exc:assert "HTML" in str(exc)
        else:raise AssertionError("HTML login page accepted as original file")
        assert not q.exists() and not list(Path(root).glob("*.partial"))
        z=Path(root)/"cancelled.pdf"
        try:stream_original(origin+"/secure/blob",z,cookies,stopped=lambda:True)
        except RuntimeError:pass
        else:raise AssertionError("Stopped transfer completed")
        assert not z.exists() and not list(Path(root).glob("*.partial"))
    print("IDA_STREAM_PASS authenticated 4MB exact bytes, denied no-cookie, HTML rejection, cancellation and atomic cleanup")
finally:server.shutdown()

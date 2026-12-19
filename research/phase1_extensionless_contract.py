"""Exercise actual HTTP original transfer and receipt promotion without a browser."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path,PurePosixPath
from tempfile import TemporaryDirectory
from threading import Thread
from phase1.metadata import Page
from phase1.file_output import reconcile_original_target,provisional_file_type
from phase1.streaming import stream_original
from phase1.receipt import Receipt

PDF=b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n%%EOF\n"
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type","application/pdf")
        self.send_header("Content-Length",str(len(PDF)))
        self.end_headers()
        self.wfile.write(PDF)
server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
Thread(target=server.serve_forever,daemon=True).start()
try:
    with TemporaryDirectory() as temp:
        folder=Path(temp)
        p=Page(f"http://127.0.0.1:{server.server_port}/certificate/123","Download","Download","","",False,kind="file")
        rel=PurePosixPath("Download.bin");preview=folder/rel
        assert provisional_file_type(p,preview)
        # Simulate an existing unrelated PDF. Must not overwrite it.
        existing=folder/"Download.pdf";existing.write_bytes(b"unrelated")
        result=stream_original(p.url,preview,resolve_target=lambda path,mime,disp:reconcile_original_target(p,path,mime,disp))
        actual=Path(result["output_path"])
        assert actual.name=="Download (2).pdf" and actual.read_bytes()==PDF
        assert existing.read_bytes()==b"unrelated" and not preview.exists()
        real=PurePosixPath(actual.relative_to(folder).as_posix())
        Receipt(folder).record(real,p,provisional_path=rel)
        assert Receipt(folder).promoted_path(rel,p)==real
        assert Receipt(folder).promoted_path(PurePosixPath("Different.bin"),p) is None
        # A separate resource planned to the same verified extension is reserved.
        reserved=folder/"New.pdf"
        assert reconcile_original_target(p,folder/"New.bin","application/pdf",reserved=[reserved]).name=="New (2).pdf"
        assert reconcile_original_target(p,folder/"Other.bin","application/octet-stream").suffix==".bin"
        actual.write_bytes(b"changed")
        assert Receipt(folder).promoted_path(rel,p) is None
finally:server.shutdown();server.server_close()
print("PASS: exact extensionless HTTP PDF transfer, verified path receipt, collision preservation, opaque fallback and corrupted receipt rejection")

"""Isolated native yt-dlp subtitle assembly proof. No IDA production adapter."""
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit
from yt_dlp import YoutubeDL
from yt_dlp.downloader.hls import HlsFD
import json,re

MANIFEST=b"""#EXTM3U
#EXT-X-VERSION:3
#EXT-X-TARGETDURATION:2
#EXT-X-MEDIA-SEQUENCE:0
#EXTINF:2.0,
one.vtt
#EXTINF:2.0,
two.vtt
#EXT-X-ENDLIST
"""
ONE=b"""WEBVTT
X-TIMESTAMP-MAP=LOCAL:00:00:00.000,MPEGTS:0

00:00:00.200 --> 00:00:00.900
Alpha

00:00:01.500 --> 00:00:02.500
Spanning

"""
TWO=b"""WEBVTT
X-TIMESTAMP-MAP=LOCAL:00:00:01.000,MPEGTS:180000

00:00:00.500 --> 00:00:01.500
Spanning

00:00:01.600 --> 00:00:02.000
Beta

"""
requests=[]
class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        path=urlsplit(self.path).path
        requests.append(path)
        mapping={"/textstream_en.m3u8":(MANIFEST,"application/x-mpegurl"),
                 "/one.vtt":(ONE,"text/vtt"),"/two.vtt":(TWO,"text/vtt"),
                 "/missing.m3u8":(MANIFEST.replace(b"two.vtt",b"absent.vtt"),"application/x-mpegurl"),
                 "/live.m3u8":(MANIFEST.replace(b"#EXT-X-ENDLIST",b""),"application/x-mpegurl")}
        # Native engine must carry the supplied authorized session and referer.
        if "authorized=yes" not in self.headers.get("Cookie","") or self.headers.get("Referer")!=self.server.origin+"/lesson":
            self.send_error(403);return
        if path not in mapping:self.send_error(404);return
        body,ctype=mapping[path]
        self.send_response(200);self.send_header("Content-Type",ctype)
        self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
server=ThreadingHTTPServer(("127.0.0.1",0),Fixture)
server.origin=f"http://127.0.0.1:{server.server_port}"
Thread(target=server.serve_forever,daemon=True).start()
def download(path,dest,cookiefile):
    settings={"quiet":True,"no_warnings":False,"cookiefile":str(cookiefile),
              "skip_unavailable_fragments":False,"fragment_retries":0,"retries":0,
              "http_headers":{"Referer":server.origin+"/lesson"}}
    info={"id":"native-subtitle-fixture","title":"Synthetic captions","url":server.origin+path,
          "ext":"vtt","protocol":"m3u8_native","http_headers":settings["http_headers"]}
    with YoutubeDL(settings) as handle:
        return HlsFD(handle,settings).download(str(dest),info)
try:
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        cookiefile=folder/"session.cookies"
        cookiefile.write_text("# Netscape HTTP Cookie File\n127.0.0.1\tFALSE\t/\tFALSE\t0\tauthorized\tyes\n",encoding="utf-8")
        result=folder/"assembled.vtt"
        print("native result",download("/textstream_en.m3u8",result,cookiefile))
        assert result.is_file()
        content=result.read_text(encoding="utf8")
        print(content)
        assert content.count("WEBVTT")==1
        assert content.count("Spanning")==1
        assert content.count("Alpha")==1 and content.count("Beta")==1
        hands=re.findall(r"(\d{2}:\d{2}:\d{2}\.\d{3}) --> (\d{2}:\d{2}:\d{2}\.\d{3})\s*([^\n]+)",content)
        expected=[("00:00:00.200","00:00:00.900","Alpha"),("00:00:01.500","00:00:02.500","Spanning"),("00:00:02.600","00:00:03.000","Beta")]
        assert hands==expected,(hands,expected)
        assert requests==["/textstream_en.m3u8","/one.vtt","/two.vtt"],requests
        missing=folder/"missing.vtt"
        try:download("/missing.m3u8",missing,cookiefile)
        except Exception as error:print("Missing segment rejected:",type(error).__name__,str(error)[:150])
        assert not missing.exists(),"Missing segment promoted incomplete file"
        # Exact IDA production adapter uses the same pinned native engine,
        # with bounded preflight, original authorized cookies and output guard.
        from phase1.captions import acquire_captions
        cookies=[{"name":"authorized","value":"yes","domain":"127.0.0.1","path":"/","secure":False,"expires":-1}]
        headers={"Referer":server.origin+"/lesson"}
        actual=folder/"production.vtt"
        record=acquire_captions(server.origin+"/textstream_en.m3u8",actual,
                                http_headers=headers,browser_cookies=cookies)
        assert record["cue_count"]==3 and actual.read_bytes()==result.read_bytes()
        assert record["format"]=="webvtt"
        for name in ("missing","live"):
            failed=folder/(name+"-production.vtt")
            try:acquire_captions(server.origin+"/"+name+".m3u8",failed,http_headers=headers,browser_cookies=cookies)
            except Exception as error:print("Production rejection",name,type(error).__name__,str(error)[:120])
            else:raise AssertionError(name+" should fail")
            assert not failed.exists()
        before=actual.read_bytes()
        try:acquire_captions(server.origin+"/textstream_en.m3u8",actual,http_headers=headers,browser_cookies=cookies)
        except FileExistsError:pass
        else:raise AssertionError("Existing file accepted")
        assert actual.read_bytes()==before
        aborted=folder/"aborted.vtt"
        try:acquire_captions(server.origin+"/textstream_en.m3u8",aborted,stopped=lambda:True,http_headers=headers,browser_cookies=cookies)
        except RuntimeError:pass
        else:raise AssertionError("Stopped capture accepted")
        assert not aborted.exists()
        Path("caption-native-proof.vtt").write_bytes(actual.read_bytes())
        proof={"passed":True,"production_adapter":True,"cue_times":hands,"deduplicated_overlap":True,
               "authorized_session":True,"missing_segment_rejected":True,"native_engine":"yt-dlp HlsFD"}
        Path("caption-native-proof.json").write_text(json.dumps(proof,indent=2),encoding="utf8")
        print("IDA_NATIVE_CAPTION_PROOF_PASS",json.dumps(proof))
finally:
    server.shutdown();server.server_close()

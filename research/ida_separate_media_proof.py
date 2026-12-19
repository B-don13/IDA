"""Exact production media adapter against a finite, two-track DASH fixture.

An authenticated synthetic HTTP origin requires the ordinary authorized cookie
and originating lesson Referer on the manifest and each segment. The fixture
has no combined representation; a video-only or audio-only file is a failure.
No external provider, DRM, account, or user content is involved.
"""
import json
import os
import re
import subprocess
import threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit


def build_fixture(ffmpeg, directory):
    target=Path(directory)/"streams";target.mkdir(parents=True,exist_ok=True)
    mpd=target/"manifest.mpd"
    cmd=[str(ffmpeg),"-hide_banner","-nostdin","-loglevel","error","-y",
         "-f","lavfi","-i","testsrc2=size=128x96:rate=8",
         "-f","lavfi","-i","sine=frequency=650:sample_rate=44100",
         "-t","3","-c:v","libx264","-pix_fmt","yuv420p","-g","8","-keyint_min","8","-sc_threshold","0",
         "-c:a","aac","-b:a","48k","-f","dash","-seg_duration","1","-use_template","1","-use_timeline","0",
         "-adaptation_sets","id=0,streams=v id=1,streams=a",mpd.name]
    # Use a relative output URL in the fixture directory. FFmpeg's DASH
    # muxer derives segment paths from that URL; a Windows absolute path
    # containing backslashes can publish a valid MPD but write segments
    # elsewhere. Validate the exact manifest init names before HTTP tests.
    subprocess.run(cmd,cwd=target,check=True,timeout=45)
    from xml.etree import ElementTree as ET
    root=ET.parse(mpd).getroot();ns={"m":"urn:mpeg:dash:schema:mpd:2011"}
    sets=root.findall(".//m:AdaptationSet",ns)
    assert len(sets)==2 and {s.get("contentType") for s in sets}=={"audio","video"}
    names=sorted(p.name for p in target.iterdir())
    for aset in sets:
        for rep in aset.findall("m:Representation",ns):
            template=rep.find("m:SegmentTemplate",ns)
            if template is None:template=aset.find("m:SegmentTemplate",ns)
            assert template is not None, names
            rid=rep.get("id")
            init=template.get("initialization").replace("$RepresentationID$",rid)
            assert (target/init).is_file(), {"missing_init":init,"files":names,"manifest":mpd.read_text()}
            prefix=template.get("media").replace("$RepresentationID$",rid).split("$Number",1)[0]
            assert any(n.startswith(prefix) for n in names), {"missing_media_prefix":prefix,"files":names}
    return mpd


def main():
    import imageio_ffmpeg
    from phase1.media import acquire_stream
    out=Path(os.environ.get("IDA_MEDIA_PROOF_OUTPUT","ida-separate-media-evidence"));out.mkdir(parents=True,exist_ok=True)
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
    with TemporaryDirectory() as temp:
        mpd=build_fixture(ffmpeg,temp)
        (out/"fixture-manifest.mpd").write_bytes(mpd.read_bytes())
        (out/"fixture-files.json").write_text(json.dumps(sorted(p.name for p in mpd.parent.iterdir()),indent=2),encoding="utf-8")
        requests=[]
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self,*args,**kwargs):super().__init__(*args,directory=temp,**kwargs)
            def log_message(self,*args):pass
            def do_GET(self):
                path=urlsplit(self.path).path
                allowed=("ida_proof=authorized" in self.headers.get("Cookie","") and
                         self.headers.get("Referer")==origin+"/lesson")
                requests.append({"path":path,"authorized":allowed,"fixture_file_exists":Path(self.translate_path(path)).is_file()})
                if not allowed:self.send_error(403,"Authorized fixture session required");return
                return super().do_GET()
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        origin=f"http://127.0.0.1:{server.server_port}"
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        dest=out/"separate-audio-video.mp4"
        dest.unlink(missing_ok=True)
        try:
            result=acquire_stream(origin+"/streams/manifest.mpd",dest,
                http_headers={"Referer":origin+"/lesson"},
                browser_cookies=[{"domain":"127.0.0.1","path":"/","name":"ida_proof","value":"authorized","expires":-1,"secure":False,"httpOnly":True}])
            decoded=subprocess.run([ffmpeg,"-hide_banner","-nostdin","-i",str(dest),"-f","null",os.devnull],capture_output=True,text=True,timeout=45)
            assert decoded.returncode==0 and "Audio:" in decoded.stderr and "Video:" in decoded.stderr,decoded.stderr[-1500:]
            elapsed=re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)",decoded.stderr)
            assert elapsed and 2.8<=int(elapsed[1])*3600+int(elapsed[2])*60+float(elapsed[3])<=3.5,decoded.stderr[-1500:]
            assert result["audio"] and result["video"] and result["assembled"]
            assert requests and all(r["authorized"] for r in requests)
            assert any("chunk-stream0" in r["path"] for r in requests) and any("chunk-stream1" in r["path"] for r in requests)
            report={"passed":True,"result":result,"requests":requests,"actual_duration_seconds":float(elapsed[3]),"separate_adaptations":2}
            (out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
            print("IDA_SEPARATE_MEDIA_PASS",json.dumps(report),flush=True)
        except Exception as error:
            (out/"report.json").write_text(json.dumps({"passed":False,"error":str(error),"requests":requests},indent=2),encoding="utf-8")
            raise
        finally:server.shutdown();server.server_close();thread.join(timeout=4)


if __name__=="__main__":main()

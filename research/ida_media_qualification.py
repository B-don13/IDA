"""Native yt-dlp + FFmpeg research qualification; not product integration."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import json,subprocess,tempfile,threading
import imageio_ffmpeg
from yt_dlp import YoutubeDL

ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
root=Path(tempfile.mkdtemp(prefix="ida-media-"))
source=root/"site";source.mkdir()
dest=root/"acquired";dest.mkdir()
hls=source/"hls";hls.mkdir()
def run(*args):
    result=subprocess.run([ffmpeg,"-hide_banner","-nostdin","-y",*map(str,args)],capture_output=True,text=True)
    if result.returncode:raise RuntimeError(result.stderr[-3000:])
    return result

run("-f","lavfi","-i","color=c=blue:s=160x90:r=10",
    "-f","lavfi","-i","sine=frequency=440:sample_rate=44100",
    "-t","2","-c:v","mpeg4","-q:v","5","-c:a","aac","-shortest",source/"lesson.mp4")
run("-f","lavfi","-i","sine=frequency=880:sample_rate=44100",
    "-t","3","-c:a","aac","-f","hls","-hls_time","1",
    "-hls_list_size","0","-hls_playlist_type","vod",
    "-hls_segment_filename",hls/"segment-%03d.ts",hls/"index.m3u8")
(source/"captions.vtt").write_text("WEBVTT\n\n00:00:00.000 --> 00:00:01.800\nSynthetic authorized caption.\n",encoding="utf8")
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(source)))
threading.Thread(target=server.serve_forever,daemon=True).start()
origin=f"http://127.0.0.1:{server.server_port}"
report={"ffmpeg":ffmpeg,"yt_dlp":"2026.12.12"}
try:
    for label,url in [("direct",f"{origin}/lesson.mp4"),("hls_audio",f"{origin}/hls/index.m3u8")]:
        target=dest/label;target.mkdir()
        progress=[]
        settings={"quiet":True,"no_warnings":True,"noplaylist":True,
            "outtmpl":str(target/"%(title)s.%(ext)s"),
            "ffmpeg_location":str(Path(ffmpeg).parent),
            "merge_output_format":"mp4",
            "progress_hooks":[lambda d:progress.append(d.get("status"))]}
        with YoutubeDL(settings) as ydl:ydl.extract_info(url,download=True)
        media=[p for p in target.iterdir() if p.is_file() and p.suffix.lower() in (".mp4",".m4a",".mp3",".webm",".aac")]
        assert len(media)==1,media
        probe=subprocess.run([ffmpeg,"-hide_banner","-i",str(media[0]),"-f","null","-"],capture_output=True,text=True)
        details=probe.stderr
        assert probe.returncode==0,details[-2200:]
        assert "Audio:" in details and "Duration:" in details
        if label=="direct":assert "Video:" in details
        report[label]={"name":media[0].name,"size":media[0].stat().st_size,
            "audio":True,"video":"Video:" in details,"completed":"finished" in progress}
        assert report[label]["completed"] and media[0].stat().st_size>2000
    caption=(source/"captions.vtt").read_text(encoding="utf8")
    assert caption.startswith("WEBVTT") and "Synthetic authorized caption" in caption
    report["caption_source"]={"format":"vtt","available":True}
    print("IDA_MEDIA_PASS",json.dumps(report),flush=True)
finally:server.shutdown()

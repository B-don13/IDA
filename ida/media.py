"""Ordinary non-DRM media acquisition; run worker independently of Qt/browser."""
from pathlib import Path
import os,sys,json,subprocess,shutil,time,tempfile,signal
from http.cookiejar import Cookie

def executable(name):
    bundled=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))/"media-bin"/(name+(".exe" if os.name=="nt" else ""))
    return str(bundled) if bundled.is_file() else shutil.which(name)

def tools_available():
    return bool(executable("ffmpeg") and executable("ffprobe"))

def validate(path,stop,expected="video",duration=None):
    ffprobe=executable("ffprobe");ffmpeg=executable("ffmpeg")
    if not ffprobe or not ffmpeg:raise RuntimeError("FFmpeg and FFprobe are required for media validation")
    raw=subprocess.check_output([ffprobe,"-v","error","-show_streams","-show_format","-of","json",str(path)],stderr=subprocess.DEVNULL,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
    data=json.loads(raw);streams={s["codec_type"] for s in data["streams"]};seconds=float(data["format"].get("duration",0))
    if expected not in streams or seconds<=0:raise RuntimeError("Media lacks the expected playable track or duration")
    if duration and abs(seconds-duration)>max(2,duration*.03):raise RuntimeError("Media duration differs from observed source")
    run([ffmpeg,"-nostdin","-v","error","-xerror","-i",str(path),"-map","0:v?","-map","0:a?","-f","null","-"],stop)
    return {"tracks":sorted(streams),"duration":seconds,"assembled":False}

def run(cmd,stop,payload=None,progress=None):
    flags=(subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_NO_WINDOW) if os.name=="nt" else 0
    with tempfile.TemporaryFile() as result:
        process=subprocess.Popen(cmd,stdin=subprocess.PIPE if payload is not None else subprocess.DEVNULL,stdout=result,stderr=subprocess.DEVNULL,creationflags=flags,start_new_session=os.name!="nt")
        try:
            if payload is not None:
                process.stdin.write(json.dumps(payload).encode("utf-8"));process.stdin.close()
            start=last=time.monotonic()
            while process.poll() is None:
                if stop.wait(.15):raise InterruptedError("Cancelled media operation")
                now=time.monotonic()
                if progress and now-last>=2:progress(now-start);last=now
            if process.returncode:raise RuntimeError("Media processing failed; unsupported, unavailable or incomplete stream")
            result.seek(0);return result.read().decode("utf-8","replace")
        finally:
            if process.poll() is None:
                if os.name=="nt":
                    subprocess.run(["taskkill","/PID",str(process.pid),"/T","/F"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
                else:
                    try:os.killpg(process.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                process.wait(timeout=15)

def assemble(url,part,cookies,referer,useragent,stop,quality="best",progress=None):
    if not tools_available():raise RuntimeError("FFmpeg runtime missing")
    with tempfile.TemporaryDirectory(prefix="ida-media-",dir=part.parent) as tmp:
        cmd=[str(Path(sys.executable).with_name("IDA-worker.exe")),"--media-worker"] if getattr(sys,"frozen",False) else [sys.executable,"-m","ida.media"]
        result=json.loads(run(cmd,stop,{"url":url,"tmp":tmp,"cookies":cookies,"referer":referer,"useragent":useragent,"quality":quality},progress))
        output=Path(tmp)/result["file"]
        if not output.is_file():raise RuntimeError("Media engine produced no complete file")
        shutil.move(output,part)
        info=validate(part,stop,result["expected"],result.get("duration"))
        if result.get("audio") and "audio" not in info["tracks"]:raise RuntimeError("Expected audio track absent")
        info["assembled"]=True
        return info

def worker():
    from yt_dlp import YoutubeDL
    job=json.load(sys.stdin);tmp=Path(job["tmp"])
    class Quiet:
        def debug(self,msg):pass
        def warning(self,msg):pass
        def error(self,msg):pass
    headers={"User-Agent":job["useragent"]}
    if job["referer"]:headers["Referer"]=job["referer"]
    # Restrict to ordinary supported manifest downloads. No DRM flags or bypass.
    height={"best":"","720p":"[height<=720]","480p":"[height<=480]"}[job["quality"]]
    options={"quiet":True,"no_warnings":True,"logger":Quiet(),"noplaylist":True,"outtmpl":str(tmp/"output.%(ext)s"),
        "format":"bestvideo"+height+"+bestaudio/best"+height+"/bestaudio",
        "merge_output_format":"mp4","postprocessors":[{"key":"FFmpegVideoRemuxer","preferedformat":"mp4"}],
        "retries":2,"fragment_retries":2,"skip_unavailable_fragments":False,"socket_timeout":30,
        "http_headers":headers,"ffmpeg_location":str(Path(executable("ffmpeg")).parent)}
    with YoutubeDL(options) as ydl:
        for c in job["cookies"]:
            domain=c["domain"];expiry=int(c["expires"]) if c["expires"]>0 else None
            ydl.cookiejar.set_cookie(Cookie(0,c["name"],c["value"],None,False,domain,domain.startswith("."),domain.startswith("."),c["path"],True,c["secure"],expiry,expiry is None,None,None,{},False))
        info=ydl.extract_info(job["url"],download=False)
        if info.get("has_drm") or any(x.get("has_drm") for x in info.get("requested_formats",[])):raise RuntimeError("Protected media unsupported")
        selected=info.get("requested_formats") or [info]
        video=any(x.get("vcodec") not in (None,"none") for x in selected)
        audio=any(x.get("acodec") not in (None,"none") for x in selected)
        ydl.download([job["url"]])
    output=tmp/"output.mp4"
    if not output.exists():raise RuntimeError("No MP4 output")
    print(json.dumps({"file":output.name,"expected":"video" if video else "audio","audio":audio,"duration":info.get("duration")}))
    return 0

if __name__=="__main__":
    try:raise SystemExit(worker())
    except Exception:raise SystemExit(1)

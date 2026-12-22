"""Native yt-dlp and FFmpeg adapter for supported non-DRM manifests.

yt-dlp owns extraction/fragment downloading/remuxing; FFmpeg owns decoding.
IDA only selects an existing specialist, validates its finished output, and
promotes it to the user's ordinary destination without overwriting files.
"""
import os,time
from .media_workspace import media_workspace,run_media_process,promote_media
from urllib.parse import urlsplit
from pathlib import Path
from yt_dlp import YoutubeDL
import imageio_ffmpeg

def write_session_cookiefile(destination,cookies):
    """Only cookies already scoped by Playwright to the requested URL.

    yt-dlp uses its native Netscape cookie jar for domain/path handling and
    segment requests; never inject a globally forwarded Cookie header.
    """
    destination=Path(destination)
    lines=["# Netscape HTTP Cookie File"]
    for c in cookies or []:
        domain=str(c.get("domain","")).strip()
        path=str(c.get("path","/")).strip()
        name=str(c.get("name",""))
        value=str(c.get("value",""))
        if not domain or not name or any(x in domain+path+name+value for x in "\t\r\n"):
            continue
        expiry=int(c.get("expires",-1))
        secure="TRUE" if c.get("secure") else "FALSE"
        includes_subdomains="TRUE" if domain.startswith(".") else "FALSE"
        hostname=domain
        if c.get("httpOnly"):hostname="#HttpOnly_"+domain
        lines.append("\t".join((hostname,includes_subdomains,path or "/",secure,
                                 str(max(expiry,0)),name,value)))
    destination.write_text("\n".join(lines)+"\n",encoding="utf-8")
    return destination

def validate_video(path,stopped=lambda:False):
    """Validate a preferred video before suppressing available alternatives."""
    ffmpeg=str(imageio_ffmpeg.get_ffmpeg_exe())
    r=run_media_process([ffmpeg,"-hide_banner","-nostdin","-xerror","-i",str(path),"-f","null",os.devnull],stopped)
    if r.returncode or "Duration:" not in r.stderr or "Video:" not in r.stderr:
        raise ValueError("Preferred resource is not a completely decodable video")
    return True

def acquire_stream(url,dest,progress=lambda message:None,stopped=lambda:False,http_headers=None,browser_cookies=None,require_video=False):
    dest=Path(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    ffmpeg=Path(imageio_ffmpeg.get_ffmpeg_exe())
    with media_workspace(dest.parent,".ida-media-",progress) as folder:
        last_update=0.0
        def hook(data):
            nonlocal last_update
            if stopped():raise RuntimeError("Media acquisition stopped by user")
            if data.get("status")=="downloading":
                now=time.monotonic()
                if now-last_update<.25:return
                last_update=now
                downloaded=data.get("downloaded_bytes",0)
                total=data.get("total_bytes") or data.get("total_bytes_estimate")
                progress("yt-dlp downloading "+str(downloaded)+(("/"+str(total)) if total else "")+" bytes")
            elif data.get("status")=="finished":progress("yt-dlp stream downloaded; verifying media")
        settings={"quiet":True,"no_warnings":True,"noplaylist":True,
                  "outtmpl":str(folder/"output.%(ext)s"),
                  # imageio-ffmpeg ships a versioned, platform-specific file
                  # name rather than a directory containing bare ffmpeg.exe.
                  # yt-dlp accepts the actual executable path; its directory
                  # lookup cannot reliably find the bundled binary for merging.
                  "ffmpeg_location":str(ffmpeg),
                  "merge_output_format":"mp4",
                  "progress_hooks":[hook],
                  "skip_unavailable_fragments":False,"fragment_retries":2,"retries":2,"socket_timeout":35}
        if http_headers:settings["http_headers"]=http_headers
        if browser_cookies:
            settings["cookiefile"]=str(write_session_cookiefile(folder/"session.cookies",browser_cookies))
        with YoutubeDL(settings) as ydl:
            ydl.extract_info(url,download=True)
        candidates=[p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in (".mp4",".m4a",".mp3",".webm",".aac",".mkv")]
        if len(candidates)!=1:
            raise ValueError("yt-dlp did not produce one recognized playable output: "+repr([p.name for p in candidates]))
        result=candidates[0]
        if result.suffix.lower()!=dest.suffix.lower():
            remux=folder/("assembled"+dest.suffix)
            r=run_media_process([str(ffmpeg),"-hide_banner","-nostdin","-y","-i",str(result),"-c","copy",str(remux)],stopped)
            if r.returncode:raise ValueError("FFmpeg could not remux output: "+r.stderr[-850:])
            result=remux
        r=run_media_process([str(ffmpeg),"-hide_banner","-nostdin","-xerror","-i",str(result),"-f","null",os.devnull],stopped)
        if r.returncode or "Duration:" not in r.stderr or not ("Audio:" in r.stderr or "Video:" in r.stderr) or (require_video and "Video:" not in r.stderr):
            raise ValueError("FFmpeg could not validate downloaded media: "+r.stderr[-900:])
        promote_media(result,dest,stopped)
        return {"bytes":dest.stat().st_size,"assembled":True,
                "audio":"Audio:" in r.stderr,"video":"Video:" in r.stderr}


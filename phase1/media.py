"""Native yt-dlp and FFmpeg adapter for supported non-DRM manifests.

yt-dlp owns extraction/fragment downloading/remuxing; FFmpeg owns decoding.
IDA only selects an existing specialist, validates its finished output, and
promotes it to the user's ordinary destination without overwriting files.
"""
import os,subprocess,tempfile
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

def acquire_stream(url,dest,progress=lambda message:None,stopped=lambda:False,http_headers=None,browser_cookies=None):
    dest=Path(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    ffmpeg=Path(imageio_ffmpeg.get_ffmpeg_exe())
    with tempfile.TemporaryDirectory(prefix=".ida-media-",dir=dest.parent) as work:
        folder=Path(work)
        def hook(data):
            if stopped():raise RuntimeError("Media acquisition stopped by user")
            if data.get("status")=="downloading":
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
                  "progress_hooks":[hook]}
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
            r=subprocess.run([str(ffmpeg),"-hide_banner","-nostdin","-y","-i",str(result),"-c","copy",str(remux)],
                             capture_output=True,text=True)
            if r.returncode:raise ValueError("FFmpeg could not remux output: "+r.stderr[-850:])
            result=remux
        r=subprocess.run([str(ffmpeg),"-hide_banner","-nostdin","-i",str(result),"-f","null",os.devnull],
                         capture_output=True,text=True)
        if r.returncode or "Duration:" not in r.stderr or not ("Audio:" in r.stderr or "Video:" in r.stderr):
            raise ValueError("FFmpeg could not validate downloaded media: "+r.stderr[-900:])
        if dest.exists():raise FileExistsError("Destination exists; will not overwrite a media file")
        if os.name=="nt":os.rename(result,dest)
        else:os.link(result,dest)
        return {"bytes":dest.stat().st_size,"assembled":True,
                "audio":"Audio:" in r.stderr,"video":"Video:" in r.stderr}


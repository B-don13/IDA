"""Native yt-dlp HLS WebVTT assembly for explicit finite text playlists.

The existing specialist owns manifest segment traversal and WebVTT timestamp
mapping/deduplication. IDA verifies the completed cue file and promotes it
atomically, preserving the original selected resource and receipt identity.
"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from yt_dlp import YoutubeDL,webvtt
from yt_dlp.downloader.hls import HlsFD
from yt_dlp.networking import Request
from .media import write_session_cookiefile

def acquire_captions(url,dest,progress=lambda message:None,stopped=lambda:False,
                     http_headers=None,browser_cookies=None):
    dest=Path(dest)
    if dest.suffix.lower()!=".vtt":raise ValueError("Caption playlist requires a .vtt output")
    if dest.exists():raise FileExistsError("Destination exists; will not overwrite captions")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix=".ida-caption-",dir=dest.parent) as work:
        folder=Path(work);target=folder/"assembled.vtt"
        def check_stop():
            if stopped():raise RuntimeError("Caption acquisition stopped by user")
        def hook(data):
            check_stop()
            if data.get("status")=="downloading":
                progress("Assembling subtitle segments using yt-dlp")
        settings={"quiet":True,"no_warnings":True,"noplaylist":True,
                  "skip_unavailable_fragments":False,"fragment_retries":2,
                  "retries":2,"socket_timeout":35}
        if http_headers:settings["http_headers"]=http_headers
        if browser_cookies:
            settings["cookiefile"]=str(write_session_cookiefile(folder/"session.cookies",browser_cookies))
        with YoutubeDL(settings) as ydl:
            check_stop()
            # The specialist's native opener applies its own cookie/header
            # policy. Preflight only verifies a finite explicit text playlist;
            # HlsFD owns segment traversal rather than parsing URLs ourselves.
            with ydl.urlopen(Request(url,headers=http_headers or {})) as response:
                content=response.read(2_000_001)
                address=response.url
            if len(content)>2_000_000:raise ValueError("Caption manifest is unexpectedly large")
            manifest=content.decode("utf-8-sig")
            if not manifest.startswith("#EXTM3U") or "#EXTINF:" not in manifest or "#EXT-X-ENDLIST" not in manifest:
                raise ValueError("Caption playlist is not a finite HLS media playlist")
            if any(line.startswith(("#EXT-X-STREAM-INF","#EXT-X-I-FRAME-STREAM-INF")) for line in manifest.splitlines()):
                raise ValueError("Select an individual subtitle rendition, not a master playlist")
            if any(line.startswith("#EXT-X-KEY:") and "METHOD=NONE" not in line for line in manifest.splitlines()):
                raise ValueError("Encrypted subtitle playlists are not supported")
            info={"id":"ida-subtitles","title":"Selected subtitle playlist","url":address,
                  "ext":"vtt","protocol":"m3u8_native","hls_media_playlist_data":manifest,
                  "http_headers":http_headers or {}}
            downloader=HlsFD(ydl,settings)
            downloader.add_progress_hook(hook)
            downloader.download(str(target),info)
        check_stop()
        if not target.is_file() or not target.stat().st_size:
            raise ValueError("Native caption assembly did not produce a complete file")
        blocks=list(webvtt.parse_fragment(target.read_bytes()))
        cues=[b for b in blocks if isinstance(b,webvtt.CueBlock)]
        if (not blocks or not isinstance(blocks[0],webvtt.Magic)
            or sum(isinstance(b,webvtt.Magic) for b in blocks)!=1 or not cues
            or any(c.start<0 or c.end<=c.start for c in cues)
            or any(a.start>b.start for a,b in zip(cues,cues[1:]))):
            raise ValueError("Native caption output has absent or invalid timed cues")
        if dest.exists():raise FileExistsError("Destination created during caption assembly")
        if os.name=="nt":os.rename(target,dest)
        else:os.link(target,dest)
        return {"bytes":dest.stat().st_size,"assembled":True,"cue_count":len(cues),"format":"webvtt"}

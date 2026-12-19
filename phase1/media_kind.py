"""Distinguish explicit HLS text renditions from playable AV streams."""
import re
from urllib.parse import urlsplit
from pathlib import PurePosixPath

def caption_playlist(page):
    if page.kind!="media":return False
    path=urlsplit(page.url).path.casefold()
    mime=(page.mime_type or "").casefold()
    return (PurePosixPath(path).suffix==".m3u8" or "mpegurl" in mime) and (
        "textstream" in path or page.extension_hint==".vtt")

def caption_language(url):
    name=PurePosixPath(urlsplit(url).path).name
    match=re.search(r"(?:textstream|subtitles?|captions?)[_-]([a-z]{2,3}(?:-[a-z]{2,8})?)(?:[=_.-]|$)",name,re.I)
    return match[1].casefold() if match else ""

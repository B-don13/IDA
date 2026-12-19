"""Media format cues used consistently in inventory, naming and acquisition."""
from urllib.parse import urlsplit
from pathlib import PurePosixPath

def unsupported_media_reason(page):
    # A text-labelled HLS manifest is not a video. Until a caption-manifest
    # adapter validates and joins subtitle segments, do not offer MP4 capture.
    if page.kind != "media":return ""
    path=urlsplit(page.url).path.casefold()
    mime=(page.mime_type or "").casefold()
    if "textstream" in path and (PurePosixPath(path).suffix==".m3u8" or "mpegurl" in mime):
        return "Caption-only playlist: segmented subtitle acquisition not yet supported. Select an available VTT/SRT file instead."
    return ""

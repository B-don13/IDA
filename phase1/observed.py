"""Read-only resource candidates from native Playwright response events.

A network response is evidence of a possible resource, not proof that IDA
can acquire or decode it. Playwright owns observation and Scrapy owns traversal.
"""
from urllib.parse import urlsplit,urlunsplit
from pathlib import PurePosixPath
from email.message import Message
from .metadata import Page

MIME_SUFFIX={
    "image/png":".png","image/jpeg":".jpg","image/gif":".gif",
    "image/svg+xml":".svg","image/webp":".webp","image/avif":".avif",
    "image/bmp":".bmp","image/tiff":".tiff","image/x-icon":".ico",
    "application/pdf":".pdf",
    "application/zip":".zip",
    "application/epub+zip":".epub",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document":".docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":".xlsx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation":".pptx",
    "application/msword":".doc",
    "application/vnd.ms-excel":".xls",
    "application/vnd.ms-powerpoint":".ppt",
    "video/mp4":".mp4",
    "video/webm":".webm",
    "audio/mpeg":".mp3",
    "audio/mp4":".m4a",
    "audio/aac":".aac",
    "audio/ogg":".ogg",
    "audio/wav":".wav",
    "text/vtt":".vtt",
    "application/x-subrip":".srt",
    "application/vnd.apple.mpegurl":".m3u8",
    "application/x-mpegurl":".m3u8",
    "application/dash+xml":".mpd",
}
STREAM_TYPES={"application/vnd.apple.mpegurl","application/x-mpegurl","application/dash+xml"}

def normalized_mime(value):
    return (value or "").split(";",1)[0].strip().lower()

def content_disposition_filename(header):
    """Decode RFC 2231/5987 filename metadata using Python's MIME parser."""
    if not header:return ""
    message=Message()
    message["Content-Disposition"]=header
    if message.get_content_disposition() not in ("attachment","inline"):return ""
    name=message.get_filename() or ""
    if not isinstance(name,str):return ""
    # Discard any user-facing remote path components.
    return name.replace("\\","/").rsplit("/",1)[-1].strip()[:220]

def plausible_record(data):
    url=data.get("url","")
    split=urlsplit(url)
    mime=normalized_mime(data.get("content_type",""))
    status=data.get("status",0)
    filename=content_disposition_filename(data.get("content_disposition",""))
    return (split.scheme in ("http","https") and bool(split.netloc)
            and 200 <= int(status) < 400 and mime not in ("text/html","application/xhtml+xml")
            and (mime in MIME_SUFFIX or bool(filename)))

def candidate(data,source):
    if not plausible_record(data):return None
    split=urlsplit(data["url"])
    url=urlunsplit((split.scheme,split.netloc,split.path,split.query,""))
    mime=normalized_mime(data["content_type"])
    download_name=content_disposition_filename(data.get("content_disposition",""))
    name=download_name or PurePosixPath(split.path).name or "Observed resource"
    if not name or name in (".",".."):name="Observed resource"
    # Keep source name for ordinary human browsing; the output planner adds
    # an extension based on the actual response MIME when absent.
    row=Page(url,name,name,source.section,source.course,source.wgu,
                kind="media" if mime in STREAM_TYPES else "file",
                source_page=source.url,custom=dict(source.custom),site=source.site,
                parent_title=source.title,parent_heading=source.heading,custom_status=dict(source.custom_status),
                navigation_actions=list(source.navigation_actions),
                mime_type=mime,observed_method="playwright_response",download_name=download_name)
    from .media_kind import caption_playlist,caption_language
    language=caption_language(url) if caption_playlist(row) else ""
    if language and source.section and (source.wgu or source.course):
        from dataclasses import replace
        name=(source.heading or source.title)+" - "+language+" subtitles"
        return replace(row,title=name,heading=name,link_text=language+" subtitle rendition")
    return row


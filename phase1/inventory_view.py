"""Presentation-only inventory queries: never reorder, change, or fetch resources.

UI row indexes always refer back to the original in-memory inventory; sorting
and filtering must not alter source identity, receipt indexes, or saved paths.
"""
from pathlib import PurePosixPath
import re
from urllib.parse import urlsplit

FILTER_TYPES=("All types","Web page","Video","Stream","Subtitles","Document","Audio","Image","Archive","Other file")

_EXT_DOC={".pdf",".doc",".docx",".xls",".xlsx",".ppt",".pptx",".csv",".txt",".epub"}
_EXT_SUB={".vtt",".webvtt",".srt",".ttml"}
_EXT_AUDIO={".mp3",".m4a",".wav",".ogg",".flac"}
_EXT_VIDEO={".mp4",".webm",".mkv",".mov",".avi"}
_EXT_IMAGE={".png",".jpg",".jpeg",".gif",".svg",".webp",".bmp"}
_EXT_ARCHIVE={".zip",".rar",".7z",".tar",".gz"}

def resource_type(page):
    """Human-readable type; HLS captions are not MP4 movies."""
    if page.kind=="html":return "Web page"
    uri=urlsplit(page.url)
    url_suffix=PurePosixPath(uri.path).suffix.lower()
    hint=(getattr(page,"extension_hint","") or "").lower()
    mime=(getattr(page,"mime_type","") or "").split(";",1)[0].lower()
    from .observed import MIME_SUFFIX
    attachment_suffix=PurePosixPath((getattr(page,"download_name","") or "").replace("\\","/")).suffix.lower()
    # Network-observed MIME and attachment name are stronger than an opaque
    # endpoint or a provisional link label. A real .docx download must appear
    # in the Document filter even if its URL has no extension.
    known=_EXT_DOC|_EXT_SUB|_EXT_AUDIO|_EXT_VIDEO|_EXT_IMAGE|_EXT_ARCHIVE|{".m3u8",".mpd"}
    suffix=(MIME_SUFFIX.get(mime) or (".txt" if mime=="text/plain" else "") or
            next((s for s in (attachment_suffix,url_suffix,hint) if s in known),""))
    from .media_kind import caption_playlist
    if caption_playlist(page):
        return "Subtitles"
    if suffix in _EXT_SUB or mime in ("text/vtt","application/x-subrip"):
        return "Subtitles"
    if suffix in (".m3u8",".mpd") or (page.kind=="media" and url_suffix in (".m3u8",".mpd")) or "mpegurl" in mime or mime=="application/dash+xml":
        return "Stream"
    if suffix in _EXT_VIDEO or mime.startswith("video/"):
        return "Video"
    if suffix in _EXT_AUDIO or mime.startswith("audio/"):
        return "Audio"
    if suffix in _EXT_DOC or mime in ("application/pdf","text/plain"):
        return "Document"
    if suffix in _EXT_IMAGE or mime.startswith("image/"):
        return "Image"
    if suffix in _EXT_ARCHIVE:
        return "Archive"
    return "Other file"

def display_name(page):
    """Identify observed stream variants without changing acquisition identity or file paths."""
    name=page.heading or page.title
    if resource_type(page)=="Stream" and page.parent_heading:
        from .media_plan import player_display_name
        recognized=player_display_name(page)
        if recognized:return recognized
        role="master manifest" if "master" in PurePosixPath(urlsplit(page.url).path).name.casefold() else "stream"
        return f"{page.parent_heading} — {role}: {name}"
    return name

def inventory_group(page):
    """Source group, independent of the chosen output folder and file name."""
    course=(page.course or "").strip()
    section=(page.section or "").strip() or "Uncategorized"
    return f"{course} / {section}" if course else section

def natural_key(value):
    return tuple((1,int(part)) if part.isdigit() else (0,part.casefold())
                 for part in re.split(r"(\d+)",str(value)))

def visible_indexes(pages,paths,selected,*,type_filter="All types",search="",
                    selected_only=False,group=None,sort_field="",descending=False,
                    statuses=None,related_source=None):
    """Stable indexes for the displayed projection, independent of acquisition."""
    phrase=" ".join(str(search or "").casefold().split())
    statuses=statuses or {}
    accepted_types=set(type_filter.split(", ")) if isinstance(type_filter,str) else set(type_filter)
    ids=[]
    for i,(p,path) in enumerate(zip(pages,paths)):
        kind=resource_type(p)
        if related_source and (p.source_page or p.url)!=related_source:continue
        if "All types" not in accepted_types and kind not in accepted_types:continue
        if selected_only and i not in selected:continue
        if group and inventory_group(p)!=group:continue
        if phrase:
            hay=" ".join([p.heading,p.title,p.parent_heading,p.section,p.course,p.url,str(path),kind]).casefold()
            if phrase not in hay:continue
        ids.append(i)
    if sort_field:
        def key(i):
            p=pages[i]
            path=paths[i]
            return {
                "selected":lambda:("0" if i in selected else "1"),
                "type":lambda:resource_type(p).casefold(),
                "heading":lambda:display_name(p).casefold(),
                "path":lambda:str(path).casefold(),
                "status":lambda:statuses.get(i,"Ready").casefold(),
            }.get(sort_field,lambda:"")()
        ids.sort(key=lambda i:natural_key(key(i)),reverse=descending)
    return ids


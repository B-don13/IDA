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
    suffix=PurePosixPath(uri.path).suffix.lower()
    hint=(getattr(page,"extension_hint","") or "").lower()
    mime=(getattr(page,"mime_type","") or "").split(";",1)[0].lower()
    label=(uri.path+" "+page.heading+" "+page.title).lower()
    if "textstream" in label and (suffix==".m3u8" or "mpegurl" in mime):
        return "Subtitles"
    if suffix in _EXT_SUB or mime in ("text/vtt","application/x-subrip"):
        return "Subtitles"
    if suffix==".m3u8" or suffix==".mpd" or "mpegurl" in mime or mime=="application/dash+xml":
        return "Stream"
    if suffix in _EXT_VIDEO or mime.startswith("video/") or hint in _EXT_VIDEO:
        return "Video"
    if suffix in _EXT_AUDIO or mime.startswith("audio/") or hint in _EXT_AUDIO:
        return "Audio"
    if suffix in _EXT_DOC or mime in ("application/pdf","text/plain") or hint in _EXT_DOC:
        return "Document"
    if suffix in _EXT_IMAGE or mime.startswith("image/"):
        return "Image"
    if suffix in _EXT_ARCHIVE or hint in _EXT_ARCHIVE:
        return "Archive"
    return "Other file"

def natural_key(value):
    return tuple((1,int(part)) if part.isdigit() else (0,part.casefold())
                 for part in re.split(r"(\d+)",str(value)))

def visible_indexes(pages,paths,selected,*,type_filter="All types",search="",
                    selected_only=False,group=None,sort_field="",descending=False,
                    statuses=None):
    """Stable indexes for the displayed projection, independent of acquisition."""
    phrase=" ".join(str(search or "").casefold().split())
    statuses=statuses or {}
    accepted_types=set(type_filter.split(", ")) if isinstance(type_filter,str) else set(type_filter)
    ids=[]
    for i,(p,path) in enumerate(zip(pages,paths)):
        kind=resource_type(p)
        if "All types" not in accepted_types and kind not in accepted_types:continue
        if selected_only and i not in selected:continue
        if group and str(path.parent)!=group:continue
        if phrase:
            hay=" ".join([p.heading,p.title,p.section,p.course,p.url,str(path),kind]).casefold()
            if phrase not in hay:continue
        ids.append(i)
    if sort_field:
        def key(i):
            p=pages[i]
            path=paths[i]
            return {
                "selected":lambda:("0" if i in selected else "1"),
                "type":lambda:resource_type(p).casefold(),
                "heading":lambda:(p.heading or p.title).casefold(),
                "path":lambda:str(path).casefold(),
                "status":lambda:statuses.get(i,"Ready").casefold(),
            }.get(sort_field,lambda:"")()
        ids.sort(key=lambda i:natural_key(key(i)),reverse=descending)
    return ids


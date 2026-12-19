"""Resource candidates extracted from native rendered HTML.

This module does NOT crawl, fetch, or download. Scrapy crawls pages; Playwright
retrieves selected ordinary files. URLs are only candidates until retrieval
validates content/status. Keep the originating page and metadata association.
"""
from html import unescape
from urllib.parse import urljoin, urlsplit, urlunsplit
from lxml import html
from .metadata import Page
from .link_policy import is_resource_link, inferred_extension

STREAMS={".m3u8",".mpd"}
FILES={".pdf",".doc",".docx",".xls",".xlsx",".ppt",".pptx",".csv",".txt",
       ".epub",".zip",".rar",".7z",".tar",".gz",".png",".jpg",".jpeg",
       ".webp",".gif",".svg",".mp3",".wav",".ogg",".mp4",".webm",
       ".vtt",".srt"}
ATTRS=(("a[@href]","href"),("embed[@src]","src"),("object[@data]","data"),
       ("iframe[@src]","src"),("source[@src]","src"),("track[@src]","src"),
       ("video[@src]","src"),("audio[@src]","src"))

def extract_candidates(content,source,include_images=False):
    """Return unique, explicitly recognizable file references, not all page links."""
    tree=html.fromstring(content)
    result={}
    selectors=ATTRS+((("img[@src]","src"),) if include_images else ())
    for selector,attr in selectors:
        for node in tree.xpath("//"+selector):
            raw=unescape(node.get(attr,"")).strip()
            if not raw or raw.startswith(("data:","blob:","javascript:","#")):continue
            url=urljoin(source.url,raw)
            u=urlsplit(url)
            if u.scheme not in ("http","https") or not u.netloc:continue
            url=urlunsplit((u.scheme,u.netloc,u.path,u.query,""))
            extension=u.path.rsplit("/",1)[-1].lower()
            extension=("."+extension.rsplit(".",1)[-1]) if "." in extension else ""
            marked_download=(node.tag=="a" and node.get("download") is not None)
            # Void media elements can acquire unrelated child/script text in
            # malformed markup. Use explicit labels, and human-facing text
            # only for anchors; never turn arbitrary DOM script into a filename.
            anchor_text=" ".join(str(t) for t in node.xpath('.//text()[not(ancestor::script or ancestor::style)]')).strip() if node.tag=="a" else ""
            title_hint=(node.get("download") or node.get("title") or node.get("aria-label") or
                        node.get("label") or node.get("alt") or anchor_text or "")
            if not is_resource_link(url,title_hint,marked_download):continue
            name=title_hint or u.path.rstrip("/").split("/")[-1] or "Resource"
            if node.tag=="track":
                language=node.get("srclang","").strip()
                label=node.get("label","").strip()
                track_label=" - ".join(dict.fromkeys(x for x in (label,language) if x))
                if track_label:
                    name=(source.heading or source.title or name)+" - "+track_label+" subtitles"
            name=" ".join(str(name).split())[:150]
            kind="media" if extension in STREAMS else "file"
            hint=".vtt" if node.tag=="track" and kind=="media" and extension==".m3u8" else (inferred_extension(name) if not extension else "")
            # The extension is inferred only; do not misrepresent it as MIME evidence.
            if hint and name.lower().startswith(("download ","get ","save ")):
                label={".mp4":"Video",".mp3":"Audio",".pdf":"PDF",".zip":"Archive"}.get(hint,"Resource")
                name=(source.heading or source.title or "Resource")+" - "+label
            result.setdefault(url,Page(url,name,name,source.section,source.course,
                                       source.wgu,kind=kind,source_page=source.url,
                                       link_text=title_hint or name,custom=dict(source.custom),
                                       site=source.site,extension_hint=hint,parent_title=source.title,
                                       parent_heading=source.heading,custom_status=dict(source.custom_status),
                                       navigation_actions=list(source.navigation_actions)))
    return list(result.values())


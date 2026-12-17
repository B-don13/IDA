"""Resource candidates extracted from native rendered HTML.

This module does NOT crawl, fetch, or download. Scrapy crawls pages; Playwright
retrieves selected ordinary files. URLs are only candidates until retrieval
validates content/status. Keep the originating page and metadata association.
"""
from html import unescape
from urllib.parse import urljoin, urlsplit, urlunsplit
from lxml import html
from .metadata import Page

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
            if extension not in FILES and extension not in STREAMS and not marked_download:continue
            name=(node.get("download") or node.get("title") or
                  node.get("aria-label") or " ".join(node.itertext()).strip() or
                  node.get("alt") or u.path.rstrip("/").split("/")[-1] or "Resource")
            name=" ".join(str(name).split())[:150]
            kind="media" if extension in STREAMS else "file"
            result.setdefault(url,Page(url,name,name,source.section,source.course,
                                       source.wgu,kind=kind,source_page=source.url,link_text=name,custom=dict(source.custom),site=source.site))
    return list(result.values())

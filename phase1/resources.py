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
            title_hint=(node.get("download") or node.get("title") or
                        node.get("aria-label") or " ".join(node.itertext()).strip() or
                        node.get("alt") or "")
            if not is_resource_link(url,title_hint,marked_download):continue
            name=(node.get("download") or node.get("title") or
                  node.get("aria-label") or " ".join(node.itertext()).strip() or
                  node.get("alt") or u.path.rstrip("/").split("/")[-1] or "Resource")
            name=" ".join(str(name).split())[:150]
            kind="media" if extension in STREAMS else "file"
            hint=inferred_extension(name) if not extension else ""
            # The extension is inferred only; do not misrepresent it as MIME evidence.
            if hint and name.lower().startswith(("download ","get ","save ")):
                label={".mp4":"Video",".mp3":"Audio",".pdf":"PDF",".zip":"Archive"}.get(hint,"Resource")
                name=(source.heading or source.title or "Resource")+" - "+label
            result.setdefault(url,Page(url,name,name,source.section,source.course,
                                       source.wgu,kind=kind,source_page=source.url,
                                       link_text=title_hint or name,custom=dict(source.custom),
                                       site=source.site,extension_hint=hint))
    return list(result.values())

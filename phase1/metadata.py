"""Engine-independent IDA output metadata and Windows file naming.

No link traversal, browser control, or capture implementation.
"""
from dataclasses import dataclass
from pathlib import PurePosixPath
import re
from urllib.parse import urljoin, urlsplit
from lxml import html
from .identity import logical_url

@dataclass(frozen=True)
class Page:
    url: str
    title: str
    heading: str
    section: str
    course: str
    wgu: bool
    kind: str = "html"
    source_page: str = ""

def extract(content, url):
    doc = html.fromstring(content)
    title = doc.xpath("string(//title)").strip()
    part = [x.strip() for x in title.split(" | ")]
    heading = doc.xpath('string(//*[contains(concat(" ", normalize-space(@class), " "), " unit ")]//h3)').strip()
    wgu = bool(heading and len(part)>=4 and re.fullmatch(r"WGU-CGP-OEX",part[-1],re.I) and part[1] and part[2])
    canon = doc.xpath('string(//link[@rel="canonical"]/@href)').strip()
    canonical = logical_url(urljoin(url, canon) if canon else url)
    if wgu:
        return Page(canonical,title,heading,part[1],part[2],True)
    heading = doc.xpath("string(//h1)").strip() or heading or title
    section = doc.xpath('string(//*[contains(concat(" ", normalize-space(@class), " "), " section ")])').strip()
    return Page(canonical,title,heading,section,"",False)

def clean(s):
    chars={":":"：","/":"／","\\":"＼"}
    v=re.sub(r'[<>:"/\\|?*\x00-\x1f]', lambda m:chars.get(m[0],"_"),str(s)).strip().rstrip(". ")
    if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)",v,re.I):v="_"+v
    return v[:145].rstrip(". ") or "Untitled"

def last_numbered_section(pages):
    sections=[(int(m[1]),p.section) for p in pages if p.wgu and (m:=re.match(r"^Section\s+(\d+)\s*:",p.section,re.I))]
    return max(sections,default=(0,""))[1]

def relative_path(page, *, section_folders=True, use_heading=True, last_section=""):
    section=page.section
    if page.wgu and section=="Exam Readiness" and last_section:
        section=last_section
    section_label=section
    name=page.heading if use_heading else page.title
    name=name or page.title or page.heading or urlsplit(page.url).path.rsplit("/",1)[-1]
    if page.wgu and (m:=re.match(r"^(Section\s+\d+)\s*:\s*(.+)$",section,re.I)):
        section_label=m[1]+" - "+m[2]
        name=m[1]+"： "+name
    if page.kind=="file":
        ext=PurePosixPath(urlsplit(page.url).path).suffix.lower()
        if not re.fullmatch(r"\.[a-z0-9]{1,10}",ext):ext=".bin"
        if name.casefold().endswith(ext.casefold()):name=name[:-len(ext)]
        file=clean(name)+ext
    else:file=clean(name)+".html"
    return PurePosixPath(clean(section_label or "Uncategorized"),file) if section_folders else PurePosixPath(file)

def plan_paths(pages, *, section_folders=True, use_heading=True):
    last=last_numbered_section(pages)
    used=set()
    result=[]
    for p in pages:
        path=relative_path(p,section_folders=section_folders,use_heading=use_heading,last_section=last)
        base=path
        n=2
        while path.as_posix().casefold() in used:
            path=base.with_name(base.stem+f" ({n})"+base.suffix);n+=1
        used.add(path.as_posix().casefold());result.append(path)
    return result

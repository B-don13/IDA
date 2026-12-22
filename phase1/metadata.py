"""Engine-independent IDA output metadata and Windows file naming.

No link traversal, browser control, or capture implementation.
"""
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from datetime import date
import re
import unicodedata
from urllib.parse import urljoin, urlsplit
from lxml import html
from .identity import logical_url, hash_route

BUILTIN_FIELDS=("Title","Heading","Section","Site","Course","H1","H2","H3","PublishedDate","ModifiedDate",
                "AcquisitionDate","LinkText","ResourceType","SourcePage","ParentTitle","ParentHeading","FileType","Extension","Sequence")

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
    h1: str = ""
    h2: str = ""
    h3: str = ""
    published: str = ""
    modified: str = ""
    link_text: str = ""
    custom: dict = field(default_factory=dict)
    mime_type: str = ""
    observed_method: str = ""
    download_name: str = ""
    site: str = ""
    extension_hint: str = ""
    parent_title: str = ""
    parent_heading: str = ""
    custom_status: dict = field(default_factory=dict)
    navigation_actions: list = field(default_factory=list)

def normalize_space(value):
    """Preserve semantic text while ignoring insignificant browser whitespace.

    HTML serialization and SingleFile may reflow indentation around inline
    elements. File names and capture identity must not depend on this markup.
    """
    return " ".join(unicodedata.normalize("NFC",str(value or "")).split())

def generic_section(doc,heading,title="",explicit_only=False):
    """Discover ordinary section context from semantic metadata or breadcrumbs.

    Deliberately reject a complete article/container's text as a section name.
    """
    fields=[
        '//meta[@property="article:section"]/@content',
        '//meta[@name="section"]/@content',
        '//*[@data-section-title][1]/@data-section-title',
        '//body/@data-section',
        '//meta[@name="category"]/@content',
        '//*[contains(concat(" ",normalize-space(@class)," ")," section-title ") and not(ancestor::*[contains(concat(" ",normalize-space(@class)," ")," course-section ") or contains(concat(" ",normalize-space(@class)," ")," slim-section ")])]/text()',
        '//*[contains(concat(" ",normalize-space(@class)," ")," section-heading ")]/text()'
    ]
    if explicit_only:fields=fields[:5] # Do not mistake an unmatched sidebar heading for current membership.
    for expr in fields:
        values=doc.xpath(expr)
        for v in values[:2]:
            label=" ".join(str(v).split())
            if 2<=len(label)<=110 and label.casefold() not in (heading.casefold(),title.casefold()):return label
    # Structured crumbs are usually more dependable than arbitrary CSS classes.
    navs=doc.xpath('//*[self::nav or self::ol or self::ul]['+
        'contains(translate(@aria-label,"ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz"),"breadcrumb") or '+
        'contains(concat(" ",normalize-space(@class)," ")," breadcrumb ")]')
    for nav in navs:
        nodes=nav.xpath('.//li')
        if not nodes:nodes=nav.xpath('.//a')
        labels=[" ".join(" ".join(n.itertext()).split()) for n in nodes]
        labels=[s for s in labels if 1<len(s)<=110]
        if len(labels)>=2:
            # Breadcrumbs ending at this document are page names, not sections.
            if labels[-1].casefold() in (heading.casefold(),title.casefold()):return labels[-2]
            return labels[-1]
    return ""

def extract(content, url, selectors=None):
    doc = html.fromstring(content)
    title = normalize_space(doc.xpath("string(//title)"))
    part = [x.strip() for x in title.split(" | ")]
    heading = normalize_space(doc.xpath('string(//*[contains(concat(" ", normalize-space(@class), " "), " unit ")]//h3)'))
    wgu = bool(heading and len(part)>=4 and re.fullmatch(r"WGU-CGP-OEX",part[-1],re.I) and part[1] and part[2])
    canon = doc.xpath('string(//link[@rel="canonical"]/@href)').strip()
    canonical = logical_url(urljoin(url, canon) if canon else url)
    # SPA route shells commonly advertise the same canonical document for
    # distinct client-router states. Preserve the actually observed route.
    if hash_route(url):canonical=logical_url(url)
    h1=normalize_space(doc.xpath("string(//h1)"))
    h2=normalize_space(doc.xpath("string(//h2)"))
    h3=normalize_space(doc.xpath("string(//h3)"))
    published=(doc.xpath('string(//meta[@property="article:published_time"]/@content)') or
               doc.xpath('string(//meta[@name="date"]/@content)') or
               doc.xpath('string(//time[@datetime]/@datetime)')).strip()
    modified=doc.xpath('string(//meta[@property="article:modified_time"]/@content)').strip()
    custom={};custom_status={}
    for key,rule in (selectors or {}).items():
        if not re.fullmatch(r"[A-Z][A-Za-z0-9]*",key):raise ValueError("Invalid custom metadata name: "+key)
        if key in BUILTIN_FIELDS:raise ValueError("Reserved custom metadata name: "+key)
        selector=rule if isinstance(rule,str) else rule.get("selector","") if isinstance(rule,dict) else ""
        attribute=rule.get("attribute","") if isinstance(rule,dict) else ""
        if not isinstance(selector,str) or not selector.strip() or not isinstance(attribute,str) or (attribute and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]*",attribute)):
            raise ValueError("Invalid metadata selector or attribute for "+key)
        try:matches=doc.cssselect(selector)
        except Exception as exc:raise ValueError("Invalid selector for "+key+": "+str(exc)) from exc
        values={normalize_space(str(node.get(attribute,"")) if attribute else node.text_content()) for node in matches}
        if not matches:custom[key]="";custom_status[key]="No matching element"
        elif len(values)>1:custom[key]="";custom_status[key]="Ambiguous matches; refine selector"
        elif not values or not next(iter(values)):custom[key]="";custom_status[key]="Attribute/text missing"
        else:
            custom[key]=next(iter(values))[:600]
            custom_status[key]="Matched" if len(matches)==1 else "Multiple identical values"
    site=(doc.xpath('string(//meta[@property="og:site_name"]/@content)').strip() or urlsplit(url).hostname or "")
    fields=dict(h1=h1,h2=h2,h3=h3,published=published,modified=modified,custom=custom,custom_status=custom_status,site=site)
    if wgu:
        return Page(canonical,title,heading,part[1],part[2],True,**fields)
    heading = h1 or heading or title
    from .curriculum import current_lesson_metadata
    curriculum=current_lesson_metadata(doc,canonical)
    if curriculum:
        course,section,lesson_heading=curriculum
        return Page(canonical,title,lesson_heading or heading,section,course,False,**fields)
    recognized_outline=bool(re.fullmatch(r"/courses/\d+/lectures/\d+/?",urlsplit(canonical).path)
        and doc.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," course-section ")]'))
    section = generic_section(doc,heading,title,explicit_only=recognized_outline)
    return Page(canonical,title,heading,section,"",False,**fields)

def clean(s):
    chars={":":"：","/":"／","\\":"＼"}
    v=re.sub(r'[<>:"/\\|?*\x00-\x1f]', lambda m:chars.get(m[0],"_"),str(s)).strip().rstrip(". ")
    if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)",v,re.I):v="_"+v
    return v[:145].rstrip(". ") or "Untitled"

def last_numbered_section(pages):
    sections=[(int(m[1]),p.section) for p in pages if p.wgu and (m:=re.match(r"^Section\s+(\d+)\s*:",p.section,re.I))]
    return max(sections,default=(0,""))[1]

def render_template(page,template,sequence=None):
    """Simple independent {Field} substitutions. Unknown fields are rejected."""
    known={"Title":page.title,"Heading":page.heading,"Section":page.section,
           "Site":page.site,"Course":page.course,"H1":page.h1,"H2":page.h2,"H3":page.h3,
           "PublishedDate":page.published,"ModifiedDate":page.modified,
           "AcquisitionDate":date.today().isoformat(),
           "LinkText":page.link_text,"ResourceType":page.kind,
           "SourcePage":page.source_page,"ParentTitle":page.parent_title,"ParentHeading":page.parent_heading,
           "Extension":output_extension(page),"Sequence":f"{sequence:03d}" if sequence is not None else ""}
    from .inventory_view import resource_type
    known["FileType"]=resource_type(page)
    known.update({key:value for key,value in page.custom.items() if key not in known})
    def field(m):
        key=m[1]
        if key not in known:raise ValueError("Unknown metadata field: "+key)
        return known[key] or ""
    return re.sub(r"\{([A-Za-z][A-Za-z0-9]*)\}",field,template)

def output_extension(page):
    if page.kind=="media":
        from .media_kind import caption_playlist
        return ".vtt" if caption_playlist(page) else ".mp4"
    if page.kind=="file":
        filename_ext=PurePosixPath(page.download_name.replace("\\","/")).suffix.lower()
        if re.fullmatch(r"\.[a-z0-9]{1,10}",filename_ext):return filename_ext
        ext=PurePosixPath(urlsplit(page.url).path).suffix.lower()
        if re.fullmatch(r"\.[a-z0-9]{1,10}",ext):return ext
        from .observed import MIME_SUFFIX
        return MIME_SUFFIX.get(page.mime_type.lower()) or page.extension_hint or ".bin"
    return ".html"

def relative_path(page, *, section_folders=True, use_heading=True, last_section="", filename_template="",folder_template="",sequence=None):
    section=page.section
    if page.wgu and section=="Exam Readiness" and last_section:
        section=last_section
    section_label=section
    name=render_template(page,filename_template,sequence) if filename_template else (page.heading if use_heading else page.title)
    name=name or page.title or page.heading or urlsplit(page.url).path.rsplit("/",1)[-1]
    if not filename_template and page.kind=="media":
        from .media_plan import player_display_name
        name=player_display_name(page) or name
    if page.wgu and (m:=re.match(r"^(Section\s+\d+)\s*:\s*(.+)$",section,re.I)):
        section_label=m[1]+" - "+m[2]
        if not filename_template:name=m[1]+"： "+name
    ext=output_extension(page)
    if page.kind=="media" and name.lower().endswith((".m3u8",".mpd")):
        name=name.rsplit(".",1)[0]
    if name.casefold().endswith(ext.casefold()):name=name[:-len(ext)]
    file=clean(name)+ext
    if folder_template:
        folders=[clean(render_template(page,part,sequence)) for part in folder_template.split("/") if part.strip()]
        return PurePosixPath(*folders,file) if folders else PurePosixPath(file)
    if section_folders:
        folder=clean(section_label or "Uncategorized")
        # A corroborated ordinary-site course name separates repeated
        # generic section titles across independent courses. WGU is unchanged.
        if page.course and not page.wgu:
            return PurePosixPath(clean(page.course),folder,file)
        return PurePosixPath(folder,file)
    return PurePosixPath(file)

def plan_paths(pages, *, section_folders=True, use_heading=True,filename_template="",folder_template="",type_templates=None):
    last=last_numbered_section(pages)
    used=set()
    result=[]
    for i,p in enumerate(pages,1):
        rule={}
        if type_templates:
            from .inventory_view import resource_type
            rule=type_templates.get(resource_type(p),{})
        path=relative_path(p,section_folders=section_folders,use_heading=use_heading,last_section=last,
                           filename_template=rule.get("filename") or filename_template,
                           folder_template=rule.get("folder") or folder_template,sequence=i)
        base=path
        n=2
        while path.as_posix().casefold() in used:
            path=base.with_name(base.stem+f" ({n})"+base.suffix);n+=1
        used.add(path.as_posix().casefold());result.append(path)
    return result


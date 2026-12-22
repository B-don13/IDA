"""Local HTML input and portable export. No network calls; existing IDA engines acquire candidates."""
from dataclasses import dataclass, asdict
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import urljoin, urlsplit, urlunsplit, unquote, quote
import hashlib, json, os, posixpath, re, shutil, tempfile
from .identity import logical_url, hash_route
from .link_policy import excluded_action, is_resource_link, inferred_extension
from .metadata import Page, normalize_space
from .receipt import Receipt, digest, public_identity, url_id
from .scope import inside, scope_pattern

ATTR = re.compile(r"""([^\s=/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?""")
TAG = re.compile(r"<\s*[^\s/>]+")
REF = {"a": {"href"}, "area": {"href"}, "img": {"src", "srcset"},
       "source": {"src", "srcset"}, "video": {"src", "poster"}, "audio": {"src"},
       "track": {"src"}, "iframe": {"src"}, "embed": {"src"}, "object": {"data"},
       "link": {"href"}, "script": {"src"}, "input": {"src"}}
HTML_EXTS = {".html", ".htm", ".xhtml"}
BASE_ATTR = "href"

@dataclass
class Reference:
    document: str
    chapter: str
    title: str
    tag: str
    attribute: str
    original: str
    start: int
    end: int
    target: str = ""
    fragment: str = ""
    status: str = ""
    local: str = ""

def file_text(path):
    raw = path.read_bytes()
    # Preserve UTF-8 BOM or original Windows-style encoding and line endings.
    try: return raw.decode("utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"), "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    except UnicodeDecodeError: return raw.decode("cp1252"), "cp1252"

class Tokenizer(HTMLParser):
    """Track exact attribute value spans without reserializing interactive HTML."""
    def __init__(self, text, document):
        super().__init__(convert_charrefs=True)
        self.text=text; self.document=document; self.lines=[0]
        self.lines.extend(m.end() for m in re.finditer("\n",text))
        self.refs=[]; self.headings={}; self.heading_level=None; self.heading_text=[]
        self.title=""; self.in_title=False; self.anchor=None; self.base=None; self.base_refs=[]
        self.feed(text); self.close()

    def handle_starttag(self, tag, attrs):
        tag=tag.lower(); attrs=dict(attrs)
        if re.fullmatch("h[1-6]",tag):
            self.heading_level=int(tag[1]); self.heading_text=[]
        if tag=="title": self.in_title=True
        if tag=="a": self.anchor=[]
        if tag not in REF and tag!="base":return
        raw=self.get_starttag_text()
        line,column=self.getpos(); offset=self.lines[line-1]+column
        tag_end=TAG.match(raw).end()
        for m in ATTR.finditer(raw,tag_end):
            attr=m[1].lower()
            if attr not in (REF.get(tag,set()) if tag!="base" else {"href"}):continue
            n=next((i for i in (2,3,4) if m[i] is not None),None)
            if n is None:continue
            value=m[n]; start=offset+m.start(n)
            chapter=" / ".join(self.headings.values()) or self.title or Path(self.document).stem
            label=normalize_space(attrs.get("title") or attrs.get("aria-label") or attrs.get("alt") or "")
            if tag=="base":
                if self.base is None:self.base=unescape(value)
                self.base_refs.append((start,start+len(value)))
                continue
            # Preserve each srcset descriptor; data-URI/mixed srcsets cannot be unambiguously patched.
            spans=[(0,len(value))]
            if attr=="srcset":
                if "data:" in value.lower():
                    self.refs.append(Reference(self.document,chapter,label,tag,attr,unescape(value),start,start+len(value),status="unsupported srcset retained"))
                    continue
                spans=[(s.start(),s.end()) for s in re.finditer(r"(?:(?<=,)|^)\s*([^\s,]+)",value)]
                spans=[(a+len(value[a:b])-len(value[a:b].lstrip()),b) for a,b in spans]
            for a,b in spans:
                v=value[a:b]
                if not v.strip():continue
                ref=Reference(self.document,chapter,label,tag,attr,unescape(v),start+a,start+b)
                if tag=="a" and self.anchor is not None:self.anchor.append(ref)
                if tag=="link" and not set((attrs.get("rel") or "").lower().split()) & {"stylesheet","icon","preload","modulepreload","apple-touch-icon"}:ref.status="metadata link retained"
                if "download" in attrs and tag=="a":ref.status="explicit download"
                self.refs.append(ref)
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs);self.handle_endtag(tag)
    def handle_data(self,data):
        if self.in_title:self.title+=data
        if self.heading_level:self.heading_text.append(data)
        if self.anchor:
            for ref in self.anchor:ref.title+=data
    def handle_endtag(self,tag):
        if tag=="title":self.in_title=False;self.title=normalize_space(self.title)
        if tag=="a":self.anchor=None
        if self.heading_level and tag==f"h{self.heading_level}":
            level=self.heading_level; self.headings={n:v for n,v in self.headings.items() if n<level}
            heading=normalize_space("".join(self.heading_text))
            if heading:self.headings[level]=heading
            self.heading_level=None

def _safe_local(root,url):
    u=urlsplit(url)
    if u.scheme!="file" or u.netloc not in ("","localhost"):return None
    raw=unquote(u.path)
    if os.name=="nt" and re.match(r"^/[A-Za-z]:",raw):raw=raw[1:]
    path=Path(raw).resolve()
    try:relative=path.relative_to(root)
    except ValueError:return None
    if not relative.parts or not path.is_file():return None
    return relative.as_posix()

def _resolve(root, file, token, ref):
    if ref.status in ("unsupported srcset retained","metadata link retained"):return
    original=ref.original.strip()
    if not original:ref.status="empty reference";return
    if original.startswith("#"):ref.status="internal navigation";return
    try:
        base=urljoin(file.as_uri(),token.base or "")
        joined=urljoin(base,original)
        u=urlsplit(joined)
        if u.scheme=="file":
            ref.local=_safe_local(root,joined) or ""
            ref.status="existing local" if ref.local else "local missing or outside textbook folder"
            return
        if u.scheme not in ("http","https") or not u.netloc or u.username or u.password:
            ref.status="unsupported reference";return
        if excluded_action(joined):ref.status="excluded action";return
        if u.fragment and not hash_route(joined):
            ref.fragment=u.fragment
            joined=urlunsplit((u.scheme,u.netloc,u.path,u.query,""))
        ref.target=logical_url(joined)
        ref.status="candidate"
    except (ValueError,OSError):ref.status="invalid reference"

def inspect_book(source, scope="", excluded=(), stopped=lambda:False):
    """Scan locally; no browser launches, no network, no unrequested website crawl."""
    source=Path(source).resolve()
    if not source.exists():raise ValueError("Choose an existing HTML file or textbook folder.")
    if source.is_file() and source.suffix.lower() not in HTML_EXTS:raise ValueError("Choose an HTML file.")
    if scope:scope_pattern(scope)
    root=source if source.is_dir() else source.parent
    pending=sorted(p for p in source.rglob("*") if p.is_file() and p.suffix.lower() in HTML_EXTS and not p.is_symlink()) if source.is_dir() else [source]
    docs={}; refs=[]; pages={}; local_files=set()
    while pending:
        if stopped():raise InterruptedError("Textbook discovery stopped; previous inventory unchanged.")
        path=pending.pop(0).resolve()
        try:rel=path.relative_to(root).as_posix()
        except ValueError:continue
        if rel in docs:continue
        content,enc=file_text(path);token=Tokenizer(content,rel)
        docs[rel]={"sha256":digest(path),"encoding":enc,"title":token.title or path.stem,"base":token.base,"base_refs":token.base_refs}
        local_files.add(rel)
        for ref in token.refs:
            explicit=ref.status=="explicit download"
            _resolve(root,path,token,ref)
            refs.append(ref)
            if ref.local:
                local_files.add(ref.local)
                target=root/ref.local
                if target.suffix.lower() in HTML_EXTS:pending.append(target)
            if not ref.target:continue
            if (scope and not inside(ref.target,scope)) or any(term.casefold() in ref.target.casefold() for term in excluded):
                ref.status="outside chosen scope";continue
            url=ref.target; suffix=PurePosixPath(urlsplit(url).path).suffix.lower()
            label=normalize_space(ref.title) or unquote(PurePosixPath(urlsplit(url).path).name) or urlsplit(url).netloc
            file_kind=(ref.tag in ("img","source","video","audio","track","script","link","input") or ref.attribute=="poster" or is_resource_link(url,label,explicit))
            kind="media" if suffix in (".m3u8",".mpd") else "file" if file_kind else "html"
            hint=inferred_extension(label) if kind=="file" and not suffix else ""
            pages.setdefault(url,Page(url,label[:150],label[:150],ref.chapter[:145],docs[rel]["title"][:145],False,kind=kind,
                link_text=label,site=urlsplit(url).hostname or "",extension_hint=hint,parent_title=docs[rel]["title"],parent_heading=ref.chapter,observed_method="textbook_link"))
    if not docs:raise ValueError("No HTML documents found.")
    # A folder import intentionally includes its existing supporting files. A single-file import
    # includes only referenced local files (and any referenced local HTML/stylesheet dependencies).
    if source.is_dir():
        for p in root.rglob("*"):
            if p.is_file() and not p.is_symlink():
                try:local_files.add(p.resolve().relative_to(root).as_posix())
                except ValueError:continue
    else:
        css_pending=[v for v in local_files if Path(v).suffix.lower()==".css"]; seen=set()
        while css_pending:
            rel=css_pending.pop()
            if rel in seen:continue
            seen.add(rel); p=root/rel
            for match in re.finditer(r"""url\(\s*['"]?([^'")]+)['"]?\s*\)|@import\s+['"]([^'"]+)['"]""",file_text(p)[0],re.I):
                v=(match[1] or match[2]).strip()
                try:local=_safe_local(root,urljoin(p.as_uri(),v))
                except (ValueError,OSError):local=None
                if local:
                    local_files.add(local)
                    if Path(local).suffix.lower()==".css":css_pending.append(local)
    return {"source":str(source),"root":str(root),"documents":docs,"references":[asdict(r) for r in refs],"local_files":sorted(local_files),"scope":scope},list(pages.values())

def verified_targets(pages, paths, acquisition):
    receipt=Receipt(acquisition); result={}
    for page,rel in zip(pages,paths):
        rel=PurePosixPath(str(rel).replace("\\","/"))
        if rel.is_absolute() or ".." in rel.parts or not rel.parts:continue
        file=Path(acquisition).joinpath(*rel.parts)
        try:
            if file.is_symlink() or not file.resolve().is_relative_to(Path(acquisition).resolve()):continue
            if receipt.matches(rel,page):result[page.url]=(rel,receipt.entries[rel.as_posix()]["sha256"])
        except OSError:continue
    return result

def preview(book, pages, paths, acquisition):
    verified=verified_targets(pages,paths,acquisition)
    return [{"document":r["document"],"chapter":r["chapter"],"label":normalize_space(r["title"]) or r["tag"],
             "status":"local replacement" if r["target"] in verified else ("online reference retained" if r["status"]=="candidate" else r["status"]),
             "path":("Resources/"+verified[r["target"]][0].as_posix()) if r["target"] in verified else r["local"]}
            for r in book["references"]]

def _relative(document, target):
    return quote(posixpath.relpath(target,posixpath.dirname("Textbook/"+document)),safe="/")

def _safe_rel(value):
    p=PurePosixPath(value)
    return bool(p.parts and not p.is_absolute() and ".." not in p.parts and "\\" not in value and ":" not in value)

def export_book(book,pages,paths,acquisition,destination,stopped=lambda:False):
    """Atomic fresh package; original files and receipt-backed acquisitions never modified."""
    root=Path(book["root"]).resolve(); out=Path(destination).resolve(); acq=Path(acquisition).resolve()
    if out.exists() or out.is_relative_to(root) or out.is_relative_to(acq) or root.is_relative_to(out):
        raise ValueError("Choose a new package folder outside the source textbook and acquisition folders.")
    # Reject stale scan, malicious/corrupt stored relative paths, or changed source.
    for rel,doc in book["documents"].items():
        if not _safe_rel(rel):raise ValueError("Invalid stored textbook document path")
        p=(root/rel).resolve()
        if not p.is_relative_to(root) or digest(p)!=doc["sha256"]:raise ValueError("Textbook HTML changed; rescan before exporting.")
    verified=verified_targets(pages,paths,acq)
    for r in book["references"]:
        # Re-evaluate each exact span before modifying it (state file is not trusted).
        if r["document"] not in book["documents"]:raise ValueError("Invalid stored textbook reference")
    out.parent.mkdir(parents=True,exist_ok=True)
    staging=Path(tempfile.mkdtemp(prefix=".ida-textbook-",dir=out.parent))
    try:
        def check():
            if stopped():raise InterruptedError("Export stopped; no package published.")
        for rel in book["local_files"]:
            check()
            if not _safe_rel(rel):raise ValueError("Invalid stored textbook asset path")
            p=(root/rel).resolve()
            if not p.is_relative_to(root) or not p.is_file():raise ValueError("Local textbook asset missing or outside source: "+rel)
            d=staging/"Textbook"/rel
            d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,d)
        for url,(rel,sha) in verified.items():
            check(); d=staging/"Resources"/Path(*rel.parts)
            d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(acq.joinpath(*rel.parts),d)
            if digest(d)!=sha:raise ValueError("Acquired file changed during export: "+str(rel))
        manifest=[]
        for rel,doc in book["documents"].items():
            check(); p=staging/"Textbook"/rel; source=p.read_bytes()
            if hashlib.sha256(source).hexdigest()!=doc["sha256"]:raise ValueError("Source changed during export.")
            text,enc=file_text(p); token=Tokenizer(text,rel); patches=[]
            # Recompute original spans and resolutions, never blindly apply metadata from a JSON file.
            for ref in token.refs:
                _resolve(root,root/rel,token,ref)
                target=ref.target; new=None; stored=verified.get(target)
                if stored:
                    new=_relative(rel,"Resources/"+stored[0].as_posix())
                    if ref.fragment:new+="#"+quote(ref.fragment,safe="/!$&'()*+,;=:@?%")
                elif token.base and ref.local:
                    new=_relative(rel,"Textbook/"+ref.local)
                    parts=urlsplit(ref.original)
                    if parts.query:new+="?"+parts.query
                    if parts.fragment:new+="#"+parts.fragment
                elif token.base and (target or ref.status=="metadata link retained"):
                    # Once base is neutralized, preserve unresolved relative online references.
                    new=urljoin(urljoin((root/rel).as_uri(),token.base),ref.original)
                if new is not None:
                    # quote ampersands and both quote characters; for unquoted original values,
                    # insert escaped whitespace and '=' as numeric references.
                    value=escape(new,quote=True).replace(" ","&#32;").replace("=","&#61;")
                    patches.append((ref.start,ref.end,value))
                manifest.append({"document":rel,"chapter":ref.chapter,"label":normalize_space(ref.title),"attribute":ref.attribute,
                    "source":public_identity(target) if target else (ref.local or ref.status),
                    "source_sha256":url_id(target) if target else None,
                    "status":"localized" if stored else ("online retained" if target else ref.status),
                    "local_path":"Resources/"+stored[0].as_posix() if stored else ref.local or None,
                    "sha256":stored[1] if stored else None})
            if token.base:
                for a,b in token.base_refs:patches.append((a,b,""))
            # Only attribute values are changed. Inline scripts, styles, text, headings and
            # internal navigation remain byte-for-byte as originally serialized.
            for a,b,new in sorted(patches,reverse=True):text=text[:a]+new+text[b:]
            p.write_bytes(text.encode(enc))
        (staging/"IDA-textbook-manifest.json").write_text(json.dumps({"schema":1,"references":manifest,"documents":list(book["documents"]),"verified_resources":len(verified)},ensure_ascii=False,indent=2),encoding="utf-8")
        check()
        if out.exists():raise FileExistsError("Package destination already exists.")
        staging.rename(out)
        return out,len([v for v in manifest if v["status"]=="localized"])
    finally:
        if staging.exists():shutil.rmtree(staging)

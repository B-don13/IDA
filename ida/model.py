"""Shared resource, path planning and run persistence contracts."""
from dataclasses import dataclass, asdict
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
import hashlib, json, re, sqlite3, string, unicodedata

def identity(url,parent="",state=""):
    return hashlib.sha256(json.dumps([url,parent,state]).encode()).hexdigest()[:24]

def public_url(url):
    try:
        p=urlsplit(url)
        sensitive=re.compile(r"token|sig(nature)?|credential|auth|key|password|session|expires|x-amz|x-goog|policy",re.I)
        q=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not sensitive.search(k)]
        return urlunsplit((p.scheme,p.netloc.rsplit("@",1)[-1],p.path,urlencode(q),p.fragment))
    except ValueError:return ""

def scope_matcher(scope):
    """Ordinary site-relative prefixes or an explicit advanced regular expression."""
    scope=scope.strip()
    if scope in ("","*",".*"):return lambda path:True
    if scope.startswith("^") or scope.startswith("regex:"):
        expr=re.compile(scope.removeprefix("regex:"))
        return lambda path:bool(expr.search(path))
    prefixes=tuple(x.strip() for x in scope.split(";") if x.strip())
    if not prefixes or any(not x.startswith("/") for x in prefixes):
        raise ValueError("Scope: use * for the site, /path/ prefixes separated by semicolons, or regex: followed by a pattern.")
    return lambda path:any(path==p.rstrip("/") or path.startswith(p.rstrip("/")+"/") for p in prefixes)

def segment(s):
    s=unicodedata.normalize("NFC",str(s))
    s=re.sub(r'[\\/:*?"<>|\x00-\x1f]+',"-",s).strip(" .")
    if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)",s,re.I):s="_"+s
    # Leave room for the extension, collision suffix and durable staging filename.
    return s[:100].encode("utf-8")[:180].decode("utf-8","ignore").rstrip(" .") or "Untitled"

def output_extension(ext):
    if not ext:return ""
    ext=unicodedata.normalize("NFC",ext)
    return "."+ext if re.fullmatch(r"[\w+-]{1,24}",ext) and len(ext.encode("utf-8"))<=24 else ".bin"

def render(rule,fields):
    parts=[]
    for literal,key,fmt,conversion in string.Formatter().parse(rule):
        parts.append(literal)
        if key is not None:
            if key not in fields or fmt or conversion:raise ValueError("Unknown or invalid field: "+key)
            parts.append(str(fields[key] or "Unknown"))
    return "".join(parts)

@dataclass
class Resource:
    id:str
    url:str
    kind:str
    title:str
    parent:str=""
    context:str=""
    ext:str=""
    mime:str=""
    name:str=""
    status:str="discovered"
    message:str=""
    selected:bool=True
    path:str=""
    digest:str=""
    metadata:dict=None
    issues:dict=None
    action:str=""
    observed:bool=False
    stream:str=""
    media_info:dict=None
    language:str=""
    media_group:str=""
    expected_duration:float=None
    acquired_at:str=""
    aliases:list=None
    def fields(self):
        return {"Title":self.title,"Parent":self.context or self.title,"ParentTitle":self.context or self.title,"ContentTitle":self.title if self.kind=="html" else self.context or self.title,"Type":self.kind,"Extension":self.ext,"LinkText":self.name or self.title,**(self.metadata or {})}

def plan_paths(rows,destination,filename,folders,type_rules=None):
    dest=Path(destination)
    occupied=set()
    type_rules=type_rules or {}
    byid={r.id:r for r in rows}
    for index,r in enumerate(rows,1):
        page=r if r.kind=="html" else byid.get(r.parent,r)
        inherited={k:(page.metadata or {}).get(k,"") for k in ("H1","H2","H3","PageTitle","PublishedDate","ModifiedDate")}
        r.metadata={**inherited,**(r.metadata or {}),"Section":page.context or page.title,"ContentTitle":page.title,"ParentTitle":r.context or r.title,"Sequence":str(index).zfill(3),"ResourceName":r.name or r.title,"Language":r.language or "Unknown","MediaGroup":r.media_group or "Unknown"}
    for r in rows:
        if r.status in ("complete","staged") and r.path:occupied.add(r.path.casefold())
    for r in rows:
        if r.status in ("complete","staged","unsupported","unreachable"):continue
        f=r.fields()
        rule=type_rules.get(r.kind,{})
        raw=render(rule.get("filename") or filename,f)
        # Folder separators belong to the template, not to metadata values.
        directory=[segment(render(x,f)) for x in rule.get("folders",folders).replace("\\","/").split("/") if x.strip()]
        source_ext="."+r.ext if r.ext else ""
        ext=output_extension(r.ext)
        stem=segment(raw[:-len(source_ext)] if source_ext and raw.lower().endswith(source_ext.lower()) else raw)
        parent=Path(*directory)
        candidate=parent/(stem+ext)
        n=2
        while str(candidate).casefold() in occupied or (dest/candidate).exists():
            candidate=parent/(stem[:90]+" ("+str(n)+")"+ext);n+=1
        r.path=str(candidate);occupied.add(r.path.casefold())

def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

class Store:
    def __init__(self,path):
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS resources (id TEXT PRIMARY KEY, body TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        self.db.commit()
    def put(self,r):
        self.db.execute("INSERT INTO resources VALUES (?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body",(r.id,json.dumps(asdict(r),ensure_ascii=False)));self.db.commit()
    def by_id(self,uid):
        x=self.db.execute("SELECT body FROM resources WHERE id=?",(uid,)).fetchone()
        return Resource(**json.loads(x[0])) if x else None
    def rows(self):
        return [Resource(**json.loads(x[0])) for x in self.db.execute("SELECT body FROM resources ORDER BY rowid")]
    def save(self,k,v):
        self.db.execute("INSERT OR REPLACE INTO state VALUES (?,?)",(k,json.dumps(v,ensure_ascii=False)));self.db.commit()
    def get(self,k,default=None):
        x=self.db.execute("SELECT value FROM state WHERE key=?",(k,)).fetchone()
        return json.loads(x[0]) if x else default
    def reset(self):
        self.db.execute("DELETE FROM resources");self.db.execute("DELETE FROM state WHERE key NOT IN ('fields','type_rules','media_quality')");self.db.commit()
    def close(self):self.db.close()

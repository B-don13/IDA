"""Minimal output receipt: recover verified prior files without overwriting.

No proprietary library; receipt stays beside ordinary output files. Only a URL
digest is needed for exact identity. A corrupt/missing receipt never authorizes
overwriting an existing file.
"""
import hashlib, json, os, tempfile
from pathlib import Path,PurePosixPath
from urllib.parse import urlsplit, urlunsplit

NAME="IDA-acquisition-receipt.json"

def url_id(url):
    return hashlib.sha256(url.encode("utf-8")).hexdigest()

def public_identity(url):
    u=urlsplit(url)
    return urlunsplit((u.scheme,u.netloc,u.path,"",""))

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

class Receipt:
    def __init__(self,folder):
        self.folder=Path(folder)
        self.path=self.folder/NAME
        self.entries={}
        self.error=None
        if self.path.exists():
            try:
                data=json.loads(self.path.read_text(encoding="utf-8"))
                if data.get("schema")!=1 or not isinstance(data.get("files"),dict):
                    raise ValueError("Unrecognized acquisition receipt format")
                self.entries=data["files"]
            except (OSError,ValueError,TypeError,AttributeError) as exc:
                self.error=f"Existing acquisition receipt could not be read: {exc}"

    def matches(self,rel,page):
        if self.error:return False
        try:
            entry=self.entries.get(rel.as_posix())
            dest=self.folder.joinpath(*rel.parts)
            return bool(isinstance(entry,dict) and entry.get("source_sha256")==url_id(page.url)
                and entry.get("sha256")==digest(dest))
        except OSError:
            return False

    def promoted_path(self,provisional,page):
        # Only reuse a verified promotion of this exact original planned path.
        # The user can intentionally acquire the same resource to a different path.
        if self.error:return None
        for saved,entry in self.entries.items():
            if not isinstance(entry,dict) or entry.get("provisional_path")!=provisional.as_posix():continue
            rel=PurePosixPath(saved)
            if rel.is_absolute() or ".." in rel.parts:continue
            if self.matches(rel,page):return rel
        return None

    def record(self,rel,page,provisional_path=None):
        if self.error:raise ValueError(self.error)
        dest=self.folder.joinpath(*rel.parts)
        self.entries[rel.as_posix()]={"source":public_identity(page.url),
            "source_sha256":url_id(page.url),"sha256":digest(dest),
            "heading":page.heading,"section":page.section,
            "kind":page.kind,"parent":public_identity(page.source_page) if page.source_page else ""}
        if provisional_path is not None and provisional_path!=rel:
            self.entries[rel.as_posix()]["provisional_path"]=provisional_path.as_posix()
        fd,tmp=tempfile.mkstemp(prefix=".ida-receipt-",suffix=".tmp",dir=self.folder)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as stream:
                json.dump({"schema":1,"files":self.entries},stream,ensure_ascii=False,indent=2)
            os.replace(tmp,self.path)
        finally:
            Path(tmp).unlink(missing_ok=True)


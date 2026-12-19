"""Reconcile provisional extensionless original paths from actual response headers."""
from pathlib import Path,PurePosixPath
from urllib.parse import urlsplit
from .observed import MIME_SUFFIX, content_disposition_filename, normalized_mime

def provisional_file_type(page, destination):
    return (page.kind=="file" and Path(destination).suffix.lower()==".bin"
            and not page.mime_type and not page.extension_hint
            and not PurePosixPath(page.download_name).suffix
            and not PurePosixPath(urlsplit(page.url).path).suffix)

def reconcile_original_target(page,target,mime,disposition="",reserved=()):
    """Change only a provisional extension; keep user-selected name/folder."""
    target=Path(target)
    if not provisional_file_type(page,target):return target
    actual=MIME_SUFFIX.get(normalized_mime(mime))
    named=PurePosixPath(content_disposition_filename(disposition)).suffix.lower()
    known=set(MIME_SUFFIX.values())
    if actual and named in known and named!=actual:
        # .jpg/.jpeg are aliases. Other conflicts need explicit correction.
        if {named,actual}!={".jpg",".jpeg"}:
            raise ValueError("Conflicting response MIME and attachment filename")
    extension=actual or (named if named in known else None)
    if not extension or extension==target.suffix.lower():return target
    base=target.with_suffix(extension);result=base
    occupied={str(p).casefold() for p in reserved}
    counter=2
    while result.exists() or str(result).casefold() in occupied:
        result=base.with_name(base.stem+f" ({counter})"+base.suffix)
        counter+=1
    return result

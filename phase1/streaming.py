"""Bounded-memory original file transfer using the mature Requests HTTP client.

Scrapy remains the crawler; Playwright supplies browser-scoped cookies. Requests
owns HTTP streaming, redirects, cookie policies and transport, not IDA.
"""
from pathlib import Path
from urllib.parse import urlsplit
import os,tempfile
import requests

def stream_original(url, destination, browser_cookies=(), source_page="",
                    stopped=lambda:False, progress=lambda message:None, chunk_size=262144,
                    expected_suffix="",resolve_target=None,validate_target=None):
    target=Path(destination)
    if target.exists():raise FileExistsError("Destination already exists")
    target.parent.mkdir(parents=True,exist_ok=True)
    split=urlsplit(url)
    if split.scheme not in ("http","https"):raise ValueError("Only ordinary HTTP(S) downloads are supported")
    with requests.Session() as session:
        for c in browser_cookies or ():
            if not c.get("name") or not c.get("domain"):continue
            session.cookies.set_cookie(requests.cookies.create_cookie(
                name=c["name"],value=c.get("value",""),domain=c["domain"],
                path=c.get("path","/"),secure=bool(c.get("secure",False)),
                expires=int(c["expires"]) if c.get("expires",-1)>0 else None,
                rest={"HttpOnly":bool(c.get("httpOnly",False))}))
        headers={"Accept-Encoding":"identity"}
        if source_page:headers["Referer"]=source_page
        fd,tmp=tempfile.mkstemp(prefix=".ida-stream-",suffix=".partial",dir=target.parent)
        size=0
        try:
            with os.fdopen(fd,"wb") as output:
                with session.get(url,headers=headers,stream=True,timeout=(25,90)) as response:
                    response.raise_for_status()
                    mime=response.headers.get("content-type","").split(";",1)[0].strip().lower()
                    # Optional extension hint comes from a human-facing link.
                    # Refuse an incompatible authoritative MIME before output.
                    from .observed import MIME_SUFFIX
                    observed_suffix=MIME_SUFFIX.get(mime)
                    if expected_suffix and observed_suffix and observed_suffix!=expected_suffix:
                        raise ValueError("Resource format conflicts with preview: "+mime)
                    if mime in ("text/html","application/xhtml+xml"):
                        raise ValueError("Resource returned HTML instead of original file (possible login)")
                    if resolve_target is not None:
                        resolved=Path(resolve_target(target,mime,response.headers.get("content-disposition","")))
                        if resolved.parent!=target.parent:raise ValueError("Resolved output must retain the destination folder")
                        target=resolved
                        if target.exists():raise FileExistsError("Resolved destination already exists")
                    expected=response.headers.get("content-length")
                    for chunk in response.iter_content(chunk_size=chunk_size):
                        if stopped():raise RuntimeError("File transfer stopped by user")
                        if not chunk:continue
                        output.write(chunk);size+=len(chunk)
                        progress("Original resource: "+str(size)+" bytes")
                    # If transfer has a declared length and no content coding, ensure
                    # that HTTP did not prematurely end. Requests checks chunks, too.
                    if expected and response.headers.get("content-encoding","identity").lower()=="identity":
                        if size!=int(expected):raise ValueError("Incomplete original transfer")
                    if size==0:raise ValueError("Original resource is empty")
            if validate_target:validate_target(Path(tmp))
            if stopped():raise RuntimeError("File transfer stopped by user")
            if target.exists():raise FileExistsError("Destination created during transfer")
            if os.name=="nt":os.rename(tmp,target)
            else:os.link(tmp,target)
            return {"bytes":size,"content_type":mime,"engine":"requests","streamed":True,"output_path":str(target)}
        finally:Path(tmp).unlink(missing_ok=True)


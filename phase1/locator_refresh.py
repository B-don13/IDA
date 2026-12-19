"""Refresh a signed acquisition address from its original, verified browser page.

Never fabricate, edit, or replay a signature. Only accept a unique freshly
observed URL that retains origin, path and all non-signature query values.
A receipt continues to identify the original selected inventory row.
"""
import re
import time
from urllib.parse import urlsplit, parse_qsl
from .identity import logical_url
from .metadata import extract
from .observed import candidate, plausible_record
from .readiness import wait_sync
from .dynamic_navigation import replay_sync
from .resources import extract_candidates

# Recognized families; the presence of an actual signature is required.
# Don't treat arbitrary "token" or "id" parameters as disposable.
AWS={"x-amz-algorithm","x-amz-credential","x-amz-date","x-amz-expires",
     "x-amz-signedheaders","x-amz-signature","x-amz-security-token"}
GOOGLE={"x-goog-algorithm","x-goog-credential","x-goog-date","x-goog-expires",
        "x-goog-signedheaders","x-goog-signature"}
CLOUDFRONT={"signature","key-pair-id","expires","policy"}
AZURE={"sig","se","st","sv","sp","sr","spr","sip","srt","ss","skoid","sktid",
       "skt","ske","sks","skv","saoid","suoid","scid"}

def stable_locator(url):
    u=urlsplit(url)
    if u.scheme not in ("http","https") or not u.netloc or u.username or u.password or u.fragment:
        return None
    try:pairs=parse_qsl(u.query,keep_blank_values=True,max_num_fields=100)
    except ValueError:return None
    keys={k.lower() for k,v in pairs if v}
    if {"x-amz-signature","x-amz-credential"}<=keys:auth=AWS;family="aws"
    elif {"x-goog-signature","x-goog-credential"}<=keys:auth=GOOGLE;family="google"
    elif {"signature","key-pair-id"}<=keys and keys&{"expires","policy"}:auth=CLOUDFRONT;family="cloudfront"
    elif {"sig","sv","se"}<=keys:auth=AZURE;family="azure"
    else:return None
    immutable=tuple((k,v) for k,v in pairs if k.lower() not in auth)
    return (u.scheme,u.netloc,u.path,family,immutable)

def choose_fresh_url(original, urls):
    key=stable_locator(original)
    if key is None:return None
    candidates={url for url in urls if url!=original and stable_locator(url)==key}
    return next(iter(candidates)) if len(candidates)==1 else None

def authorization_failure(exc):
    """Recognize real denial/expiry status, not unrelated decoder or disk errors."""
    seen=set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        response=getattr(exc,"response",None)
        status=getattr(response,"status_code",None) or getattr(exc,"status",None) or getattr(exc,"code",None)
        if status in (401,403,410):return True
        # yt-dlp may expose an HTTPError only in its wrapped error text.
        if re.search(r"\bHTTP(?: Error| error| status)?[ :]+(?:401|403|410)\b",str(exc)):return True
        exc=exc.__cause__ or exc.__context__
    return False

def refresh_from_browser(context, resource, stopped=lambda:False, wait_ms=2400):
    """One bounded revisit, no discovery crawl, no speculative link requests."""
    if not stable_locator(resource.url) or not resource.source_page or stopped():return None
    page=context.new_page(background=True)
    records=[]
    def observed(response):
        try:
            frame=response.request.frame
            if frame.page!=page:return
            while frame.parent_frame is not None:frame=frame.parent_frame
            data={"url":response.url,"status":response.status,
                  "content_type":response.headers.get("content-type",""),
                  "content_disposition":response.headers.get("content-disposition",""),
                  "top":logical_url(frame.url)}
            if plausible_record(data):records.append(data)
        except Exception:pass
    page.on("response",observed)
    try:
        response=page.goto(resource.source_page,wait_until="domcontentloaded",timeout=35000)
        if response is None or not response.ok or stopped():return None
        content=wait_sync(page,resource.source_page)
        if resource.navigation_actions:content=replay_sync(page,resource.navigation_actions,stopped=stopped)
        # Canonical identity AND rendered origin/path prevent an unauthenticated
        # redirect or a neighboring page from supplying a different asset.
        actual=logical_url(page.url)
        parent=extract(content,actual)
        if parent.url!=logical_url(resource.source_page):return None
        a,b=urlsplit(actual),urlsplit(resource.source_page)
        if (a.scheme,a.netloc,a.path)!=(b.scheme,b.netloc,b.path):return None
        # Bounded response observation lets a player load asynchronously.
        end=time.monotonic()+wait_ms/1000
        while time.monotonic()<end:
            if stopped():return None
            page.wait_for_timeout(min(150,max(1,int((end-time.monotonic())*1000))))
        if logical_url(page.url)!=actual:return None
        content=page.content()
        if extract(content,actual).url!=parent.url:return None
        matches=[p for p in extract_candidates(content,parent,include_images=True) if p.kind==resource.kind]
        for data in records:
            if data["top"]!=actual:continue
            p=candidate(data,parent)
            if p and p.kind==resource.kind:matches.append(p)
        return choose_fresh_url(resource.url,(p.url for p in matches))
    finally:
        page.remove_listener("response",observed)
        page.close()

"""Refresh a signed acquisition address from its original, verified browser page.

Never fabricate, edit, or replay a signature. Only accept a unique freshly
observed URL that retains origin, path and all non-signature query values.
A receipt continues to identify the original selected inventory row.
"""
import re
import time
from dataclasses import dataclass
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

def edge_token(value):
    """Recognize an observed Akamai-style EdgeAuth envelope, not arbitrary tokens."""
    pairs=[part.partition("=") for part in value.split("~")]
    if any(not k or not sep or not v for k,sep,v in pairs):return None
    fields={k:v for k,sep,v in pairs}
    if len(fields)!=len(pairs) or not {"exp","hmac"}<=fields.keys():return None
    if not fields["exp"].isdigit() or not re.fullmatch(r"[0-9a-fA-F]{32,128}",fields["hmac"]):return None
    if "st" in fields and not fields["st"].isdigit():return None
    return fields

def _edge_query(pairs):
    tokens=[(k,v) for k,v in pairs if k in ("hdnts","hdntl")]
    if len(tokens)!=1:return None
    key,value=tokens[0]
    fields=edge_token(value)
    if not fields:return None
    return key,fields

def locator_expired(url,now=None):
    """Known absolute expiry only; no guessing from other query parameters."""
    try:token=_edge_query(parse_qsl(urlsplit(url).query,max_num_fields=100))
    except ValueError:return False
    fields=token[1] if token else None
    return fields is not None and int(fields["exp"]) <= (time.time() if now is None else now)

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
    elif keys&{"hdnts","hdntl"}:
        token=_edge_query(pairs)
        if not token:return None
        key,fields=token
        # Preserve ACL, IP and all other non-time/non-signature token fields.
        immutable=tuple((k,v) for k,v in pairs if k!=key)
        constraints=tuple(sorted((k,v) for k,v in fields.items() if k not in ("st","exp","hmac")))
        return (u.scheme,u.netloc,u.path,"edgeauth-"+key,immutable,constraints)
    else:return None
    immutable=tuple((k,v) for k,v in pairs if k.lower() not in auth)
    return (u.scheme,u.netloc,u.path,family,immutable)

def choose_fresh_url(original, urls):
    key=stable_locator(original)
    if key is None:return None
    candidates={url for url in urls if url!=original and stable_locator(url)==key and not locator_expired(url)}
    return next(iter(candidates)) if len(candidates)==1 else None

def authorization_status(exc):
    """Recognize real denial/expiry status, not unrelated decoder or disk errors."""
    seen=set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        response=getattr(exc,"response",None)
        status=getattr(response,"status_code",None) or getattr(exc,"status",None) or getattr(exc,"code",None)
        if status in (401,403,410):return status
        # yt-dlp may expose an HTTPError only in its wrapped error text.
        match=re.search(r"\bHTTP(?: Error| error| status)?[ :]+(401|403|410)\b",str(exc))
        if match:return int(match[1])
        exc=exc.__cause__ or exc.__context__
    return None

def authorization_failure(exc):
    return authorization_status(exc) is not None

@dataclass(frozen=True)
class RefreshEvidence:
    url: str
    evidence: str
    response_status: int | None = None
    referer: str | None = None

def safe_observed_referer(value):
    # Forward only the ordinary, actual referrer for the successful resource
    # request, never authentication or signed-query data from a browser header.
    if not isinstance(value,str) or not value or len(value)>2048 or any(c.isspace() or ord(c)<32 for c in value):
        return None
    try:u=urlsplit(value)
    except ValueError:return None
    if (u.scheme in ("http","https") and u.hostname and not u.username and not u.password
            and not u.query and not u.fragment):
        return value
    return None

def refresh_evidence(original,urls,records):
    fresh=choose_fresh_url(original,urls)
    if not fresh:return None
    observed=[r for r in records if r["url"]==fresh and 200<=r["status"]<300]
    if not observed:
        denied=[r for r in records if r["url"]==fresh and r["status"] in (401,403,410)]
        if denied:return RefreshEvidence(fresh,"browser_denied",denied[0]["status"])
        return RefreshEvidence(fresh,"rendered_link")
    # Do not guess the referrer when conflicting requests were observed.
    refs={safe_observed_referer(r.get("referer")) for r in observed}
    return RefreshEvidence(fresh,"browser_response",observed[0]["status"],next(iter(refs)) if len(refs)==1 else None)

def refresh_from_browser(context, resource, stopped=lambda:False, wait_ms=None, details=False):
    """One bounded revisit, no discovery crawl, no speculative link requests."""
    if not stable_locator(resource.url) or not resource.source_page or stopped():return None
    if wait_ms is None:wait_ms=6500 if resource.kind=="media" else 2400
    page=context.new_page(background=True)
    records=[]
    def observed(response):
        try:
            frame=response.request.frame
            if frame.page!=page:return
            while frame.parent_frame is not None:frame=frame.parent_frame
            try:referer=safe_observed_referer(response.request.headers.get("referer"))
            except Exception:referer=None
            data={"url":response.url,"status":response.status,
                  "content_type":response.headers.get("content-type",""),
                  "content_disposition":response.headers.get("content-disposition",""),
                  "top":logical_url(frame.url),
                  "referer":referer}
            if plausible_record(data) or (data["status"] in (401,403,410) and stable_locator(data["url"])==stable_locator(resource.url)):
                records.append(data)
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
        evidence=refresh_evidence(resource.url,(p.url for p in matches),[r for r in records if r["top"]==actual])
        return evidence if details else evidence.url if evidence and evidence.evidence!="browser_denied" else None
    finally:
        page.remove_listener("response",observed)
        page.close()

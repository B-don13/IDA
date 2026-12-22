"""JSON-safe diagnostic URL redaction and interruption classification."""
import json
import re
from urllib.parse import urlsplit,urlunsplit

URL=re.compile(r'https?://[^\s"<>\\]+',re.I)

def redact_url(url):
    """Strip query-bearing authorization values before JSON serialization."""
    try:
        parts=urlsplit(url)
        if parts.scheme not in ("http","https") or not parts.netloc or not parts.query:return url
        return urlunsplit((parts.scheme,parts.netloc,parts.path,"[redacted]",parts.fragment))
    except ValueError:return url

# Some engines print only an abbreviated query rather than its full URL.
# Redact the recognized signature envelope even in such error fragments.
SIGNED_FRAGMENT=re.compile(r"(?i)(?:hdnts|hdntl|x-amz-signature|x-goog-signature|hmac|signature|sig)\s*(?:=|%3D)[^\s&\"'<>]+")
def redact(value):
    """Sanitize nested data values, including URLs embedded in an error string."""
    if isinstance(value,dict):return {k:redact(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [redact(v) for v in value]
    if isinstance(value,str):return SIGNED_FRAGMENT.sub("[redacted signature]",URL.sub(lambda m:redact_url(m.group(0)),value))
    return value

def issue_counts(issues):
    """Interrupted, deferred traversal is not a genuine discovery failure."""
    failed=deferred=0
    for raw in issues:
        try:row=json.loads(raw) if isinstance(raw,str) else raw
        except (TypeError,ValueError):row={}
        if isinstance(row,dict) and row.get("status")=="deferred":deferred+=1
        else:failed+=1
    return failed,deferred

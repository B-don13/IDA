"""Output identity policy; Scrapy still owns request fingerprints and traversal."""
from urllib.parse import urlsplit, urlunsplit, unquote
import re

def textbook_route(url):
    return "/learning/course/" in unquote(urlsplit(url).path)

def lesson_route(url):
    path=unquote(urlsplit(url).path)
    return textbook_route(url) and ("type@vertical" in path or "/unit-" in path)

def sequence_alias(url):
    path=unquote(urlsplit(url).path)
    return textbook_route(url) and bool(re.search(r"/(?:first|last)/?$",path))

def logical_url(url):
    u=urlsplit(url)
    # An HTTP origin with no path and with "/" represents the same root.
    # Preserve query/fragment because they may encode a real application state.
    if u.scheme in ("http","https") and u.netloc and not u.path:
        return urlunsplit((u.scheme,u.netloc,"/",u.query,u.fragment))
    # Only remove a verified same-document anchor on this textbook profile.
    # Other sites can use fragments for real application routing.
    if lesson_route(url) and u.fragment=="unit-content":
        return urlunsplit((u.scheme,u.netloc,u.path,u.query,""))
    return url

def matching_lesson(requested, observed):
    if lesson_route(requested):
        return logical_url(requested)==logical_url(observed)
    if sequence_alias(requested):
        a,b=urlsplit(requested),urlsplit(observed)
        return (a.scheme,a.netloc)==(b.scheme,b.netloc) and lesson_route(observed) and b.path.startswith(a.path.rstrip("/").rsplit("/",1)[0]+"/")
    return True



def hash_route(url):
    """Recognize explicit client-router paths, not ordinary document anchors."""
    return urlsplit(url).fragment.startswith(("/", "!/"))

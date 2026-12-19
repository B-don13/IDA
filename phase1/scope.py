"""Shared scope policy for GUI, Scrapy links and browser redirect checks.

Numeric curriculum routes commonly have distinct enrolled landing and
lesson URL families. Recognize the route shape, not a specific provider.
Explicit host scope remains unrestricted within that host.
"""
import re
from urllib.parse import urlsplit

_COURSE = re.compile(r"/courses/(?:enrolled/)?(\d+)(?:/|$)")
_COURSE_ROOT = re.compile(r"/courses/(?:enrolled/)?(\d+)/?$")
_TEXTBOOK = re.compile(r"(/learning/course/[^/]+)(?:/|$)")

def default_scope(url):
    s = urlsplit(url)
    if s.scheme not in ("https", "http") or not s.netloc:
        raise ValueError("Enter an HTTP or HTTPS page address.")
    course = _COURSE.match(s.path)
    textbook = _TEXTBOOK.match(s.path)
    path = (f"/courses/{course[1]}/" if course else
            textbook[1] + "/" if textbook else "/")
    return f"{s.scheme}://{s.netloc}{path}"

def scope_pattern(scope):
    """One rule for native Scrapy LinkExtractor and browser redirect validation."""
    s = urlsplit(scope)
    if s.scheme not in ("https", "http") or not s.netloc:
        raise ValueError("Scope must be an HTTP or HTTPS address.")
    if s.query or s.fragment:
        raise ValueError("Scope must be a URL path, without query or fragment.")
    origin = re.escape(f"{s.scheme}://{s.netloc}")
    course = _COURSE_ROOT.fullmatch(s.path)
    if course:
        # Boundary is essential: course 123 must not include course 1234.
        return rf"^{origin}/courses/(?:enrolled/)?{course[1]}(?:/|[?#]|$)"
    base = s.path.rstrip("/")
    return rf"^{origin}{re.escape(base)}(?:/|[?#]|$)"

def inside(url, scope):
    return bool(re.match(scope_pattern(scope), url))

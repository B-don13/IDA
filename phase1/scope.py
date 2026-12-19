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

def inside(url, scope, aliases=()):
    if re.match(scope_pattern(scope), url):return True
    if not numeric_course_id(scope):return False
    s=urlsplit(scope);u=urlsplit(url)
    if (s.scheme,s.netloc)!=(u.scheme,u.netloc):return False
    key=lesson_alias_key(url)
    if key is None:return False
    if url in aliases:return True
    return any(lesson_alias_key(candidate)==key for candidate in aliases)

def numeric_course_id(scope):
    match=_COURSE_ROOT.fullmatch(urlsplit(scope).path)
    return match[1] if match else None

# Only exact, independently observed lesson routes can expand numeric scope.
_SLUG_LECTURE=re.compile(r"/courses/([a-zA-Z0-9][a-zA-Z0-9_-]*)/lectures/(\d+)/?$")

def lesson_alias_key(url):
    s=urlsplit(url)
    match=_SLUG_LECTURE.fullmatch(s.path)
    if not match:return None
    return (s.scheme,s.netloc,s.path.rstrip("/"))

def course_alias_pattern(scope):
    s=urlsplit(scope)
    if not numeric_course_id(scope):return None
    return (r"^"+re.escape(f"{s.scheme}://{s.netloc}")+
            r"/courses/[a-zA-Z0-9][a-zA-Z0-9_-]*/lectures/\d+(?:/|[?#]|$)")

def access_problem(requested,observed,status,has_password=False):
    """Explain what the existing browser actually returned; never infer access."""
    if status in (401,403):
        return f"Website returned HTTP {status}; verify access in your existing browser session."
    if status in (404,410):
        return f"Website returned HTTP {status}; the requested page is unavailable."
    if has_password:
        return "Browser reached a sign-in form. Sign in normally in Chrome, then retry discovery."
    # A changed URL to a recognized sign-in/SSO route is distinct from an
    # ordinary out-of-scope site redirect. Don't classify /account as login.
    if requested!=observed and re.search(r"(?:^|/)(?:log[-_]?in|sign[-_]?in|sso|oauth2?|authorize)(?:/|$)",urlsplit(observed).path,re.I):
        return "Browser redirected to a sign-in or authorization page. Sign in normally in Chrome, then retry discovery."
    return ""

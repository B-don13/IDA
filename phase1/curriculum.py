"""Read exact lecture-route aliases from corroborated course outline structure.

No site hostnames, no external search, no fabricated URLs. Numeric curriculum
landing/lesson scope is expanded only to actually linked lesson paths in the
course outline, never to an entire slug or another course.
"""
from collections import defaultdict
from urllib.parse import urljoin,urlsplit,urlunsplit
from lxml import html
from .scope import numeric_course_id,inside,lesson_alias_key

def _class(name):
    return 'contains(concat(" ",normalize-space(@class)," ")," '+name+' ")'

def observed_course_aliases(content,source,scope,known=()):
    course=numeric_course_id(scope)
    if not course or not inside(source,scope,known):return set()
    doc=html.fromstring(content)
    # Course landing and authenticated lesson sidebar use different outline
    # containers. Restrict adaptation to these recognizable curriculum sections.
    xpath=('//*['+_class("slim-section")+' or '+_class("course-section")+']'
           '//*['+_class("lectures")+' or '+_class("section-list")+']//a[@href]/@href')
    candidates=defaultdict(set)
    origin=urlsplit(scope)
    for raw in doc.xpath(xpath):
        url=urljoin(source,raw)
        s=urlsplit(url)
        if (s.scheme,s.netloc)!=(origin.scheme,origin.netloc):continue
        key=lesson_alias_key(url)
        if not key:continue
        slug=s.path.split("/")[2]
        # Numeric links belong strictly to the explicit ID.
        if slug.isdigit():continue
        clean=urlunsplit((s.scheme,s.netloc,s.path.rstrip("/"),s.query,""))
        candidates[slug].add(clean)
    if not candidates:return set()
    # Multiple unrelated slug families are ambiguous. Admit just a single
    # corroborated family or a previously approved family present in this outline.
    established={urlsplit(u).path.split("/")[2] for u in known if lesson_alias_key(u)}
    matching=established.intersection(candidates)
    if len(matching)==1:
        return candidates[next(iter(matching))]
    if len(candidates)==1:
        group=next(iter(candidates.values()))
        # A single link could be a recommendation, not a curriculum.
        if len(group)>=2:return group
    return set()

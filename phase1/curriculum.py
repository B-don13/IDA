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

def current_lesson_metadata(doc,canonical):
    """Resolve the exact current lesson against its own course-outline group.

    A numeric lesson address and a corroborated slug link can identify the
    same lesson, but an identical lecture number on another course cannot.
    Never use the first sidebar section just because it appears first.
    Return (course, section, heading) when there is unambiguous evidence.
    """
    import re
    u=urlsplit(canonical)
    match=re.fullmatch(r"/courses/(\d+)/lectures/(\d+)/?",u.path)
    if not match:return None
    course_id,lesson_id=match.groups()
    found=[]
    for group in doc.xpath('//*['+_class("course-section")+']'):
        labels=group.xpath('./*['+_class("section-title")+']')
        if len(labels)!=1:continue
        section=" ".join(labels[0].text_content().split())
        if not section:continue
        for a in group.xpath('.//*['+_class("section-list")+']//a[@href]'):
            target=urlsplit(urljoin(canonical,a.get("href","")))
            if (target.scheme,target.netloc)!=(u.scheme,u.netloc):continue
            route=re.fullmatch(r"/courses/([a-zA-Z0-9][a-zA-Z0-9_-]*)/lectures/(\d+)/?",target.path)
            if not route or route[2]!=lesson_id:continue
            if route[1]!=course_id:
                if route[1].isdigit() or a.get("data-ss-course-id")!=course_id or a.get("data-ss-lecture-id")!=lesson_id:continue
            # Ancestor group and exact matched lesson provide evidence for
            # the section. The heading must be corroborated by the lesson's
            # own accessible name, without the trailing displayed runtime.
            label_nodes=a.xpath('.//*['+_class("lecture-name")+']')
            label=" ".join((label_nodes[0] if label_nodes else a).text_content().split())
            label=re.sub(r"\s*\(\d+:\d{2}(?::\d{2})?\)\s*$","",label).strip()
            courses=group.xpath('ancestor::*['+_class("course-sidebar")+'][1]//h2[not(ancestor::*['+_class("course-section")+'])]')
            course=" ".join(courses[0].text_content().split()) if len(courses)==1 else ""
            # Do not silently replace a heading with a generic Start/Continue
            # action; require exact visible lesson-title corroboration.
            visible=[ " ".join(node.text_content().split()) for node in doc.xpath(
                '//h2['+_class("section-title")+' and not(ancestor::*['+_class("course-section")+' or '+_class("course-sidebar")+'])]')]
            heading=label if label and label in visible else ""
            found.append((course,section,heading))
    unique=set(found)
    return next(iter(unique)) if len(unique)==1 else None

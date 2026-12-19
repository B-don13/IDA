"""General-purpose course/section relationships from corroborated page headings.

Do not rely on a particular provider's URL layout. Require repeated lesson
references to an independently discovered landing-page heading before
assigning a course name, then propagate to related files/media.
"""
from collections import Counter
from dataclasses import replace

def associate_courses(rows):
    rows=list(rows)
    landing={p.heading.casefold():p.heading for p in rows
             if p.kind=="html" and not p.wgu and p.heading}
    references=Counter(p.h2.casefold() for p in rows if p.kind=="html"
                       and not p.wgu and p.h2
                       and (not p.course or p.course.casefold()==p.h2.casefold())
                       and p.h2.casefold()!=p.heading.casefold())
    corroborated={key:title for key,title in landing.items()
                  if references[key]>=2}
    updated={}
    for p in rows:
        if p.kind!="html" or p.wgu or p.course:continue
        match=corroborated.get(p.h2.casefold()) or corroborated.get(p.heading.casefold())
        if match:updated[p.url]=replace(p,course=match)
    parents={p.url:updated.get(p.url,p) for p in rows if p.kind=="html"}
    for p in rows:
        if p.kind=="html" or not p.source_page:continue
        parent=parents.get(p.source_page)
        if parent is None:continue
        course=p.course or parent.course
        section=p.section or parent.section
        if course!=p.course or section!=p.section or not p.parent_title or not p.parent_heading:
            updated[p.url]=replace(p,course=course,section=section,parent_title=p.parent_title or parent.title,
                                   parent_heading=p.parent_heading or parent.heading)
    return [updated.get(p.url,p) for p in rows]


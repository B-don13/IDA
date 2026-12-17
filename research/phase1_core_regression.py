"""Fast deterministic contract checks for existing and generalized IDA metadata.

The real Windows SingleFile/Playwright/Scrapy integration is a separate test.
"""
from phase1.metadata import Page, extract, plan_paths
from phase1.identity import logical_url
from phase1.controller import inside

base="https://apps.cgp-oex.wgu.edu/learning/course/course-v1:WGUx+OEX0467+v02/"
lesson=base+"block-v1:WGUx+OEX0467+v02+type@sequential+block@a/block-v1:WGUx+OEX0467+v02+type@vertical+block@b"
other=base+"block-v1:WGUx+OEX0467+v02+type@sequential+block@a/block-v1:WGUx+OEX0467+v02+type@vertical+block@c"
def fixture(url,group,heading):
    return f"""<html><head><title>Overview | {group} | Fictional Course | WGU-CGP-OEX</title>
      <link rel="canonical" href="{url}#unit-content"></head>
      <body><div class="unit"><h3>{heading}</h3></div></body></html>"""
pairs=[("Section 1: Course Overview","Welcome"),
       ("Exam Readiness","Exam prep"),
       ("Course Introduction","Welcome to Practical Applications of Prompt"),
       ("Course Practice Test","Course Practice Test")]
for group,heading in pairs:
    p=extract(fixture(lesson,group,heading),lesson)
    assert p.wgu and p.section==group and p.heading==heading
    assert p.url==logical_url(lesson+"#unit-content")
    assert not any(c in str(plan_paths([p])[0]) for c in ('<','>','|','?','*'))
intro=extract(fixture(lesson,pairs[2][0],"Same"),lesson)
practice=extract(fixture(other,pairs[3][0],"Same"),other)
paths=plan_paths([intro,practice])
assert paths[0].parts[0]=="Course Introduction" and paths[1].parts[0]=="Course Practice Test"
dup=plan_paths([intro,intro])
assert dup[0]!=dup[1] and dup[1].stem.endswith(" (2)")
shell=extract("<html><title>Course |</title><body></body></html>",lesson)
assert not shell.wgu
generic=extract("<html><title>Ordinary Page</title><h1>Some other website</h1></html>","https://example.org/docs")
assert not generic.wgu and generic.heading=="Some other website"
assert logical_url("https://example.org/#route/one")=="https://example.org/#route/one"
assert inside(lesson,base) and not inside("https://other.test",base)
print("IDA_CORE_PASS four WGU grouping classes incl unnumbered, canonical aliases, generic fallback, naming collisions and scope")

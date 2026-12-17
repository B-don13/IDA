import json
"""Fast deterministic contract checks for existing and generalized IDA metadata.

The real Windows SingleFile/Playwright/Scrapy integration is a separate test.
"""
from phase1.metadata import Page, extract, plan_paths,render_template
from phase1.identity import logical_url
from phase1.controller import inside
from phase1.session import store,restore,NAME as SESSION_NAME
from phase1.presets import save_preset,read_presets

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

custom=plan_paths([intro,practice],filename_template="{Title} - {Heading}",folder_template="{Course}/{Section}")
assert len(custom[0].parts)==3 and custom[0].parts[0]=="Fictional Course"
assert "Same" in custom[0].name and "Section 1：" not in custom[0].name
assert render_template(intro,"{PublishedDate}") == ""
try:
    render_template(intro,"{NotAField}")
    raise AssertionError("Missing-field name should fail")
except ValueError:pass
print("IDA_TEMPLATE_PASS title+heading, hierarchical course/section folder, missing publication date and unknown field")

from tempfile import TemporaryDirectory
from pathlib import Path
from dataclasses import asdict
with TemporaryDirectory() as d:
    path=store(d,{"address":lesson,"scope_value":"","scope_resolved":base,
        "rows":[{"page":asdict(intro),"path":"Course Introduction/lesson.html","selected":True}]})
    data,rows=restore(path)
    assert len(rows)==1 and not rows[0][3]  # A stale label never proves bytes exist.
print("IDA_SESSION_PASS read/write and verified-output-only resume")

with TemporaryDirectory() as d:
    config=Path(d)/"presets.json"
    save_preset("My reusable profile",{"name_mode":"Heading","section_folders":True,"file_template":"{Topic} - {Heading}","folder_template":"{Course}/{Section}","custom_selectors":{"Topic":".unit h3"}},config)
    assert read_presets(config)["My reusable profile"]["custom_selectors"]=={"Topic":".unit h3"}
    selected=extract(fixture(lesson,"Course Introduction","A sample lesson"),lesson,{"Topic":".unit h3"})
    assert selected.custom["Topic"]=="A sample lesson"
    named=plan_paths([selected],filename_template="{Topic} - {Heading}",folder_template="{Course}/{Section}")
    assert named[0].parts[0]=="Fictional Course" and "A sample lesson" in named[0].name
    none=extract(fixture(lesson,"Course Introduction","Other"),lesson,{"Topic":".missing"})
    assert none.custom["Topic"]==""
print("IDA_PRESET_PASS custom CSS, reusable named profile, missing selector fallback and template")

from phase1.observed import candidate,plausible_record
source=extract("<html><title>Generic Course</title><h1>Page</h1></html>","https://example.org/topic")
headless={"url":"https://example.org/file/id123","status":200,"content_type":"application/pdf","request_type":"fetch"}
assert plausible_record(headless)
new=candidate(headless,source)
assert new.kind=="file" and new.mime_type=="application/pdf" and new.source_page==source.url
assert plan_paths([new])[0].suffix==".pdf"
assert candidate({**headless,"content_type":"text/html"},source) is None
assert candidate({**headless,"status":403},source) is None
assert candidate({**headless,"content_type":"application/json"},source) is None
stream=candidate({**headless,"content_type":"application/vnd.apple.mpegurl"},source)
assert stream.kind=="media" and plan_paths([stream])[0].suffix==".mp4"
print("IDA_OBSERVED_PASS native response MIME classification, extensionless PDF, stream output, unsupported exclusion")

from scrapy.http import HtmlResponse
from phase1.scrapy_discovery import WebsiteSpider
scope="https://example.org/limits/"
spider=WebsiteSpider(start=scope+"root",scope=scope,exclude_terms=["private","ignore-me"])
ex=spider._rules[0].link_extractor
document=HtmlResponse(url=scope+"root",body=(
    '<a href="/limits/child">Child</a><a href="/limits/private">Private</a>'
    '<a href="/limits/ignore-me">Exclude</a><a href="/other">Wrong scope</a>'
).encode(),encoding="utf-8")
urls=[l.url for l in ex.extract_links(document)]
assert urls==[scope+"child"],urls
print("IDA_CRAWL_RULES_PASS native Scrapy LinkExtractor scope and literal exclusions")

from phase1.observed import content_disposition_filename
opaque={"url":"https://example.org/files/token-872","status":200,
        "content_type":"application/octet-stream",
        "content_disposition":"attachment; filename*=UTF-8''Unit%20Instructions.docx",
        "request_type":"fetch"}
header_doc=candidate(opaque,source)
assert header_doc.kind=="file"
assert header_doc.download_name=="Unit Instructions.docx",header_doc
assert plan_paths([header_doc])[0].name=="Unit Instructions.docx"
assert content_disposition_filename('attachment; filename="../../weird.pdf"')=="weird.pdf"
assert candidate({**opaque,"content_disposition":"","content_type":"application/octet-stream"},source) is None
assert candidate({**opaque,"content_type":"text/html"},source) is None
print("IDA_ATTACHMENT_HEADERS_PASS RFC5987 filename, opaque MIME, sanitization and HTML denial")

from phase1.metadata import generic_section
ordinary=extract("""<html><head><title>My Guide</title>
  <meta property="og:site_name" content="Developer Library"></head>
  <body><h1>Lesson 2: Routing</h1><nav aria-label="Breadcrumb"><ol>
  <li>Home</li><li>Protocols</li><li>Lesson 2: Routing</li></ol></nav>
  <div class="section">An enormous block of article text must not be the section name.</div></body></html>""",
  "https://example.org/protocols/routing")
assert ordinary.section=="Protocols" and ordinary.site=="Developer Library",ordinary
assert plan_paths([ordinary],folder_template="{Site}/{Section}")[0].parts[:2]==("Developer Library","Protocols")
sem=extract('<html><head><meta property="article:section" content="Networking"></head><body><h1>Routing</h1></body></html>',
    "https://example.org/foo")
assert sem.section=="Networking",sem
plain=extract('<html><title>Page</title><h1>Hi</h1><div class="section"><p>'+("long text "*200)+'</p></div></html>',
    "https://example.org/foo")
assert not plain.section and plan_paths([plain])[0].parent.as_posix()=="Uncategorized"
assert render_template(ordinary,"{Site} - {Section} - {Heading}")=="Developer Library - Protocols - Lesson 2: Routing"
print("IDA_GENERIC_SECTION_PASS semantic article section, breadcrumb grouping, site metadata and long-container exclusion")

from phase1.resources import extract_candidates as source_assets
image_parent=extract('<html><title>Site</title><h1>Article</h1></html>',"https://example.org/article")
markup='<html><img src="/logo.svg" alt="Logo"><a href="/manual.pdf">Document</a></html>'
assert len(source_assets(markup,image_parent))==1
with_images=source_assets(markup,image_parent,include_images=True)
assert len(with_images)==2 and any(p.url.endswith("logo.svg") and p.kind=="file" for p in with_images)
picture=candidate({"url":"https://example.org/hidden-image","status":200,
                   "content_type":"image/svg+xml","request_type":"fetch"},image_parent)
assert picture.mime_type=="image/svg+xml" and plan_paths([picture])[0].suffix==".svg"
print("IDA_INDIVIDUAL_IMAGES_PASS opt-in DOM inclusion and native response image classification")

from phase1.controller import verify as verify_singlefile
from phase1.metadata import normalize_space
url="https://example.org/world/countries"
discovery_html='<html><title>Countries of the World: A Simple Example</title><h1>Countries of the World: A Simple Example\n                            250 items</h1></html>'
capture_html='<html><title>Countries of the World: A Simple Example</title><h1>Countries of the World: A Simple Example\n 250 items</h1></html>'
discovery_page=extract(discovery_html,url)
assert discovery_page.heading=="Countries of the World: A Simple Example 250 items"
assert normalize_space("Something\n \tElse")=="Something Else"
assert verify_singlefile(capture_html,discovery_page)
assert "250 items" in plan_paths([discovery_page])[0].name
try:
    verify_singlefile(capture_html.replace("250 items","251 items"),discovery_page)
    raise AssertionError("A semantically different heading was silently accepted")
except ValueError:pass
print("IDA_WHITESPACE_PASS legitimate SingleFile indentation reflow accepted; changed heading rejected")


# Test 3: a user-visible download button is a file inventory candidate,
# not a recursive HTML page and never a discovery-stage browser download.
from phase1.link_policy import is_resource_link,excluded_action
from phase1.reporting import redact,issue_counts
testroot="https://test.example/course/"
markup="""<html><title>My Course</title><h1>Lesson 1</h1>
    <a href="/course/lesson-two">Next lesson</a>
    <a href="/course/video_download_link/123">Download this video</a>
    <a href="/sign_out">Sign out</a></html>"""
source=extract(markup,testroot)
assets=source_assets(markup,source)
assert len(assets)==1 and assets[0].url.endswith("/video_download_link/123")
assert assets[0].extension_hint==".mp4" and assets[0].source_page==source.url
assert assets[0].mime_type=="" and "Lesson 1 - Video" in plan_paths(assets)[0].name
spider=WebsiteSpider(start=testroot,scope="https://test.example/")
ex=spider._rules[0].link_extractor
candidates=ex.extract_links(HtmlResponse(url=testroot,body=markup.encode(),encoding="utf-8"))
links=spider.normalize_links(candidates)
assert any(x.url.endswith("/lesson-two") for x in links)
assert not any("download_link" in x.url or "sign_out" in x.url for x in links)
assert is_resource_link(testroot+"video_download_link/123","Download this video")
assert is_resource_link(testroot+"video_download_link/123")  # old retry seed without link text
assert excluded_action("https://test.example/sign_out")
assert not is_resource_link(testroot+"lesson-two","Read this lesson")
report={"pages":[{"url":"https://site.test/file.mp4?X-Amz-Signature=123&token=abc"}],
    "events":[{"error":"Downloading https://site.test/file.mp4?X-Amz-Date=1&secret=2 failed"}]}
clean=redact(report)
assert json.loads(json.dumps(clean))==clean
assert "token=abc" not in json.dumps(clean) and "secret=2" not in json.dumps(clean)
assert issue_counts(['{"status":"deferred"}','{"error":"unreachable"}'])==(1,1)
print("IDA_ROUTING_PASS download candidate preserved, browser navigation suppressed, source/naming, valid diagnostic JSON, deferred status")


# Test 3 corpus exposed repeated course section names across three courses.
# Corroborate course titles against independently discovered landing headings.
from phase1.associations import associate_courses
course_url="https://lesson.example/"
landing=Page(course_url+"catalog/alpha","Example Course A","Example Course A","","",False)
unit1=Page(course_url+"unit/a","Unit A","Unit A","Introduction (5m)","",False,h2="Example Course A")
unit2=Page(course_url+"unit/b","Unit B","Unit B","Introduction (5m)","",False,h2="Example Course A")
other_landing=Page(course_url+"catalog/beta","Example Course B","Example Course B","","",False)
other1=Page(course_url+"unit/c","Unit C","Unit C","Introduction (5m)","",False,h2="Example Course B")
other2=Page(course_url+"unit/d","Unit D","Unit D","Introduction (5m)","",False,h2="Example Course B")
file=Page(course_url+"video_download_link/10","Video","Video","","",False,kind="file",
    source_page=unit1.url,extension_hint=".mp4")
source_pages=[landing,unit1,unit2,other_landing,other1,other2,file]
associated=associate_courses(source_pages)
assert associated[0].course=="Example Course A" and associated[1].course=="Example Course A"
assert associated[3].course=="Example Course B" and associated[4].course=="Example Course B"
assert associated[6].course=="Example Course A" and associated[6].section=="Introduction (5m)"
paths=plan_paths(associated)
assert paths[1].parts[:2]==("Example Course A","Introduction (5m)")
assert paths[4].parts[:2]==("Example Course B","Introduction (5m)")
assert paths[6].suffix==".mp4"
assert associate_courses([intro,practice])==[intro,practice]
print("IDA_COURSE_CONTEXT_PASS corroborated generic course hierarchy, source-file inheritance, WGU unchanged")

"""Focused regression: route families, prefix boundaries, natural multi-type view."""
from pathlib import PurePosixPath
from phase1.scope import default_scope, inside
from phase1.metadata import Page
from phase1.inventory_view import visible_indexes, natural_key
from phase1.reporting import issue_counts

host="https://courses.example.test"
landing=host+"/courses/enrolled/417695"
scope=default_scope(landing)
assert scope==host+"/courses/417695/"
assert all(inside(url,scope) for url in (landing,landing+"?x=1",host+"/courses/417695",
    host+"/courses/417695/lectures/12",host+"/courses/417695/lectures/12#content"))
assert not any(inside(url,scope) for url in (host+"/courses/4176950/lectures/12",
    host+"/courses/enrolled/417696",host+"/",host+"/sign-in",
    "https://another.example.test/courses/417695/lectures/12"))
assert inside(host+"/courses/417695/lectures/12",landing)
assert inside(host+"/courses/417696",host+"/")
assert not inside(host+"/courses/417695/other",host+"/courses/417695/lectures/")
assert default_scope(host+"/learning/course/fictional/one")==host+"/learning/course/fictional/"
assert default_scope(host+"/docs/start")==host+"/"
assert not inside(host+"/docs2",host+"/docs")
assert not inside("https://courses.example.test.evil.test/docs",host+"/")
assert issue_counts(['{"status":"deferred","reason":"Configured page limit reached"}','actual failure'])==(1,1)
assert sorted(["Section 10","Section 2","Section 1"],key=natural_key)==["Section 1","Section 2","Section 10"]
pages=[Page(host+"/lesson/"+str(n),f"Lesson {n}",f"Lesson {n}","","",False) for n in (10,2,1)]
pages.append(Page(host+"/handout.pdf","Handout","Handout","","",False,kind="file"))
paths=[PurePosixPath(p.heading) for p in pages]
assert visible_indexes(pages,paths,set(),type_filter="Web page, Document",sort_field="heading")==[3,2,1,0]
assert visible_indexes(pages,paths,set(),type_filter="None")==[]
assert visible_indexes(pages,paths,{0},type_filter="Web page, Document",selected_only=True)==[0]
print("PASS: shared course scope, explicit scopes, limit classification, natural sort, multi-type selection")

from phase1.curriculum import observed_course_aliases
markup='''<html><title>Course</title><div class="slim-section"><div class="lectures">
<a href="/courses/curriculum-slug/lectures/10">Lesson A</a>
<a href="/courses/curriculum-slug/lectures/11">Lesson B</a>
</div></div><a href="/courses/unrelated-slug/lectures/12">Recommended</a></html>'''
aliases=observed_course_aliases(markup,landing,scope)
assert len(aliases)==2
assert inside(host+"/courses/curriculum-slug/lectures/10",scope,aliases)
assert not inside(host+"/courses/curriculum-slug/lectures/12",scope,aliases)
assert not inside(host+"/courses/unrelated-slug/lectures/12",scope,aliases)
assert not inside("https://another.site/courses/curriculum-slug/lectures/10",scope,aliases)
assert not observed_course_aliases(markup,host+"/courses/enrolled/999",scope)
assert not observed_course_aliases(markup.replace("curriculum-slug/lectures/11","unrelated-slug/lectures/11"),landing,scope)
assert not observed_course_aliases('<a href="/courses/curriculum-slug/lectures/10">Other</a>',landing,scope)
print("PASS: exact observed course slug curriculum aliases, ambiguity rejection, no unrelated recommendation expansion")

from phase1.metadata import plan_paths
from phase1.media_kind import caption_playlist,caption_language
caption=Page(host+"/media/textstream_eng=1000.m3u8","Caption","Caption","","",False,kind="media",mime_type="application/x-mpegurl")
video=Page(host+"/media/master.m3u8","Stream","Stream","","",False,kind="media",mime_type="application/x-mpegurl")
vtt=Page(host+"/captions/en.vtt","Caption","Caption","","",False,kind="file",mime_type="text/vtt")
assert caption_playlist(caption)
assert caption_language(caption.url)=="eng"
assert not caption_playlist(video) and not caption_playlist(vtt)
assert [p.suffix for p in plan_paths([caption,video,vtt])]==[".vtt",".mp4",".vtt"]
print("PASS: explicit caption playlist plans WebVTT, regular stream plans MP4 and direct VTT retained")

from phase1.identity import logical_url
assert logical_url(host)==logical_url(host+"/")
assert logical_url(host+"?mode=one")==host+"/?mode=one"
assert logical_url(host+"/path")!=logical_url(host+"/path/")
print("PASS: equivalent origin-root canonical addresses; preserve actual path and query distinctions")


# Actual observed lesson sidebar shape: earlier section is not the current
# section, slug aliases carry numeric course and lecture corroboration.
from phase1.metadata import extract
from phase1.associations import associate_courses
from phase1.resources import extract_candidates
lesson=host+"/courses/417695/lectures/15"
outline='''<html><head><title>Lesson Two | Example</title></head><body>
<div class="course-sidebar"><div><h2>Example Course</h2></div>
<div class="course-section"><div class="section-title">Getting Started</div>
<ul class="section-list"><li><a href="/courses/example/lectures/1" data-ss-course-id="417695" data-ss-lecture-id="1">Other Lesson</a></li></ul></div>
<div class="course-section"><div class="section-title">Machine Learning (30m)</div>
<ul class="section-list"><li><a href="/courses/example/lectures/15" data-ss-course-id="417695" data-ss-lecture-id="15"><span class="lecture-name">Lesson Two (6:26)</span></a></li></ul></div></div>
<h2 class="section-title">Lesson Two</h2><video><track src="/textstream_eng=1000.m3u8" srclang="en"></video>
</body></html>'''
p=extract(outline,lesson)
assert (p.course,p.section,p.heading,p.title)==("Example Course","Machine Learning (30m)","Lesson Two","Lesson Two | Example")
track=extract_candidates(outline,p)[0]
assert caption_playlist(track) and track.section==p.section and track.course==p.course
assert plan_paths([p,track])[1].suffix==".vtt"
assert "Machine Learning" in str(plan_paths([p,track])[1])
wrong=extract(outline.replace('data-ss-course-id="417695" data-ss-lecture-id="15"','data-ss-course-id="999" data-ss-lecture-id="15"'),lesson)
assert wrong.section not in ("Getting Started","Machine Learning (30m)") and not wrong.course
ambiguous=outline.replace('</div></div>\n<h2 class="section-title">Lesson Two</h2>','</div><div class="course-section"><div class="section-title">Unrelated</div><ul class="section-list"><li><a href="/courses/417695/lectures/15">Lesson Two</a></li></ul></div></div>\n<h2 class="section-title">Lesson Two</h2>')
assert extract(ambiguous,lesson).section not in ("Getting Started","Machine Learning (30m)","Unrelated")
print("PASS: exact curriculum lesson section, course/heading, caption propagation, wrong-course/ambiguity rejection")

from phase1.curriculum import observed_course_lesson_ids,course_coverage
mixed=markup.replace('</div></div>', '<a href="/courses/417695/lectures/10">Numeric alias</a><a href="/courses/417695/lectures/15">Numeric only</a><a href="/courses/999/lectures/15">Foreign</a></div></div>')
advertised=observed_course_lesson_ids(mixed,landing,scope,aliases)
assert advertised=={"10","11","15"},advertised
assert observed_course_lesson_ids(mixed,landing,scope)=={"10","15"}
assert not observed_course_lesson_ids(mixed,host+"/courses/enrolled/999",scope,aliases)
lesson_pages=[Page(host+"/courses/417695/lectures/10","Lesson A","Lesson A","","",False),
              Page(host+"/courses/curriculum-slug/lectures/10","Alias A","Alias A","","",False),
              Page(host+"/courses/417695/lectures/11","Lesson B","Lesson B","","",False,kind="media"),
              Page(host+"/courses/999/lectures/15","Other","Other","","",False),
              Page(host+"/courses/417695/lectures/42","Extra","Extra","","",False)]
coverage=course_coverage(scope,lesson_pages,advertised,aliases,{1,2,3,4})
assert coverage=={"advertised_count":3,"discovered_advertised_count":1,"saved_advertised_count":1,
                  "discovered_lesson_count":2,"saved_lesson_count":2,"unvisited_lesson_ids":["11","15"],
                  "observed_outline_only":True},coverage
assert course_coverage(scope,lesson_pages,[],aliases)["advertised_count"] is None
assert course_coverage(host+"/",lesson_pages,advertised,aliases) is None
print("PASS: observed outline coverage, numeric/slug deduplication, media and foreign lesson rejection, unknown denominator")

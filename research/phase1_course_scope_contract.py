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

"""Naming metadata contract, using real HTML extraction and persistent presets."""
import tempfile
from pathlib import Path, PurePosixPath
from dataclasses import replace
from phase1.metadata import extract,plan_paths,render_template,Page
from phase1.resources import extract_candidates
from phase1.observed import candidate
from phase1.associations import associate_courses
from phase1.presets import save_preset,read_presets

HTML='''<html><head><title>Browser title</title></head><body>
<h1>Main heading</h1><time datetime="2026-02-03">February 3</time>
<span class="same">Identical</span><span class="same">Identical</span>
<span class="distinct">First</span><span class="distinct">Second</span>
<a href="/notes.pdf">Notes</a></body></html>'''
URL="https://example.test/lesson"
rules={"LessonDate":{"selector":"time","attribute":"datetime"},
       "LegacyHeading":"h1","NoMatch":".not-present",
       "MissingAttribute":{"selector":"time","attribute":"data-absent"},
       "Identical":".same","Ambiguous":".distinct"}
overrides={"Document":{"filename":"{Sequence} - {ParentHeading} - {LessonDate}","folder":"Originals/{FileType}"}}

def naming_contract(page):
    dom=extract_candidates(HTML,page)[0]
    observed=candidate({"url":"https://example.test/opaque","status":200,
                        "content_type":"application/pdf","content_disposition":"attachment; filename=observed.pdf"},page)
    associated=associate_courses([page,replace(observed,parent_title="",parent_heading="")])[-1]
    for row in (dom,observed,associated):
        assert row.parent_title=="Browser title" and row.parent_heading=="Main heading"
        assert row.custom["LessonDate"]=="2026-02-03"
    rows=[page,dom,observed]
    paths=plan_paths(rows,filename_template="{Sequence} - {Heading}",folder_template="Saved",type_templates=overrides)
    assert paths==[PurePosixPath("Saved/001 - Main heading.html"),
                   PurePosixPath("Originals/Document/002 - Main heading - 2026-02-03.pdf"),
                   PurePosixPath("Originals/Document/003 - Main heading - 2026-02-03.pdf")],paths
    assert plan_paths(rows,filename_template="{Sequence} - {Heading}",folder_template="Saved",type_templates=overrides)==paths
    assert render_template(dom,"{Extension} {FileType}") == ".pdf Document"
    with tempfile.TemporaryDirectory() as temp:
        loc=Path(temp)/"presets.json"
        save_preset("My naming",{"custom_selectors":rules,"type_templates":overrides,"file_template":"{Heading}","folder_template":"Saved"},loc)
        saved=read_presets(loc)["My naming"]
        assert saved["custom_selectors"]==rules and saved["type_templates"]==overrides
        assert plan_paths(rows,filename_template="{Sequence} - {Heading}",folder_template=saved["folder_template"],type_templates=saved["type_templates"])==paths
    print("PASS: parent context, typed naming, stable sequence, extensions and preset persistence")

def main():
    page=extract(HTML,URL,rules)
    assert page.custom=={"LessonDate":"2026-02-03","LegacyHeading":"Main heading","NoMatch":"","MissingAttribute":"","Identical":"Identical","Ambiguous":""},page.custom
    assert page.custom_status=={"LessonDate":"Matched","LegacyHeading":"Matched","NoMatch":"No matching element","MissingAttribute":"Attribute/text missing","Identical":"Multiple identical values","Ambiguous":"Ambiguous matches; refine selector"}
    for bad in ({"Heading":"h1"},{"Broken":{"selector":"h1","attribute":"bad attr"}}):
        try:extract(HTML,URL,bad)
        except ValueError:pass
        else:raise AssertionError("invalid custom metadata accepted")
    print("PASS: actual CSS attribute, text, missing, ambiguous, reserved-field validation")
    naming_contract(page)

if __name__=="__main__":main()

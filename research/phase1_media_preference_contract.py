"""Deterministic proof of selected media preference, identity and cleanup.

No owner proprietary content or signed credentials in these fixtures.
"""
import sys, tempfile, time
from pathlib import Path, PurePosixPath
from dataclasses import replace
from unittest.mock import patch
from phase1.metadata import Page,plan_paths
from phase1.media_plan import player_asset,preference_groups,selected_plan,AlternativeRun
from phase1.media_workspace import retry_sharing,media_workspace,run_media_process,promote_media
from phase1.reporting import redact

source="https://school.invalid/courses/1/lectures/2"
root="https://vod-akm.play.hotmart.com/video/test_asset/hls/"
direct=Page(source+"/hotmart_lecture_video_download_link/3","Lesson - Video","Lesson - Video","Section","Course",False,kind="file",source_page=source,extension_hint=".mp4",link_text="Download this video",parent_heading="Lesson")
primary=replace(direct,url=root+"master-pkg-t-123.m3u8?app=fixture",kind="media",extension_hint="",heading="master-pkg-t-123.m3u8")
variant=replace(primary,url=root+"test_asset-123-audio_eng=128-video_eng=240000.m3u8?app=fixture")
caption=replace(primary,url=root+"textstream_eng=1.m3u8?app=fixture",extension_hint=".vtt")
other=replace(direct,url=source+"/another.mp4",link_text="Additional demo")
pages=[variant,caption,primary,direct,other]
assert preference_groups(pages)==[(3,2,0)]
assert selected_plan(pages,range(5))==([3,2,0,1,4],[(3,2,0)])
assert selected_plan(pages,range(5),done={2})==([2,3,0,1,4],[(3,2,0)])
assert selected_plan(pages,{0})==([0],[])
assert selected_plan(pages,range(5),prefer=False)==(list(range(5)),[])
assert plan_paths([primary])[0].name=="Lesson - Video (primary stream).mp4"
assert "alternate eng 240 kbps" in plan_paths([variant])[0].name
assert plan_paths([primary],filename_template="{Heading}")[0].name=="master-pkg-t-123.mp4"
assert player_asset(replace(variant,url=root+"test_asset-123-audio=128-video=240000.m3u8?app=fixture"))
assert preference_groups([direct,primary,replace(variant,url=variant.url.replace("test_asset-123","not_same_asset-123"))])==[]
assert preference_groups([direct,primary,variant,replace(variant,url=variant.url.replace("240000","480000"))])==[(0,1)]
assert preference_groups([direct,primary,variant,replace(primary,url=primary.url.replace("test_asset","another_asset"))])==[(1,2)]
assert preference_groups([replace(direct,link_text="Some video"),primary,variant])==[(1,2)]
assert preference_groups([replace(direct,url="https://other.invalid/video.mp4"),replace(primary,url="https://another.invalid/stream.m3u8")])==[]
results={};statuses={};events=[]
progress=lambda i,s:statuses.__setitem__(i,s)
run=AlternativeRun([(3,2,0)])
assert not run.omit(3,results,progress,events.append,pages)
results[3]=(False,"HTTP 403")
assert not run.omit(2,results,progress,events.append,pages)
results[2]=(True,"primary.mp4")
run.verified(2,"primary.mp4",results,progress,events.append,pages)
assert results[3][0] is None and results[2][0] is True
assert run.omit(0,results,progress,events.append,pages) and results[0][0] is None
assert not run.omit(1,results,progress,events.append,pages)
assert len(events)==2 and events[0]["event"]=="media_alternative_fallback_saved"
print("PASS: preference grouping, no unrelated collapse, explicit alternatives, captions, naming, selected fallback, no fabricated saved result")

# Simulate the exact Windows sharing error deterministically on any OS.
def locked():
    exc=PermissionError("sharing violation");exc.winerror=32;return exc
count=[0]
def transient():
    count[0]+=1
    if count[0]<3:raise locked()
    return "complete"
assert retry_sharing(transient,pause=0)=="complete" and count[0]==3
count[0]=0
try:retry_sharing(transient,stopped=lambda:True,pause=0)
except PermissionError:assert count[0]==1
else:raise AssertionError("Cancelled access retried")
with tempfile.TemporaryDirectory() as temp:
    folder=Path(temp)
    messages=[]
    with patch("phase1.media_workspace.shutil.rmtree",side_effect=locked()):
        try:
            with media_workspace(folder,".ida-media-",messages.append) as work:
                (work/"output.mp4.part").write_bytes(b"not a completed file")
                raise RuntimeError("original transfer condition")
        except RuntimeError as exc:assert str(exc)=="original transfer condition"
        else:raise AssertionError("lost original condition")
    assert messages and (work/"output.mp4.part").exists()
    target=folder/"target.mp4";target.write_bytes(b"saved")
    try:promote_media(work/"output.mp4.part",target)
    except FileExistsError:pass
    else:raise AssertionError("overwrote saved output")
    assert target.read_bytes()==b"saved"
    start=time.monotonic()
    try:run_media_process([sys.executable,"-c","import time; time.sleep(30)"],lambda:time.monotonic()-start>.5)
    except RuntimeError:pass
    else:raise AssertionError("subprocess not cancelled")
    assert time.monotonic()-start<5
assert "secret" not in redact("ERROR generic: *~data=hdntl~hmac=secret&app=fixture HTTP Error 403")
assert "secret" not in redact("https://fixture.invalid/path?hdntl=secret")
print("PASS: bounded sharing retry, cancellation, original error retained, non-overwriting, subprocess termination and signature redaction")

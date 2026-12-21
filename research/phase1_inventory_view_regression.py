"""Fast pure checks for the IDA discovery inventory view without any network."""
from pathlib import PurePosixPath
from phase1.metadata import Page
from phase1.inventory_view import FILTER_TYPES,resource_type,visible_indexes,inventory_group,display_name,natural_key

base="https://courses.example.test/"
html=Page(base+"course/lesson","Lesson 1","Lesson 1","Getting Started","Python",False,kind="html")
video=Page(base+"course/video_download_link/11","Lesson 1 - Video","Lesson 1 - Video","Getting Started","Python",False,kind="file",source_page=html.url,extension_hint=".mp4")
other=Page(base+"course/video_download_link/12","Lesson 2 - Video","Lesson 2 - Video","Getting Started","Java",False,kind="file",extension_hint=".mp4")
subtitle=Page(base+"video/id/textstream_eng=1000.m3u8","Subtitle stream","Subtitle stream","Getting Started","Python",False,kind="media",mime_type="application/x-mpegurl")
stream=Page(base+"video/id/master.m3u8","Video stream","Video stream","Getting Started","Python",False,kind="media",mime_type="application/x-mpegurl")
pdf=Page(base+"downloads/opaque","Lesson PDF","Lesson PDF","Getting Started","Python",False,kind="file",mime_type="application/pdf")
captions=Page(base+"subtitle/file.webvtt","English captions","English captions","Getting Started","Python",False,kind="file",mime_type="text/vtt")
pictures=Page(base+"img/logo.webp","Logo","Logo","Getting Started","Python",False,kind="file",mime_type="image/webp")
pages=[html,video,other,subtitle,stream,pdf,captions,pictures]
paths=[PurePosixPath("Python/Getting Started/Lesson.html"),
       PurePosixPath("Python/Getting Started/Lesson - Video.mp4"),
       PurePosixPath("Java/Getting Started/Lesson - Video.mp4"),
       PurePosixPath("Python/Getting Started/Subtitles.mp4"),
       PurePosixPath("Python/Getting Started/Stream.mp4"),
       PurePosixPath("Python/Getting Started/Lesson.pdf"),
       PurePosixPath("Python/Getting Started/Lesson.webvtt"),
       PurePosixPath("Python/Getting Started/Logo.webp")]
assert [resource_type(p) for p in pages]==[
    "Web page","Video","Video","Subtitles","Stream","Document","Subtitles","Image"]
assert resource_type(subtitle)!="Video"
assert "All types" in FILTER_TYPES and "Document" in FILTER_TYPES
all_ids=visible_indexes(pages,paths,set())
assert all_ids==list(range(len(pages)))
assert visible_indexes(pages,paths,set(),type_filter="Video")==[1,2]
assert visible_indexes(pages,paths,set(),type_filter="Subtitles")==[3,6]
assert visible_indexes(pages,paths,set(),type_filter="Document")==[5]
assert visible_indexes(pages,paths,{1,5,7},selected_only=True)==[1,5,7]
assert visible_indexes(pages,paths,set(),search="lesson 1")==[0,1]
assert visible_indexes(pages,paths,set(),group="Java / Getting Started")==[2]
flat=[PurePosixPath(f"{i}.html") for i in range(len(pages))]
assert visible_indexes(pages,flat,set(),group="Java / Getting Started")==[2]
assert visible_indexes(pages,flat,set(),group="Python / Getting Started")==[0,1,3,4,5,6,7]
assert inventory_group(pictures)=="Python / Getting Started"
assert resource_type(Page(base+"opaque", "Attachment","Attachment","","",False,kind="file",mime_type="application/octet-stream",download_name="Instructions.docx"))=="Document"
assert resource_type(Page(base+"video_download", "Attachment","Attachment","","",False,kind="file",mime_type="application/pdf",extension_hint=".mp4"))=="Document"
assert resource_type(Page(base+"download.php", "Video","Video","","",False,kind="file",extension_hint=".mp4"))=="Video"
assert visible_indexes(pages,paths,set(),sort_field="heading")[0] in range(len(pages))
assert set(visible_indexes(pages,paths,set(),sort_field="heading",descending=True))==set(all_ids)
assert visible_indexes(pages,paths,set(),type_filter="Video",search="lesson 1")==[1]
from dataclasses import replace
related_stream=replace(stream,source_page=html.url,parent_heading=html.heading)
related_pages=[html,video,other,subtitle,related_stream]
assert display_name(related_stream).startswith("Lesson 1 — master manifest:")
assert visible_indexes(related_pages,paths[:5],set(),related_source=html.url)==[0,1,4]
assert visible_indexes(related_pages,paths[:5],set(),search="lesson 1",type_filter="Stream")==[4]
assert sorted(["Lesson 10","Lesson 1","Lesson 2"],key=natural_key)==["Lesson 1","Lesson 2","Lesson 10"]

# 1,700 resources: views are projections of stable inventory identities,
# and changing type/search/sort cannot mutate saved selections or source rows.
big=pages*212+pages[:4]
big_paths=paths*212+paths[:4]
assert len(big)==1700
chosen={1,17,1650}
result=visible_indexes(big,big_paths,chosen,type_filter="Video",
                       selected_only=True,sort_field="heading",descending=True)
assert set(result)=={1,17,1650}
assert chosen=={1,17,1650}
assert len(visible_indexes(big,big_paths,chosen))==1700
print("IDA_INVENTORY_VIEW_PASS type classification, subtype guard, 1700 stable indexes, search, sort, selection and group filtering")


# IDA 0.17 — Real Complete Python Mastery acquisition smoke-test evidence

**Evidence date:** 2026-12-17. **Candidate installed by owner:** `0.17.0-alpha.1` (qualified package source `4370dbca6f5ddb3933b070e24321dad40d6c0552`). **Source of claims:** owner-uploaded `Complete Python Mastery.zip`, independently inspected with Python ZIP/hashes, lxml, FFprobe and full FFmpeg decode. Do not upload this owner's archive or signed media links to GitHub.

## Archive verification
- ZIP has 11 entries (including directories and 3 JSON reports). ZIP CRC check **PASS**.
- Receipt contains exactly **4 acquired records**, and all **4/4 SHA-256 digests match actual ZIP bytes**.
- Three HTML pages: course landing `Complete Python Mastery.html` (2,274,956 B), lesson `11- Visualizing a Decision Tree` (562,763 B) and lesson `12- Thank You` (457,378 B). All contain official SingleFile serialized-page markers, valid HTML and real course/lesson titles. Source curriculum links enumerate 187 distinct lesson IDs, but those linked lessons were **not all acquired**.
- One real video: `11- Visualizing a Decision Tree - Video.mp4` (25,311,655 B), original bytes SHA-256 verified against receipt.
- `ffprobe` exit=0: ISO MP4 H.264 1920×1080 video with AAC 44.1-kHz stereo audio, duration **386.432 seconds** (6m26.4s). **Full FFmpeg audio/video decode** to null returned exit=0 with no errors.
- Receipt parent URL associates the downloaded video with the correct lesson; file lies under **Complete Python Mastery / Getting Started**. The separate course landing HTML is under `Complete Python Mastery/Uncategorized/` because it has no section.
- The accompanying diagnostic confirms `4 of 1700 saved; 0 failed; 1696 pending`. The remaining single discovery `closespider_pagecount` message is a configured crawl cap, not a transfer failure.
- The run's raw `IDA-discovery-state.json` is runtime data containing signed playback links and is not safe as a public report. GitHub documentation intentionally stores no signed queries or course content.

## Acceptance interpretation
**PASS (real authenticated original MP4 transfer, lesson-associated path, bytes/receipt integrity and full decoder validity).**
**PASS (three usable static HTML document captures and receipt verification; interactive website behaviors not independently tested).**
**NOT ACCEPTED**: Windows owner's manual playback/usability, full course 187-lesson completeness, authoritative HLS provenance/assembled media and subtitle handling, general course-limited discovery, broader unfamiliar-site acceptance, and final application release.

## UI findings and corrections staged on isolated development branch
The owner provided screenshots of all 1,700 resources pre-selected, truncated group dropdown text, no actionable selection feedback, no sorting, no dedicated file-type column, no type/search filters, and confusing Scope/filename/folder help. Previous `Select section` added to an already-all-selected set, so it appeared to do nothing and did not scroll to the chosen group.

`development/inventory-usability` now includes a pure, stable-view inventory classifier; visible type/search/selected-only/group filters; clickable sort headers; exclusive group selection with focused display and counts; searchable full-name group browser; simple scope and naming guidance, with naming preview without recrawling existing metadata. All new inventories start unselected, while resumed session selections are preserved. CI qualification remains authoritative for whether the implementation is ready for packaging. No user-deployed executable is implied by a source branch.

For course traversal and media provenance defects, see GitHub Issues #4 and #5. The present view fixes intentionally do not claim to fix those crawler-engine behaviors.

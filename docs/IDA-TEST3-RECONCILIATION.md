# IDA Test 3 — Owner evidence and corrective-development baseline

Date: 2026-12-17. Owner test candidate: `0.16.0-alpha.1`, exact source `71c919982c7b121ee261ab8c4ca77c04e88ff317`.
This record preserves engineering findings, not course content or signed media links.

## Verified owner-supplied output
- D336: 30 distinct acquired WGU HTML files, all 30 match portable receipt SHA-256; iframe instructional text present.
- D685: 81 acquired WGU HTML files, all 81 match receipt SHA-256; course introduction and two practice-test pages included.
- D793: 51 acquired WGU HTML files, all 51 match receipt SHA-256.
- Across 162 files, static HTML/SingleFile content and embedded frames were inspected. Actual interactive grading/answer reveal and independent rendered `file://` replay were not accepted.
- Code with Mosh: inventory of 502 entries, comprising 171 HTML, 147 extensionless video download endpoints, 162 observed playlists and 22 other files/captions; no Mosh acquisition files in Test 3 archive.
- 306 of 307 Mosh issue records refer to owner stop; one was an actual download-triggered navigation failure. Numerous Chrome GUID downloads appeared during discovery.

## Shipping-engine diagnosis
The actual installer entry point is `ida_entry.py` → `phase1.app` → `phase1.controller`/`phase1.scrapy_discovery`. It connects to the owner's existing Chrome over DevTools, runs Scrapy on rendered pages, and uses the installed official SingleFile extension for HTML capture. The separate `ida/engine.py` persistent-profile implementation is not the installed GUI.

The discovery middleware previously followed semantic file-download links as HTML navigations with Playwright `page.goto()`. A course-media endpoint redirected to an MP4 attachment, triggering an unintended Chrome download during **Discover**. These are not intended acquisition outputs.

The exported Mosh diagnostic report became malformed JSON because a regex operated on serialized JSON rather than on values; the separate portable discovery-state JSON was valid.

## Current isolated corrective branch
`development/discovery-resource-routing` contains:
- A generic link-classifier shared by Scrapy routing and DOM resource inventory.
- Resource links retained with source lesson, inferred preview suffix kept separate from observed MIME, and optional MIME consistency validation on actual selected acquisition.
- Suppression of navigation to download-labelled URLs and sign-out/destructive action routes.
- Correct grouping of user-stopped requests as deferred, rather than real failures.
- Structural URL-query redaction before JSON serialization to keep exported reports parseable.
- Deterministic contracts and native Windows integration fixture for redirecting MP4 download endpoints: verify *zero* GETs during Discover, then exact bytes and media decode after explicit Acquire.

Do not promote or present this branch as a qualified build until the actual Windows CI jobs are checked. Source `main` and 0.16 owner candidate remain intact.

## Remaining work and evidence boundaries
1. Verify the Windows source integration. Fix demonstrated failures only; confirm existing WGU/synthetic/public regression continues passing.
2. Improve course/lesson relationship inference and course-scoped UI without hard-coding WGU or Code with Mosh.
3. Handle old persisted inventories and retry paths containing downloadable endpoints without triggering downloads.
4. Validate classification of direct/assembled video, audio, subtitles, and attached documents with original bytes and playback. Never treat opaque HLS subtitle playlists as accepted MP4 videos without evidence.
5. Build one complete next Windows installer when source and frozen integration are qualified.
6. Owner's live signed-in course and unfamiliar-authenticated-site acceptance are still required by Charter IDA-01–09; no final release yet.

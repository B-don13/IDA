# IDA 0.17 — Complete Python Mastery live discovery audit (owner Test 4)

**Date:** 2026-12-17. **Evidence:** owner-provided `IDA-diagnostic-report(1).json` (~2.6 MB), `IDA-discovery-state.json` (~1.8 MB) and screenshot. Analyses ran on uploaded bytes. The original files are NOT committed: the discovery state retains expiring signed HLS query parameters. Source candidate remains 0.17.0-alpha.1; documentation-only updates do not imply a new executable.

## Exact run configuration and termination

- Owner seed: `https://members.codewithmosh.com/courses/enrolled/417695` (Complete Python Mastery).
- Automatic scope resolves to entire `https://members.codewithmosh.com/` **domain**, not selected course. `max_pages=1000`; `max_depth=10`; no exclusions.
- 1,000 page requests were rendered; 506 unique HTML page identities accepted and **494 duplicate aliases** (especially sign-in redirects) observed.
- Scrapy reached `closespider_pagecount` after 1,000 requests; 1,333 queued, 1,000 dequeued; 333 pending at cutoff. Deepest observed request depth 7; page cap, not depth cap, stopped the run.
- UI reports `1 failures`, but `errors=[]`; the sole `issues` entry is `Crawler stopped: closespider_pagecount`. **This is an incomplete scan due to configured limit, not an actual site-navigation exception or failed file.**
- 4,196 diagnostic events; normal `discovery_finished`, 1,683,766 ms elapsed. No resource was acquired in this test.

## Complete inventory decomposition (1700 resources; 1700/1700 selected by default)

| Resource category | Count |
| --- | ---: |
| HTML pages | 506 |
| Original-file candidates | 541 |
| Observed media playlists | 653 |
| **Total** | **1,700** |

Original-file candidates include **466** extensionless, DOM-discovered video-download links (previewed as MP4), 30 observed WebVTT subtitle files, and 45 PDF/ZIP/PAGES attachments. These are discovered candidates, not successful transfers.

Observed media includes **653** HLS `.m3u8` URLs currently previewed as `.mp4` outputs. **23** URLs contain `textstream` (subtitle/text-only playlists) and should not be treated as actual movie files. **413/653** media URLs and **30/30** WebVTT URLs have `source_page` set to the site root, not a real lesson; this prevents trustworthy lesson naming/folder association. Network resources are captured but lose initiating page association when general Chrome responses are seen.

## Crucial course-specific completeness check

The previous depth-one archived `Complete Python Mastery` curriculum contains **14 sections and 187 distinct lecture URLs**. The new so-called full-course scan visited only **TWO** Python lesson HTML pages:
- **11 — Visualizing a Decision Tree** (HTML and associated original-download video candidate).
- **12 — Thank You** (HTML).

It also inventoried the **Complete Python Mastery** landing page. Thus **3 HTML + 1 video candidate = just 4 of the 1700 records** belong to the intended course. The other **1696** rows belong to other courses, account pages or unassociated network media. Distinct Python lesson coverage = **2/187** (approximately 1.1%). Do not claim the course was comprehensively discovered or acquired.

Breakdown of 506 HTML identities:
- Angular 4 Crash Course for Busy Developers — 184 HTML
- Build a Real-world App with ASP.NET Core 1.0+ and Angular 2+ — 157
- Ultimate C++ Part 1: Fundamentals — 67
- Ultimate Java Part 3: Advanced Topics — 43
- C# Developers: Double Your Coding Speed — 30
- Clean Coding and Refactoring — 19
- Complete Python Mastery — 3 (landing + two lessons)
- Site, policies or account — 3

UI paths for the three useful Python section test selections are:
- `Complete Python Mastery/Getting Started/11- Visualizing a Decision Tree _ Code with Mosh.html`
- `Complete Python Mastery/Getting Started/11- Visualizing a Decision Tree _ Code with Mosh - Video.mp4` (download candidate, MIME/bytes unverified)
- `Complete Python Mastery/Getting Started/12- Thank You _ Code with Mosh.html`

The file-select dropdown is populated with output parent folders. After **Clear selection**, choose **`Complete Python Mastery/Getting Started`** and click **Select section** to select exactly those three records; acquire in a clean output destination. This is a 3-resource **transport/HTML/video smoke test**, not a full-course acceptance test. A playback/content/receipt check is required before passing.

## Development priorities evidenced

1. **Course-limited traversal** from existing curriculum graph: depth-one landing page advertised 187 lecture URLs with 14 parent section relationships. Restrict subsequent crawling to selected course's actual lecture IDs / corroborated parent graph and associated resources; ordinary URL prefix scoping from `/courses/enrolled/417695` cannot work because lessons canonicalize to `/courses/417695/lectures/... `. Navigation to a sibling course must not consume the page budget by default.
2. **Crawler saturation semantics:** report page-cap reached/incomplete separately from true failures; prioritize seed course lessons before unrelated domain-wide navigation; avoid repeatedly fetching sign-in aliases and handling high repeated link noise as if useful work.
3. **Media initiation provenance:** attribute each HLS/video/subtitle candidate to its actual originating lesson, not a home/root placeholder. Keep stable media ID and resource association independently of expiring playback link.
4. **Caption-only stream treatment:** prevent `textstream*.m3u8` playlist being previewed as a video `.mp4`; classify text/caption track and avoid accidentally selecting duplicate variant playlists as independent movies. Maintain original `.webvtt` as captions and associate by media identifier and language when evidence allows.
5. **Signed links:** `IDA-discovery-state.json` contains full signed media query parameters, unlike the redacted diagnostic export; these can expire, and saved-state sharing potentially exposes temporary access. For functionality, acquisition must refresh authorized media URLs and bind them to stable lesson identities. Consider sanitized diagnostic/evidence export that does not break runtime acquisition.
6. **Default selection:** all 1,700 rows are marked selected immediately. A single accidental Acquire could attempt a large unrelated collection. Recommend explicit selection, course-centric tree/filter and an accurate count/confirm before large acquisition.

## Limits / next owner acceptance

No media or HTML bytes were acquired in the attached run, therefore neither actual MP4 validity nor 0.17's original Chrome download-suppression behavior is accepted from this report alone. The separate authorized owner smoke test of one Python original video + two HTML files provides meaningful real-world evidence. The rest of 187-course completeness requires the course-scoped crawler correction. Preserve 0.16/0.17 WGU regressions.

Do not commit full state files, signed media URLs, course content, or owner-specific protected material into source control. Report numeric structural findings only.

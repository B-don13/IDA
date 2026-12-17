# IDA 0.17 — Code with Mosh depth-1 owner artifact: structural analysis

**Evidence source:** owner-supplied `CodeWithMosh.com - Link Depth 1.zip` on December 17, 2026. Archive examined locally (not checked into GitHub; contains authenticated course captures). ZIP CRC PASS. IDA application version in report `0.17.0-alpha.1`. This is owner testing, not a synthetic site.

## Correct run provenance

The authoritative per-inventory `IDA-discovery-state.json` recorded initial address `https://members.codewithmosh.com/`, automatic domain scope, maximum depth **1**, and maximum pages **1,000**. The crawler event independently recorded `request_depth_max=1`, 50 successful rendered requests, 55 scheduled requests, 5 excluded out-of-scope redirects, 3 duplicate home aliases and 3,926 depth-ignored link attempts. It finished normally after **73.438 seconds**. Depth pruning counts attempts, not unique URLs or failures.

The later exported `IDA-diagnostic-report.json` says address `.../courses/enrolled/417695`, max depth **10**, `inventory_matches_input=false` and `Address, scope or crawl limits changed`. Those are the **current GUI control values at report export**, not what produced the stored inventory. Do not misstate this depth-1 run as depth 10. Engineering issue: diagnostic output should retain an immutable inventory/run configuration snapshot separately from current form controls.

## Inventory and acquired outputs

| Structure/evidence | Verified count |
| --- | ---: |
| Inventory rows | **48** |
| HTML candidates | **47** |
| Original-file candidates | **1** |
| Acquired/saved items and receipt records | **47** |
| HTML captures saved | **46** |
| Original file saved | **1** |
| File-vs-receipt SHA-256 matches | **47/47** |
| SingleFile marker and serialized HTML present in saved HTML | **46/46** |
| Failed capture | **1** |
| Crawl scope/redirect issues | **5** |

All 47 receipt paths exist in the ZIP, have matching SHA-256, and no duplicate receipt targets. Actual offline/browser behavior of the captures was not tested by this archive-only audit. Saved HTML totals approximately 76.35 MB uncompressed.

The one failed capture is the site home: discovery identity `https://members.codewithmosh.com` (without trailing slash) was rejected with `Captured canonical address differs from discovery`. This is consistent with a URL-normalization/canonical-identity edge case, not evidence that course material failed.

The **five** discovery issues are redirects from account/profile/billing/purchase/subscription navigation to external Teachable SSO pages. They are outside the requested site scope and should not be presented as five course lessons failing. Avoid traversing irrelevant account areas by default where scope or observed context permits, while retaining user-configurable access to useful resources.

**Format classification defect confirmed:** the item inventoried as `Download.bin` at an extensionless certificate endpoint has actual **PDF** bytes (starts `%PDF-1.4`, ends `%%EOF`); the acquisition event explicitly recorded `content_type=application/pdf`, size **342,277 bytes**. Original transfer is valid, but the output planner retained the provisional `.bin` extension. Acquired resources need post-response type reconciliation, without triggering early browser downloads during discovery.

## Sitemap structure visible at depth 1

Across 48 inventory rows:
- **27** ordinary enrolled-course landing pages with a substantive heading.
- **9** enrolled bundle/series landing pages with generic browser title `Code with Mosh` but an identifiable *first prominent H2* with the true bundle name.
- **2** generic course/listing pages.
- **6** catalog category pages.
- **2** policy/legal pages.
- **1** home page (failed capture as above).
- **1** original certificate PDF incorrectly named `.bin`.

Across the **27** captured ordinary course pages, the serialized curriculum DOM contains **269** section containers and **3,325 distinct lesson/lecture hyperlink paths**, with **no duplicate lesson hyperlink paths across those 27 courses**. These are **advertised link targets, not separately visited or acquired lesson pages**, and do not establish authorization, link accessibility or output completeness. The ordinary course pages provide enough structural information to build a coarse course/section/lesson graph before visiting each lesson.

The generic curriculum structure uses section headings (`h2`) inside section containers and lesson `a[href]` links, often nested under `h3` lesson labels. The observed `slim-section` class is an implementation detail of the current provider UI: use semantic proximity/heading/document hierarchy rather than relying on its stability or hardcoding provider-specific IDs.

### Representative next-test baseline

The archived **Complete Python Mastery** course landing page contains **14 course sections and 187 distinct lecture URLs**, all assignable to one of the 14 section containers from the snapshot. This is the prospective curriculum-reference set for the owner's separate full-course test, *not* evidence those 187 pages have been downloaded or are accessible. Multiple anchors may refer to a single lesson.

For comparison, the archived **Complete SQL Mastery** landing contains **15 sections and 159 distinct lecture URLs**, with all section assignments resolvable from the saved curriculum HTML.

A course's landing address has the form `/courses/enrolled/<id>` whereas its lecture links use `/courses/<course-slug>/lectures/<id>`. Therefore, strict URL **path-prefix** scoping based on the landing URL would incorrectly omit legitimate lectures. Course selection needs link-graph/contextual scope plus an owner-controlled inclusion rule rather than simply restricting the crawl to the starting path. Conversely, a domain-root scope can wander into all other courses/account pages if sitewide links are followed indiscriminately.

## Confirmed metadata/display gap

Nine bundle/series pages were saved with generic names `Code with Mosh.html`, `Code with Mosh (2).html`, and so on, despite having meaningful series names prominently visible in the document's H2 headings. Current `phase1.metadata.extract` picks H1 or generic title if H1 absent, while its H2 data is recorded separately. Consider a guarded fallback to a meaningful H2 when page title is generic, preserving existing WGU rules and not selecting navigational headings blindly.

## Observed performance (not extrapolated)

- Native discovery finished normally in **73.438 s** for this depth-1 run; includes 5 out-of-scope redirects.
- The **46** completed HTML capture-timing events sum to **259.67 s**, median **5.82 s** per capture (min 3.97, max 8.48). This sum is not an independently measured wall-clock acquisition duration or a prediction for a 3,325-lesson run.
- The original certificate PDF streamed in **4.703 s**.
- Avoid estimating the duration of full-course acquisition from depth-1 catalog capture; media sizes and authentication behavior differ materially.

## Development implications / acceptance

1. **Highest-value next user test:** compare the Complete Python Mastery run against the archived reference of **14 sections / 187 distinct lecture targets**, while separately reporting HTML, videos, playlists, captions, and download endpoints. A resource count greater than 187 is not necessarily wrong; lesson identities must be compared separately.
2. **Course-level discovery plan:** construct a generic hierarchy from course landing headings, section containers, and lecture links first. Allow selecting one or more courses before traversing thousands of lessons. Require explicit or corroborated course identity to avoid false group assignments.
3. **File-format reconciliation:** promote authoritative response MIME/disposition after selected acquisition and choose appropriate `.pdf`, etc., while preserving collision/receipt/inventory consistency; never browse media endpoints during Discover.
4. **Metadata fallback:** avoid generic `Code with Mosh (n).html` for bundle pages when the meaningful heading is present.
5. **Diagnostics:** snapshot actual run settings, separate expected off-scope/account redirects and deferred URLs from true content failures; make root slash/canonical URL equivalence robust without weakening unrelated route identity.
6. **Scope:** preserve lesson links that change URL patterns between enrolled landing pages and lecture routes; offer simple domain/graph/course selection and exclusions rather than provider hardcoding.
7. **Evidence boundary:** this shallow run does not exercise the new media-download suppression against Code with Mosh MP4 endpoints; those live endpoints are more likely on deeper lesson pages. Await the owner's separate single-course report before asserting that regression accepted.

No raw owner course material, personal account data, URLs bearing signatures, or signed media query parameters are stored in this repository report.

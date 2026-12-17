# IDA — Release acceptance matrix (living evidence, not a completion claim)

Authority: owner Product Charter v1.1 (15 December 2026), CURRENT account standards, dedicated IDA Active Memory, exact source and verified tests. Development branch `research/phase1-scrapy-qualification`. Do not infer implementation from a feature's inclusion here.

| Charter | Current verified evidence | Remaining implementation/acceptance | Status |
|---|---|---|---|
| IDA-01 public/authenticated access | Existing Chrome CDP, normal WGU sessions used for 108 HTML lesson captures (D336, D685). | Public site and broader auth/session refresh coverage; browser interference. | PARTIAL |
| IDA-02 recursive/dynamic discovery | Real D336 30 distinct, D685 78 saved plus 2 diagnosed unnumbered group URLs; native Scrapy CrawlSpider/LinkExtractor, Playwright. | Repeated site coverage, targeted retries, generalized navigation, scope/depth controls, broader sites. | PARTIAL |
| IDA-03 resource discovery beyond links | Rendered HTML lesson references and embedded iframe content observed. | Qualify new selected HTML-attribute direct-file candidates in synthetic Windows integration; still missing network-only and embedded resources; qualify PDFs/Office/images/audio/video/captions/archives, embedded and network-observed resources, cross-origin parent association and truthful unsupported classification. | NOT COMPLETE |
| IDA-04 reliable acquisition and HTML capture | Official SingleFile produced 108 real intact files; receipt hashes verified, frames/images structurally present. | Original-file adapter under development; public and authenticated document tests; offline interactive checks; broader non-WGU sites. | PARTIAL |
| IDA-05 embedded media/captions | None qualified inside IDA. | Research and integrate mature non-DRM media/caption engine; playback, duration, tracks and caption association tests. | NOT COMPLETE |
| IDA-06 flexible metadata/compound naming | Heading/title and section folder naming; actual 108 file verification. | Generic fallback, multiple selector variables, title/heading/date/parent/sequence templates, preview, collisions and missing-field tests. | PARTIAL |
| IDA-07 configurable logical folders | WGU six- and four-folder tests; flat option. | General path variables, resource-to-lesson association and multi-resource ordinary folder tests. | PARTIAL |
| IDA-08 visual selectors and reusable presets | Not implemented. | Visual selection, saved profile/preset, actual reuse on unrelated second site, no source edit. | NOT COMPLETE |
| IDA-09 reliability/provenance/usability | Real 108 files and receipt hashes, acquisition retries, diagnostics; alpha.3 synthetic Windows repeatability. | Targeted discovery recovery, restart inventory, lower browser interruption, reporting and UI/packaging refinement, acceptance tests on owner Chrome. | PARTIAL |

## Current corrective cycle

0.4.0-alpha.1 source under development adds generalized unnumbered lesson group extraction (e.g. D685 Course Introduction and Course Practice Test), native Scrapy seeded failure-only discovery retry with existing-page exclusion, inventory+saved-state preservation, timing instrumentation, one temporary tab per crawl/capture, native Playwright v1.66 background tab creation, and Windows multi-case regression. **Windows result and owner acceptance are not asserted until actual CI finishes.**

## Deliverable boundary

Final application = working portable Windows install + actual verified requirements above, not an HTML-only alpha renamed 1.0.0. Preserve existing acquisition files and production baseline; do not promote unqualified candidates. Favor native Scrapy/Playwright/SingleFile and independently qualified specialists for files/media; avoid separate Preparation/Management applications. Real hosted Windows results and actual owner tests must be distinguished from research, static analysis and synthetic fixtures.

## 0.5.0-alpha.1 development (qualification pending)

Added direct linked/embedded recognizable original-resource candidates (preserving originating page) and bounded same-browser Playwright request to save original bytes, plus optional filename/folder metadata templates. Neither broad network-only/extensionless discovery, media stream processing, visual selector, presets, nor final standalone Windows installer is implemented yet. Windows integrated native PDF + eight HTML/SingleFile regression and templates must pass before candidate qualification. All work remains on research branch, not production.

Synthetic qualification extended to a distinct public generic HTML hierarchy plus original PDF, using actual Scrapy/Playwright/SingleFile with no authentication; must pass Windows integration. Does not substitute for tests against independently hosted public sites.

0.6.0-alpha.1 development introduces yt-dlp/FFmpeg for discovered HLS/DASH manifest candidates and marks outputs assembled, plus direct media/caption original resource candidates. Windows full UI integration, authenticated media handoff and playback/sidecar checks still required before marking IDA-05 accepted.

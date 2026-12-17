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

## Qualified 0.6.0-alpha.1 integrated Windows candidate — December 16 PST / 17 UTC

Full Windows Actions run [49988408050](https://github.com/B-don13/IDA/actions/runs/49988408050), job 154085886302, **SUCCESS**, exact source `e929d9fe9f26914dc0a66e957956b1b4449b35d9`. Actual Python setup launcher, static syntax, core metadata/title/date/template/receipt regression, native Scrapy + Playwright + official unmodified SingleFile 1.47.1 exercised. Synthetic authenticated WGU-like textbook: 8 complete HTML lessons, one exact original PDF, targeted failure-only retry 8 retained / ninth recovered, repeat inventory, stable paths, actual SingleFile 8/8 HTML, offline frames/images/CSS, interruption, failure/retry and restart verified. Real acquisition restart without recrawl restores 9/9 receipt-verified resources. Generic public independent-structure fixture: 2 HTML pages, original PDF, native direct MP4 (video + audio), VTT caption file, and native yt-dlp/FFmpeg HLS assembled audio MP4; **6/6 discovered and acquired**, verified original bytes, media audio/video decoding and caption syntax. Standalone native media specialist Windows run [49987374962](https://github.com/B-don13/IDA/actions/runs/49987374962) also PASS. 

Package **`IDA-Phase1-0.6.0-alpha.1-Windows.zip`**, 47,838 bytes, SHA-256 `65f2d30874dc9ad0fce6c6ff2b4ca6e3ef720c9c2f3ea0c7ab1f5bb267d75ec7`. Outer source artifact [17085184893](https://github.com/B-don13/IDA/actions/runs/49988408050/artifacts/17085184893), ZIP SHA-256 `bb5374565aab27a8a3b43d2a707aac5978294fbc5800978e2cf9dd715154be8a`. Both downloaded and independently verified, **all 23 manifest file digests, Python syntax and ZIP CRC**. Saved personal Library as `libfile_17cd11a8c1f08191912a29b1c0c8efe3` and conversation `/mnt/data/IDA-Phase1-0.6.0-alpha.1-Windows.zip`. Test source contains no user-private textbook contents.

**Qualification scope**: fixture, not owner D685 live missing two pages; actual WGU alpha.3 remains 30 D336 and 78 D685 HTML with prior owner evidence, alpha.4 source naming replay 108/108. This is not a standalone EXE; requires Python 3.12. No broad network-only/extensionless files, authenticated provider media session, visual metadata picker, saved presets or general release accepted. Production/main untouched. Continue owner-authorized final Charter IDA-01–09 development rather than claiming completion.

0.7.0-alpha.1 adds user-initiated native Chrome visual element picker for top-level DOM, editable CSS metadata fields, and reusable local user settings/presets independent of credentials. Windows integrated verification must prove actual click selector + naming and preset unit regression before IDA-08 progress is credited. No owner acceptance yet.

### Windows 0.7 visual-metadata regression correction
First 0.7 Windows run 49990111652 failed because the fixture expected custom {Topic} previews without first discovering custom field values. Core extractor/preset regression passed. Corrected the fixture expectation and disabled acquisition whenever an unresolved template metadata field would otherwise silently fall back to a different filename. This is a failure-signaling and test correction; the custom selector still requires a new discovery. Re-run pending.

# IDA Phase 1: specialist engine qualification
Owner-approved controlling scope, December 16, 2026. This is development evidence, not a stable release or real-provider acceptance.

## Scope
Desktop controller for established engines: rendered recursive page inventory, selection, offline standalone HTML, metadata-driven filenames and section folders, progress and retry. All nine charter requirements preserved, ordinary-file/media acquisition deferred. No new crawler or HTML serializer. Existing production branch and main retained.

## Evidence
- Original WGU D336 archive (private, never committed): 30 distinct canonical pages / six folders. Existing manual SingleFile captures are the acceptance reference. New independent engine-neutral metadata adapter reproduced 30/30 exact relative paths; case-insensitive name collision and flat folder checks passed.
- Existing prior helper found 30/30 pages in the user's authenticated browser but saved 0; readiness timeout before the capture API. Retain this as discovery evidence only.
- SingleFile CLI 2.35.0: prior simple isolated fixture capture passed. New multi-page test [49946070466](https://github.com/B-don13/IDA/actions/runs/49946070466) found Crawl4AI BFS 5/6, two direct files produced, four direct and three selected captures timed out; subsequent session check timed out. Native crawler subcase not reached. CLI relies on HTTP CDP endpoints through simple-cdp; Chrome's contrastively newer consented default-profile CDP can be WebSocket-only. Do not assume CLI compatibility with the owner's normal Chrome or choose it as the main route.
- Official Chrome Store SingleFile extension 1.47.1 tested independently, unmodified payload; native external capture API permission UI, returned 1,597-byte standalone HTML, offline heading/frame/frame image/CSS checks passed [49946753085](https://github.com/B-don13/IDA/actions/runs/49946753085). First attempt [49946545388](https://github.com/B-don13/IDA/actions/runs/49946545388) stopped at test harness extension CSP; corrected poll without altering permissions or CSP.
- Crawl4AI native BFS streamed desktop test returned 2/6 [49947578708](https://github.com/B-don13/IDA/actions/runs/49947578708). Native DFS with serial dispatch, supported explicit target/context and session, actual WebSocket connection to isolated signed-in Chrome, returned 6/6 with exact section-based names and original fixture tabs preserved [49948161747](https://github.com/B-don13/IDA/actions/runs/49948161747). Capture failed before actual call due connector tab load timeout. Must investigate. Normal default-profile owner browser consent not verified.
- Alternative Scrapy 2.19.0 native CrawlSpider + documented rendering middleware returned 0/6 in first integrated test [49948485633](https://github.com/B-don13/IDA/actions/runs/49948485633); no approval. Separate branch research/phase1-scrapy-qualification at 7456d6b50880b7088d4902d17a96e807e8a61011. No need to select absent practical improvement.
- Current candidate test revision c8c70bc19b962aeb553f933f63916de02ef763d4 [49948791479](https://github.com/B-don13/IDA/actions/runs/49948791479) verifies bridge before discovery, native permission, disconnecting fixture driver before actual desktop controls, original tabs preservation, select three of six, deliberate changed heading, retry, offline validation, UI screenshot.

## Acceptance gates
No architecture approved until actual integrated evidence passes and the consented existing Chrome session is demonstrated. No final release without 30/30 D336 pages, six folders, offline content/frames and successful repeat using another compatible WGU textbook; retain private course source and URLs outside public repo. A synthetic fixture success is not provider acceptance.

## Reference sources
- Chrome DevTools MCP existing-browser connection: https://developer.chrome.com/docs/devtools/agents/get-started/configuration/
- Existing WebSocket-only discovery limitation reports: https://github.com/vercel-labs/agent-browser/issues/516
- SingleFile CLI and native crawling: https://github.com/gildas-lormeau/single-file-cli
- SingleFile external capture source: https://github.com/gildas-lormeau/SingleFile/blob/v1.33.0/src/core/bg/external-messages.js
- Crawl4AI deep crawl: https://docs.crawl4ai.com/core/deep-crawling/
- Scrapy CrawlSpider: https://docs.scrapy.org/en/latest/topics/spiders.html

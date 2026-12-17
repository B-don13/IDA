# IDA Phase 1 — Research and qualification evidence
2026-12-16 • Owner-acceptance candidate 0.3.0-alpha.1, not a final release.

## Specialist responsibilities

| Component | Responsibility |
|---|---|
| Scrapy 2.19.0 | Established CrawlSpider and LinkExtractor: recursive frontier scheduling, scope, URL and request deduplication, depth/page limits and retry settings. |
| Playwright 1.66.0 | Render a requested page in a temporary tab of the attached authenticated Chrome profile, using a documented CDP WebSocket. No new browser/profile launched in production. One connection per discovery operation. |
| SingleFile browser extension 1.47.1 | Actual standalone HTML serialization, embedded resources and frame preservation; official unmodified extension. |
| IDA desktop UI | Input/scope, inventory/selection, metadata mapping, path planning, dispatch, file writing, validation, status and retry. A tiny browser connector calls SingleFile's existing API. |

## Research and selection

- D336 private archive: 30 canonical pages, six expected folders. Real manual SingleFile outputs used as the reference. Local extraction of titles, headings, section labels and filenames: 30/30 exact relative paths, 30 unique URLs, six folders. Collision and flat-mode tests passed. Prior owner helper discovered 30/30 on WGU but saved 0 because its readiness gate failed before capture; this does not prove SingleFile failed.
- Existing specialist evaluation: WebScrapBook single-HTML in-depth limitation and acquisition-before-selection mismatch; previous Crawl4AI and SingleFile CLI research; new actual native CLI multi-page trial [49946070466](https://github.com/B-don13/IDA/actions/runs/49946070466) had 2/6 successful direct captures, selected 0/3, timeouts and no completed native crawl. Crawl4AI BFS 5/6 and later desktop 2/6 [49947578708](https://github.com/B-don13/IDA/actions/runs/49947578708); DFS 6/6 [49948161747](https://github.com/B-don13/IDA/actions/runs/49948161747) but connector timeout. Improved independent browser-state test [49948791479](https://github.com/B-don13/IDA/actions/runs/49948791479) found 6/6 but did not preserve original lesson tab; reject that integration. CLI HTTP debugging discovery is not reliable for normal Chrome's newer consented WebSocket-only mode.
- Official unmodified SingleFile 1.47.1 independently exercised [49946753085](https://github.com/B-don13/IDA/actions/runs/49946753085): actual native permission approval, API returned 1,597 bytes, offline heading, frame, embedded image and style passed. Prior 49946545388 harness had CSP issue, corrected without modifying CSP.
- Scrapy first desktop run [49948485633](https://github.com/B-don13/IDA/actions/runs/49948485633) yielded 0 pages. Diagnostic [49949303891](https://github.com/B-don13/IDA/actions/runs/49949303891) proved Windows Twisted SelectorEventLoop does not support the Playwright subprocess. Separate worker Proactor event loop corrected this without modifying either specialist.
- Integrated Windows test [49949507873](https://github.com/B-don13/IDA/actions/runs/49949507873) at 4a9f46301c1549c68c9f57a6c47c9cf7cbddf7e3: PASS 6/6 discovered, 3 selected/saved after deliberate failure/retry, offline checks, session and tabs preserved.
- Final candidate integrated Windows test [49950118985](https://github.com/B-don13/IDA/actions/runs/49950118985), source c6a8b00959e683369d62cdb211db2af32d7a7f62: one persistent discovery connection, actual desktop UI, actual authorized synthetic site reached through isolated Chromium login, official SingleFile CRX 1.47.1 untouched. Native permission preflight passed. 6/6 discovered across 3 sections, dynamic DOM link, aliases, scope, 0 reported discovery issues. Both original tabs preserved. Three selected: 2 saved and one rejected for changed heading; retry saved third; select all saved remaining three. All six independently opened in offline Chromium; heading/frame lesson/image/CSS confirmed. Session remained alive. Report, offline output HTML, and screenshot generated inside Windows runner; verified results from job logs, artifact archive not independently downloaded at this point. [Artifact](https://github.com/B-don13/IDA/actions/runs/49950118985/artifacts/17068726926) runner SHA-256 d363363086c5e1587cd6c3ef609007dbaaca9c1c22eb5441523bdd65c1f10639.

## Decision and gates

Qualified for owner practical testing, **not full real-world acceptance or release approval**. No ordinary files/media or deferred scope. Preserve all nine charter requirements; main and production branches unchanged. Pending:
1. Actual normal owner Chrome consented CDP access, WGU authentication and exact 30/30 D336 acquisition in six folders, offline lesson content and no omissions/duplicates.
2. Repeat on a second compatible WGU textbook.
3. Validate stop behavior beyond selected capture/retry, any provider-specific delayed navigation, and final packaging usability. Current test ZIP launches with installed Python, not a self-contained binary. Fix failures and repeat integrated tests before production promotion.

## Primary technical references
- Chrome DevTools existing-browser connection: https://developer.chrome.com/docs/devtools/agents/get-started/configuration/
- SingleFile source/API: https://github.com/gildas-lormeau/SingleFile
- Scrapy CrawlSpider: https://docs.scrapy.org/en/latest/topics/spiders.html
- Scrapy asyncio Windows limitations: https://docs.scrapy.org/en/latest/topics/asyncio.html
- Playwright CDP: https://playwright.dev/python/docs/api/class-browsertype#browser-type-connect-over-cdp

Owner candidate Library artifact: IDA-Phase1-0.3.0-alpha.1-Windows.zip; SHA-256 4862e1d06284d0096b77d2747bdfe7e18370ed78585148d69d4acad85df081e8; 26,416 bytes; archive CRC PASS. No version promotion.

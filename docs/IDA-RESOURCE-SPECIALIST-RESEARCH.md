# IDA specialist research: resource discovery and acquisition

Research note, **not an implemented capability or a substitute for Product Charter IDA-01–09**. Continue to retain Scrapy, Playwright and SingleFile for qualified HTML. Charter: `Information Discovery & Acquisition — Product Charter & Requirements Baseline v1.1`.

## Existing gap confirmed from native documentation

Scrapy 2.19 `LinkExtractor` excludes ordinary file extensions (PDF, Office, ZIP, MP4, images, etc.) by default. That behavior is appropriate when following *HTML traversal links*, but cannot itself satisfy IDA-03 non-HTML resource inventory. Official reference: https://docs.scrapy.org/en/2.19/topics/link-extractors.html . Do not remove the exclusions from the crawler and accidentally feed binary files into the HTML renderer; distinguish traversal from resource discovery.

## Preferred architecture for further qualification

- **Discover**: retain Scrapy as the navigation scheduler. Collect native Scrapy `LinkExtractor(deny_extensions=())` results and rendered HTML element associations separately as *resource candidates*: `a[href]`, `iframe[src]`, `embed[src]`, `object[data]`, HTML5 media source / track attributes, and browser-observed network requests when necessary. Maintain the originating page/lesson identity. A URL extension is not proof of a file; qualify by response MIME/content and distinguish HTML navigation from downloadable assets. This is coordination, not a second crawler.
- **Ordinary files**: test Playwright's native `browser_context.request` for same-session authenticated HTTP retrieval; Playwright documents that it shares cookies with its browser context: https://playwright.dev/python/docs/api/class-apirequestcontext . Test native `page.expect_download`/Download.save_as for downloads produced by browser interactions; avoid assuming an authenticated site will allow direct HTTP requests. For large-file streaming and retry, compare established aria2/jDownloader download engines after verifying how authorized session credentials or browser-initiated downloads are conveyed. A Python `body()` response buffers bytes and should not be presumed suitable for arbitrarily large files. Keep exact direct-resource bytes and provenance in ordinary folders.
- **Embedded video/audio/captions**: qualify yt-dlp (https://github.com/yt-dlp/yt-dlp) plus FFmpeg for ordinary supported non-DRM media, caption language selection and HLS/DASH remuxing. Successful extraction metadata is not proof of a playable output. Do not assume ordinary Chrome authenticated cookies can be transparently shared with arbitrary CLI tools, or circumvent DRM/access controls. Test a representative public non-DRM embedded player and a provider-permitted authenticated resource.
- **HTML**: keep official unmodified SingleFile for standalone capture. Capture saved by IDA must be checked offline using real HTML content, embedded resources and frame behavior.
- **IDA data model**: a unified resource candidate should distinguish page URL/source context, type, discovery method, proposed identity, metadata fields, output policy, verified acquisition result, and explicit unsupported/failed state. Optional per-site profile overrides defaults, not mandatory on first use.

## Acceptance gates / next bounded work

1. Public pages: discover direct linked PDF/Office/image/archive and save original bytes; inspect MIME, SHA-256, content and filename with no side effects on existing HTML test.
2. Authorized browser session: discover a file link that cannot be fetched without sign-in; test browser-context native request and browser-initiated download before selecting external engine.
3. Embedded resource without a download button: find it from rendered DOM/network with an explicit originating lesson relation; save a supported item and report any inaccessible candidates.
4. Media: discover and download one supported public embedded non-DRM stream with independent playback/duration/audio/caption verification; authenticated representative only with owner acceptance access.
5. Unify output naming, folder preview, selection, collision protection, receipts, retry, cancellation and logs across resource types. Then qualify larger website samples.

### Evidence classification
Scrapy's default ignored extensions, Playwright browser-context shared cookie behavior, and yt-dlp's published capabilities are **documentation evidence**, not direct IDA integration proof. No resource-engine code delivered by this note. Existing real D336/D685 files verify HTML only, not file/media capture. Source decisions and further dependencies remain subject to comparative integrated tests.

## Implementation increment — IDA 0.5.0-alpha.1 (qualification pending)

Resources from rendered HTML `a[href]`, embed/object/iframe/source/track/audio/video attributes are separately inventoried as selected file candidates if their extension is recognizable or the link carries `download`. This is not a general extensionless/player/network discovery solution yet. Original bytes are retrieved through **native Playwright BrowserContext.request**, which shares the authenticated browser cookie jar; a bounded 64 MB adapter avoids claiming streaming support. SingleFile remains unmodified for HTML; Scrapy remains the only crawler. Validate actual Windows synthetic authenticated PDF flow before qualification; no real provider document acceptance claimed.

Windows integration fixture extended with an authenticated original PDF link under a course lesson, preserving all 8 prior SingleFile page tests; exact original bytes and stable association are asserted. Integrated outcome awaiting Windows run.

## Non-DRM specialist qualification (pending)
Stable yt-dlp 2026.12.12 (verified PyPI) and native FFmpeg via imageio-ffmpeg are independently tested on Windows against self-hosted direct MP4 with audio/video, HLS audio fragments and VTT source. Real FFmpeg decoding and native downloader progress required. This validates specialists only, not IDA integrated media acquisition or authenticated streaming. No custom media engine.

IDA 0.6 integrated Windows test fixture now generates actual MP4 with audio/video, HLS audio fragments and VTT captions, exposes them in a generic public rendered HTML page without direct download buttons, uses Scrapy discovery/Playwright original file retrieval/yt-dlp native HLS assembly/FFmpeg decoding and SingleFile HTML, and requires ordinary receipt-verified outputs. Actual WGU/provider media access remains unverified.

## Playwright network-observed extensionless resources (development)
Native Playwright `page.on("response")` observes response status, URL and content-type of document/media/fetch/XHR requests associated with the rendered page; this can reveal extensionless PDF or streaming manifests with no DOM download link. Scrapy still controls page traversal; IDA merges supported MIME-classified candidates with DOM inventory, preserving the originating lesson. It deliberately excludes ordinary HTML/JSON and stylesheet/script tracking noise; it is not exhaustive network capture, full MIME sniffing or guaranteed provider access. Real Windows dynamic fetch and receipt tests are mandatory before qualification. Source: https://playwright.dev/python/docs/api/class-page#page-event-response .

Observed response integration fixture: a synthetic public HTML page initiates an asynchronous fetch of an extensionless resource returning application/pdf with no download link. IDA must inventory it with MIME, parent page and .pdf preview, then save exact bytes using Playwright BrowserContext.request while leaving ordinary HTML and yt-dlp/SingleFile integrations unaffected. Windows job on research/observed-resources must pass before this feature can merge into the main research branch.

## Browser-session media cookie integration (development, pending Windows qualification)
The native Playwright BrowserContext.cookies([media_url]) API provides cookies specifically scoped to the media address. IDA transiently serializes only those cookies into yt-dlp's documented Netscape cookie-jar input, allowing yt-dlp to handle path/domain scoping for HLS fragments; the temporary file is destroyed after the operation and no credentials appear in diagnostic reports. A synthetic HTTP fixture requires an HttpOnly session cookie for HLS playlist/segments and verifies assembled FFmpeg playback via the actual native specialist. This does not bypass DRM, MFA or site authorization; cross-domain media CDNs and non-cookie bearer authentication still require separate qualification.

## Large original-file streaming specialist (independent qualification)
Playwright APIRequestContext retains complete API responses in memory (official API docs). A large-file adapter requires a native streaming client instead of `APIResponse.body()`. Requests 2.34.2 is already an established Scrapy dependency and provides iter_content streaming, cookie jars, redirect logic, timeouts, and HTTP response handling. Adapter `phase1/streaming.py` delegates actual transport to Requests, using **only** Playwright-scoped browser cookie records; copies chunks to a temporary file and atomically promotes it, so cancellation never marks an incomplete output as saved. An independent Windows fixture tests a >4MB protected PDF, no-cookie denial, HTML login rejection and interruption. This is still a specialist proof until integrated into the actual UI/capture workflow and qualified with real authorized sources. No HTTP downloader engine was developed.

# IDA Phase 1 — Windows 0.16.0-alpha.1
Owner acceptance candidate; not a final release. Scrapy 2.19.0, Playwright 1.66.0 and the official unmodified SingleFile extension perform discovery, browser rendering and HTML capture. IDA coordinates them.

## Complete package — no manual merge
1. Close IDA and extract this ZIP into a new folder. Keep your previously authorized IDA browser connector folder in place; the connector is unchanged and the existing Chrome authorization remains valid.
2. Double-click Start-IDA.cmd in phase1 (or Start IDA.cmd at the package root). It automatically checks and installs pinned dependencies in its own environment. No new browser is installed.
3. Choose a fresh output directory for the acceptance test, preserving the successfully acquired alpha.2 files.

## First installation only
Extract to a persistent folder. Chrome 144+ must be signed in normally. Install the official SingleFile extension (Chrome Web Store ID mpiodijhokgodhhofbcjdecpffjipkle). In chrome://extensions enable Developer mode, Load unpacked, and select phase1\bridge. Enable Chrome's remote debugging via chrome://inspect/#remote-debugging; approve native Chrome and SingleFile prompts when requested. Install Python 3.12 with the Windows Python launcher, then run phase1\Start-IDA.cmd. Keep your ordinary authenticated Chrome running.

## Practical test
1. Open an actual D336 textbook lesson in normal Chrome. Copy the address to IDA. Leave Scope blank (automatic course scope); choose a fresh output folder. Click Discover pages and approve Chrome if requested. Repeat discovery once with the same start and scope; both runs should show the same 30 unique lessons and identical paths.
2. Expect 30 distinct named lessons and six section folders; if incorrect, click **Export report…** and return the JSON rather than repeating tests. Editing URL/scope invalidates the current inventory until rediscovery.
3. Select two or three lessons with actual embedded instructional content (click Save cells to toggle, or Clear selection first). Acquire selected. Inspect their local HTML files: actual lesson heading, embedded content and images/styles. If successful, select all and acquire remaining files. Expect 30 HTML files. One additional IDA-acquisition-receipt.json is an output receipt, not a textbook page.
4. Repeat on a second compatible textbook. Export reports for each run. If discovery/capture fails, stop and send the report; no need to reinstall or provide many screenshots. Reports contain URLs with query strings redacted and page headings, local path previews, discovery stats and full failure messages; do not send credentials.
5. Stop requests finish the active browser request where possible. After interruption, rediscover and acquire selected. A previously saved file with matching URL and digest is recognized via the receipt; existing untracked/modified files are not overwritten. To intentionally obtain fresh versions, choose another destination folder. Naming/destination controls lock after successful saves until rediscovery.

## Limitations
The tested route remains rendered anchor navigation; WGU grouping includes numbered and unnumbered course titles and the known lesson frame structure. Other navigation models or unusually delayed sites may need adaptation. The actual default Chrome consent mechanism and WGU 30/30 acquisition are owner acceptance gates; separate operations may still ask for native Chrome approval. Ordinary recognized linked/embedded direct files up to 64MB are retrieved using Playwright's shared authenticated request context; streaming, network-only/extensionless resources and embedded media qualification remain pending. This is a Python-launched development candidate, not a self-contained installer. The packaged evidence is from fictional Windows tests only; no private textbook content is included.

## Optional compound naming
The interface supports File name template and Folder template fields, e.g. `{Title} - {Heading}` and `{Course}/{Section}`. Available fields button lists supported variables. A missing published/modified date remains empty rather than invented. Output previews use the same naming planner as acquisition; all choices lock once files are saved. Visual webpage selector editing and stored presets remain future requirements.

## Resume after interruption or restart
Each completed discovery/acquisition saves a lightweight `IDA-discovery-state.json` beside the output. Click **Resume inventory…** and select that file to restore the selected resource inventory and output paths without recrawling. IDA verifies each saved file against its receipt rather than trusting a previous 'Saved' label. If a file is missing or modified it is shown as pending; existing untracked files are never overwritten. The session file is local and can contain source URLs necessary for retries, so keep it with your personal output. Ordinary HTML/PDF files do not require IDA to view them.

## Supported non-DRM media (development qualification)
Manifest URLs with .m3u8/.mpd are separate selected Media candidates, handled by the independently qualified yt-dlp 2026.12.12 and FFmpeg specialist. IDA verifies successful decode before saving assembled MP4 outputs. Direct MP4/video/audio and VTT caption links remain original-file candidates. Unsupported/protected streams, network-only/extensionless media and authenticated media-provider compatibility require further qualification; this is not a claim of DRM/provider bypass or a final media implementation.

After targeted discovery recovery, proposed names remain stable by default. If nothing has been acquired, you can still deliberately change the filename or folder template; after successful saves, controls lock to protect existing output paths.

## Metadata picker and reusable presets
Use **Pick metadata from page** to open the current page in Chrome intentionally, hover/click a heading or text element, then name the field (for example Topic). IDA records only the selected CSS selector and text sample, not credentials. You may alternatively enter a CSS selector under **Edit metadata rules**. Use `{Topic}` in filename/folder templates, then rediscover pages to apply it. **Save preset** stores naming/templates/selectors locally in your Windows profile without authentication cookies or course URLs; **Load preset** reuses it on another compatible site. Choose presets manually; none are mandatory. Current picker operates on the page top-level DOM; embedded cross-origin frame element selection is not yet qualified.

## Network-observed resources
Native Playwright response events expose supported PDF/Office/media/caption MIME types even for extensionless URLs loaded by page scripts. IDA inventories them alongside DOM resources, preserving original source page and choosing a file suffix from the declared content-type. This is qualified in a synthetic site only; hidden resources blocked by access controls, encrypted media and unsupported MIME responses are not downloaded automatically. Existing Scrapy navigation and SingleFile HTML capture are unchanged.

## Original file streaming
IDA delegates ordinary HTTP file transfer to the established Requests 2.34.2 streaming client, inheriting only matching authorized browser cookies. It writes chunkwise to a temporary file before atomically saving, with cancellation. For 401/403 responses, a bounded native Playwright request is a compatibility fallback for small explicitly sized resources. No custom HTTP downloader engine. Sites with non-cookie authentication or inaccessible files are reported, not silently omitted.

## Native discovery controls
Use **Crawl limits…** in the desktop interface to configure maximum visited pages (1–100,000; default 1,000), link depth (0–500; default 50, zero means unlimited), and comma-separated URL substrings to exclude from discovered links and resources. Native Scrapy DEPTH_LIMIT/CLOSESPIDER_PAGECOUNT and LinkExtractor.deny control traversal; no custom scheduler or crawl engine is used. Changes invalidate the current discovery inventory until rediscovery. These rules are included in user presets and resumable inventory and exported diagnostics. The original starting URL is still visited even if it contains an exclusion substring.

## Native network download headers
IDA also detects ordinary requested download attachments through the native Playwright response events. This includes extensionless URLs carrying Content-Disposition filename/filename* metadata and application/octet-stream responses. Python's standard email MIME parser decodes and sanitizes names; Requests saves exact original bytes, with existing receipt verification. HTML login pages are excluded. Only actually observed network responses are inventoried; IDA does not click unrelated links or bypass authentication.

## Generic site hierarchy
IDA derives ordinary website section groupings from explicit semantic article/category metadata, data-section attributes and common breadcrumb navigation. It avoids treating the full text of a generic `.section` container as a folder name. `{Site}` is available for grouping files by the current page's `og:site_name` (falling back to hostname), and resource files inherit their parent page's site identity. Unknown sections remain `Uncategorized`; website presets and custom selectors allow overrides without hardcoded website/course fixes.

## Complete Windows installation
The preferred complete package is the standalone native Windows installer built by Inno Setup, producing a Start Menu entry and optional desktop shortcut. No Python installation or source-file merges are required. It includes the Windows GUI executable IDA.exe, hidden helper IDA-Worker.exe, and the unchanged IDA Chrome connector directory. Existing user data in Downloads/IDA and the user-local IDA presets directory are kept separate from the install folder. The official SingleFile Chrome extension and the browser's permission to connect to your existing signed-in Chrome remain user-controlled one-time prerequisites. A portable ZIP is also built and qualified. No claims of final release or real WGU acceptance until verified.

## Individual original images
Enable **Individual images** before discovery to include separate image file candidates in addition to complete SingleFile HTML page captures. This uses native rendered image links and Playwright response MIME metadata (PNG, JPEG, SVG, WebP, GIF, AVIF, TIFF/BMP/ICO). The established Requests original-byte streaming adapter performs downloads and the normal receipt handles recovery. The option is off by default so a textbook scan continues to show its lesson-page inventory without potentially hundreds of icons; enabling it invalidates existing discovery and triggers a fresh scan. The preference is retained in workflow presets and resumable local inventory.

## Robust capture identity validation
Ordinary website headings and titles are normalized for insignificant browser and SingleFile whitespace reflows before validating identity. Meaningful actual title/heading changes still reject stale or incorrect capture. This correction follows real hosted public-site evidence and is not a WGU-specific workaround.

# IDA Phase 1 — Windows owner-acceptance candidate 0.3.0-alpha.1

**Pre-release, not final acceptance.** This version is intentionally limited to website discovery and standalone HTML acquisition. The user interface controls Scrapy, Playwright and the official installed SingleFile browser extension; it does not implement a crawling engine or HTML serializer.

## One-time setup (Windows 11, Chrome 144 or newer)

1. Extract the ZIP to a persistent folder (e.g. Documents\IDA). Do not run files inside the archive.
2. Use your ordinary Chrome profile, already signed in to WGU and the textbook. Install the official [SingleFile extension](https://chromewebstore.google.com/detail/singlefile/mpiodijhokgodhhofbcjdecpffjipkle) if it is not already installed.
3. In Chrome, open `chrome://extensions`, enable Developer mode, choose **Load unpacked**, and select the extracted `phase1\bridge` folder. This installs only the small IDA-to-SingleFile connector. It does not replace SingleFile.
4. Open `chrome://inspect/#remote-debugging` in that same Chrome profile, enable remote debugging, and approve Chrome's connection prompt when requested. The application attaches to the existing browser, not a separate embedded browser. Keep Chrome and the textbook signed in.
5. Install [Python 3.12 for Windows](https://www.python.org/downloads/) if unavailable. Ensure the Windows Python launcher (`py -3.12`) works. Double-click **phase1\Start-IDA.cmd**. First launch installs pinned Scrapy 2.19.0 and Playwright 1.66.0 into a local virtual environment; Internet access is required. Subsequent launches use it. It does not download a separate browser.

## Use

1. Copy a textbook lesson URL from the address bar into IDA. Leave Scope blank for automatic course scope.
2. Choose an empty destination folder. Click **Discover pages**. Allow the normal Chrome connection if prompted.
3. Review the count and output filenames. Default **Heading** and **Section folders** reproduce the supplied D336 organization. Choose Title or flat folders if desired. Click a row to toggle it, select all, or select a group.
4. Click **Acquire selected**. If SingleFile requests permission to accept captures from the IDA connector, approve that native dialog in Chrome.
5. Wait for the completion line and row statuses. **Retry failed** retries only failed items; existing files are never overwritten. If you stop or a native capture times out, wait for it to finish or dismiss any native SingleFile prompt before starting another acquisition. Completion is in the current session; restart recovery is not implemented.
6. Open several saved HTML pages locally, preferably after disabling the browser's Internet access (do not sign out of WGU). Look for actual lesson text, embedded lesson frame, images and styling. Re-enable Internet access afterward.

## Required practical acceptance (two courses)

- D336: 30 distinct pages, 30 successfully saved files, six section folders, correct actual heading-based filenames; inspect lesson content and ensure no duplicates or omissions.
- Repeat with a different compatible WGU textbook; compare discovery with its actual table of contents and check standalone files.
- Send the final IDA screenshot for each book, plus any error text in **Discovery details** or row status. If there are omissions, provide the expected count and missing headings rather than credentials. Do not send cookies or session tokens. The supplied D336 manual archive is the naming reference.

## Evidence and restrictions

- Current Windows integrated runtime evidence is described in `EVIDENCE.md`. Reproducible fictional fixture test in `research/phase1_desktop_integration.py`. Chrome Store SingleFile 1.47.1 was exercised unmodified via its real external API. Synthetic browser uses an isolated test profile, not your existing profile.
- Actual default Chrome consented attachment, WGU authentication, complete real textbook capture, and second-book compatibility still need owner acceptance. A fixed short rendered-DOM settling period may not capture delayed/client-side navigation on every site. Discovery operates on rendered anchor links; arbitrary non-link navigation is not guaranteed. The Stop control is best-effort; full interruption/restart recovery is not verified. This is a Python-launched test candidate, not a self-contained signed installer.
- WGU pages use course scope, real heading and section title mapping, not a hard-coded D336 URL list. No textbook content or private URLs are embedded.
- All nine long-term charter requirements remain preserved. Ordinary-file acquisition, video/media and other deferred functionality are not added.

## Uninstall

Close IDA, remove the unpacked IDA SingleFile Connector from Chrome if desired, disable remote debugging when no longer needed, and remove the extracted folder. Your original Chrome profile and SingleFile remain installed.

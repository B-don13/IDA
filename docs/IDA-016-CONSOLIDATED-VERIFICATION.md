# IDA 0.16.0-alpha.1 — integrated qualification gate
This commit merges 0.15 native opt-in individual images (DOM and script-requested original bytes) with the independent 0.14.1 whitespace-normalized metadata fix derived from actual hosted public website testing. The current source also retains the qualified 0.14 native Windows PyInstaller graphical executable and console Scrapy worker, Inno Setup installer, and prior Scrapy/Playwright/official unmodified SingleFile/Requests/yt-dlp/FFmpeg integrations.

Acceptance requires both exact-source Windows Actions pipelines PASS:
1) Complete native Scrapy + Playwright + official SingleFile synthetic public+authenticated fixture, including 8 HTML lessons + PDF, 70MB source, RFC5987 downloaded attachment, captions/media, opt-in DOM + fetch-only image resource acquisition, offline inspection, retries/recovery.
2) Native Windows PyInstaller + Inno Setup installer compiled, silently installed, every installed file SHA256 matched against build manifest, and actual native frozen Scrapy subprocess exercised in complete Chrome/SingleFile integration.
3) Independent true external public hosted tests must pass with whitespace fix without weakening content identity.

Only then deliver a complete installer for ONE practical owner acceptance pass. D336 full 30 files / six folders and D685 completeness remain unaccepted on the new version. No production promotion or final release claim until owner verifies real authenticated sites and release gate.
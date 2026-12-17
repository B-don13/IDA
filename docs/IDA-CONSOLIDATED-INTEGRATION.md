# IDA 0.10.0-alpha.1 consolidated engineering candidate

Source baseline: 0.9.0-alpha.1 integrated Windows PASS 49993494832 (commit ed0f820c47e871cc1bd841fc51d67a9d5456f828); standalone 0.7.0-alpha.1 frozen EXE native Windows + actual Scrapy worker/browser/SingleFile integrated PASS 49992585880 (commit d50fda2b4c52b56e9bffc7fb771bed8ef6b4f716).

Scope: merge and requalify both verified streams without redesign. Scrapy 2.19.0; Playwright 1.66.0; official unmodified SingleFile Chrome extension; Requests 2.34.2 for large original file streaming; yt-dlp 2026.12.12 + FFmpeg for supported non-DRM media; IDA for orchestration.

Test requirements:
* Full source-mode native Windows complete test, including 8 WGU-like authenticated HTML pages with embedded live frames and offline assets; full retry/stop/restart/receipt and rendering; independent public fixture with extensionless PDF+70MB raw file, audio/video/VTT media, failed/retied source.
* Native PyInstaller executable with Python-independent Scrapy worker exercised by same full desktop integration. GUI frozen smoke and worker invocation; exact artifact checksums.
* Do not promote only because separate branches passed; the exact consolidated source must pass both workflows.
* Owner real Chrome WGU D336+ D685+ unfamiliar public/authenticated sites still pending. Final Product Charter IDA-01 to IDA-09 not fully accepted, package is NOT a final release.

The source-mode ZIP is a complete development installation; the standalone exe is a separate application package. Production main untouched. Do not replace installed alpha.3 without owner testing.

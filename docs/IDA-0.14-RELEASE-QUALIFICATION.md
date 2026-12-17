# IDA 0.14.0-alpha.1 release candidate qualification

This branch consolidates current functional IDA from 0.13 generic metadata/attachment/crawl controls (source commit 452d1c3dc1ba053b0ebd6dccbc7b0c05016c0c62), windowed GUI + independent bundled native Scrapy worker from research source 4dd1301e8e5b8501a3afb3a1a23555937553ca35, and the mature Inno Setup installer from e04f0e84a2e620317ec20d054a725dff5a51eb19.

Previously proven independently:
- alpha.9 full 70MB and extensionless network file native Windows acquisition PASS 49993494832.
- standalone 0.7 frozen native Scrapy worker + full Chrome/SingleFile synthetic integration PASS 49992585880.
- newer 0.10 source-mode full integrated Windows PASS 49998114933.
- 0.11 native Scrapy rule, 0.12 download header, and 0.13 generic metadata qualification are distinct GitHub runs and MUST be checked before claiming qualification.

Release gates for exact combined source:
- Windows setup launcher and core contract regressions.
- Actual synthetic 8-lesson authenticated Chrome CDP + official SingleFile, rendering, embedded frames, offline images/styles, retries, stop, resume, receipts and originality.
- Public site: recursive HTML, media audio/video via yt-dlp/FFmpeg, VTT, linked PDF, extensionless PDF via Playwright response, Content-Disposition DOCX with original bytes, large 70MB file with native Requests streaming, ordinary semantic breadcrumb grouping.
- Native PyInstaller windowed GUI and hidden separate worker frozen smoke including Playwright driver, certificate bundle and FFmpeg.
- Same full Windows browser/SingleFile test using frozen native Scrapy worker.
- Inno Setup install, exact all-file SHA-256 manifest, frozen GUI/worker smoke, portable ZIP and EXE installer artifacts.

Owner practical acceptance remains separate: existing D336 30 pages in 6 expected folders, D685 at least 80 candidate pages (78 observed accepted in alpha.3, 2 unnumbered previously missed), external signed-in textbook, public sites, fully readable offline, real browser session performance/interruption. No release to production main until criteria and owner acceptance demonstrate all 9 Product Charter requirements.

No custom crawling, browser automation, HTML serialization, network downloader or installer engine. All specialist technology boundaries preserved.

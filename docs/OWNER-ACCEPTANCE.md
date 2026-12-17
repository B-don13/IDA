# IDA owner practical acceptance — current Chrome-connected Windows workflow

This protocol is for a **qualified private candidate**, not a completed owner test or final-release authorization. Use only courses and resources for which you have normal access. No account passwords, browser profiles, signed URLs, session cookies or private course content should be sent to the development conversation.

## Installation and browser environment
- Verify the provided `IDA-0.17.0-alpha.1-Setup-Windows.exe` SHA-256 against `bdcb5c8743e3135af363664fa1c75d58693ea818875689956b10d2c8f82aff9e`. Run the **complete Inno Setup installer**, not individual files or an overlay.
- The installed Windows GUI uses **the owner's existing Google Chrome session**, via Chrome DevTools protocol. It does not launch a separate dedicated Chromium profile. In Chrome, open `chrome://inspect/#remote-debugging` and enable remote debugging/accept Chrome's consent prompt if required.
- Use the already installed official SingleFile extension and IDA connector. IDA's normal PDF/media file acquisition should remain usable independently of SingleFile.
- Use a fresh destination directory for this test. Preserve existing 0.16 outputs and receipts; do not load the stale 0.16 Code with Mosh `.bin` inventory when evaluating the newly inferred file types.

## Focused Test 4 — Code with Mosh
1. In normal Chrome, sign into your authorized account and open a **single representative course or lesson** that contains HTML material, the labelled video-download link and, if available, a PDF/caption/HLS stream. Enter that starting URL in IDA. Set reasonable Crawl limits for a bounded test rather than scanning the entire account.
2. Run **Discover**. Confirm that browser download history does **not** fill with UUID-named files before acquisition. Compare the lesson and resource inventory with what Chrome displays. Check that `Download this video` appears as a source-associated video with a meaningful filename preview, not an unexplained `.bin`. Check course/section grouping where independently inferable.
3. Clear selection and select only **one HTML lesson, one original MP4 download and one PDF/stream/caption if present**; inspect the output previews before clicking Acquire. No need to download 500 resources. Acquire, then open the HTML/PDF/video locally; check actual audio/video playback and filenames/folders.
4. Export the diagnostic report and preserve the output receipt. Record discovered/selected/completed/failed/unsupported counts and any missing items, video duration/playability, and whether the process was easier than manual download. If genuine failures occur, send the sanitized report and error text, not signed tokens or protected media.
5. Optionally reopen IDA and verify saved-file receipt recovery without overwriting; test retry only for a true failure. A stop-before-first-page may still show misleading crawler-summary failure counters; this is a known remaining diagnostic defect and should not be interpreted as proof that content failed.

## Broader final Charter acceptance
- Previous owner Test 3 produced 162 verified WGU HTML archives (D336=30, D685=81, D793=51), so repeating the entire WGU acquisition is unnecessary unless a targeted regression appears. A short WGU check is enough to confirm the new installation did not regress HTML acquisition.
- Final acceptance still requires a representative authenticated provider beyond these course examples, correct generic resource naming and relationships, supported playable media and captions, recoverable transfers, and the owner's practical ease-of-use decision.
- Distinguish PASS, PARTIAL and FAIL with observations; never describe a candidate as final solely because hosted Windows integration passed.

# IDA 0.19.0-alpha.3 — final qualification build for this cycle

Prior alpha.2 source de88ef25c5093cf0a44df1306c6443831dfeb207, native Windows workflow 50915844691. Core, native browser, inventory, course scope, file transfer, captions, naming, separate audio/video and complete bundled desktop integration passed. This included capped course merge, preserved acquisition receipts, real checkbox mouse interaction, natural ordering, depth-preserving continuation, scope-checked additional seeds and actual renewed signed-stream assembly and decode. Packaging/installation evidence for the exact delivery version is still required.

## Final correction
A Windows-restored inventory can contain WindowsPath values while new previews use PurePosixPath. Comparing their raw strings could miss an equal relative filename. The native receipt protection still prevented overwriting a mismatched file, but an otherwise valid newly discovered row could receive a conflicting path. Normalize restored paths and all relative path collision keys to POSIX representation (case-folded). Preserve existing paths/receipts, allocate unique names for new collisions. The native regression intentionally adds a duplicate title with an earlier-sorting URL after restoring an inventory and verifies all retained paths, new distinct path, and exact old file/receipt bytes. The final stream fixture explicitly requires the existing authenticated browser cookie on its source page. Related-resource view and natural numeric sorting have direct contract tests. Invalid naming preview during continuation now retains the inventory and reports the problem rather than interrupting the results callback.

No final application release or live provider acceptance is implied. Run the full Windows qualification and inspect actual artifacts before delivering alpha.3. Consolidated owner test plan: see docs/IDA-0191-CANDIDATE-QUALIFICATION.md.


---

## Final qualification result — 2026-12-21

# IDA 0.19.0-alpha.3 — Windows release candidate

**Qualification:** controlled native Windows qualification passed. Owner real-world acceptance pending; not Final Application Release.

## What changed
- Continue a discovery from its retained frontier, with increased per-pass page or absolute link-depth limits. Add scope-checked starting URLs without discarding existing results. Merge resources while retaining selections, saved status, receipts, and established output paths.
- Report limits, unresolved frontier, observed course coverage, and discovery errors separately. Reduce redundant navigation and requests.
- Detect supported expired signed media addresses and recover a current, authorized equivalent from the verified source page in the existing browser session. Preserve direct media, streaming, captions and supplemental alternatives; show related resources. Do not assume distinct direct and streaming addresses are identical content.
- Interactive Save checkboxes (mouse and keyboard), natural numerical ordering, persistent selection through filtering and sorting, improved related-resource inspection, retained naming and folder previews.
- Fix associations across continued inventory passes and Windows path collision handling for previously saved outputs.

## Verified build and evidence
- Source: `8f7600d763eff0370ecd69ec1b4549cb2cda2e84`, branch `development/inventory-usability`.
- Native Windows run: https://github.com/B-don13/IDA/actions/runs/50917942563 (success).
- Integration evidence: https://github.com/B-don13/IDA/actions/runs/50917942563/artifacts/17490295486
- Installer: `IDA-0.19.0-alpha.3-Setup-Windows.exe`, 117,026,968 bytes.
- Installer SHA-256: `47c599e2b04a6d5836a0b20e26e90d7a5bd6f066da3a8e8bba39f637c9ffac1b`.
- Native GUI/worker, Chrome Connector files, custom install location, and 3,686 installed file hashes verified.
- Controlled regression/functional/packaged tests passed: 1,700-row inventory, scope, absolute depth continuation, merge and preserved receipt/path/selection, additional seeds, no repeated old page crawl, signed stream renewal, direct media, captions, audio/video assembly, rendered offline HTML, naming and folder organization. Independent evidence inspection verified hashes of 32 actual receipt-backed output files and fully decoded four media files. The renewed signed stream decoded to 27,608 bytes.
- Earlier alpha.1 and alpha.2 qualification identified an association defect and a restored Windows-path collision respectively; both corrected and retested in alpha.3.

## Real-world evidence and remaining limitations
The prior WGU run found and saved 51 HTML resources; a second run found 81 across six visible groups. Depth limits were implicated by the diagnostic evidence, not conclusively proven as the sole cause. The prior scoped Complete Python Mastery run observed 187/187 lessons and 516 resources; the full website run hit its 1,000-page cap. The earlier stream failure returned HTTP 403 and its provider-issued signed address appeared expired. The controlled renewal case passed; live provider acceptance remains pending. Old inventories that never recorded a frontier cannot recover their historical depth retroactively; use new in-scope seeds or a controlled bounded run. No claim is made that an observed outline or a completed crawl guarantees all website resources. The source branch has not been merged into main and no final release is declared.

---

# IDA 0.19.0-alpha.3 — Owner acceptance test

**Purpose:** one targeted real-world round, not Final Application Release. Use the qualified installer only after the exact build's Windows qualification has passed.

## Install once
- Install the supplied full Windows setup file using your preferred installation location. The Chrome Connector folder is bundled.
- If Chrome already has the IDA connector loaded, reload it in `chrome://extensions` if necessary. If it is not loaded, use Developer mode → Load unpacked → select the installed `Chrome Connector` folder. Keep the established Chrome profile and approved browser connection; normal sign-in remains in Chrome. The installer includes the extension files, but Chrome's activation is separate.

## Test 1 — Discovery continuation and inventory integrity
Use WGU Practical Applications of Prompt or a similar authenticated course.
1. Use a **copy of a representative existing output folder** (including IDA-discovery-state.json and IDA-acquisition-receipt.json), or begin a fresh deliberately bounded discovery. Do not delete prior output.
2. On a bounded run, use a small maximum page count or link depth; note discovered resources and Discovery / errors. In Show settings → Crawl limits, increase the page count or depth; click **Continue / retry pending**, not Discover pages. A page budget is per pass; depth is carried forward from the original visited link path.
3. Verify that the inventory grows without clearing selected items, saved file status, or existing filenames. The original saved files should remain intact. If an older inventory has no recorded depth frontier, add an explicit missing in-scope URL via **Add URLs…**, or use the deliberately bounded fresh run for the continuation test. Historical depth cannot be reconstructed from an older state that never saved it.
4. Confirm group and file-type filters, search, numerical lesson order, individual Save checkboxes, and the naming preview. Select a row, change filters and sort, then return to all results; the checked row should still be selected.

## Test 2 — Authorized Code With Mosh media
Use the existing Complete Python Mastery saved inventory (187/187 observed lessons on the previous bounded acceptance). There is no need to rescan the full Mosh website.
1. Resume the copied prior inventory while signed in to the same Chrome profile. Select the previously failed Stream row (it may be Ready when restored).
2. Acquire that stream. Its original signed URL may be expired; IDA should revisit its verified source page and obtain a current equivalent if the provider exposes one. If selecting multiple related resources, double-click a row and use Show related resources to identify direct, stream, caption and supplemental alternatives.
3. Verify actual playback and inspect one associated caption/supplemental file if present. If the stream still fails, preserve the original files and export the diagnostic report; do not repeatedly rediscover or keep retrying the same failure.
4. Export the discovery/acquisition report and provide only representative failed or newly acquired outputs if needed; a full course ZIP is unnecessary unless specifically requested.

## Acceptance evidence
Send the exported report for each targeted test, whether the stream played, whether the inventory/paths/selections were retained, and any missing groups or resources. Observed course-outline counts are useful coverage evidence, not proof that every resource on a website was discoverable. No final release until these real-world results are reconciled.

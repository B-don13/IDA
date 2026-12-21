# IDA 0.19.0-alpha.1 — development candidate and qualification record

Baseline: 0.18.0-alpha.5, development/inventory-usability, 8f020014880f4ccf53219f070a32ffb81c06a9c1. This is not Final Application Release.

## Owner evidence and changes
- WGU: the first report contained 51 acquired HTML rows; the later report contained 81 HTML rows, all six visible course groups, and included the first inventory. The first run recorded a depth limit and ignored requests; the second did not. This supports a limit/traversal finding, not proof of every lesson or a precise cause of the difference.
- Complete Python Mastery: 187/187 observed lessons, 516 inventory rows across 14 groups, no observed missing advertised lesson; full-site discovery hit the configured 1,000-page cap. Raw depth-ignored proposals are not a count of unique missed pages.
- Sample owner media: five selected bytes/receipts independently matched; the stream failed HTTP 403. Its provider-issued edge authorization had expired before acquisition. This is a likely cause; the provider has not confirmed it and the live fix remains unaccepted.

## Candidate implementation
- Native Scrapy continues to own crawl scheduling, depth, deduplication and limits. Breadth-first priority, explicit unique deferred frontier with original depth/source, page-limit continuation, scope-checked extra starting URLs, accepted request identities persisted in the inventory.
- Continue / retry pending uses current limits; page count is a per-pass budget, depth is retained from original traversal. Add URLs explicitly creates a new depth-zero seed within the existing scope. Changing address, scope, exclusions or image policy requires fresh discovery. Old inventories without recorded frontier depth cannot reconstruct historical link depth; their unresolved URLs are treated as explicit depth-zero recovery seeds.
- Continuation retains original rows, checked selections, receipt identities, saved paths and file bytes; new rows are unselected. Paths are stable unless the owner deliberately changes naming before saving.
- Graphical Save checkboxes with space-key interaction, natural numeric default ordering and header sorts, related resource view with source-page grouping and stream labels. Distinct renditions remain selectable; no assumption that all media on one page is equivalent. Repeated recognized signed locators with equal origin/path, immutable parameters and originating page are deduplicated.
- Recognized edge authorization expiry can trigger a bounded revisit of the original authenticated source, accepting only a unique current observed equivalent. No synthesized or altered signature; unrelated or ambiguous candidates rejected. Existing signed-original fallback retained. Native stream assembler still validates complete decoded output.

## Qualification gates
Local compile, inventory contract, course/scope contract and real HTTP locator contract can run independently. Full native browser, media, bundled worker, Windows GUI, installer, and output verification are required on the existing Windows workflow. Record the exact workflow result and inspect evidence before delivering any installer. Controlled tests cannot establish live WGU/Mosh acceptance.

## Consolidated owner acceptance (after qualification only)
1. Install the complete package using the normal installer, including the bundled Chrome Connector folder. If already loaded, reload the installed connector after update; follow the owner guide for normal Chrome debugging authorization.
2. Restore the previous WGU inventory and verify saved receipts. Set depth high enough to allow deferred URLs, use Continue / retry pending, and compare the six observed groups. On a capped fresh test, confirm remaining depth addresses are indicated; continue without clearing selections and saved paths. Export report.
3. Restore the Mosh course inventory. Verify observed 187/187, natural lesson ordering, checkboxes by mouse and space key, file-type/search/group filters, naming previews and related resources. If testing a fresh bounded inventory, increase budget and continue; ensure no neighboring course is entered.
4. Select one authorized direct MP4, one stream alternative and relevant captions/supplemental file for the same source. Acquire after the original stream address has expired; verify actual media playback, captions, HTML rendering and receipt paths. If the stream still fails, export diagnostics and record exact visible error. Do not acquire duplicate alternatives unless intentionally testing them.
5. Confirm output files and receipt bytes, report continuation behavior and any missing resources. Owner live results remain the acceptance gate.

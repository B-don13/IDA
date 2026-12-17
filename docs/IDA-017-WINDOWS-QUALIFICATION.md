# IDA 0.17.0-alpha.1 — Qualified private Windows installer (Test 3 corrections)

## Exact release identity
- Source/build commit: `4370dbca6f5ddb3933b070e24321dad40d6c0552` on `development/test3-integrated-candidate`.
- Application version: `0.17.0-alpha.1`; neither final release nor production/main promotion.
- Windows packaging and silent-install workflow: https://github.com/B-don13/IDA/actions/runs/50036471530 — SUCCESS, completed 2026-12-17.
- Prior focused source-mode Windows discovery-routing regression: https://github.com/B-don13/IDA/actions/runs/50035459734 — SUCCESS.
- Complete Inno Setup executable: `IDA-0.17.0-alpha.1-Setup-Windows.exe`, 113,069,165 bytes, SHA-256 `bdcb5c8743e3135af363664fa1c75d58693ea818875689956b10d2c8f82aff9e`.
- GitHub Actions installer artifact ZIP digest: `sha256:4e6f028e979dd073e5a5dc2b18c3f44b8a0aea2f1302a8cc9272eeab1e85c2c2`; ZIP CRC and PE executable header independently checked.
- Installed executable/product integrity: `IDA_INSTALLER_PASS installed_bytes_sha256 3681 native_gui native_worker version 0.17.0-alpha.1`, on hosted Windows runner.
- Native Chrome/SingleFile integration evidence ZIP digest: `sha256:32357460e097620e8dafd8edced82d6b4081d16a70ba0f819e463780c0e50ce0`; CRC PASS; `report.json` confirms exact file/media fixture tests.

## Implemented and specifically verified
- Scrapy no longer navigates recognized file-download endpoint links as if they were HTML; they are inventoried, not acquired during Discover.
- In synthetic browser/HTTP fixture, zero requests to a real redirecting MP4 endpoint before user selects Acquire. Explicit Acquire produces original exact MP4 bytes, successful FFmpeg audio/video decode, and a lesson-linked descriptive output file.
- Conservatively infer media preview suffix from download-button semantics while retaining original HTTP MIME validation on transfer.
- Structural diagnostic URL redaction yields parseable JSON, distinct deferred-after-stop entries are counted separately.
- General-purpose course grouping: repeated lesson H2 text corroborated against independent course landing heading; source-associated files inherit course/section; WGU-specific metadata and output layout preserved.
- Full source core contracts, eight authenticated synthetic WGU-like HTML lessons, SingleFile, original PDF, 70MB original, HLS media, caption, image, retry and recovery, frozen GUI/Scrapy worker, and silent installer qualification passed.
- Independent replay of owner Test 3 Code with Mosh inventory: 147/147 extensionless course video download endpoints match new generic link route; 382/502 legacy rows can be assigned corroborated course context; 116 observed playlists still lack reliable lesson provenance.

## Remaining requirements / evidence boundaries
- Test 3 owner original WGU archive: 30 D336 + 81 D685 + 51 D793 HTML files, 162/162 exact receipt hashes and embedded instructional frames, but interactive offline behavior not accepted.
- No real Code with Mosh media was acquired in CI/owner Test 3. Browser download suppression on actual Mosh needs owner verification.
- Real authenticated original MP4, HLS/alternate media/captions, per-lesson grouping and new unfamiliar site usability remain practical acceptance requirements.
- One synthetic user-stop-before-first-page diagnostic still counted crawler stop metadata as two failures. This is an honest low-severity remaining classification defect; stopped work is not an actual content failure.
- 116 observed Mosh media rows remain without reliable source hierarchy; do not infer or fabricate parent relationships.
- Owner Windows 11 installation/Chrome/CDP/official SingleFile behavior, actual signed-in site success and Charter IDA-01–09 acceptance are not established by hosted Windows CI.

No changes to production/main, credentials or owner files. Final release gate remains closed.

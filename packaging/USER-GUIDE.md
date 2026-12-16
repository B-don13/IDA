# Information Discovery & Acquisition — private development candidate

This is a personal-use development candidate, not the accepted final release. It includes the Qt desktop application, dedicated Chromium runtime, SingleFile capture, FFmpeg/FFprobe and media worker. No Python, Node or separate browser installation should be needed.

## Start
1. Extract the entire ZIP into a normal local folder. Keep IDA.exe, IDA-worker.exe and _internal together.
2. Launch IDA.exe. Wait for "Browser ready"; a dedicated browser opens. No normal startup command-line tools are needed.
3. Enter the course or public resource URL. Open browser / sign in normally, including provider-required authentication. IDA does not request or export passwords.
4. Discover the relevant scope. Use * for the site or paths separated by semicolons (for example /course/; /lesson/). Set a bounded item limit. Resume discovery as necessary.
5. Select the desired resources, choose a local output folder, preview paths and acquire. Stop cancels work; retry selected resources to preserve already completed outputs.
6. Optional metadata: expand the metadata controls, select a representative page in the resource tree, define a variable and pick the element in the browser. Evaluate on discovered pages before preview. Optional per-type rules and presets are independent of browser login.
7. Select supported video representations and preferred available captions; direct files retain original bytes, assembled supported streams become MP4. Unsupported/protected content is not bypassed. Export receipt for source/file mapping.

## Data and recovery
Run state and dedicated browser profile are in %LOCALAPPDATA%\IDA. Keep this folder when replacing application binaries. The output folder is separate. Do not delete it or overwrite existing outputs. Close IDA before replacing a package. A cancelled file can be retried; a completed verified file should not be reacquired. If a session expires, open browser, sign in and retry. If a provider-specific page or stream fails, report the status and non-sensitive receipt, not your password or session tokens.

IDA-worker.exe is the bundled companion used by the GUI. It also supports the development diagnostics on synthetic/public fixtures; the owner does not need to run it separately. Actual Windows 11 compatibility and authorized course workflow require practical owner acceptance.

Variable insertion controls include explicit publication and modification dates when a page provides them; missing values remain Unknown. AcquisitionDate is the preview date used in the planned filename, while the receipt records actual completion time. Filter by resource type or text; Select visible and Clear visible affect matching rows only, not hidden selections. Review the selected-count summary before acquiring.

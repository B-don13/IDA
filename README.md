# IDA Academy — development fixture v0.1

A small fictional website for evaluating whether IDA can be developed and tested as an integrated application. This is not IDA product source. No real accounts or course material are present. The server and all resources are included; no external site hosting is required for fixture tests.

## Run the website on any machine with Python 3.10+

```sh
python fixture_site.py
```

Open http://127.0.0.1:8765/ in a normal browser. The member-area test account is `ida-test` / `ida-test`. Stop with Ctrl+C. The fixture is intentionally local-only; no public deployment is necessary.

## Contents

- Three public pages and a member course containing two sections and three lessons.
- Ordinary form login and cookie-backed session simulation (fictional test accounts only).
- One additional lesson exposed by a JavaScript load-more button, one under an expandable details element.
- Two distinct extensionless PDF responses, both advertised as `notes.pdf`; one DOCX attachment.
- An embedded four-second original MP4 with audio and WebVTT captions, plus an unencrypted HLS manifest and two segments. The HLS fixture exposes the manifest through a normal load action; it does not bundle an HLS browser player.
- CSS, SVG diagram, independent HTML titles, headings, dates, section/lesson numbers.

## Verify the test environment

The ordinary HTTP fixture check needs no external libraries:

```sh
python check_http.py
```

A browser execution environment needs Playwright, Chromium, FFmpeg and FFprobe. Install the Playwright package and browser in that environment if needed. Then run:

```sh
python browser_fixture_probe.py --public --out evidence
```

The probe uses actual browser navigation, login, dynamic content, DOM metadata, network requests, file output and HLS remux. It uses known fixture structure deliberately; it is an environment qualification harness, not a general crawler. The saved HTML is a rendered DOM snapshot, not SingleFile offline capture. Public navigation and fixture results are separate; a public failure produces a partial result if the fixture succeeds. `result.json`, output files and screenshots (when available) provide actual evidence. Do not report a passing browser workflow until executed successfully.

## Hosted runner — proposed one-time setup

1. Create a new GitHub repository named `IDA` (private is fine), distinct from the retired project. Upload/commit the contents of this ZIP into its root, retaining the `.github/workflows/ida-fixture.yml` path. GitHub Desktop or ordinary Git can preserve the directory layout.
2. From the repository Actions tab, choose **IDA development browser feasibility** and **Run workflow** on the default branch. Leave the public probe enabled. The provided workflow installs Chromium and FFmpeg on an Ubuntu runner, runs the HTTP check and then the real browser probe, and uploads `IDA-browser-evidence` even on failure. This uses GitHub Actions minutes under the account's normal billing rules.
3. Share the repository name or run URL in chat. The GitHub connector can inspect job steps, logs and artifacts; it cannot directly create a repository or dispatch a new workflow in the current tool set. We have not yet demonstrated automatic push-triggered runs for IDA. This run is intended to establish whether hosted execution solves the browser restriction, not to qualify an application release.

## Actual results at creation

- `fixture-http-local.json`: 17/17 HTTP checks passed, including session reuse and exact resource bytes.
- `public-probe-local.json`: both external browser attempts returned `ERR_BLOCKED_BY_ADMINISTRATOR`.
- `local-browser-evidence/result.json`: browser navigation to the new local fixture also returned `ERR_BLOCKED_BY_ADMINISTRATOR`; no browser checks ran.
- Both PDFs and DOCX rendered and visually inspected; FFprobe confirmed the original MP4 contains H.264 video and AAC audio.
- Hosted workflow YAML was parsed and Python source compiled; hosted execution is pending. No real authenticated site or full IDA workflow qualified.

Use the browser evidence to choose the actual IDA development environment. Extend this fixture only when a material acquisition behavior needs reproduction. Do not introduce extra product infrastructure or repeat generic primitive tests.

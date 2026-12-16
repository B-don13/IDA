"""Frozen private connector trial. Browser is installed and operated separately by owner."""
import sys
if "--register" in sys.argv or "--unregister" in sys.argv:
    from research.connector.package.register_host import main
    raise SystemExit(main())
if "--diagnostics" in sys.argv:
    # PyInstaller Playwright hook can select a package-local browser by default.
    # The CI harness explicitly uses the separately installed test browser only.
    import os
    from pathlib import Path
    external=Path(os.environ["IDA_TEST_BROWSER_PATH"]).resolve()
    if not external.is_dir():raise RuntimeError("External test browser location missing")
    os.environ["PLAYWRIGHT_BROWSERS_PATH"]=str(external)
    # Generated from the actual integrated desktop test during the build.
    import research.connector.package.frozen_desktop_check
    raise SystemExit(0)
from research.connector.desktop_trial import main
raise SystemExit(main())

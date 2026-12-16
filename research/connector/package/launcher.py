"""Frozen private connector trial. Browser is installed and operated separately by owner."""
import sys
if "--register" in sys.argv or "--unregister" in sys.argv:
    from research.connector.package.register_host import main
    raise SystemExit(main())
if "--diagnostics" in sys.argv:
    # Generated from the actual integrated desktop test during the build.
    import research.connector.package.frozen_desktop_check
    raise SystemExit(0)
from research.connector.desktop_trial import main
raise SystemExit(main())

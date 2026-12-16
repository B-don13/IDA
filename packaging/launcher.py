"""Frozen entry point for the normal GUI and companion media/diagnostic executable."""
import os,sys
if getattr(sys,"frozen",False):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"]="0"
if "--media-worker" in sys.argv:
    from ida.media import worker
    raise SystemExit(worker())
if "--diagnostics" in sys.argv:
    from tests.integrated import main
    raise SystemExit(main())
from ida.app import main
raise SystemExit(main())

import sys
if "--media-worker" in sys.argv:
    from .media import worker
    raise SystemExit(worker())
from .app import main
raise SystemExit(main())

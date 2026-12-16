"""Prepare exact owner extension and frozen-test adaptation without altering source tests."""
import json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
src=HERE.parent/"run_desktop.py"
s=src.read_text(encoding="utf-8")
def rep(old,new):
    global s
    if old not in s:raise RuntimeError("Test source changed: "+old[:100])
    s=s.replace(old,new,1)
rep('HERE=Path(__file__).resolve().parent\nREPO=HERE.parents[1]\nEVIDENCE=REPO/"connector-desktop-evidence";EVIDENCE.mkdir(exist_ok=True)',
    'HERE=Path(sys.executable).resolve().parent\nREPO=HERE\nEVIDENCE=Path(os.environ["IDA_CONNECTOR_EVIDENCE"]);EVIDENCE.mkdir(parents=True,exist_ok=True)')
rep('ext=root/"extension";shutil.copytree(HERE/"desktop-extension",ext)\nfor filename in ("capture.bundle.js","frames.bundle.js"):shutil.copyfile(REPO/"ida"/filename,ext/filename)',
    'ext=root/"extension";shutil.copytree(HERE/"extension",ext)')
rep('assets=REPO/"assets"','assets=Path(sys._MEIPASS)/"assets"')
rep('shutil.copyfile(REPO/"dist"/host.name,host)','shutil.copyfile(REPO/host.name,host)')
(HERE/"frozen_desktop_check.py").write_text(s,encoding="utf-8")
def install_files(dest):
    dest=Path(dest)
    ext=dest/"extension";shutil.copytree(HERE.parent/"desktop-extension",ext,dirs_exist_ok=True)
    manifest=json.loads((ext/"manifest.json").read_text(encoding="utf-8"))
    manifest["key"]=(HERE/"extension-key.txt").read_text().strip()
    (ext/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    for name in ("capture.bundle.js","frames.bundle.js"):shutil.copyfile(ROOT/"ida"/name,ext/name)
    for name in ("USER-GUIDE.md","Register-Connector.cmd","Unregister-Connector.cmd","VERSION.txt"):
        shutil.copyfile(HERE/name,dest/name)
if __name__=="__main__":
    import sys
    if len(sys.argv)>1:install_files(sys.argv[1])

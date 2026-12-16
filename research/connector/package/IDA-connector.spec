from pathlib import Path
from PyInstaller.utils.hooks import collect_all
import os
root=Path(SPECPATH).parents[2]
# The existing engine imports Playwright. Keep its Python dependency during the
# research trial, but do not ship any browser executable/runtime cache.
pd,pb,ph=collect_all("playwright")
pd=[x for x in pd if ".local-browsers" not in x[0] and ".local-browsers" not in x[1]]
pb=[x for x in pb if ".local-browsers" not in x[0] and ".local-browsers" not in x[1]]
media=Path(os.environ["IDA_MEDIA_BIN"])
a=Analysis([str(root/"research"/"connector"/"package"/"launcher.py")],pathex=[str(root)],
    binaries=pb+[(str(media/"ffmpeg.exe"),"media-bin"),(str(media/"ffprobe.exe"),"media-bin")],
    datas=pd+[(str(root/"assets"),"assets")],
    hiddenimports=ph,hookspath=[],hooksconfig={},runtime_hooks=[],excludes=[],noarchive=False)
pyz=PYZ(a.pure)
gui=EXE(pyz,a.scripts,[],exclude_binaries=True,name="IDA-connector-trial",debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=False)
tool=EXE(pyz,a.scripts,[],exclude_binaries=True,name="IDA-connector-tool",debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=True)
coll=COLLECT(gui,tool,a.binaries,a.datas,strip=False,upx=False,name="IDA-connector-trial")

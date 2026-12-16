# Windows onedir package; both entry points use exactly the same analysis.
from PyInstaller.utils.hooks import collect_all
from pathlib import Path
import os
root=Path(SPECPATH).parent
pd,pb,ph=collect_all("playwright")
yd,yb,yh=collect_all("yt_dlp")
media=Path(os.environ["IDA_MEDIA_BIN"])
a=Analysis([str(root/"packaging"/"launcher.py")],pathex=[str(root)],
    binaries=pb+yb+[(str(media/"ffmpeg.exe"),"media-bin"),(str(media/"ffprobe.exe"),"media-bin")],
    datas=pd+yd+[(str(root/"ida"/"capture.bundle.js"),"ida"),(str(root/"ida"/"frames.bundle.js"),"ida"),(str(root/"assets"),"assets"),(str(root/"packaging"/"USER-GUIDE.md"),".")],
    hiddenimports=ph+yh,hookspath=[],hooksconfig={},runtime_hooks=[],excludes=[],noarchive=False)
pyz=PYZ(a.pure)
gui=EXE(pyz,a.scripts,[],exclude_binaries=True,name="IDA",debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=False)
worker=EXE(pyz,a.scripts,[],exclude_binaries=True,name="IDA-worker",debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=True)
coll=COLLECT(gui,worker,a.binaries,a.datas,strip=False,upx=False,name="IDA")

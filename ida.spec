# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all,collect_submodules
from pathlib import Path
extra=[];binaries=[];hidden=[]
for package in ("scrapy","twisted","playwright","yt_dlp","imageio_ffmpeg","cssselect","lxml"):
    data,bs,modules=collect_all(package)
    extra+=data;binaries+=bs;hidden+=modules
hidden+=collect_submodules("phase1")
a=Analysis(["ida_entry.py"],pathex=[str(Path(".").resolve())],
    binaries=binaries,datas=extra,hiddenimports=sorted(set(hidden)),
    hookspath=[],hooksconfig={},runtime_hooks=[],excludes=[],noarchive=False)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name="IDA",
    debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=True)
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name="IDA")

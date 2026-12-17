# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all,collect_submodules,copy_metadata
from pathlib import Path
extra=[];binaries=[];hidden=[]
for package in ("scrapy","twisted","playwright","yt_dlp","imageio_ffmpeg","cssselect","lxml"):
    data,bs,modules=collect_all(package)
    extra+=data;binaries+=bs;hidden+=modules
# Scrapy's native diagnostic banner uses importlib.metadata.version("parsel"),
# and its plugin ecosystem uses installed package metadata at runtime.
for pkg in ("scrapy","parsel","w3lib","Twisted","lxml","cssselect",
            "pyOpenSSL","cryptography","playwright","yt-dlp",
            "imageio-ffmpeg","itemadapter","itemloaders"):
    try:extra+=copy_metadata(pkg,recursive=False)
    except Exception:pass
hidden+=collect_submodules("phase1")
a=Analysis(["ida_entry.py"],pathex=[str(Path(".").resolve())],
    binaries=binaries,datas=extra,hiddenimports=sorted(set(hidden)),
    hookspath=[],hooksconfig={},runtime_hooks=[],excludes=[],noarchive=False)
pyz=PYZ(a.pure)
gui=EXE(pyz,a.scripts,[],exclude_binaries=True,name="IDA",
    debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=False)
worker=EXE(pyz,a.scripts,[],exclude_binaries=True,name="IDA-Worker",
    debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=True)
coll=COLLECT(gui,worker,a.binaries,a.datas,strip=False,upx=False,name="IDA")

"""IDA Windows executable entry point and internal Scrapy worker."""
import sys,multiprocessing
def main():
    multiprocessing.freeze_support()
    if len(sys.argv)>1 and sys.argv[1]=="--smoke":
        import scrapy,playwright,yt_dlp,imageio_ffmpeg,certifi
        from pathlib import Path
        from playwright.sync_api import sync_playwright
        import subprocess
        # Exercise the native Playwright driver and bundled FFmpeg, not imports alone.
        with sync_playwright() as pw:assert pw.chromium is not None
        assert Path(certifi.where()).is_file(), "Native CA trust bundle unavailable"
        ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
        assert subprocess.run([ffmpeg,"-version"],capture_output=True,timeout=30).returncode==0
        from lxml import html
        from phase1 import __version__
        from phase1.app import App
        from phase1.controller import discover
        from phase1.media import acquire_stream
        import tkinter as tk
        root=tk.Tk();root.withdraw();App(root);root.destroy()
        print("IDA_STANDALONE_SMOKE_PASS",__version__)
        return
    if len(sys.argv)>1 and sys.argv[1]=="--scrapy-worker":
        sys.argv=["phase1.scrapy_discovery",*sys.argv[2:]]
        from phase1.scrapy_discovery import main as crawler
        crawler()
        return
    from phase1.app import App
    import tkinter as tk
    root=tk.Tk();App(root);root.mainloop()
if __name__=="__main__":main()

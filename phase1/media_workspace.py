"""Bounded recovery of temporary media artifacts and cancellable FFmpeg.

Retries only ordinary Windows sharing violations. Do not hide the original
transfer or decoder failure behind a secondary cleanup failure. No owner
files outside the newly created temporary directory are removed.
"""
import os
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

def sharing_violation(exc):
    return isinstance(exc,OSError) and getattr(exc,"winerror",None) in (32,33)

def retry_sharing(operation,stopped=lambda:False,attempts=5,pause=0.20):
    for attempt in range(attempts):
        try:return operation()
        except OSError as exc:
            if not sharing_violation(exc) or attempt==attempts-1 or stopped():raise
            time.sleep(pause*(attempt+1))

@contextmanager
def media_workspace(parent,prefix,progress=lambda _:None):
    work=Path(tempfile.mkdtemp(prefix=prefix,dir=parent))
    try:
        yield work
    finally:
        try:
            retry_sharing(lambda:shutil.rmtree(work) if work.exists() else None)
        except OSError:
            # A provider/OS subprocess may still own a .part handle. Do not
            # misreport a completed verified file or overwrite the original
            # download error with TemporaryDirectory's cleanup error.
            progress("Temporary media cleanup deferred; incomplete files remain in "+work.name)

def run_media_process(args,stopped=lambda:False):
    """Drain pipes and await process termination before cleanup on cancellation."""
    if stopped():raise RuntimeError("Media acquisition stopped by user")
    proc=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        while True:
            try:
                out,err=proc.communicate(timeout=.25)
                return subprocess.CompletedProcess(args,proc.returncode,out,err)
            except subprocess.TimeoutExpired:
                if stopped():raise RuntimeError("Media acquisition stopped by user")
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:proc.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill();proc.communicate()

def promote_media(result,dest,stopped=lambda:False):
    if stopped():raise RuntimeError("Media acquisition stopped by user")
    if dest.exists():raise FileExistsError("Destination exists; will not overwrite a media file")
    retry_sharing(lambda:os.rename(result,dest) if os.name=="nt" else os.link(result,dest),stopped)

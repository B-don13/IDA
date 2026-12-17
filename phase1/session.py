"""Lightweight resumable resource inventory, not a proprietary library.

Ordinary output files and the independently verified acquisition receipt remain
authoritative for acquired bytes. A session JSON is only a recoverable UI snapshot.
"""
from dataclasses import asdict
from pathlib import Path
import json, os, tempfile
from .metadata import Page
from .receipt import Receipt

NAME="IDA-discovery-state.json"
SCHEMA=1

def store(folder, data):
    dest=Path(folder)
    dest.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".ida-session-",suffix=".tmp",dir=dest)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            json.dump({"schema":SCHEMA,**data},stream,ensure_ascii=False,indent=2)
        os.replace(tmp,dest/NAME)
    finally:Path(tmp).unlink(missing_ok=True)
    return dest/NAME

def restore(path):
    file=Path(path)
    data=json.loads(file.read_text(encoding="utf-8"))
    if data.get("schema")!=SCHEMA or not isinstance(data.get("rows"),list):
        raise ValueError("Unsupported or incomplete IDA session file")
    folder=file.parent
    receipt=Receipt(folder)
    if receipt.error:raise ValueError(receipt.error)
    rows=[]
    for item in data["rows"]:
        p=Page(**item["page"])
        rel=Path(item["path"])
        if not rel.parts or rel.is_absolute() or ".." in rel.parts:
            raise ValueError("Invalid stored output path")
        # Do not trust a prior 'Saved' label. Check every file against its receipt.
        is_saved=receipt.matches(rel,p)
        rows.append((p,rel,bool(item.get("selected",True)),is_saved))
    return data,rows

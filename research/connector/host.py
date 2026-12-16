"""Synthetic-only Native Messaging host using the actual IDA model and journal.
No cookie permission, cookie transfer, credential input or access-control workaround.
"""
import os,sys,struct,json,shutil
from pathlib import Path
from ida.model import Store,digest,public_url
root=Path(sys.executable if getattr(sys,"frozen",False) else __file__).resolve().parent
store=Store(root/"run.sqlite")
plan=json.loads((root/"plan.json").read_text())
expected=json.loads((root/"expected.json").read_text())
observed=None;results=[]
def send(obj):
    data=json.dumps(obj).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("=I",len(data))+data);sys.stdout.buffer.flush()
def receive():
    h=sys.stdin.buffer.read(4)
    if not h:return None
    if len(h)!=4:raise RuntimeError("Incomplete header")
    n=struct.unpack("=I",h)[0]
    if n>1024*1024:raise RuntimeError("Unexpected control message size")
    body=sys.stdin.buffer.read(n)
    if len(body)!=n:raise RuntimeError("Incomplete control message")
    return json.loads(body)
try:
    while True:
        msg=receive()
        if msg is None:break
        if msg["kind"]=="start":send(plan)
        elif msg["kind"]=="observed":observed=msg["data"]
        elif msg["kind"]=="download":
            result=msg["result"];r=store.by_id(result["id"]);result["promoted"]=False
            if r is None:raise RuntimeError("Unknown plan item")
            if result["state"]=="complete" and r.id in expected:
                src=Path(result["path"]).resolve()
                if not src.is_relative_to((root/"downloads").resolve()):raise RuntimeError("Unexpected completed fixture location")
                target=root/"output"/r.path
                target.parent.mkdir(parents=True,exist_ok=True)
                stage=target.with_name("."+target.name+"."+r.id+".part")
                shutil.copyfile(src,stage)
                if digest(stage)!=expected[r.id]:
                    stage.unlink();r.status="failed";r.message="Original digest differs"
                else:
                    r.digest=digest(stage);r.status="staged";store.put(r)
                    if os.name=="nt":os.rename(stage,target)
                    else:os.link(stage,target);stage.unlink()
                    r.status="complete";result["promoted"]=True;result["sha256"]=r.digest
            else:r.status="failed";r.message=result.get("error") or result["state"]
            result["output"]=r.path if result["promoted"] else None
            store.put(r);results.append(result)
        elif msg["kind"]=="finish":
            ok=(observed is not None and observed["heading"]=="Authorized lesson"
                and len(observed["media"])==2 and len(results)==len(plan["items"])
                and all(r["promoted"] and r["state"]=="complete" for r in results if r["id"] in expected)
                and all(not r["promoted"] and r["state"]!="complete" for r in results if r["id"] not in expected)
                and sum(r["promoted"] for r in results)==len(expected))
            report={"pass":bool(ok),"observed":observed,"results":results,
                "receipt":[{"source":public_url(r.url),"path":r.path,"status":r.status,"sha256":r.digest} for r in store.rows() if r.selected]}
            (root/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
            send({"kind":"result","pass":bool(ok)})
except Exception:
    import traceback
    (root/"host-error.txt").write_text(traceback.format_exc(),encoding="utf-8")
    raise
finally:store.close()

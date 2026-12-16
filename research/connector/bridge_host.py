"""Native Messaging relay: bounded control messages only, no credentials/file contents."""
import os,sys,json,struct,time,re,uuid
from pathlib import Path
here=Path(sys.executable if getattr(sys,"frozen",False) else __file__).resolve().parent
root=Path(json.loads((here/"bridge-location.json").read_text(encoding="utf-8"))["bridge"]).resolve();root.mkdir(parents=True,exist_ok=True)
def atomic(path,obj):
    temp=path.with_name(path.name+"."+uuid.uuid4().hex+".tmp");temp.write_text(json.dumps(obj,ensure_ascii=False),encoding="utf-8");os.replace(temp,path)
def send(obj):
    b=json.dumps(obj).encode("utf-8")
    if len(b)>1024*1024:raise ValueError("Control message exceeds native messaging bound")
    sys.stdout.buffer.write(struct.pack("=I",len(b))+b);sys.stdout.buffer.flush()
def receive():
    h=sys.stdin.buffer.read(4)
    if not h:return None
    if len(h)!=4:raise ValueError("Incomplete message")
    n=struct.unpack("=I",h)[0]
    if n>1024*1024:raise ValueError("Unexpected control message length")
    b=sys.stdin.buffer.read(n)
    if len(b)!=n:raise ValueError("Incomplete message")
    return json.loads(b)
active=None
try:
    while True:
        msg=receive()
        if msg is None:break
        (root/"online").touch();kind=msg.get("kind")
        if kind=="poll":
            command=None
            for req in sorted(root.glob("request-*.json")):
                try:data=json.loads(req.read_text(encoding="utf-8"));req.unlink()
                except FileNotFoundError:continue
                if not re.fullmatch("[0-9a-f]{32}",data.get("id","")):continue
                if data.get("expires",0)<time.time() or (root/("cancel-"+data["id"])).exists():continue
                command=data;active=data["id"];break
            send({"command":command})
        elif kind in ("result","progress"):
            token=msg.get("id","")
            if token!=active or not re.fullmatch("[0-9a-f]{32}",token):raise ValueError("Unknown command ID")
            cancelled=(root/("cancel-"+token)).exists()
            if kind=="result":
                if not cancelled:atomic(root/("response-"+token+".json"),msg["result"])
                (root/("cancel-"+token)).unlink(missing_ok=True);active=None;send({"ack":True})
            else:
                if not cancelled:atomic(root/("progress-"+token+".json"),{"bytes":int(msg.get("bytes",0)),"phase":str(msg.get("phase",""))[:100]})
                send({"cancel":cancelled})
        else:raise ValueError("Unknown control message")
finally:(root/"online").unlink(missing_ok=True)

"""Focused native messaging subprocess regression, no browser or account needed."""
import json,struct,subprocess,sys,time,uuid,shutil,tempfile
from pathlib import Path
HOST=Path(__file__).with_name("bridge_host.py")
def main():
    checks=[]
    def check(label,ok):
        checks.append({"check":label,"pass":bool(ok)})
        if not ok:raise AssertionError(label)
    with tempfile.TemporaryDirectory(prefix="ida-bridge-protocol-") as tmp:
        root=Path(tmp);host=root/"bridge_host.py";shutil.copyfile(HOST,host)
        bridge=root/"mailbox";bridge.mkdir()
        (root/"bridge-location.json").write_text(json.dumps({"bridge":str(bridge)}))
        def start():return subprocess.Popen([sys.executable,str(host)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        def rpc(p,value):
            b=json.dumps(value).encode()
            p.stdin.write(struct.pack("=I",len(b))+b);p.stdin.flush()
            h=p.stdout.read(4)
            if len(h)!=4:raise RuntimeError("Native host terminated")
            return json.loads(p.stdout.read(struct.unpack("=I",h)[0]))
        def request(expires=None):
            token=uuid.uuid4().hex
            data={"id":token,"op":"inspect","args":{},"expires":time.time()+30 if expires is None else expires}
            (bridge/("request-"+token+".json")).write_text(json.dumps(data))
            return token,data
        def close(p):
            p.stdin.close();p.wait(timeout=5)
        p=start();q=None
        try:
            check("Idle heartbeat",rpc(p,{"kind":"poll"})=={"command":None} and (bridge/"online").exists())
            t,d=request();check("Command dispatch",rpc(p,{"kind":"poll"})["command"]==d)
            check("Progress accepted",rpc(p,{"kind":"progress","id":t,"bytes":42})=={"cancel":False} and json.loads((bridge/("progress-"+t+".json")).read_text())["bytes"]==42)
            (bridge/("cancel-"+t)).touch()
            check("Cancellation delivered",rpc(p,{"kind":"progress","id":t,"bytes":43})["cancel"])
            check("Cancelled completion suppressed",rpc(p,{"kind":"result","id":t,"result":{"ok":True}})["ack"] and not (bridge/("response-"+t+".json")).exists())
            t,d=request();check("Next command after cancellation",rpc(p,{"kind":"poll"})["command"]==d)
            rpc(p,{"kind":"result","id":t,"result":{"ok":True,"value":7}})
            check("Next result delivered",json.loads((bridge/("response-"+t+".json")).read_text())["value"]==7)
            t,d=request(time.time()-1);check("Expired request skipped",rpc(p,{"kind":"poll"})["command"] is None)
            q=start();rpc(q,{"kind":"poll"});close(q);q=None
            # Observe rather than enshrine the known limitation in a passing assertion.
            concurrent_marker_removed=not (bridge/"online").exists() and p.poll() is None
            close(p);p=start()
            check("Normal reconnect restores heartbeat",rpc(p,{"kind":"poll"})["command"] is None and (bridge/"online").exists())
        finally:
            for proc in (p,q):
                if proc and proc.poll() is None:proc.terminate();proc.wait(timeout=5)
    print(json.dumps({"checks":checks,"known_limitation_reproduced":concurrent_marker_removed},indent=2))
if __name__=="__main__":main()

"""Verify the installed native Inno Setup application is byte-identical to build."""
from pathlib import Path
from hashlib import sha256
import json,subprocess,sys
target=Path(sys.argv[1])
manifest=json.loads((target/"BUILD-MANIFEST.json").read_text(encoding="utf8"))
files=manifest["files"]
assert len(files)>100,"Standalone package manifest unexpectedly incomplete"
for rel,digest in files.items():
    path=target.joinpath(*Path(rel).parts)
    assert path.is_file(),f"Missing installed file: {rel}"
    assert sha256(path.read_bytes()).hexdigest()==digest,f"Installed artifact digest changed: {rel}"
worker=target/"IDA-Worker.exe"
gui=target/"IDA.exe"
assert gui.is_file() and worker.is_file()
r=subprocess.run([str(worker),"--smoke"],capture_output=True,text=True,timeout=60)
assert r.returncode==0 and "IDA_STANDALONE_SMOKE_PASS" in r.stdout,(r.stdout,r.stderr)
r=subprocess.run([str(worker),"--scrapy-worker","--help"],capture_output=True,text=True,timeout=60)
assert r.returncode==0 and "max-depth" in r.stdout,(r.stdout,r.stderr)
r=subprocess.run([str(gui),"--smoke"],capture_output=True,text=True,timeout=60)
assert r.returncode==0,(r.stdout,r.stderr)
print("IDA_INSTALLER_PASS installed_bytes_sha256",len(files),
      "native_gui","native_worker","version",manifest["version"])

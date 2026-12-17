"""Package exact tested Phase 1 files after Windows integration succeeds."""
from pathlib import Path
import hashlib, json, os, subprocess, zipfile
from phase1 import __version__

def sha(data):
    return hashlib.sha256(data).hexdigest()

root=Path(os.environ["RUNNER_TEMP"])
evidence=root/"phase1-ui-evidence"
report=json.loads((evidence/"report.json").read_text(encoding="utf-8"))
assert report["result"].startswith("PASS")
assert len(report["offline"])==8 and report["restart_receipt"]["unchanged"] and report["repeatable_discovery"]["identical"] and report["native_retry_recovered"] and report["recovery_preserves_saved"] and report["targeted_discovery_recovery"]["count"]==9 and report["original_file"]["exact"] and report["public_website"]["verified"] and report["public_website"]["media"]==1 and report["public_website"]["extensionless_network_resource"] and report["public_website"]["streamed_large"] and report["public_website"]["attachment_headers"] and report["public_website"]["generic_breadcrumb_section"] and report["individual_images"]["saved"]==2 and report["public_website"]["caption"]
commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
paths=subprocess.check_output(["git","ls-files","Start IDA.cmd","phase1","ida_entry.py","ida.spec","research/phase1_desktop_integration.py","research/phase1_package.py","research/phase1_core_regression.py"],text=True).splitlines()
files={p:Path(p).read_bytes() for p in paths}
files["README.md"]=Path("phase1/README.md").read_bytes()
files["TEST-RESULTS.json"]=(evidence/"report.json").read_bytes()
files["MANIFEST.json"]=json.dumps({"version":__version__,"source_commit":commit,"windows_run":os.environ.get("GITHUB_RUN_ID"),"files":{p:sha(data) for p,data in files.items()}},indent=2).encode()
name=f"IDA-Phase1-{__version__}"
out=root/"phase1-package";out.mkdir(exist_ok=True)
package=out/(name+"-Windows.zip")
with zipfile.ZipFile(package,"w",zipfile.ZIP_DEFLATED) as z:
    for p,data in sorted(files.items()):z.writestr(f"{name}/{p}",data)
with zipfile.ZipFile(package) as z:
    assert z.testzip() is None
    for p,data in files.items():assert z.read(f"{name}/{p}")==data
digest=sha(package.read_bytes())
(out/"SHA256.txt").write_text(f"{digest}  {package.name}\n",encoding="ascii")
print("IDA_PACKAGE",package.name,commit,package.stat().st_size,digest,flush=True)

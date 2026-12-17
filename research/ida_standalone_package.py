"""Pack only an executable that passes native Windows frozen smoke checks."""
from pathlib import Path
from phase1 import __version__
import hashlib,json,os,shutil,subprocess,zipfile
root=Path("dist/IDA")
exe=root/"IDA.exe"
assert exe.is_file(),"No IDA Windows executable"
def run(*args):
    r=subprocess.run([str(exe),*args],capture_output=True,text=True,timeout=75)
    if r.returncode:raise RuntimeError((r.stdout+"\n"+r.stderr)[-2400:])
    return r.stdout
assert "IDA_STANDALONE_SMOKE_PASS" in run("--smoke")
report=Path(os.environ["RUNNER_TEMP"])/"phase1-ui-evidence"/"report.json"
assert report.exists() and "PASS" in json.loads(report.read_text(encoding="utf8"))["result"]
help_output=run("--scrapy-worker","--help")
assert "max-depth" in help_output and "scope" in help_output
shutil.copytree("phase1/bridge",root/"Chrome Connector")
(root/"README.txt").write_text(
    "IDA Windows native build (development candidate)\n"
    "Double-click IDA.exe; Python does not need to be installed.\n"
    "Use your normally installed Chrome, with user-controlled remote debugging enabled.\n"
    "For first installation, load unpacked Chrome Connector in chrome://extensions,\n"
    "and independently install the official SingleFile Chrome extension.\n"
    "The connector is user-installed; this package never bundles/replaces Chrome or SingleFile.\n"
    "Frozen startup/import/crawler-help passed; owner live acceptance remains required.\n",
    encoding="utf-8")
files=sorted(p for p in root.rglob("*") if p.is_file())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest={"version":__version__,"source_commit":subprocess.check_output(
    ["git","rev-parse","HEAD"],text=True).strip(),
    "build_run":os.getenv("GITHUB_RUN_ID"),
    "frozen_checks":["--smoke","--scrapy-worker --help"],
    "files":{str(p.relative_to(root)).replace("\\","/"):sha(p) for p in files}}
(root/"BUILD-MANIFEST.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
out=Path(os.environ.get("RUNNER_TEMP","."))/"ida-exe-artifact";out.mkdir(exist_ok=True)
name=f"IDA-{__version__}-Standalone-Windows"
archive=out/(name+".zip")
with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in root.rglob("*"):
        if p.is_file():z.write(p,str(Path(name)/p.relative_to(root)))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
(out/"SHA256.txt").write_text(f"{sha(archive)}  {archive.name}\n",encoding="ascii")
print("IDA_STANDALONE_PACKAGE_PASS",archive.name,archive.stat().st_size,sha(archive),flush=True)

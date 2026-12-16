"""Explicit per-user Chrome native messaging registration. No browser profile changes."""
import base64,hashlib,json,os,sys
from pathlib import Path
NAME="org.ida.connector_trial"
def register(root,remove=False):
    import winreg
    root=Path(root).resolve()
    host=root/"IDA-connector-trial-host.exe"
    manifest_path=root/"native-host.json"
    ext=json.loads((root/"extension"/"manifest.json").read_text(encoding="utf-8"))
    public=base64.b64decode(ext["key"],validate=True)
    extension_id="".join(chr(97+int(c,16)) for c in hashlib.sha256(public).hexdigest()[:32])
    keypath="Software\\Google\\Chrome\\NativeMessagingHosts\\"+NAME
    def existing():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,keypath) as k:return winreg.QueryValueEx(k,"")[0]
        except FileNotFoundError:return None
    old=existing()
    if remove:
        if old and Path(old).resolve()==manifest_path:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER,keypath)
            print("IDA native host registration removed. Remove the unpacked extension in Chrome if desired.")
        else:print("No registration for this package; nothing changed.")
        return
    if not host.is_file():raise FileNotFoundError("Native host executable is missing. Extract the entire package.")
    if old and Path(old).resolve()!=manifest_path:
        try:prior=json.loads(Path(old).read_text(encoding="utf-8"))
        except (OSError,ValueError):raise RuntimeError("A different connector registration already exists. Unregister its package first.")
        if prior.get("name")!=NAME or prior.get("allowed_origins")!=["chrome-extension://"+extension_id+"/"]:
            raise RuntimeError("A different connector registration exists; it was not replaced.")
    state=Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"IDA-connector-trial"
    bridge=state/"bridge";bridge.mkdir(parents=True,exist_ok=True)
    (root/"bridge-location.json").write_text(json.dumps({"bridge":str(bridge)},indent=2),encoding="utf-8")
    manifest={"name":NAME,"description":"IDA personal-use browser connector trial","path":str(host),"type":"stdio","allowed_origins":["chrome-extension://"+extension_id+"/"]}
    manifest_path.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,keypath) as k:winreg.SetValueEx(k,"",0,winreg.REG_SZ,str(manifest_path))
    if existing()!=str(manifest_path):raise RuntimeError("Native host registration readback failed")
    print("Registration verified for Chrome extension:",extension_id)
    print("Load the unpacked extension folder in chrome://extensions:",root/"extension")
def main():
    root=Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else Path.cwd()
    try:register(root,remove="--unregister" in sys.argv)
    except Exception as exc:
        print("Setup failed:",exc,file=sys.stderr);return 1
    return 0

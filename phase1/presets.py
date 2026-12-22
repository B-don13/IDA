"""Reusable user metadata and naming preferences; no session credentials."""
from pathlib import Path
import json,os,re,tempfile

SCHEMA=1
def default_path():
    return Path(os.environ.get("LOCALAPPDATA") or (Path.home()/".config"))/"IDA"/"presets.json"

def read_presets(path=None):
    path=Path(path or default_path())
    if not path.exists():return {}
    data=json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema")!=SCHEMA or not isinstance(data.get("presets"),dict):
        raise ValueError("Unsupported IDA presets file")
    return data["presets"]

def save_preset(name,settings,path=None):
    if not name or len(name)>80 or any(c in name for c in "\r\n\t/\\"):
        raise ValueError("Preset name must be 1-80 characters without slashes")
    path=Path(path or default_path())
    existing=read_presets(path)
    clean={key:settings[key] for key in ("name_mode","section_folders","file_template","folder_template","custom_selectors","type_templates","max_pages","max_depth","exclude_terms","include_images","prefer_one_video") if key in settings}
    existing[name]=clean
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".ida-presets-",suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            json.dump({"schema":SCHEMA,"presets":existing},stream,ensure_ascii=False,indent=2)
        os.replace(tmp,path)
    finally:Path(tmp).unlink(missing_ok=True)
    return path


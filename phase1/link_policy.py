"""General-purpose detection of resource links before browser navigation."""
import re
from pathlib import PurePosixPath
from urllib.parse import urlsplit

RESOURCE_EXTENSIONS=frozenset((
    ".pdf",".doc",".docx",".xls",".xlsx",".ppt",".pptx",".csv",
    ".txt",".epub",".zip",".rar",".7z",".tar",".gz",".png",
    ".jpg",".jpeg",".webp",".gif",".svg",".mp3",".m4a",".wav",
    ".ogg",".mp4",".webm",".vtt",".webvtt",".srt",".m3u8",".mpd",".bin"))
ACTION_ROUTES=re.compile(r"(?:^|/)(?:sign[_-]?out|log[_-]?out|delete[_-]?account)(?:/|$)",re.I)
DOWNLOAD_ROUTE=re.compile(r"(?:^|[/_-])(?:download|attachment|export)(?:$|[/_-])",re.I)
DOWNLOAD_ENDPOINT=re.compile(r"(?:video|audio|media|file|document|pdf)[_-]download(?:[_/-]|$)",re.I)
DOWNLOAD_LABEL=re.compile(r"\b(?:download|save|get)\b",re.I)
RESOURCE_LABEL=re.compile(r"\b(?:video|audio|pdf|file|attachment|document|slides|transcript|handout|worksheet|archive|source\s+code|mp4|mp3|zip)\b",re.I)

def excluded_action(url):
    """Do not automatically crawl sign-out or destructive account actions."""
    return bool(ACTION_ROUTES.search(urlsplit(url).path))

def resource_suffix(url):
    return PurePosixPath(urlsplit(url).path).suffix.lower()

def is_resource_link(url,text="",explicit_download=False):
    """Recognize link semantics without requesting or downloading its content."""
    if explicit_download or resource_suffix(url) in RESOURCE_EXTENSIONS:return True
    if DOWNLOAD_ENDPOINT.search(urlsplit(url).path):return True
    label=" ".join(str(text or "").split())
    path=urlsplit(url).path
    return bool(DOWNLOAD_ROUTE.search(path) and RESOURCE_LABEL.search(label)) or bool(DOWNLOAD_LABEL.search(label) and RESOURCE_LABEL.search(label))

def inferred_extension(text):
    """A preview hint, not proof of the server's Content-Type."""
    label=" ".join(str(text or "").lower().split())
    if re.search(r"\b(?:video|mp4)\b",label):return ".mp4"
    if re.search(r"\b(?:audio|mp3)\b",label):return ".mp3"
    if re.search(r"\bpdf\b",label):return ".pdf"
    if re.search(r"\bzip\b",label):return ".zip"
    return ""


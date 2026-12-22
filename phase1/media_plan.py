"""Conservative, reversible acquisition preferences; never erase inventory rows.

An observed player asset is not proof of byte or quality equivalence. The
optional policy acquires one selected video for a corroborated player instead
of every representation, preserving explicitly distinct rendition choices.
Unknown providers and ambiguous relationships stay independent.
"""
from collections import defaultdict
from urllib.parse import urlsplit, parse_qs
import re

# Observed Hotmart player contract, not a course-specific title or ID.
# Match the entire asset path, provider origin, generation and application.
_HOTMART = "vod-akm.play.hotmart.com"
_PLAYER = re.compile(r"/video/([A-Za-z0-9_-]+)/hls/([^/]+)\.m3u8", re.I)
_MASTER = re.compile(r"master-pkg-t-(\d+)", re.I)
_VARIANT = re.compile(r"([A-Za-z0-9_-]+)-(\d+)-audio(?:_([a-z]{2,8}))?=(\d+)-video(?:_([a-z]{2,8}))?=(\d+)", re.I)
_DOWNLOAD = re.compile(r"(.+/lectures/\d+)/hotmart_lecture_video_download_link/\d+/?")

def player_asset(p):
    """Return corroborated asset key and role, or None for unrecognized media."""
    if p.kind != "media" or not p.source_page or not p.parent_heading:
        return None
    u=urlsplit(p.url)
    if u.scheme!="https" or u.hostname!=_HOTMART or u.port is not None:
        return None
    m=_PLAYER.fullmatch(u.path)
    if not m:return None
    asset,name=m.groups()
    q=parse_qs(u.query)
    if len(q.get("app",[]))!=1 or not q["app"][0]:return None
    master=_MASTER.fullmatch(name)
    variant=_VARIANT.fullmatch(name)
    # Exact asset id repeated by rendition; the timestamp binds the generation.
    if master:return ((p.source_page,u.netloc,asset,master[1],q["app"][0]),"primary")
    if variant and variant[1]==asset and (variant[3] or "").lower()==(variant[5] or "").lower():
        return ((p.source_page,u.netloc,asset,variant[2],q["app"][0]),"rendition")
    return None

def direct_player_download(p):
    """An explicit provider-issued lesson video download, not just a nearby MP4."""
    if p.kind!="file" or not p.source_page or p.extension_hint.lower()!=".mp4":
        return False
    src=urlsplit(p.source_page);u=urlsplit(p.url);m=_DOWNLOAD.fullmatch(u.path)
    return bool(m and (u.scheme,u.netloc)==(src.scheme,src.netloc)
                and m[1].rstrip("/")==src.path.rstrip("/")
                and p.link_text.strip().casefold()=="download this video")

def preference_groups(pages):
    """Disjoint groups, preferred first. Ambiguous multi-player pages stay distinct.

    Different explicit audio/video language or bitrate selections are never
    collapsed into one when more than one rendition is observed. Direct link
    and master grouping requires one identified asset on the source lesson and
    exactly one explicit video download. Captions and other files are excluded.
    """
    assets=defaultdict(list);direct=defaultdict(list);unrecognized=defaultdict(int)
    for i,p in enumerate(pages):
        info=player_asset(p)
        if info:assets[info[0]].append((i,info[1]))
        elif direct_player_download(p):direct[p.source_page].append(i)
        elif p.kind=="media" and p.source_page:
            # Unrecognized media may be another player. Ignore known subtitle
            # playlists, but don't trust a single-master inference otherwise.
            from .media_kind import caption_playlist
            if not caption_playlist(p):unrecognized[p.source_page]+=1
    bysource=defaultdict(list)
    for key,rows in assets.items():bysource[key[0]].append((key,rows))
    groups=[]
    for source,items in bysource.items():
        for key,rows in items:
            masters=[i for i,r in rows if r=="primary"]
            variants=[i for i,r in rows if r=="rendition"]
            # A unique primary links a single rendition to the same player.
            # Multiple renditions may represent intentional quality choices.
            if len(masters)!=1:continue
            group=[]
            if len(items)==1 and not unrecognized[source] and len(direct[source])==1:
                group.extend(direct[source])
            group.extend(masters)
            if len(variants)==1:group.extend(variants)
            if len(group)>1:groups.append(tuple(group))
    return groups

def selected_plan(pages,selected,done=(),prefer=True):
    """Stable order plus alternative groups in original inventory indexes.

    Include a selected verified-success candidate in a group so the controller
    can revalidate its receipt before omitting alternatives. Never download an
    unselected row. If only one alternative is selected it is acquired normally.
    """
    selected=set(selected);done=set(done)
    groups=[tuple(i for i in g if i in selected) for g in preference_groups(pages)] if prefer else []
    groups=[g for g in groups if len(g)>1 and any(i not in done for i in g)]
    grouped={i:g for g in groups for i in g}
    ids=[];seen=set()
    for i in sorted(selected):
        g=grouped.get(i)
        if g:
            if g not in seen:
                # Existing selected and verified output takes precedence over
                # any new download, otherwise direct/primary/rendition order.
                ids.extend(sorted(g,key=lambda j:j not in done));seen.add(g)
        elif i not in done:ids.append(i)
    return ids,groups

class AlternativeRun:
    """Tracks actual preferred receipts, not presumed success.

    Indices refer to submitted rows. A successful entry is never fabricated
    for a skipped representation. Failed attempts remain in diagnostics.
    """
    def __init__(self,groups):
        self.group_for={i:tuple(g) for g in groups for i in g}
        self.winners={}
    def winner(self,i):
        return self.winners.get(self.group_for.get(i))
    def verified(self,i,path,results,progress,diagnostic,pages):
        group=self.group_for.get(i)
        if not group:return
        self.winners[group]=(i,path)
        for prior in group:
            if prior in results and results[prior][0] is False:
                results[prior]=(None,path)
                progress(prior,"Alternative failed; selected fallback saved")
                diagnostic({"event":"media_alternative_fallback_saved","url":pages[prior].url,"preferred_url":pages[i].url})
    def omit(self,i,results,progress,diagnostic,pages):
        match=self.winner(i)
        if not match:return False
        winner,path=match
        results[i]=(None,path)
        progress(i,"Alternative not acquired; preferred file saved")
        diagnostic({"event":"media_alternative_not_acquired","url":pages[i].url,"preferred_url":pages[winner].url})
        return True

def player_display_name(p):
    """Human name for recognized player manifests; raw heading stays available."""
    info=player_asset(p)
    if not info:return None
    if info[1]=="primary":return f"{p.parent_heading} - Video (primary stream)"
    name=urlsplit(p.url).path.rsplit("/",1)[-1][:-5]
    m=_VARIANT.fullmatch(name)
    audio=f"{m[3]} " if m[3] else ""
    return f"{p.parent_heading} - Video (alternate {audio}{int(m[6])//1000} kbps)"

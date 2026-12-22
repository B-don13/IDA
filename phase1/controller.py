"""Thin orchestration: existing Scrapy, Chrome CDP and SingleFile extension."""
import asyncio
from dataclasses import asdict, replace
from pathlib import Path,PurePosixPath
import os, re, time, tempfile, uuid, subprocess, sys, json, queue, threading
from urllib.parse import urlsplit
from lxml import html
from .metadata import extract, plan_paths, normalize_space
from .associations import associate_courses
from .readiness import wait_sync, lesson_route, textbook_route
from .identity import logical_url, hash_route
from .dynamic_navigation import replay_sync
from .receipt import Receipt
from .media_plan import AlternativeRun
from .reporting import redact
from .resources import extract_candidates
from .observed import candidate as observed_candidate, MIME_SUFFIX
from .media import acquire_stream,validate_video
from .media_kind import caption_playlist
from .captions import acquire_captions
from .locator_refresh import authorization_failure,authorization_status,refresh_from_browser,locator_expired,stable_locator
from .inventory_view import natural_key
from .streaming import stream_original
from .file_output import reconcile_original_target,provisional_file_type
import requests
BRIDGE_ID="glicpbcdbgkdakcpgbakddnhojlhbjen"
SINGLEFILE_ID="mpiodijhokgodhhofbcjdecpffjipkle"

def browser_endpoint():
    # Chrome's user-enabled DevTools connection. No profile copying or browser launch.
    root=Path(os.environ.get("LOCALAPPDATA",""))/"Google/Chrome/User Data"
    try:
        port,path=(root/"DevToolsActivePort").read_text().splitlines()[:2]
        if not (0<int(port)<65536 and path.startswith("/devtools/browser/")):raise ValueError("invalid endpoint")
    except (OSError,ValueError) as e:
        raise RuntimeError("In your running Chrome, open chrome://inspect/#remote-debugging and enable remote debugging. Confirm the connection in Chrome when requested.") from e
    return f"ws://127.0.0.1:{port}{path}"

from .scope import default_scope, inside

def discover(start,scope,endpoint,progress=lambda s:None,stopped=lambda:False,max_pages=1000,max_depth=50,diagnostic=lambda d:None,seeds=None,known=None,selectors=None,exclude_terms=None,include_images=False,lecture_aliases=None,seed_depths=None):
    lecture_aliases=set(lecture_aliases or ())
    if not inside(start,scope,lecture_aliases):raise ValueError("Starting page must be within scope")
    if not (1 <= int(max_pages) <= 100000):raise ValueError("Maximum pages must be between 1 and 100,000")
    if not (0 <= int(max_depth) <= 500):raise ValueError("Depth must be between 0 and 500 (0 = unlimited)")
    exclude_terms=[str(s).strip() for s in (exclude_terms or []) if str(s).strip()]
    if seeds is not None:
        if not seeds or any(not inside(url,scope,lecture_aliases) for url in seeds):raise ValueError("Retry addresses must be nonempty and inside the current scope")
    if getattr(sys,"frozen",False):
        native_worker=Path(sys.executable).with_name("IDA-Worker.exe")
        if not native_worker.is_file():raise RuntimeError("Bundled IDA-Worker.exe not found beside IDA.exe.")
        worker=[str(native_worker),"--scrapy-worker"]
    elif os.environ.get("IDA_TEST_FROZEN_WORKER"):worker=[os.environ["IDA_TEST_FROZEN_WORKER"],"--scrapy-worker"]
    else:worker=[sys.executable,"-m","phase1.scrapy_discovery"]
    args=[*worker,start,scope,endpoint,"--max-pages",str(max_pages),"--max-depth",str(max_depth)]
    if include_images:args.append("--include-images")
    pages={};issues=[];done=False;diagnostics=[];pending=[];resolved=set();started=time.monotonic()
    observed=[];sources={}
    with tempfile.TemporaryDirectory(prefix="ida-discovery-") as workdir:
        if lecture_aliases:
            alias_file=Path(workdir)/"authorized-curriculum-aliases.json"
            alias_file.write_text(json.dumps(sorted(lecture_aliases)),encoding="utf-8")
            args.extend(["--lecture-aliases",str(alias_file)])
        if seeds is not None:
            seed_file=Path(workdir)/"retry-seeds.json";seed_file.write_text(json.dumps(seeds),encoding="utf-8")
            args.extend(["--seed-file",str(seed_file)])
            depth_file=Path(workdir)/"seed-depths.json"
            depth_file.write_text(json.dumps({logical_url(u):int(d) for u,d in (seed_depths or {}).items()}),encoding="utf-8")
            args.extend(["--seed-depths",str(depth_file)])
        if known is not None:
            known_file=Path(workdir)/"already-discovered.json";known_file.write_text(json.dumps(known),encoding="utf-8")
            args.extend(["--known-file",str(known_file)])
        if exclude_terms:
            excluded_file=Path(workdir)/"excluded-url-terms.json";excluded_file.write_text(json.dumps(exclude_terms),encoding="utf-8")
            args.extend(["--exclude-file",str(excluded_file)])
        with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as proc:
            incoming=queue.Queue()
            def drain():
                try:
                    for line in proc.stdout:incoming.put(line)
                finally:incoming.put(None)
            reader=threading.Thread(target=drain,daemon=True);reader.start()
            stop_sent=None
            while True:
                if stopped() and stop_sent is None:
                    stop_sent=time.monotonic()
                    progress("Stopping discovery after the current browser request…")
                    try:
                        proc.stdin.write("STOP\n");proc.stdin.flush()
                    except (OSError,ValueError):pass
                if stop_sent is not None and time.monotonic()-stop_sent>100:
                    issues.append("Discovery worker did not stop cooperatively; terminated. Check for an unfinished IDA tab.")
                    proc.terminate();break
                try:line=incoming.get(timeout=.2)
                except queue.Empty:continue
                if line is None:break
                prefix,_,data=line.partition(" ")
                if not prefix.startswith("IDA_"):diagnostics.append(line.rstrip());diagnostics=diagnostics[-30:]
                try:
                    if prefix=="IDA_PAGE":
                        r=json.loads(data)
                        p=replace(extract(r["html"],r["url"],selectors),navigation_actions=r.get("navigation_actions",[]))
                        d=html.fromstring(r["html"])
                        if not inside(p.url,scope,lecture_aliases) or d.xpath('//input[@type="password"]') or not (p.title or p.heading):
                            raise ValueError("Unavailable or unsuitable rendered page")
                        if lesson_route(r["url"]) and not p.wgu:
                            pending.append({"url":r["url"],"error":"Textbook lesson metadata incomplete; title="+p.title,"depth":r.get("depth",0)});continue
                        if textbook_route(r["url"]) and not p.wgu:
                            diagnostic({"event":"navigation_only","url":r["url"]})
                            resolved.update((logical_url(r["url"]),logical_url(r.get("requested_url",r["url"]))))
                            diagnostic({"event":"accepted_request","requested_url":r.get("requested_url",r["url"]),"identity":p.url})
                            continue
                        for alias in (logical_url(r["url"]),logical_url(r.get("requested_url",r["url"])),p.url):
                            sources[alias]=p
                        resolved.update([logical_url(r["url"]),logical_url(r.get("requested_url",r["url"])),p.url])
                        diagnostic({"event":"accepted_request","requested_url":r.get("requested_url",r["url"]),"identity":p.url})
                        if p.url in pages:
                            if pages[p.url]!=p:issues.append("Conflicting metadata for "+p.url)
                            diagnostic({"event":"duplicate_alias","url":r.get("requested_url",r["url"]),"identity":p.url})
                        else:
                            pages[p.url]=p
                            diagnostic({"event":"discovered","url":p.url,"heading":p.heading,"section":p.section})
                        for resource in extract_candidates(r["html"],p,include_images=include_images):
                            if any(s.casefold() in resource.url.casefold() for s in exclude_terms):continue
                            if resource.url not in pages:
                                pages[resource.url]=resource
                                diagnostic({"event":"resource_candidate","url":resource.url,"source":p.url,"kind":resource.kind})
                        progress(f"Discovered {len(pages)} unique resources/pages")
                    elif prefix=="IDA_CURRICULUM":
                        curriculum=json.loads(data)
                        lecture_aliases.update(curriculum.get("aliases",[]))
                        diagnostic({"event":"curriculum_scope",**curriculum})
                    elif prefix=="IDA_RESOURCE":observed.append(json.loads(data))
                    elif prefix=="IDA_DYNAMIC":
                        event=json.loads(data);diagnostic({"event":"dynamic_navigation",**event})
                        if event.get("status") not in ("expanded","unaddressed_tabs"):
                            issues.append(json.dumps({"status":"deferred","url":event.get("url"),"reason":"Dynamic discovery: "+event["status"],"label":event.get("label","")}))
                    elif prefix=="IDA_ISSUE":pending.append(json.loads(data))
                    elif prefix in ("IDA_ATTEMPT","IDA_RETRY"):
                        event=json.loads(data)
                        diagnostic({"event":"render_attempt" if prefix=="IDA_ATTEMPT" else "native_retry",**event})
                        if prefix=="IDA_ATTEMPT":pending.append(event)
                    elif prefix=="IDA_STOP":diagnostic({"event":"worker_stop_received",**json.loads(data)})
                    elif prefix=="IDA_TIMING":diagnostic(json.loads(data))
                    elif prefix=="IDA_DONE":
                        done=True
                        summary=json.loads(data)
                        diagnostic({"event":"crawler_summary",**summary})
                        reason=summary.get("reason")
                        if reason=="closespider_pagecount" or stopped() or reason=="ida_stopped":
                            # Limits and user interruption are incomplete coverage, not failed resources.
                            issues.append(json.dumps({"status":"deferred","reason":
                                "Configured page limit reached" if reason=="closespider_pagecount" else "Discovery stopped by user"}))
                        elif reason!="finished":
                            issues.append("Crawler stopped: "+str(reason))
                        pending.extend(summary.get("frontier",[]))
                        if reason=="finished" and not pages and not pending and not seeds:
                            issues.append("No usable resources were discovered.")
                except Exception as exc:issues.append(str(exc))
            code=proc.wait()
    if not stopped() and (code or not done):raise RuntimeError(f"Scrapy did not finish normally (exit {code}).")
    unresolved={}
    for issue in pending:
        key=logical_url(issue['url'])
        if key in resolved:diagnostic({"event":"recovered_issue",**issue})
        elif key not in unresolved or issue.get("status")!="deferred":unresolved[key]=issue
    depth_unresolved=sum(issue.get("reason")=="Depth limit reached" for issue in unresolved.values())
    if depth_unresolved:
        issues.append(json.dumps({"status":"deferred","reason":"Configured depth limit reached","count":depth_unresolved}))
    for issue in unresolved.values():
        if "Discovery stopped by user" in issue.get("error","") or issue.get("status")=="deferred":
            issue={**issue,"status":"deferred",
                   "reason":issue.get("reason","Not visited because discovery was stopped")}
        issues.append(json.dumps(issue,ensure_ascii=False))
    if stopped():
        diagnostic({"event":"discovery_interrupted","deferred":sum(
            '"status": "deferred"' in issue for issue in issues)})
    for item in observed:
        parent=sources.get(logical_url(item["page_url"]))
        if parent is None:continue
        resource=observed_candidate(item,parent)
        if resource is None or (resource.mime_type.startswith("image/") and not include_images) or any(s.casefold() in resource.url.casefold() for s in exclude_terms):continue
        current=pages.get(resource.url)
        if current is None:
            pages[resource.url]=resource
            diagnostic({"event":"network_resource_candidate","url":resource.url,"source":parent.url,"mime":resource.mime_type})
        elif current.kind in ("file","media") and not current.mime_type:
            # An actual HLS/DASH response is stronger evidence than a
            # provisional original-file DOM hint; keep explicit text-track
            # metadata while allowing the native adapter to assemble it.
            pages[resource.url]=replace(current,kind="media" if resource.kind=="media" else current.kind,mime_type=resource.mime_type,
                                             download_name=resource.download_name,observed_method="dom_and_response")
    signed_rows={}
    for url,p in list(pages.items()):
        key=stable_locator(url) if p.kind in ("file","media") and p.source_page else None
        if key is None:continue
        identity=(p.kind,p.source_page,key)
        prior=signed_rows.get(identity)
        if prior is not None:
            if locator_expired(prior) and not locator_expired(url):
                pages.pop(prior);signed_rows[identity]=url
            else:pages.pop(url)
            diagnostic({"event":"duplicate_signed_locator","source":p.source_page,"kind":p.kind})
        else:signed_rows[identity]=url
    if not pages:diagnostic({"event":"worker_log","lines":diagnostics})
    diagnostic({"event":"discovery_finished","pages":len(pages),"issues":len(issues),"exit_code":code,"duration_ms":round((time.monotonic()-started)*1000),"mode":"retry" if seeds else "full"})
    return sort_pages(associate_courses(pages.values())),issues

def sort_pages(pages):
    return sorted(pages,key=lambda p:(natural_key(p.course),int(m[1]) if (m:=re.match(r"Section\s+(\d+)",p.section,re.I)) else 100000,natural_key(p.section),natural_key(p.heading),p.url))

def verify(content,p):
    d=html.fromstring(content)
    captured=extract(content,p.url)
    if d.xpath('//input[@type="password"]'):raise ValueError("Capture appears to be a login page")
    if p.wgu and not captured.wgu:raise ValueError("Captured textbook metadata incomplete")
    if captured.url!=p.url:raise ValueError("Captured canonical address differs from discovery")
    if p.heading and normalize_space(captured.heading)!=normalize_space(p.heading):raise ValueError(f"Captured heading differs from discovery: expected {p.heading!r}, captured {captured.heading!r}")
    if p.title and normalize_space(captured.title)!=normalize_space(p.title):raise ValueError("Captured title differs from discovery")
    if p.wgu:
        frame=d.xpath('string(//iframe[@id="unit-iframe"]/@srcdoc)')
        if not frame.strip():raise ValueError("Embedded lesson was not saved")
        inner=html.fromstring(frame)
        if len(inner.text_content().strip())<20 or inner.xpath('//input[@type="password"]'):
            raise ValueError("Embedded lesson is empty or a login form")
    return True

def capture(pages,paths,folder,endpoint,progress=lambda i,status:None,stopped=lambda:False,sf_id=SINGLEFILE_ID,timeout=240,diagnostic=lambda d:None,alternative_groups=()):
    from playwright.sync_api import sync_playwright
    results={}
    alternatives=AlternativeRun(alternative_groups)
    folder=Path(folder)
    output_receipt=Receipt(folder)
    reserved={str(folder.joinpath(*rel.parts)).casefold() for rel in paths}
    if output_receipt.error:raise ValueError(output_receipt.error+"; choose another output folder.")
    with sync_playwright() as pw:
        browser=pw.chromium.connect_over_cdp(endpoint,timeout=30000)
        context=browser.contexts[0]
        bridge=None
        page=None
        def ensure_bridge():
            nonlocal bridge
            if bridge is None:
                bridge=context.new_page(background=True)
                try:
                    bridge.goto(f"chrome-extension://{BRIDGE_ID}/bridge.html",wait_until="domcontentloaded",timeout=30000)
                    if not bridge.evaluate("typeof window.idaCapture === 'function'"):
                        raise RuntimeError("IDA SingleFile Connector is not installed in this Chrome profile")
                except Exception:
                    bridge.close();bridge=None
                    raise
            return bridge
        try:
            for i,(p,rel) in enumerate(zip(pages,paths)):
                if stopped():break
                dest=folder.joinpath(*rel.parts)
                capture_started=time.monotonic()
                if not dest.exists() and alternatives.omit(i,results,progress,diagnostic,pages):continue
                grouped=i in alternatives.group_for
                validated_video=False
                def verify_preferred(path):
                    nonlocal validated_video
                    progress(i,"Verifying playable preferred video")
                    validate_video(path,stopped)
                    validated_video=True
                def media_progress(msg):
                    progress(i,msg)
                    if msg.startswith("Temporary media cleanup deferred"):
                        diagnostic({"event":"media_cleanup_deferred","url":p.url,"detail":msg})
                try:
                    promoted=output_receipt.promoted_path(rel,p) if provisional_file_type(p,dest) else None
                    if promoted is not None:
                        actual=folder.joinpath(*promoted.parts)
                        results[i]=(True,str(actual));progress(i,"Already saved (verified file type and receipt)")
                        diagnostic({"event":"existing_file_verified","url":p.url,"path":str(promoted)})
                        continue
                    if dest.exists():
                        if output_receipt.matches(rel,p):
                            results[i]=(True,str(dest));progress(i,"Already saved (verified receipt)")
                            diagnostic({"event":"existing_file_verified","url":p.url,"path":str(rel)})
                            continue
                        raise FileExistsError("Destination exists but does not match a verified receipt; choose another folder or filename")
                    renewed=False
                    renewal_evidence=None
                    def refresh_locator(err=None):
                        nonlocal renewed,renewal_evidence
                        if renewed or stopped() or (err is not None and not authorization_failure(err)):return None
                        renewed=True
                        if not stable_locator(p.url):
                            diagnostic({"event":"resource_locator_refresh_unavailable","source":p.source_page,"reason":"Unrecognized signed locator"})
                            return None
                        progress(i,"Checking the original page for a current resource address")
                        try:fresh=refresh_from_browser(context,p,stopped=stopped,details=True)
                        except Exception as exc:
                            diagnostic({"event":"resource_locator_refresh_failed","source":p.source_page,"reason":type(exc).__name__})
                            return None
                        if fresh and fresh.evidence=="browser_denied":
                            diagnostic({"event":"resource_locator_refresh_browser_denied","url":p.url,
                                        "source":p.source_page,"http_status":fresh.response_status})
                            raise RuntimeError(f"HTTP {fresh.response_status}: Browser itself was denied the replacement resource. No further automatic attempts.")
                        if fresh:
                            renewal_evidence=fresh
                            diagnostic({"event":"resource_locator_refreshed","url":p.url,
                                        "source":p.source_page,"method":"verified_source_page",
                                        "evidence":fresh.evidence,"browser_response_status":fresh.response_status,
                                        "observed_referer_available":bool(fresh.referer)})
                        else:
                            diagnostic({"event":"resource_locator_refresh_unavailable","source":p.source_page,"reason":"No unique current equivalent observed on the verified source page"})
                        return fresh.url if fresh else None
                    address=p.url
                    if p.kind in ("file","media") and locator_expired(address):
                        diagnostic({"event":"resource_locator_expired","source":p.source_page})
                        address=refresh_locator() or address
                        if locator_expired(address):
                            raise ValueError("Signed address expired and no unique current equivalent was observed. Retry with the original page accessible in Chrome.")
                    if p.kind=="media":
                        caption=caption_playlist(p)
                        progress(i,"Assembling subtitle playlist using yt-dlp" if caption else "Acquiring supported non-DRM media using yt-dlp")
                        # Native cookie scoping; one retry using a freshly observed
                        # equivalent signed URL, while retaining original receipt identity.
                        def download_media(address):
                            adapter=acquire_captions if caption else acquire_stream
                            # The top-level lesson and embedded player's ordinary
                            # request can have different referrers. Reuse only a
                            # successful observed referrer for this exact new URL,
                            # with normal browser-scoped cookies. Never invent a
                            # signature or retry access denial indefinitely.
                            evidence=renewal_evidence if renewal_evidence and renewal_evidence.url==address else None
                            referer=(evidence.referer if evidence else None) or p.source_page
                            try:
                                return adapter(address,dest,progress=media_progress,stopped=stopped,
                                    browser_cookies=context.cookies([address]),
                                    http_headers={"Referer":referer} if referer else None,
                                    **({"require_video":grouped} if not caption else {}))
                            except Exception as err:
                                status=authorization_status(err)
                                if evidence and status:
                                    diagnostic({"event":"resource_locator_denied_after_refresh","url":p.url,
                                        "source":p.source_page,"http_status":status,"evidence":evidence.evidence,
                                        "browser_response_status":evidence.response_status,
                                        "observed_referer_used":bool(evidence.referer)})
                                    raise RuntimeError(f"HTTP {status}: Host denied the refreshed stream address. No further automatic attempts; use an authorized available direct or primary alternative.") from err
                                raise
                        try:result=download_media(address)
                        except Exception as err:
                            fresh=refresh_locator(err)
                            if not fresh:raise
                            result=download_media(fresh)
                        validated_video=grouped and bool(result.get("video"))
                        diagnostic({"event":"caption_playlist_acquired" if caption else "media_acquired","url":p.url,**result,"source":p.source_page,
                                    "duration_ms":round((time.monotonic()-capture_started)*1000)})
                        try:output_receipt.record(rel,p)
                        except (OSError,ValueError) as exc:
                            diagnostic({"event":"receipt_error","url":p.url,"error":str(exc)})
                        results[i]=(True,str(dest));progress(i,"Saved assembled captions" if caption else "Saved assembled media")
                        continue
                    if p.kind=="file":
                        progress(i,"Streaming original file using Requests")
                        provisional=rel
                        def resolve_file(path,mime,disposition):
                            return reconcile_original_target(p,path,mime,disposition,reserved)
                        def download_original(address):
                            return stream_original(address,dest,context.cookies([address]),source_page=p.source_page,
                                                   stopped=stopped,progress=lambda msg:progress(i,msg),
                                                   expected_suffix=p.extension_hint,resolve_target=resolve_file,validate_target=verify_preferred if grouped else None)
                        try:
                            try:record=download_original(address)
                            except requests.HTTPError as err:
                                fresh=refresh_locator(err)
                                if not fresh:raise
                                address=fresh
                                record=download_original(address)
                            dest=Path(record.pop("output_path"))
                        except requests.HTTPError as err:
                            # The official native browser request is a bounded
                            # fallback for providers needing browser-only auth.
                            if err.response is None or err.response.status_code not in (401,403):raise
                            diagnostic({"event":"native_browser_request_fallback","url":p.url,"reason":"Cookie-auth HTTP access denied"})
                            response=context.request.get(address,timeout=60000)
                            if not response.ok:raise RuntimeError(f"Native file request returned HTTP {response.status}")
                            media=response.headers.get("content-type","").lower().split(";",1)[0]
                            if media in ("text/html","application/xhtml+xml"):
                                raise ValueError("Native request returned HTML instead of original file")
                            suffix=MIME_SUFFIX.get(media)
                            if p.extension_hint and suffix and p.extension_hint!=suffix:
                                raise ValueError("Resource format conflicts with preview: "+media)
                            dest=resolve_file(dest,media,response.headers.get("content-disposition",""))
                            size=response.headers.get("content-length")
                            if not size or int(size)>64000000:raise ValueError("Browser-only response too large or unknown size to buffer")
                            content=response.body()
                            if not content or len(content)>64000000:raise ValueError("Invalid native file response")
                            dest.parent.mkdir(parents=True,exist_ok=True)
                            fd,tmp=tempfile.mkstemp(prefix=".ida-",suffix=".tmp",dir=dest.parent)
                            try:
                                with os.fdopen(fd,"wb") as stream:stream.write(content)
                                if grouped:verify_preferred(Path(tmp))
                                if stopped():raise RuntimeError("File transfer stopped by user")
                                if os.name=="nt":os.rename(tmp,dest)
                                else:os.link(tmp,dest)
                            finally:Path(tmp).unlink(missing_ok=True)
                            record={"engine":"playwright_native_fallback","bytes":len(content),
                                    "content_type":media,"streamed":False}
                        rel=PurePosixPath(dest.relative_to(folder).as_posix())
                        reserved.add(str(dest).casefold())
                        if rel!=provisional:
                            diagnostic({"event":"file_type_resolved","url":p.url,"planned_path":str(provisional),"saved_path":str(rel)})
                        diagnostic({"event":"original_file_acquired","url":p.url,**record,
                                    "source":p.source_page,
                                    "duration_ms":round((time.monotonic()-capture_started)*1000)})
                        try:output_receipt.record(rel,p,provisional_path=provisional)
                        except (OSError,ValueError) as exc:
                            diagnostic({"event":"receipt_error","url":p.url,"error":str(exc)})
                        results[i]=(True,str(dest));progress(i,"Saved original file")
                        continue
                    ensure_bridge()  # The SingleFile extension is needed only for HTML.
                    progress(i,"Opening page")
                    # Playwright opens the already discovered address in the authenticated browser.
                    if page is None or page.is_closed():
                        page=context.new_page(background=True)
                        marker="about:blank#ida-"+uuid.uuid4().hex
                        page.goto(marker)
                        tab_id=bridge.evaluate("url=>window.idaTabId(url)",marker)
                    if hash_route(p.url):page.goto("about:blank")
                    response=page.goto(p.url,wait_until="domcontentloaded",timeout=45000)
                    snapshot=wait_sync(page,p.url)
                    if p.navigation_actions:
                        snapshot=replay_sync(page,p.navigation_actions,stopped=stopped)
                        diagnostic({"event":"dynamic_navigation_replayed","url":p.url,"actions":p.navigation_actions})
                    if stopped():raise RuntimeError("Stopped before capture")
                    if not inside(page.url,default_scope(p.url)):raise RuntimeError("Redirected outside course/site")
                    current=extract(snapshot,page.url)
                    if p.wgu and not current.wgu:raise ValueError("Rendered textbook metadata incomplete before capture")
                    verification_page=p
                    if p.observed_method=="textbook_link":
                        # A local HTML anchor supplies a description, not verified
                        # remote title metadata. Validate the ordinary rendered
                        # response against its actual identity at acquisition time.
                        from .scope import access_problem
                        problem=access_problem(p.url,page.url,response.status if response else None,
                            bool(page.locator("input[type=password]").count()))
                        if problem:raise ValueError(problem)
                        if response is None or not response.ok:
                            raise ValueError("Linked page did not return a successful browser response.")
                        if not inside(current.url,default_scope(p.url)) or not current.heading:
                            raise ValueError("Linked page identity or rendered content could not be verified.")
                        verification_page=current
                        diagnostic({"event":"textbook_link_rendered","requested_url":p.url,"observed_url":current.url})
                    elif current.url!=p.url or current.heading!=p.heading or current.title!=p.title:
                        raise ValueError(f"Rendered page changed since discovery: expected {p.heading!r}, observed {current.heading!r}; rediscover if the change persists")
                    progress(i,"SingleFile capturing (approve permission in Chrome if prompted)")
                    bridge.evaluate("([tabId,id])=>{window.idaCapture(tabId,id);}",[tab_id,sf_id])
                    deadline=time.monotonic()+timeout
                    while time.monotonic()<deadline:
                        if bridge.evaluate("window.idaReceipt!==null"):break
                        if stopped():raise RuntimeError("Stopped")
                        bridge.wait_for_timeout(200)
                    else:raise TimeoutError("SingleFile response timed out")
                    receipt=bridge.evaluate("window.idaReceipt")
                    if not receipt["ok"]:raise RuntimeError(receipt["error"])
                    content=receipt["value"]["content"]
                    diagnostic({"event":"singlefile_returned","url":p.url,"bytes":len(content.encode("utf-8")),"heading":extract(content,p.url).heading})
                    verify(content,verification_page)
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    # Stage verified bytes, then move without overwriting any existing file.
                    fd,tmp=tempfile.mkstemp(prefix=".ida-",suffix=".tmp",dir=dest.parent)
                    try:
                        with os.fdopen(fd,"wb") as stream:stream.write(content.encode("utf-8"))
                        if os.name=="nt":os.rename(tmp,dest)
                        else:os.link(tmp,dest)
                    finally:
                        Path(tmp).unlink(missing_ok=True)
                    diagnostic({"event":"capture_timing","url":p.url,"duration_ms":round((time.monotonic()-capture_started)*1000)})
                    try:output_receipt.record(rel,p)
                    except (OSError,ValueError) as exc:
                        diagnostic({"event":"receipt_error","url":p.url,"error":str(exc)})
                        results[i]=(True,str(dest));progress(i,"Saved; receipt write failed (file retained)")
                    else:results[i]=(True,str(dest));progress(i,"Saved")
                except Exception as exc:
                    message=redact(str(exc))
                    if stopped():
                        diagnostic({"event":"capture_stopped","url":p.url,"error":message})
                        progress(i,"Ready (stopped before completion)")
                    else:
                        diagnostic({"event":"capture_failed","url":p.url,"error":message})
                        results[i]=(False,message);progress(i,f"Failed: {message}")
                finally:
                    # A relationship is not a receipt. Suppress alternatives
                    # only after the preferred selected output is verified.
                    if grouped and results.get(i,(False,))[0] is True:
                        actual=Path(results[i][1])
                        saved_rel=PurePosixPath(actual.relative_to(folder).as_posix())
                        if output_receipt.matches(saved_rel,p):
                            try:
                                # Prior receipt verifies bytes, not content.
                                # Check legacy media before skipping selected alternatives.
                                if not validated_video:verify_preferred(actual)
                            except Exception as exc:
                                diagnostic({"event":"existing_preferred_video_unvalidated","url":p.url,"reason":redact(str(exc))})
                                progress(i,"Existing file retained; trying selected video alternatives")
                            else:
                                alternatives.verified(i,str(actual),results,progress,diagnostic,pages)
                                progress(i,"Saved (verified preferred video)")
                    # Keep one temporary capture tab; do not repeatedly focus Chrome.
                    # Do not move to a new capture after timeout/cancel if the prior native capture may be running.
                    if stopped() or (i in results and "timed out" in results[i][1]):break
        finally:
            if page:
                try:page.close()
                except Exception:pass
            if bridge is not None:bridge.close()
        # Disconnect the Playwright client. Never shut down the owner's browser.
    return results


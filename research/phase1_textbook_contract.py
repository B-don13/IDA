"""Deterministic local HTML discovery/export contracts (not provider acceptance)."""
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from collections import Counter
import json, os, shutil
from lxml import html
from phase1.textbook import inspect_book, export_book, preview
from phase1.metadata import plan_paths
from phase1.receipt import Receipt, digest
from phase1.session import store, restore
from dataclasses import asdict

def check():
    with TemporaryDirectory() as temp:
        root=Path(temp); book=root/"source"; book.mkdir(); (book/"chapters").mkdir(); (book/"assets").mkdir()
        (book/"assets"/"style.css").write_bytes(b"body{background:url(icon.png)}")
        (book/"assets"/"icon.png").write_bytes(b"test local asset")
        js='<script>function reveal(){document.getElementById("answer").hidden=false;}\nconst html = "<a href=foo>";</script>'
        source='<!doctype html>\r\n<title>Book</title><link rel="stylesheet" href="assets/style.css"><h1>Chapter 1</h1><a href="#answer">Jump</a><a href="https://example.test/ref.pdf?mode=a&amp;v=1">Reference</a><img srcset="https://example.test/image.png 1x, https://example.test/image2.png 2x"><a href="https://example.test/article#section">Article</a><a href="https://example.test/forbidden.pdf">Unavailable</a><a href="chapters/second.html">Chapter</a><a href="mailto:test@example.test">Email</a><a href="https://example.test/logout">Logout</a><div id="answer" hidden>Answer</div><button onclick="reveal()">Reveal</button>'+js
        start=book/"index.html";start.write_bytes(source.encode())
        (book/"chapters"/"second.html").write_text('<title>Book</title><h1>Chapter 2</h1><a href="https://example.test/ref.pdf?mode=a&amp;v=1">Repeated reference</a><a href="../index.html">Back</a>',encoding="utf-8")
        model,pages=inspect_book(start)
        assert len(model["documents"])==2
        assert set(model["local_files"])=={"index.html","chapters/second.html","assets/style.css","assets/icon.png"}
        assert len(pages)==5,[(p.url,p.kind) for p in pages]
        assert sum(v["target"].endswith("mode=a&v=1") for v in model["references"])==2
        assert {r["chapter"] for r in model["references"] if r["target"].endswith("mode=a&v=1")}=={"Chapter 1","Chapter 2"}
        assert Counter(r["status"] for r in model["references"])["excluded action"]==1
        limited, limited_pages=inspect_book(book,"https://example.test/ref.pdf")
        assert len(limited_pages)==1 and len(limited["documents"])==2
        out=root/"acquired";out.mkdir();paths=plan_paths(pages)
        receipt=Receipt(out)
        for p,rel in zip(pages,paths):
            if p.url.endswith("forbidden.pdf") or p.url.endswith("image2.png"):continue
            target=out/rel;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(b"<html><h1>Article</h1><div id='section'>Reference</div></html>" if p.kind=="html" else b"fixture resource")
            receipt.record(rel,p)
        # Round-trip the exact inventory, preserve selections and verified paths.
        state=store(out,{"mode":"textbook","book":model,"rows":[{"page":asdict(p),"path":rel.as_posix(),"selected":True} for p,rel in zip(pages,paths)]})
        restored,rows=restore(state)
        assert restored["mode"]=="textbook" and sum(saved for _,_,_,saved in rows)==3
        pre=preview(model,pages,paths,out)
        assert sum(r["status"]=="local replacement" for r in pre)==4
        package=root/"package"
        path,count=export_book(model,pages,paths,out,package)
        assert count==4, ("localized_count",count)
        assert path.resolve()==package.resolve(), (path,package)
        assert start.read_bytes()==source.encode(), "original changed"
        exported=(package/"Textbook/index.html").read_bytes()
        assert js.encode() in exported and b"\r\n" in exported and b"hidden>Answer" in exported
        doc=html.fromstring(exported); anchors=doc.xpath("//a/@href")
        assert "#answer" in anchors and "https://example.test/forbidden.pdf" in anchors and "chapters/second.html" in anchors
        assert "https://example.test/image2.png 2x" in doc.xpath("string(//img/@srcset)")
        assert any(a.endswith("#section") and a.startswith("../Resources/") for a in anchors)
        shutil.move(str(package),str(root/"relocated"))
        relocated=root/"relocated"
        manifest=json.loads((relocated/"IDA-textbook-manifest.json").read_text())
        for v in manifest["references"]:
            if v["status"]=="localized":assert digest(relocated/v["local_path"])==v["sha256"]
        assert (relocated/"Textbook/assets/icon.png").read_bytes()==b"test local asset"
        # Tampered acquisition is never localized, and a subsequent valid
        # receipt can add a previously missing resource without re-scanning.
        p,rel=next((p,r) for p,r in zip(pages,paths) if p.url.endswith("mode=a&v=1"))
        target=out/rel;target.write_bytes(b"tampered")
        _,n=export_book(model,pages,paths,out,root/"tampered")
        assert n==2
        target.write_bytes(b"fixture resource")
        missing_p,missing_rel=next((p,r) for p,r in zip(pages,paths) if p.url.endswith("forbidden.pdf"))
        f=out/missing_rel;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b"newly available");receipt.record(missing_rel,missing_p)
        _,n=export_book(model,pages,paths,out,root/"next")
        assert n==5
        # URL base, ordinary fragments, unresolved absolute fallback, data URL, script.
        base=book/"base.html"
        base.write_text('<base href="https://example.test/docs/"><title>Other</title><h1>Part</h1><a href="one.pdf">One</a><a href="two.html#part">Two</a><img src="data:image/png;base64,AA=="><a href="#local">Local</a>',encoding="utf-8")
        m,ps=inspect_book(base);rp=plan_paths(ps)
        p,r=next((p,r) for p,r in zip(ps,rp) if p.url.endswith("one.pdf"))
        f=out/r;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b"base content");receipt.record(r,p)
        _,n=export_book(m,ps,rp,out,root/"base-out");assert n==1
        d=html.parse(str(root/"base-out/Textbook/base.html"))
        assert d.xpath("string(//base/@href)")==""
        assert d.xpath("//a/@href")[1:]==["https://example.test/docs/two.html#part","#local"]
        # Cancel/changed source must not publish.
        try:export_book(m,ps,rp,out,root/"cancel",lambda:True)
        except InterruptedError:pass
        else:raise AssertionError("cancel")
        assert not (root/"cancel").exists()
        base.write_text("Changed",encoding="utf-8")
        try:export_book(m,ps,rp,out,root/"stale")
        except ValueError:pass
        else:raise AssertionError("stale source")
        assert not (root/"stale").exists()
        # Scale: 1,800 explicit occurrences; one row per unique URL.
        large=book/"large.html"
        large.write_text("<title>Large</title>"+"".join(f'<h2>Section {i//100}</h2><a href="https://example.test/{i%900}.pdf">Resource {i}</a>' for i in range(1800)),encoding="utf-8")
        k,items=inspect_book(large);assert len(k["references"])==1800 and len(items)==900
        print("PASS: textbook file/folder, repeated references, prefixes, local assets, base/srcset, 1800 references, receipt verification, relocation, continuation, stale source and cancellation")

if __name__=="__main__":check()

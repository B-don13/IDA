"""Focused path contract regression, including actual staging writes."""
from pathlib import Path
import tempfile,re
from ida.model import Resource,plan_paths,identity

def test_paths():
    examples=[("CON","pdf"),("AUX.txt","pdf"),("résumé","pdf"),("re\u0301sume\u0301","pdf"),("A:B/C?D","pdf"),("Report","we?rd"),("Long","x"*300),("🙂"*100,"pdf"),("🙂"*100,"pdf")]
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)
        rows=[Resource(str(i),"https://fixture.test/"+str(i),"document",name,ext=ext) for i,(name,ext) in enumerate(examples)]
        plan_paths(rows,dest,"{Title}","")
        assert [r.path for r in rows[:7]]==["_CON.pdf","_AUX.txt.pdf","résumé.pdf","résumé (2).pdf","A-B-C-D.pdf","Report.bin","Long.bin"]
        for r in rows:
            assert not re.search(r'[<>:"/\\|?*]',r.path)
            (dest/r.path).write_bytes(b"data")
            part=dest/("."+r.path+"."+identity(r.url)+".part")
            part.write_bytes(b"staged");part.unlink()
        assert len({r.path.casefold() for r in rows})==len(rows)

if __name__=="__main__":
    test_paths()
    print("PASS: nine real file and staging writes, Unicode collisions, invalid/overlong extensions")

"""No network, no external model in unit tests. Real integrations in smoke.py."""
import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
import rskms as a


def make_pdf(path):
    w=PdfWriter()
    for text in ("Synthetic molecular evidence: a receptor transports calcium.",
                 "A second page describes an independent control experiment.", None):
        page=w.add_blank_page(width=612,height=792)
        if text is None: continue
        font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),
                               NameObject("/BaseFont"):NameObject("/Helvetica")})
        page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):w._add_object(font)})})
        stream=DecodedStreamObject()
        stream.set_data(("BT /F1 12 Tf 60 730 Td ("+text+") Tj ET").encode("ascii"))
        page[NameObject("/Contents")]=w._add_object(stream)
    with open(path,"wb") as f:w.write(f)


def fixture(root):
    root.mkdir()
    a.git(root,"init","-q")
    a.git(root,"config","user.email","fixture@example.invalid")
    a.git(root,"config","user.name","Fixture")
    (root/"source.md").write_text("Prior candidate count 12; revised candidate count 7. A receptor transports calcium.\n",encoding="utf-8")
    (root/"helper.py").write_text("def calcium_transport():\n    return 7\n\ndef experiment():\n    return calcium_transport()\n",encoding="utf-8")
    a.git(root,"add","source.md","helper.py")
    a.git(root,"commit","-qm","fixture")
    ref=a.git(root,"rev-parse","HEAD").strip()
    blob=a.git(root,"rev-parse","HEAD:source.md").strip()
    source={"id":"s1","path":"source.md","ref":ref,"blob":blob,"title":"Fixture evidence","access":"REPO_METADATA_APPROVED"}
    def claim(i,obj,statement,supersedes):
        row={"id":i,"subject":"candidate","predicate":"count","scope":"synthetic experiment","object":obj,"statement":statement,
             "kind":"observation","review":"REVIEW_REQUIRED","tags":["count","candidate"],"limitations":"Synthetic only.",
             "supersedes":supersedes,"evidence":[{"source":"s1","anchor":statement,"role":"SUPPORTS"}]}
        if supersedes:row["revision_reason"]="Fixture correction"
        return row
    c1=claim("old","12","Prior candidate count 12",[])
    c2=claim("new","7","revised candidate count 7",["old"])
    c3={"id":"calcium","subject":"receptor","predicate":"transport","scope":"synthetic experiment","object":"calcium",
        "statement":"A receptor transports calcium","kind":"observation","review":"REVIEW_REQUIRED","tags":["receptor","calcium"],
        "limitations":"Synthetic only.","supersedes":[],"evidence":[{"source":"s1","anchor":"A receptor transports calcium","role":"SUPPORTS"}]}
    ledger={"schema_version":1,"project":"fixture","baseline":ref,"sources":[source],"claims":[c1,c2,c3],"conflicts":[]}
    (root/"knowledge").mkdir()
    a.write_json(root/"knowledge/ledger.json",ledger)
    return ref,ledger


class FakeModel:
    signature={"model":"TEST_ONLY_NOT_SEMANTIC","dimension":3}
    def encode(self,texts,query=False):
        out=[]
        for t in texts:
            v=[1.0+("alpha" in t),1.0+("beta" in t),1.0+len(t)%3]
            n=math.sqrt(sum(x*x for x in v));out.append([x/n for x in v])
        return out


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.base=Path(self.temp.name)
        self.root=self.base/"repo";self.cache=self.base/"cache"
        self.ref,self.ledger=fixture(self.root)
        self.cache.mkdir(mode=0o700)
    def tearDown(self):self.temp.cleanup()
    def test_current_and_provenance(self):
        d=a.checked_ledger(self.root)
        self.assertEqual({x["id"] for x in d},{"new","calcium"})
        self.assertEqual(d[0]["evidence"][0]["ref"],self.ref)
        self.assertEqual(d[0]["review"],"REVIEW_REQUIRED")
    def test_reject_cache_inside_repo(self):
        with self.assertRaises(ValueError):a.ensure_cache(self.root,self.root/"cache")
    def test_path_safety(self):
        for p in ("../secret.pdf","/secret.pdf","x/../a.pdf","x//a.pdf","x\\a.pdf",".git/a"):
            with self.assertRaises(ValueError):a.relpath(p)
    def test_pdf_pages_chunks_reuse_and_review(self):
        f=self.base/"paper.pdf";make_pdf(f)
        row={"id":"paper","title":"Synthetic article","path":"paper.pdf","storage":"local","kind":"literature",
             "approval":"APPROVED_LOCAL_TEXT_EXTRACTION","sha256":a.file_hash(f)}
        m={"schema_version":1,"pdfs":[row],"code":[]}
        docs,r=a.pdf_records(self.root,self.cache,m,self.base,True)
        self.assertEqual(len(docs),2)
        self.assertEqual(r[0]["pages"],3)
        self.assertEqual(r[0]["page_status"]["NO_EXTRACTABLE_TEXT_REVIEW_REQUIRED"],1)
        self.assertEqual(r[0]["status"],"PARTIAL_REVIEW_REQUIRED")
        self.assertIn("receptor transports calcium",docs[0]["passage"])
        self.assertEqual(docs[0]["source"]["page"],1)
        self.assertEqual(docs[1]["source"]["page"],2)
        self.assertEqual(docs[0]["state"],"UNREVIEWED_DOCUMENT")
        self.assertEqual(a.digest(docs[0]["passage"]),docs[0]["source"]["chunk_sha256"])
        d2,r2=a.pdf_records(self.root,self.cache,m,self.base,True)
        self.assertEqual(docs,d2);self.assertTrue(r2[0]["cache_hit"])
        f.write_bytes(f.read_bytes()+b"\n")
        with self.assertRaises(ValueError):a.pdf_records(self.root,self.cache,m,self.base,False)
    def test_pdf_not_approved(self):
        docs,r=a.pdf_records(self.root,self.cache,{"pdfs":[{"id":"unapproved","path":"does-not-exist.pdf"}],"code":[]},self.base,True)
        self.assertFalse(docs);self.assertEqual(r[0]["status"],"SKIPPED_NOT_APPROVED")
    def test_pdf_git_discovery_and_approval(self):
        d=self.root/"figures";d.mkdir();make_pdf(d/"figure.pdf")
        a.git(self.root,"add","figures/figure.pdf");a.git(self.root,"commit","-qm","figure")
        inv=a.discover_pdfs(self.root)
        self.assertEqual(inv["count"],1)
        self.assertEqual(inv["candidates"][0]["classification"],"FIGURE_OR_ARCHIVE_CANDIDATE")
        self.assertEqual(inv["candidates"][0]["approval"],"NOT_APPROVED")
        row={**inv["candidates"][0],"id":"figure","title":"Figure","storage":"git","kind":"figure",
             "sha256":a.file_hash(d/"figure.pdf"),"approval":"APPROVED_LOCAL_TEXT_EXTRACTION"}
        with self.assertRaises(ValueError):a.approved_pdf_bytes(self.root,row,None)
    def test_index_incremental_and_drift(self):
        docs=a.checked_ledger(self.root);m=FakeModel()
        s=a.build_index(docs,self.cache,m);self.assertEqual(s["embedded"],2)
        s=a.build_index(docs,self.cache,m);self.assertEqual(s["reused"],2)
        changed=[dict(docs[0],text=docs[0]["text"]+" changed")]
        with self.assertRaises(ValueError):a.load_index(changed,self.cache,m)
        s=a.build_index(changed,self.cache,m)
        self.assertEqual(s["embedded"],1);self.assertEqual(s["removed"],1)
    def test_scope_and_rrf(self):
        docs=a.checked_ledger(self.root)
        pdf={"id":"pdf:one","type":"pdf_passage","state":"UNREVIEWED_DOCUMENT","text":"calcium"}
        docs.append(pdf);m=FakeModel();a.build_index(docs,self.cache,m);idx=a.load_index(docs,self.cache,m)
        self.assertNotIn("pdf:one",[x["id"] for x in a.retrieve("calcium",docs,idx,m,"hybrid",3)])
        self.assertEqual(a.retrieve("calcium",docs,idx,m,"hybrid",3,"pdf")[0]["id"],"pdf:one")
        self.assertEqual(a.fuse([("x",10),("y",1)],[("y",10),("z",1)],k=3)[0][0],"y")
    def test_source_drift(self):
        (self.root/"source.md").write_text("changed",encoding="utf-8")
        a.git(self.root,"add","source.md");a.git(self.root,"commit","-qm","drift")
        with self.assertRaises(ValueError):a.checked_ledger(self.root)
    def test_cjk_lexical(self):
        d=[{"id":"a","text":"泛素化位点"},{"id":"b","text":"unrelated"}]
        self.assertEqual(a.lexical("泛素化",d,1)[0][0],"a")
    def test_local_environment_strips_keys(self):
        e=a.local_env(self.cache/"home")
        self.assertNotIn("OPENAI_API_KEY",e);self.assertNotIn("GITHUB_TOKEN",e)
        self.assertEqual(e["GRAPHIFY_BACKEND"],"none")
    def test_pdf_chunks_offsets(self):
        text="abc "*1000
        c=a.split_page(text)
        self.assertTrue(all(text[s:e]==v for s,e,v in c))
        self.assertEqual(c[-1][1],len(text));self.assertEqual(c[1][0],850)


if __name__=="__main__":
    unittest.main(verbosity=2)

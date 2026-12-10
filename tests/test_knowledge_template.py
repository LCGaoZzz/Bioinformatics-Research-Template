"""Fresh target, legacy migration, and actual Git history tests.
All research-like contents below are synthetic fixtures in temporary directories.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import knowledge_manager as km
from init_phase import create_phase


def git(root,*args):
    return km.git(root,*args).strip()


def commit(root,message):
    git(root,"add","-A")
    git(root,"commit","-qm",message)
    return git(root,"rev-parse","HEAD")


def copy_scaffold(root):
    # Downstream tests never copy the actual project's ledger, data, config,
    # research paths or history. Only the hash-locked generic engine is reused.
    root.mkdir()
    for rel in [km.LOCK, *[km.VENDOR+"/"+p for p in sorted(km.VENDOR_PATHS)]]:
        dst=root/rel;dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/rel,dst)
    km.write_json(root,km.STATE,{"schema_version":1,"status":"TEMPLATE_ONLY","project":None,
                  "baseline":None,"mode":None,"coverage":"NOT_INITIALIZED"})
    km.write_json(root,km.APPROVALS,{"schema_version":1,"pdfs":[],"code":[]})
    km.write_json(root,km.BENCH,{"benchmark":"unpopulated","k":3,"baseline_sources":[],"cases":[]})
    km.atomic_text(root/"knowledge/history/CHANGELOG.md","# Synthetic fixture history\n")
    km.atomic_text(root/"knowledge/CURRENT_STATE.md","# Template-only fixture\n")
    km.atomic_text(root/"config/project.yaml",'project:\n  name: "TODO_PROJECT_NAME"\n  owner: "TODO_PROJECT_OWNER"\n')
    km.atomic_text(root/"phases/PHASE_INDEX.tsv","phase_id\ttitle\tdesign_status\texecution_status\tscientific_status\tlatest_return\thuman_approved\tlast_reviewed\n")
    for p,txt in {
        "README.md":"# Phase template (copy only; no analysis executed)\n",
        "01_design/README.md":"# Synthetic design scaffold\n",
        "02_campaign/AGENT_ENTRY.md":"# Instructions only\n",
        "03_returns/README.md":"# No results\n"
    }.items():km.atomic_text(root/"phases/_template"/p,txt)
    git(root,"init","-q","-b","main")
    git(root,"config","user.name","Template synthetic fixture")
    git(root,"config","user.email","fixture@example.invalid")


def source(root,path,id_):
    return {"id":id_,"path":path,"ref":git(root,"rev-parse","HEAD"),
            "blob":git(root,"rev-parse","HEAD:"+path),
            "title":"Synthetic test evidence","access":"REPO_METADATA_APPROVED"}


def claim(id_,sid,value,anchor,previous=None):
    c={"id":id_,"subject":"synthetic signal","predicate":"count","scope":"fixture experiment",
       "object":str(value),"statement":"Fixture count "+str(value),"kind":"observation",
       "review":"REVIEW_REQUIRED","tags":["fixture","signal","count"],"limitations":"Synthetic test only.",
       "evidence":[{"source":sid,"anchor":anchor,"role":"SUPPORTS"}],
       "supersedes":[previous] if previous else []}
    if previous:c["revision_reason"]="Fixture calculation correction"
    return c


def add_claim(root,s,c):
    # Delta stays outside Git; only canonical ledger and derived views persist.
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/"delta.json"
        f.write_text(json.dumps({"sources":[s],"claims":[c],"conflicts":[]}),encoding="utf-8")
        km.cli(root,"apply",f)
    km.refresh(root)


class FullTemplateExportTest(unittest.TestCase):
    def test_full_public_scaffold_adoption(self):
        # Only an actual template-only Git checkout is copied. No downstream
        # initialized project's assets or Git history ever enter this test.
        if km.current_state(ROOT)["status"]!="TEMPLATE_ONLY":
            self.skipTest("initialized target; use isolated synthetic tests instead")
        km.check(ROOT,template_only=True)
        try:
            tracked=km.git(ROOT,"ls-files","-z").split("\0")
        except subprocess.SubprocessError:
            self.skipTest("export is not a Git checkout; synthetic tests still run")
        if not any(tracked):self.skipTest("no tracked files")
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/"new-project";target.mkdir()
            for rel in sorted(set(tracked)-{""}):
                f=ROOT/rel
                if not f.is_file():continue
                dest=target/rel;dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(f,dest)
            git(target,"init","-q","-b","main")
            git(target,"config","user.name","Full export fixture")
            git(target,"config","user.email","export@example.invalid")
            baseline=commit(target,"independent target copy")
            # Execute the copied script, not the parent repo's code.
            subprocess.run([sys.executable,str(target/"scripts/knowledge_manager.py"),
                "init","--project","Synthetic exported project","--mode","new"],cwd=target,check=True,capture_output=True)
            self.assertEqual(km.read(target,km.LEDGER)["baseline"],baseline)
            commit(target,"initialized export fixture")
            subprocess.run([sys.executable,str(target/"scripts/validate_repo.py")],
                cwd=target,check=True,capture_output=True)
            self.assertEqual(km.check(target,base=baseline)["claims"],0)


class KnowledgeTemplateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)/"target"
        copy_scaffold(self.root)
        # An actual independently created target commit with its own metadata.
        p=self.root/"config/project.yaml"
        p.write_text(p.read_text().replace("TODO_PROJECT_NAME","SYNTHETIC_TEST_PROJECT"),encoding="utf-8")
        self.baseline=commit(self.root,"target scaffold fixture")
    def tearDown(self):self.temp.cleanup()
    def init(self):
        km.initialize(self.root,"Synthetic fixture","new")
        return commit(self.root,"initialize target-local ledger fixture")
    def test_empty_template_and_target_bootstrap(self):
        self.assertEqual(km.check(self.root)["ledger"],"NOT_INITIALIZED")
        self.assertFalse((self.root/km.LEDGER).exists())
        head=self.init()
        l=km.read(self.root,km.LEDGER)
        self.assertEqual(l["baseline"],self.baseline)
        self.assertEqual(l["project"],"Synthetic fixture")
        self.assertEqual(l["claims"],[])
        self.assertEqual(l["sources"],[])
        self.assertEqual(l["conflicts"],[])
        self.assertEqual(km.read(self.root,km.GRAPH),{"nodes":[],"edges":[]})
        self.assertEqual(km.check(self.root,base=self.baseline)["benchmark"],"NOT_CONFIGURED")
        self.assertEqual(km.validate_approvals(self.root),{"schema_version":1,"pdfs":[],"code":[]})
        self.assertNotEqual(head,self.baseline)
        with self.assertRaises(ValueError):km.initialize(self.root,"Another fixture","new")
        with self.assertRaises(ValueError):km.check(self.root,template_only=True)

    def test_real_new_design_requires_fresh_note(self):
        base=self.init()
        create_phase("phase-01","Synthetic design",root=self.root)
        commit(self.root,"design-only fixture")
        with self.assertRaisesRegex(ValueError,"NO_DELTA"):
            km.check(self.root,base=base)
        note=km.no_delta(self.root,base,"fixture-design","Only design scaffolding created; no observation or new scientific decision.")
        self.assertIn("phases/PHASE_INDEX.tsv",(self.root/note).read_text())
        commit(self.root,"scoped no-delta fixture")
        self.assertEqual(km.check(self.root,base=base)["claims"],0)
        with self.assertRaises(ValueError):
            km.no_delta(self.root,base,"fixture-design","Attempt to reuse prior note.")
        later=git(self.root,"rev-parse","HEAD")
        (self.root/"phases/phase-01/01_design/README.md").write_text("# Updated design fixture\n")
        commit(self.root,"second design fixture")
        with self.assertRaisesRegex(ValueError,"NO_DELTA"):
            km.check(self.root,base=later)

    def test_append_revision_and_search_actual_git(self):
        base=self.init()
        p="phases/phase-01/03_returns/R001/RESULTS.md"
        f=self.root/p;f.parent.mkdir(parents=True)
        f.write_text("Synthetic observed signal count: 12.\n")
        commit(self.root,"synthetic first source")
        add_claim(self.root,source(self.root,p,"s1"),claim("c1","s1",12,"Synthetic observed signal count: 12"))
        first=commit(self.root,"synthetic first memory")
        self.assertEqual(km.check(self.root,base=base)["claims"],1)
        p2="phases/phase-01/03_returns/R002/RESULTS.md"
        f2=self.root/p2;f2.parent.mkdir(parents=True)
        f2.write_text("Synthetic corrected signal count: 7.\n")
        commit(self.root,"synthetic correction source")
        add_claim(self.root,source(self.root,p2,"s2"),claim("c2","s2",7,"Synthetic corrected signal count: 7","c1"))
        commit(self.root,"synthetic correction memory")
        self.assertEqual(km.check(self.root,base=first)["claims"],2)
        curr=json.loads(km.cli(self.root,"search","fixture signal count"))
        hist=json.loads(km.cli(self.root,"search","fixture signal count","--history"))
        self.assertEqual([x["id"] for x in curr],["c2"])
        self.assertEqual({x["id"] for x in hist},{"c1","c2"})
        self.assertEqual(f.read_text(),"Synthetic observed signal count: 12.\n")
        # Changing a prior record is forbidden even if its anchor remains valid.
        l=km.read(self.root,km.LEDGER)
        l["claims"][0]["statement"]="Mutated prior record"
        km.write_json(self.root,km.LEDGER,l)
        km.refresh(self.root)
        commit(self.root,"invalid historic mutation fixture")
        with self.assertRaisesRegex(ValueError,"prior ledger rows"):
            km.check(self.root,base=first)

    def test_migration_never_imports_or_overwrites_automatically(self):
        p=self.root/"phases/phase-01/03_returns/R001/RESULTS.md"
        p.parent.mkdir(parents=True);p.write_text("Synthetic preexisting artifact.\n")
        legacy=commit(self.root,"legacy artifact fixture")
        blob=km.blob_hash(p)
        with self.assertRaisesRegex(ValueError,"not initialized"):km.check(self.root)
        with self.assertRaisesRegex(ValueError,"migrate"):km.initialize(self.root,"Legacy fixture","new")
        state=km.initialize(self.root,"Legacy fixture","migrate")
        self.assertEqual(state["baseline"],legacy)
        self.assertEqual(state["coverage"],"MIGRATION_REVIEW_REQUIRED")
        commit(self.root,"migration bootstrap fixture")
        self.assertEqual(km.check(self.root,base=legacy)["claims"],0)
        self.assertEqual(km.blob_hash(p),blob)

    def test_generated_view_missing_or_stale(self):
        self.init()
        f=self.root/km.WIKI
        original=f.read_text();f.write_text(original+"untracked edit\n")
        with self.assertRaisesRegex(ValueError,"stale"):km.check(self.root)
        km.refresh(self.root);self.assertEqual(f.read_text(),original)
        (self.root/km.GRAPH).unlink()
        with self.assertRaises(ValueError):km.check(self.root)

    def test_lock_tampering_detected(self):
        p=self.root/km.VENDOR/"src/core.cjs"
        p.write_text(p.read_text()+"\n// modified\n")
        with self.assertRaisesRegex(ValueError,"engine lock hash mismatch"):km.check(self.root)

    def test_non_ancestor_source_rejected_even_when_blob_matches(self):
        base=self.init()
        p="ref-article/fixture.md";f=self.root/p;f.parent.mkdir(parents=True,exist_ok=True)
        git(self.root,"switch","-qc","evidence")
        f.write_text("Synthetic evidence count: 3.\n")
        commit(self.root,"synthetic source on branch")
        s=source(self.root,p,"s")
        git(self.root,"switch","-q","main")
        git(self.root,"merge","--squash","evidence")
        commit(self.root,"squashed source fixture")
        add_claim(self.root,s,claim("c","s",3,"Synthetic evidence count: 3"))
        commit(self.root,"invalid ancestry fixture")
        with self.assertRaisesRegex(ValueError,"not in project HEAD ancestry"):
            km.check(self.root,base=base)

    def test_cannot_reset_initialized_project(self):
        base=self.init()
        for rel in (km.LEDGER,km.WIKI,km.GRAPH):(self.root/rel).unlink()
        km.write_json(self.root,km.STATE,{"schema_version":1,"status":"TEMPLATE_ONLY","project":None,
                      "baseline":None,"mode":None,"coverage":"NOT_INITIALIZED"})
        commit(self.root,"invalid reset fixture")
        with self.assertRaisesRegex(ValueError,"revert"):km.check(self.root,base=base)

    def test_existing_return_cannot_be_replaced(self):
        self.init()
        p=self.root/"phases/phase-01/03_returns/R001/RESULTS.md"
        p.parent.mkdir(parents=True);p.write_text("Synthetic archival artifact.\n")
        before=commit(self.root,"synthetic archival artifact")
        p.write_text("Altered archival artifact.\n")
        commit(self.root,"invalid historical overwrite")
        km.no_delta(self.root,before,"fixture-edit","Synthetic test explanation of edit; archival mutation must still fail.")
        commit(self.root,"fixture note")
        with self.assertRaisesRegex(ValueError,"prior returned artifact changed"):
            km.check(self.root,base=before)


if __name__=="__main__":
    unittest.main(verbosity=2)

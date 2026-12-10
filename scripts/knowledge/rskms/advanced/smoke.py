"""Actual optional-engine smoke tests; never use project/private data here."""
import argparse
import json
from pathlib import Path
import tempfile
import rskms as a
from test_advanced import fixture,make_pdf


def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["dense","graphify","qmd"])
    p.add_argument("--model-dir",type=Path)
    p.add_argument("--qmd-embed",action="store_true")
    args=p.parse_args()
    # Only synthetic fixtures: expose subprocess diagnostics for failed adapter tests.
    real_run=a.run
    def fixture_run(argv,cwd,env=None,timeout=300,binary=False):
        import subprocess
        if str(argv[0]) in ("graphify","qmd"):
            q=subprocess.run([str(x) for x in argv],cwd=cwd,env=env,capture_output=True,timeout=timeout)
            if q.returncode:
                print(q.stdout.decode("utf-8",errors="replace")[-6000:])
                print(q.stderr.decode("utf-8",errors="replace")[-6000:])
                raise RuntimeError("synthetic adapter failed: "+str(q.returncode))
            return q.stdout if binary else q.stdout.decode("utf-8")
        return real_run(argv,cwd,env,timeout,binary)
    a.run=fixture_run
    with tempfile.TemporaryDirectory() as d:
        base=Path(d);root=base/"repo";cache=base/"cache";cache.mkdir(mode=0o700)
        ref,ledger=fixture(root);docs=a.checked_ledger(root)
        if args.mode=="dense":
            # True pretrained ONNX model, cross-language retrieval and incremental cache.
            model=a.E5(args.model_dir)
            docs += [{"id":"control","type":"claim","state":"CURRENT","text":"Astronomy: a telescope observes a distant galaxy."}]
            first=a.build_index(docs,cache,model);second=a.build_index(docs,cache,model)
            assert first["dimension"]==384 and first["embedded"]==3 and second["reused"]==3
            index=a.load_index(docs,cache,model)
            results=a.retrieve("哪种受体运输钙离子？",docs,index,model,"dense",3)
            assert results[0]["id"]=="calcium", [x["id"] for x in results]
            assert all(x["id"]!="old" for x in results)
            print("REAL_DENSE_PASS "+json.dumps({"dimension":384,"embedded":first["embedded"],"reused":second["reused"],
                "cross_lingual_top1":results[0]["id"],"model":model.signature}))
        elif args.mode=="graphify":
            m={"pdfs":[],"code":[{"path":"helper.py","ref":ref,"blob":a.git(root,"rev-parse","HEAD:helper.py").strip(),
                                  "approval":"APPROVED_LOCAL_CODE_GRAPH"}]}
            g=a.graphify_build(root,cache,m)
            assert g["nodes"]>0 and g["edges"]>0 and len(g["source_files"])==1
            assert Path(g["graph_path"]).exists()
            print("REAL_GRAPHIFY_PASS "+json.dumps({"nodes":g["nodes"],"edges":g["edges"],"source_files":len(g["source_files"])}))
        elif args.mode=="qmd":
            summary=a.qmd_build(cache,docs,args.qmd_embed)
            hits=a.qmd_search(cache,docs,"calcium",5,"search")
            assert hits and hits[0]["id"]=="calcium", [x["id"] for x in hits]
            assert all(x["id"]!="old" for x in hits)
            print("REAL_QMD_LEXICAL_PASS "+json.dumps({"documents":summary["documents"],"top1":hits[0]["id"]}))
            if args.qmd_embed:
                hits=a.qmd_search(cache,docs,"a substance transported by a receptor",5,"vsearch")
                assert hits and hits[0]["id"]=="calcium"
                print("REAL_QMD_VECTOR_PASS "+json.dumps({"top1":hits[0]["id"]}))


if __name__=="__main__":
    main()

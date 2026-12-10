#!/usr/bin/env python3
"""RSKMS optional offline retrieval and PDF ingestion. Canonical ledger is read-only."""
from __future__ import annotations
import argparse
import collections
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import unicodedata
import urllib.request

ENGINE = Path(__file__).resolve().parents[1]
MODEL_REPO = "Xenova/multilingual-e5-small"
MODEL_REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
MODEL_FILES = {
    "onnx/model_quantized.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}
CODE_SUFFIXES = {".py", ".js", ".ts", ".tsx", ".jsx", ".cjs", ".mjs", ".r", ".go", ".rs", ".java", ".cpp", ".c", ".h"}
SHA = re.compile(r"^[0-9a-f]{64}$")
GIT_SHA = re.compile(r"^[0-9a-f]{40}$")
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
SCHEMA = 1
PDF_MAX_BYTES = 50 * 1024 * 1024
PDF_MAX_PAGES = 1000
CHUNK_SIZE, CHUNK_OVERLAP = 1000, 150


def fail(message):
    raise ValueError(message)


def stable(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode("utf-8")).hexdigest()


def file_hash(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp = tempfile.mkstemp(prefix=".rskms-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(stable(value) + "\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def local_env(home):
    home = Path(home).resolve()
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    # No inherited API keys, proxy, GitHub token, model endpoints, or user config.
    return {"PATH": os.environ.get("PATH", os.defpath), "HOME": str(home),
            "XDG_CACHE_HOME": str(home / "cache"), "XDG_CONFIG_HOME": str(home / "config"),
            "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
            "QMD_FORCE_CPU": "1", "QMD_CONFIG_DIR": str(home / "qmd-config"),
            "GRAPHIFY_BACKEND": "none", "GRAPHIFY_QUERY_LOG_DISABLE": "1",
            "PYTHONNOUSERSITE": "1"}


def run(argv, cwd, env=None, timeout=300, binary=False):
    p = subprocess.run([str(x) for x in argv], cwd=cwd, env=env, capture_output=True, timeout=timeout)
    if p.returncode:
        # External output can contain private evidence: do not print it into CI logs.
        fail(f"{Path(str(argv[0])).name} exited {p.returncode}; inspect locally (stderr withheld)")
    return p.stdout if binary else p.stdout.decode("utf-8")


def git(root, *args, binary=False):
    return run(["git", "-C", root, *args], root, timeout=120, binary=binary)


def relpath(value):
    if not isinstance(value, str) or "\\" in value or any(ord(c) < 32 for c in value):
        fail("invalid relative source path")
    p = PurePosixPath(value)
    if p.is_absolute() or not p.parts or str(p) != value or any(x in (".", "..", ".git") for x in p.parts):
        fail("unsafe relative source path")
    return p


def safe_local(base, path):
    relpath(path)
    base = Path(base).resolve()
    dst = (base / path).resolve(strict=True)
    if not dst.is_relative_to(base) or not dst.is_file():
        fail("source escaped approved root or is not a file")
    return dst


def ensure_cache(root, path=None):
    root = Path(root).resolve()
    base = Path(path).expanduser() if path else Path(os.environ.get("XDG_CACHE_HOME", Path.home()/".cache")) / "rskms" / digest(str(root))[:24]
    base = base.resolve()
    if base == root or base.is_relative_to(root) or root.is_relative_to(base):
        fail("cache must be outside project and not an ancestor of project")
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix" and base.stat().st_mode & 0o077:
        fail("cache directory must be private (chmod 700)")
    return base


def checked_ledger(root):
    result = json.loads(run(["node", ENGINE/"src/cli.cjs", "validate"], root,
                            env={**os.environ, "RSKMS_ROOT": str(root)}, timeout=180))
    if result.get("errors"):
        fail("canonical ledger validation failed")
    l = read_json(root/"knowledge/ledger.json")
    old = {x for c in l["claims"] for x in c["supersedes"]}
    conflict = {i for x in l["conflicts"] if not any(i in old for i in x["claims"]) for i in x["claims"]}
    sources = {s["id"]: s for s in l["sources"]}
    out = []
    for c in l["claims"]:
        if c["id"] in old:
            continue
        evidence = [dict(e, **{k: sources[e["source"]][k] for k in ("path","ref","blob","title")}) for e in c["evidence"]]
        state = "CONFLICT" if c["id"] in conflict else "CURRENT"
        text = "\n".join([c["subject"], c["predicate"], c["scope"], c["object"], c["statement"],
                          c["limitations"], c["kind"], " ".join(c["tags"])])
        out.append({"id": c["id"], "type": "claim", "state": state, "text": text,
                    "statement": c["statement"], "scope": c["scope"], "review": c["review"],
                    "kind": c["kind"], "limitations": c["limitations"], "evidence": evidence,
                    "supersedes": c["supersedes"], "revision_reason": c.get("revision_reason"),
                    "conflicts": [x for x in l["conflicts"] if c["id"] in x["claims"] and not any(i in old for i in x["claims"])]})
    return out


def approved_manifest(root, manifest=None):
    p = Path(manifest) if manifest else root/"knowledge/advanced/approved_sources.json"
    if not p.exists():
        return {"schema_version": 1, "pdfs": [], "code": []}
    m = read_json(p)
    if m.get("schema_version") != 1 or not isinstance(m.get("pdfs"), list) or not isinstance(m.get("code"), list):
        fail("invalid approved_sources manifest")
    return m


def pinned_git_bytes(root, row, size_limit):
    ref, blob = row.get("ref"), row.get("blob")
    path = str(relpath(row.get("path")))
    if not isinstance(ref, str) or not GIT_SHA.fullmatch(ref) or not isinstance(blob, str) or not GIT_SHA.fullmatch(blob):
        fail("immutable commit and blob SHA required")
    if git(root, "rev-parse", "--verify", ref+"^{commit}").strip() != ref:
        fail("source commit does not exist")
    if git(root, "rev-parse", "--verify", ref+":"+path).strip() != blob:
        fail("pinned source blob mismatch")
    if git(root, "cat-file", "-t", blob).strip() != "blob":
        fail("source not a blob")
    if int(git(root,"cat-file","-s",blob)) > size_limit:
        fail("source exceeds size cap")
    # Fail closed if the current committed path has changed.
    if git(root, "rev-parse", "--verify", "HEAD:"+path).strip() != blob:
        fail("source changed since approval; approve new version")
    return git(root, "cat-file", "blob", blob, binary=True)


def discover_pdfs(root):
    ref = git(root, "rev-parse", "HEAD").strip()
    rows = []
    for raw in git(root, "ls-tree","-r","-l","-z",ref).split("\0"):
        if not raw:
            continue
        meta, p = raw.split("\t", 1)
        mode, kind, blob, size = meta.split()
        if kind == "blob" and p.lower().endswith(".pdf"):
            lower = p.lower().split("/")
            classification = "FIGURE_OR_ARCHIVE_CANDIDATE" if any("figure" in x or "archive" in x for x in lower[:-1]) else "UNCLASSIFIED_PDF"
            rows.append({"path": p, "ref": ref, "blob": blob, "bytes": int(size),
                         "classification": classification, "approval": "NOT_APPROVED"})
    return {"ref": ref, "count": len(rows), "candidates": rows}


def approved_pdf_bytes(root, row, pdf_root):
    if row.get("approval") != "APPROVED_LOCAL_TEXT_EXTRACTION":
        fail("PDF approval missing")
    if row.get("kind") not in ("literature", "method", "report"):
        fail("PDF kind must be literature/method/report; figures are not articles")
    if not isinstance(row.get("id"), str) or not ID.fullmatch(row["id"]) or not isinstance(row.get("title"), str) or not row["title"].strip():
        fail("PDF ID/title required")
    if not isinstance(row.get("sha256"), str) or not SHA.fullmatch(row["sha256"]):
        fail("expected PDF SHA-256 required")
    p = str(relpath(row.get("path")))
    if not p.lower().endswith(".pdf"):
        fail("not a PDF path")
    if row.get("storage") == "git":
        data = pinned_git_bytes(root, row, PDF_MAX_BYTES)
    elif row.get("storage") == "local":
        if not pdf_root:
            fail("local PDFs require explicit --pdf-root")
        file = safe_local(pdf_root, p)
        if file.stat().st_size > PDF_MAX_BYTES:
            fail("PDF exceeds size cap")
        data = file.read_bytes()
    else:
        fail("PDF storage must be git/local")
    if digest(data) != row["sha256"] or not data.startswith(b"%PDF-"):
        fail("PDF SHA-256 or format mismatch")
    return data


def split_page(text):
    if not text.strip():
        return []
    chunks = []
    for start in range(0, len(text), CHUNK_SIZE-CHUNK_OVERLAP):
        end = min(len(text), start+CHUNK_SIZE)
        snippet = text[start:end]
        if snippet.strip():
            chunks.append((start,end,snippet))
        if end == len(text):
            break
    return chunks


def extract_pdf(data):
    from io import BytesIO
    from pypdf import PdfReader
    reader = PdfReader(BytesIO(data), strict=False)
    if reader.is_encrypted:
        fail("encrypted PDF; cannot ingest without an approved decrypted copy")
    if len(reader.pages) > PDF_MAX_PAGES:
        fail("PDF exceeds page cap")
    pages = []
    for i,p in enumerate(reader.pages,1):
        try:
            text = p.extract_text() or ""
            text = text.replace("\x00","")
            if len(text) > 500000:
                fail("extracted page exceeds text limit")
            status = "EXTRACTED_TEXT" if text.strip() else "NO_EXTRACTABLE_TEXT_REVIEW_REQUIRED"
        except Exception:
            text = ""
            status = "EXTRACTION_FAILED_REVIEW_REQUIRED"
        pages.append({"page":i,"text":text,"status":status,"sha256":digest(text)})
    return pages


def pdf_records(root, cache, m, pdf_root=None, build=False):
    docs, reports = [], []
    ids = set()
    if not m["pdfs"]:
        return docs, reports
    parser = "pypdf@" + importlib.metadata.version("pypdf")
    for row in m["pdfs"]:
        if row.get("approval") != "APPROVED_LOCAL_TEXT_EXTRACTION":
            reports.append({"id":row.get("id"),"status":"SKIPPED_NOT_APPROVED"})
            continue
        if row.get("id") in ids:
            fail("duplicate approved PDF ID")
        ids.add(row.get("id"))
        data = approved_pdf_bytes(root,row,pdf_root)
        key = digest(stable({"sha256":row["sha256"],"parser":parser,"schema":SCHEMA}))
        pagefile = cache/"pdf"/(key+".json")
        hit = pagefile.is_file()
        if hit:
            record = read_json(pagefile)
            if record.get("pdf_sha256") != row["sha256"] or record.get("parser") != parser:
                fail("PDF cache identity mismatch")
            pages = record["pages"]
            if any(digest(p["text"]) != p["sha256"] for p in pages):
                fail("PDF cache content hash mismatch")
        elif build:
            pages = extract_pdf(data)
            write_json(pagefile,{"pdf_sha256":row["sha256"],"parser":parser,"pages":pages})
        else:
            fail("approved PDF not yet ingested; run pdf-ingest")
        if [p["page"] for p in pages] != list(range(1,len(pages)+1)):
            fail("PDF page numbering mismatch")
        statuses = dict(collections.Counter(p["status"] for p in pages))
        reports.append({"id":row["id"],"sha256":row["sha256"],"parser":parser,"pages":len(pages),
                        "page_status":statuses,"cache_hit":hit,
                        "status":"TEXT_EXTRACTED" if all(p["status"]=="EXTRACTED_TEXT" for p in pages) else "PARTIAL_REVIEW_REQUIRED"})
        for page in pages:
            if page["status"]!="EXTRACTED_TEXT":
                continue
            for start,end,chunk in split_page(page["text"]):
                docid = f"pdf:{row['id']}:{row['sha256']}:{page['page']}:{start}"
                docs.append({"id":docid,"type":"pdf_passage","state":"UNREVIEWED_DOCUMENT",
                             "text":row["title"]+"\n"+chunk,"passage":chunk,"title":row["title"],
                             "source":{"id":row["id"],"kind":row["kind"],"path":row["path"],"storage":row["storage"],
                                       "sha256":row["sha256"],"ref":row.get("ref"),"blob":row.get("blob"),
                                       "page":page["page"],"start_char":start,"end_char":end,
                                       "page_text_sha256":page["sha256"],"chunk_sha256":digest(chunk),"parser":parser},
                             "review":"NOT_REVIEWED","limitations":"Extracted text, not a scientific claim; inspect source PDF and page layout. No image/OCR interpretation."})
    return docs,reports


def prepare_model(directory):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    for name,expected in MODEL_FILES.items():
        path=directory/name
        path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        if path.is_file() and file_hash(path)==expected:
            continue
        fd,tmp=tempfile.mkstemp(prefix=".download-",dir=path.parent); os.close(fd)
        try:
            # This command downloads public model bytes only. Never sends project text.
            url=f"https://huggingface.co/{MODEL_REPO}/resolve/{MODEL_REVISION}/{name}"
            req=urllib.request.Request(url,headers={"User-Agent":"RSKMS-model-prep/1"})
            with urllib.request.urlopen(req,timeout=120) as resp, open(tmp,"wb") as f:
                remaining=600*1024*1024
                while block:=resp.read(1024*1024):
                    remaining-=len(block)
                    if remaining<0: fail("model download too large")
                    f.write(block)
            if file_hash(tmp)!=expected:
                fail("model download SHA-256 mismatch")
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
    return {"model":MODEL_REPO,"revision":MODEL_REVISION,"sha256":MODEL_FILES,"status":"VERIFIED"}


class E5:
    """Fixed quantized multilingual E5, CPU inference, no model hub/API at query time."""
    def __init__(self,directory):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
        directory=Path(directory)
        for n,h in MODEL_FILES.items():
            if not (directory/n).is_file() or file_hash(directory/n)!=h:
                fail("missing/invalid local model; run model-prepare explicitly")
        self.np=np
        self.signature={"model":MODEL_REPO,"revision":MODEL_REVISION,"sha256":MODEL_FILES,
                        "onnxruntime":ort.__version__,"tokenizers":importlib.metadata.version("tokenizers"),
                        "pooling":"attention-mask mean + L2","dimension":384,"max_tokens":512,"prefix":"e5"}
        self.tokenizer=Tokenizer.from_file(str(directory/"tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=512)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id("<pad>") or 1,pad_token="<pad>")
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=min(4,os.cpu_count() or 1)
        opts.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(directory/"onnx/model_quantized.onnx"),sess_options=opts,providers=["CPUExecutionProvider"])
    def encode(self,texts,query=False):
        np=self.np
        allv=[]
        for i in range(0,len(texts),16):
            enc=self.tokenizer.encode_batch([("query: " if query else "passage: ")+x for x in texts[i:i+16]])
            feeds={"input_ids":np.array([x.ids for x in enc],dtype=np.int64),
                   "attention_mask":np.array([x.attention_mask for x in enc],dtype=np.int64),
                   "token_type_ids":np.array([x.type_ids for x in enc],dtype=np.int64)}
            required=[x.name for x in self.session.get_inputs()]
            if any(n not in feeds for n in required):
                fail("unsupported ONNX input")
            outputs=self.session.run(None,{n:feeds[n] for n in required})
            hidden=next((x for x in outputs if x.ndim==3 and x.shape[-1]==384 and x.shape[1]==feeds["attention_mask"].shape[1]),None)
            if hidden is None:
                fail("expected E5 token hidden states")
            mask=feeds["attention_mask"][...,None]
            pooled=(hidden*mask).sum(axis=1)/np.maximum(mask.sum(axis=1),1)
            norms=np.linalg.norm(pooled,axis=1,keepdims=True)
            if (norms<=0).any() or not np.isfinite(pooled).all():
                fail("invalid E5 embedding")
            allv.extend((pooled/norms).astype(np.float32).tolist())
        return allv


def vector_ok(v,dim):
    return isinstance(v,list) and len(v)==dim and all(isinstance(x,(float,int)) and math.isfinite(x) for x in v) and 0.99<=math.sqrt(sum(x*x for x in v))<=1.01


def corpus_fingerprint(docs):
    ids=[d["id"] for d in docs]
    if len(set(ids))!=len(ids): fail("duplicate corpus IDs")
    return digest(stable(docs))


def build_index(docs,cache,model):
    path=cache/"dense.json"; fp=corpus_fingerprint(docs); sig=model.signature; dim=sig["dimension"]
    prior=read_json(path) if path.is_file() else {}
    old=prior.get("entries",{}) if prior.get("model")==sig and prior.get("schema_version")==SCHEMA else {}
    entries, pending=[],[]
    for d in docs:
        h=digest(d["text"]); x=old.get(d["id"],{})
        if x.get("text_sha256")==h and vector_ok(x.get("vector"),dim):
            entries.append((d["id"],x)); continue
        pending.append((d,h))
    vecs=model.encode([d["text"] for d,h in pending])
    if len(vecs)!=len(pending): fail("embedding count mismatch")
    for (d,h),v in zip(pending,vecs):
        if not vector_ok(v,dim): fail("embedding validation failed")
        entries.append((d["id"],{"text_sha256":h,"vector":v}))
    write_json(path,{"schema_version":SCHEMA,"fingerprint":fp,"model":sig,"entries":dict(entries)})
    return {"documents":len(docs),"embedded":len(pending),"reused":len(docs)-len(pending),"removed":len(set(old)-{d["id"] for d in docs}),"dimension":dim,"fingerprint":fp,"model":sig}


def load_index(docs,cache,model):
    p=cache/"dense.json"
    if not p.is_file(): fail("missing dense index; run build")
    idx=read_json(p)
    if idx.get("schema_version")!=SCHEMA or idx.get("fingerprint")!=corpus_fingerprint(docs) or idx.get("model")!=model.signature:
        fail("stale corpus/model; rebuild index")
    if set(idx["entries"])!={d["id"] for d in docs}: fail("index ID mismatch")
    for d in docs:
        e=idx["entries"][d["id"]]
        if e["text_sha256"]!=digest(d["text"]) or not vector_ok(e["vector"],model.signature["dimension"]):
            fail("invalid vector cache")
    return idx


def tokens(text):
    text=unicodedata.normalize("NFKC",str(text)).lower().strip()
    parts=re.findall(r"[a-z0-9]+(?:[_.-][a-z0-9]+)*|[\u3400-\u9fff]+",text)
    out=[]
    for w in parts:
        if "\u3400"<=w[0]<="\u9fff":
            for i,c in enumerate(w):
                out.append(c)
                if i+1<len(w):out.append(w[i:i+2])
        else:
            out.append(w)
            if re.search(r"[_.-]",w):out.extend(re.split(r"[_.-]",w))
    return out


def lexical(query,docs,k):
    if not docs:return []
    q=set(tokens(query))
    freqs=[collections.Counter(tokens(d["text"])) for d in docs]
    lens=[sum(f.values()) for f in freqs]; avg=sum(lens)/len(lens) or 1
    df={t:sum(t in f for f in freqs) for t in q}
    ranks=[]
    for d,f,n in zip(docs,freqs,lens):
        score=sum(math.log(1+(len(docs)-df[t]+.5)/(df[t]+.5))*f[t]*2.2/(f[t]+1.2*(.25+.75*n/avg)) for t in q if f[t])
        if score>0:ranks.append((d["id"],score))
    return sorted(ranks,key=lambda x:(-x[1],x[0]))[:k]


def dense(query,docs,idx,model,k):
    q=model.encode([query],query=True)[0]
    if not vector_ok(q,model.signature["dimension"]):fail("invalid query vector")
    scores=[(d["id"],sum(x*y for x,y in zip(q,idx["entries"][d["id"]]["vector"]))) for d in docs]
    return sorted(scores,key=lambda x:(-x[1],x[0]))[:k]


def fuse(*ranks,k=5):
    scores=collections.defaultdict(float)
    for ranking in ranks:
        for i,(id_,_) in enumerate(ranking,1):scores[id_]+=1/(60+i)
    return sorted(scores.items(),key=lambda x:(-x[1],x[0]))[:k]


def retrieve(query,docs,idx,model,mode,k,scope="claims"):
    if not query.strip() or not 1<=k<=100: fail("nonempty query and 1<=k<=100 required")
    allowed=[d for d in docs if scope=="all" or (scope=="claims" and d["type"]=="claim") or (scope=="pdf" and d["type"]=="pdf_passage")]
    pool=max(20,3*k)
    lr=lexical(query,allowed,pool) if mode in ("lexical","hybrid") else []
    dr=dense(query,allowed,idx,model,pool) if mode in ("dense","hybrid") and allowed else []
    chosen=(lr if mode=="lexical" else dr if mode=="dense" else fuse(lr,dr,k=k))[:k]
    dm={d["id"]:d for d in allowed}
    return [dict(dm[i],score=float(s),retrieval=mode) for i,s in chosen]


def evaluate(docs,idx,model,spec):
    cases=spec["cases"]; k=spec.get("k",3)
    rows=[]
    for c in cases:
        target=set(c["expected_claims"])
        expected=set(c.get("expected_sources",[]))
        row={"id":c["id"]}
        for mode in ("lexical","dense","hybrid"):
            hits=retrieve(c["query"],docs,idx,model,mode,k,"claims")
            rank=next((i for i,x in enumerate(hits,1) if x["id"] in target),None)
            row[mode]={"ids":[x["id"] for x in hits],"claim_hit":bool(rank),"reciprocal_rank":1/rank if rank else 0,
                       "evidence_hit":any(e["source"] in expected for x in hits for e in x["evidence"]),
                       "stale_exposure":any(x["state"]=="HISTORICAL" or any(e["source"] in c.get("avoid_sources",[]) for e in x["evidence"]) for x in hits)}
        rows.append(row)
    n=len(rows)
    if not n:fail("empty benchmark")
    summary={mode:{"claim_hits":sum(r[mode]["claim_hit"] for r in rows),"evidence_hits":sum(r[mode]["evidence_hit"] for r in rows),
                   "mrr":sum(r[mode]["reciprocal_rank"] for r in rows)/n,"stale_exposures":sum(r[mode]["stale_exposure"] for r in rows)}
             for mode in ("lexical","dense","hybrid")}
    return {"n":n,"k":k,"model":model.signature,"corpus_fingerprint":corpus_fingerprint(docs),"summary":summary,"rows":rows,
            "limitations":"Author-curated retrieval benchmark; not generated answer quality or independent-agent validation."}


def qmd_folder(cache,docs):
    return cache/"qmd"/corpus_fingerprint(docs)


def qmd_build(cache,docs,embed=False):
    base=qmd_folder(cache,docs); base.mkdir(parents=True,exist_ok=True,mode=0o700)
    corpus=base/"corpus"; corpus.mkdir(exist_ok=True,mode=0o700)
    mapping={}
    for d in docs:
        name=digest(d["id"])+".md"
        mapping[name]=d["id"]
        target=corpus/name
        target.write_text("# "+d["id"]+"\n\n"+d["text"]+"\n",encoding="utf-8")
    env=local_env(base/"home")
    done=base/"ready.json"
    prior=read_json(done) if done.exists() else {}
    if prior.get("fingerprint")!=corpus_fingerprint(docs):
        # A fresh fingerprint-isolated config; no user collection, hooks, or remote model settings.
        run(["qmd","collection","add",corpus,"--name","rskms"],base,env,timeout=300)
        run(["qmd","update"],base,env,timeout=300)
        write_json(done,{"fingerprint":corpus_fingerprint(docs),"mapping":mapping,"embedded":False})
    if embed:
        run(["qmd","embed"],base,env,timeout=1800)
        write_json(done,{"fingerprint":corpus_fingerprint(docs),"mapping":mapping,"embedded":True})
    return {"documents":len(mapping),"fingerprint":corpus_fingerprint(docs),"embedded":read_json(done)["embedded"],"index":str(base)}


def qmd_search(cache,docs,query,k,mode):
    if not query.strip() or not 1<=k<=100 or query.startswith("-"):
        fail("invalid QMD query or k")
    base=qmd_folder(cache,docs); ready=base/"ready.json"
    if not ready.exists():fail("QMD index not built for current corpus")
    meta=read_json(ready)
    if meta["fingerprint"]!=corpus_fingerprint(docs):fail("stale QMD index")
    if mode!="search" and not meta["embedded"]:fail("QMD vectors not built; explicitly run qmd-build --embed")
    env=local_env(base/"home")
    raw=json.loads(run(["qmd",mode,query,"-c","rskms","--json","-n",str(k)],base,env,timeout=900) or "[]")
    if not isinstance(raw,list):fail("unexpected QMD JSON")
    ids={d["id"]:d for d in docs}; result=[]
    for hit in raw:
        names=[Path(str(hit.get(f,""))).name for f in ("file","path","displayPath")]
        did=next((meta["mapping"][n] for n in names if n in meta["mapping"]),None)
        if did not in ids:fail("QMD result could not be bound to approved corpus")
        if any(x["id"]==did for x in result):continue
        result.append(dict(ids[did],score=hit.get("score"),retrieval="qmd:"+mode))
    return result


def graphify_build(root,cache,m):
    rows=m["code"]; approved=[]
    for row in rows:
        if row.get("approval")!="APPROVED_LOCAL_CODE_GRAPH":continue
        path=str(relpath(row.get("path")))
        if PurePosixPath(path).suffix.lower() not in CODE_SUFFIXES:fail("non-code Graphify input")
        data=pinned_git_bytes(root,row,2*1024*1024)
        approved.append((path,row,data))
    if not approved:fail("no explicitly approved code files")
    if len({p for p,_,_ in approved})!=len(approved):fail("duplicate Graphify paths")
    fp=digest(stable([{"path":p,"ref":r["ref"],"blob":r["blob"]} for p,r,_ in approved]))
    base=cache/"graphify"/fp; stage=base/"corpus"; stage.mkdir(parents=True,exist_ok=True,mode=0o700)
    ready=base/"ready.json"
    for path,row,data in approved:
        target=stage/path;target.parent.mkdir(parents=True,exist_ok=True,mode=0o700);target.write_bytes(data)
    if not ready.exists():
        env=local_env(base/"home")
        run(["graphify","extract",stage,"--code-only","--no-dedup","--no-viz"],base,env,timeout=1200)
    graphpath=stage/"graphify-out/graph.json"
    g=read_json(graphpath)
    if not isinstance(g.get("nodes"),list) or not g["nodes"]:fail("Graphify output missing nodes")
    edges=g.get("edges",g.get("links",[]))
    if not isinstance(edges,list):fail("Graphify output missing edges")
    sources=[{"path":p,"ref":r["ref"],"blob":r["blob"]} for p,r,_ in approved]
    summary={"fingerprint":fp,"nodes":len(g["nodes"]),"edges":len(edges),"source_files":sources,
             "graph_sha256":file_hash(graphpath),"graph_path":str(graphpath),
             "authority":"Navigation-only code AST; no scientific causal claims; separate from ledger"}
    write_json(ready,summary)
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.cwd())
    p.add_argument("--cache-dir",type=Path)
    p.add_argument("--manifest",type=Path)
    p.add_argument("--pdf-root",type=Path)
    p.add_argument("--model-dir",type=Path)
    cmd=p.add_subparsers(dest="cmd",required=True)
    cmd.add_parser("model-prepare")
    cmd.add_parser("pdf-discover")
    cmd.add_parser("pdf-ingest")
    for name in ("build","qmd-build","search","qmd-search","evaluate"):
        a=cmd.add_parser(name)
        a.add_argument("--include-pdf",action="store_true")
        if name in ("search","qmd-search"):
            a.add_argument("query");a.add_argument("-k",type=int,default=5)
            if name=="search":
                a.add_argument("--mode",choices=["lexical","dense","hybrid"],default="hybrid")
                a.add_argument("--scope",choices=["claims","pdf","all"],default="claims")
            else:a.add_argument("--mode",choices=["search","vsearch","query"],default="search")
        if name=="qmd-build":a.add_argument("--embed",action="store_true")
        if name=="evaluate":a.add_argument("--cases",type=Path,required=True)
    cmd.add_parser("graphify-build")
    args=p.parse_args();root=args.root.resolve()
    cache=ensure_cache(root,args.cache_dir)
    modeldir=(args.model_dir or cache/"model").resolve()
    if modeldir.is_relative_to(root):fail("model files must remain outside repository")
    if args.cmd=="model-prepare":out=prepare_model(modeldir)
    elif args.cmd=="pdf-discover":out=discover_pdfs(root)
    else:
        m=approved_manifest(root,args.manifest)
        if args.cmd=="pdf-ingest":
            docs,report=pdf_records(root,cache,m,args.pdf_root,build=True)
            out={"pdfs":report,"passages":len(docs),"claim_ledger_modified":False}
            write_json(cache/"pdf_ingestion_report.json",out)
        elif args.cmd=="graphify-build":out=graphify_build(root,cache,m)
        else:
            docs=checked_ledger(root)
            if args.include_pdf:docs+=pdf_records(root,cache,m,args.pdf_root,build=args.cmd=="build")[0]
            if args.cmd=="qmd-build":out=qmd_build(cache,docs,args.embed)
            elif args.cmd=="qmd-search":out=qmd_search(cache,docs,args.query,args.k,args.mode)
            elif args.cmd=="search" and args.mode=="lexical":out=retrieve(args.query,docs,None,None,"lexical",args.k,args.scope)
            else:
                model=E5(modeldir)
                if args.cmd=="build":out=build_index(docs,cache,model)
                else:
                    idx=load_index(docs,cache,model)
                    if args.cmd=="search":out=retrieve(args.query,docs,idx,model,args.mode,args.k,args.scope)
                    else:out=evaluate(docs,idx,model,read_json(args.cases))
    print(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False))


if __name__=="__main__":
    main()

#!/usr/bin/env python3
"""Repository-native knowledge lifecycle for this template; no automatic scientific claims."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STATE = "knowledge/registry/project_state.json"
LOCK = "knowledge/registry/engine_lock.json"
LEDGER = "knowledge/ledger.json"
VENDOR = "scripts/knowledge/rskms"
CLI = VENDOR + "/src/cli.cjs"
WIKI = "knowledge/wiki/CURRENT_CLAIMS.md"
GRAPH = "knowledge/graph/graph.json"
BENCH = "knowledge/evals/cases.json"
APPROVALS = "knowledge/advanced/approved_sources.json"
SHA = re.compile(r"[0-9a-f]{40}\Z")
NOTE = re.compile(r"knowledge/history/NO_DELTA_[A-Za-z0-9_.-]+\.md\Z")
VENDOR_PATHS = {
    "src/core.cjs", "src/cli.cjs", "test/core.test.cjs", "test/cli.integration.cjs",
    "package.json", "schema/ledger.schema.json", "docs/PROTOCOL.md", "advanced/rskms.py",
    "advanced/requirements.txt", "advanced/approved_sources.json", "advanced/README.md",
    "advanced/test_advanced.py", "advanced/smoke.py",
}
UPSTREAM = "https://github.com/LCGaoZzz/Repository-native-Scientific-Knowledge-Memory-System"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(root, path):
    return json.loads((root / path).read_text(encoding="utf-8"))


def atomic_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".rskms-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def write_json(root, path, value):
    atomic_text(root / path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def run(root, *args, check=True):
    return subprocess.run([str(x) for x in args], cwd=root, capture_output=True,
                          encoding="utf-8", check=check, timeout=180)


def git(root, *args):
    return run(root, "git", "-C", root, *args).stdout


def cli(root, *args):
    env = dict(os.environ, RSKMS_ROOT=str(root))
    result = subprocess.run(["node", str(root / CLI), *map(str, args)], cwd=root, env=env,
                            capture_output=True, encoding="utf-8", timeout=180)
    if result.returncode:
        raise ValueError("RSKMS command failed: " + result.stderr.strip()[:1000] + "\n" + result.stdout.strip()[:1000])
    return result.stdout


def safe_file(root, rel):
    require(isinstance(rel, str) and "\\" not in rel and "\x00" not in rel, "unsafe path")
    p = PurePosixPath(rel)
    require(not p.is_absolute() and str(p) == rel and all(x not in (".", "..", ".git") for x in p.parts), "unsafe path")
    f = root / rel
    require(f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(root.resolve()), "missing/unsafe file: " + rel)
    return f


def blob_hash(path):
    b = path.read_bytes()
    return hashlib.sha1(("blob " + str(len(b)) + "\0").encode("ascii") + b).hexdigest()


def verify_lock(root):
    lock = read(root, LOCK)
    require(lock.get("schema_version") == 1 and lock.get("repository") == UPSTREAM
            and SHA.fullmatch(str(lock.get("commit"))), "invalid upstream engine lock")
    entries = lock.get("files", [])
    require(isinstance(entries, list) and len(entries) == len(VENDOR_PATHS), "engine lock incomplete")
    require({x.get("upstream_path") for x in entries} == VENDOR_PATHS, "engine file allowlist mismatch")
    for e in entries:
        rel = VENDOR + "/" + e["upstream_path"]
        require(e.get("path") == rel and SHA.fullmatch(str(e.get("git_blob"))), "invalid locked path or hash")
        require(blob_hash(safe_file(root, rel)) == e["git_blob"], "engine lock hash mismatch: " + rel)
    return lock


def actual_research(root):
    """Conservative detection of real project paths/registry rows, not science inference."""
    out = []
    phases = root / "phases"
    if phases.exists():
        out.extend(p.relative_to(root).as_posix() for p in phases.iterdir() if p.is_dir() and p.name != "_template")
    manifests = root / "manifests"
    if manifests.exists():
        for p in manifests.glob("*.tsv"):
            lines = p.read_text(encoding="utf-8-sig").splitlines()
            if any(line.strip() for line in lines[1:]):
                out.append(p.relative_to(root).as_posix())
    ref = root / "ref-article"
    if ref.exists():
        out.extend(p.relative_to(root).as_posix() for p in ref.rglob("*")
                   if p.is_file() and p.relative_to(ref).as_posix() not in {"README.md", "REFERENCE_TEMPLATE.md"})
    for name in ("REPORTING_ENTRY.md", "REVISIONS.md"):
        if (root / name).exists():
            out.append(name)
    return sorted(set(out))


def current_state(root):
    state = read(root, STATE)
    require(state.get("schema_version") == 1 and state.get("status") in {"TEMPLATE_ONLY", "INITIALIZED"}, "invalid project state")
    return state


def require_git(root):
    require(Path(git(root, "rev-parse", "--show-toplevel").strip()).resolve() == root.resolve(), "must use actual project Git root")
    return git(root, "rev-parse", "HEAD").strip()


def require_ancestor(root, ref):
    require(isinstance(ref, str) and SHA.fullmatch(ref), "expected full Git SHA")
    require(git(root, "rev-parse", "--verify", ref + "^{commit}").strip() == ref, "source is not an exact commit")
    require(run(root, "git", "merge-base", "--is-ancestor", ref, "HEAD", check=False).returncode == 0,
            "evidence commit is not in project HEAD ancestry; preserve source commits (no squash/rebase): " + ref)


def validate_benchmark(root, ledger):
    spec = read(root, BENCH)
    cases = spec.get("cases")
    require(isinstance(cases, list) and isinstance(spec.get("baseline_sources"), list), "invalid benchmark structure")
    require(isinstance(spec.get("k"), int) and 1 <= spec["k"] <= 100, "invalid benchmark k")
    sources = {s["id"] for s in ledger["sources"]}
    claims = {c["id"] for c in ledger["claims"]}
    require(set(spec["baseline_sources"]) <= sources, "unknown benchmark baseline source")
    seen = set()
    for c in cases:
        require(isinstance(c.get("id"), str) and c["id"] not in seen and isinstance(c.get("query"), str) and c["query"].strip(), "invalid benchmark question")
        seen.add(c["id"])
        require(isinstance(c.get("expected_claims"), list) and c["expected_claims"] and set(c["expected_claims"]) <= claims, "invalid expected claim IDs")
        require(isinstance(c.get("expected_sources"), list) and c["expected_sources"] and set(c["expected_sources"]) <= sources, "invalid expected source IDs")
    return len(cases)


def validate_approvals(root):
    m = read(root, APPROVALS)
    require(m.get("schema_version") == 1 and isinstance(m.get("pdfs"), list) and isinstance(m.get("code"), list), "invalid advanced approval manifest")
    return m


def read_base(root, base, path):
    # A missing path at the base is different from a malformed or unreadable file.
    if not git(root, "ls-tree", base, "--", path).strip():
        return None
    return git(root, "show", base + ":" + path)


def watched(path):
    return ((path.startswith("phases/") and not path.startswith("phases/_template/") and
             path not in {"phases/README.md", "phases/PHASE_LIFECYCLE.md"})
            or path.startswith("manifests/") and path != "manifests/README.md"
            or path.startswith("ref-article/") and path not in {"ref-article/README.md", "ref-article/REFERENCE_TEMPLATE.md"}
            or path in {"REVISIONS.md", "REPORTING_ENTRY.md", "docs/SCIENTIFIC_DESIGN.md", "config/project.yaml", APPROVALS}
            or path.startswith(("analysis/", "src/", "notebooks/", "results_public/"))
            or path.startswith("scripts/") and not path.startswith("scripts/knowledge/")
               and path not in {"scripts/README.md", "scripts/init_phase.py", "scripts/validate_repo.py",
                                "scripts/knowledge_manager.py", "scripts/publish_github.sh"})


def changed_paths(root, base):
    require_ancestor(root, base)
    return sorted(set(git(root, "diff", "--no-renames", "--name-only", "-z", base, "HEAD").strip("\0").split("\0")) - {""})


def research_changes(root, base):
    return [p for p in changed_paths(root, base) if watched(p)]


def note_coverage(root, base, changed):
    covered = set()
    for rel in changed:
        if not NOTE.fullmatch(rel) or read_base(root, base, rel) is not None or not (root / rel).is_file():
            continue
        txt = safe_file(root, rel).read_text(encoding="utf-8")
        if "## Changed research paths\n" not in txt or "\n## Reason\n" not in txt:
            continue
        paths, reason = txt.split("## Changed research paths\n", 1)[1].split("\n## Reason\n", 1)
        if len(reason.strip()) < 12:
            continue
        covered.update(line[3:-1] for line in paths.splitlines() if line.startswith("- \x60") and line.endswith("\x60"))
    return covered


def initialize(root, project, mode):
    root = root.resolve()
    verify_lock(root)
    state = current_state(root)
    require(state["status"] == "TEMPLATE_ONLY" and not (root / LEDGER).exists(), "already initialized; never replace ledger")
    require(not (root / WIKI).exists() and not (root / GRAPH).exists(), "generated views already exist; inspect before migration")
    require(project.strip() and len(project) <= 200 and "\n" not in project and "\r" not in project
            and project.strip() not in {"TODO_PROJECT_NAME", "Bioinformatics-Research-Template"}, "real project name required")
    base = require_git(root)
    require(SHA.fullmatch(base), "Git SHA-1 repository required by current RSKMS")
    require(not git(root, "status", "--porcelain", "--untracked-files=all").strip(), "commit the target scaffold and metadata first; initialize on clean Git tree")
    existing = actual_research(root)
    require(mode == "migrate" or not existing, "existing research detected; use explicit migrate mode, preserve existing evidence")
    # The upstream init command anchors to the actual target repository's HEAD.
    cli(root, "init", project.strip())
    status = {"schema_version":1,"status":"INITIALIZED","project":project.strip(),"baseline":base,"mode":mode,
              "coverage":"EMPTY_NEW_PROJECT" if mode == "new" else "MIGRATION_REVIEW_REQUIRED"}
    write_json(root, STATE, status)
    refresh(root)
    atomic_text(root / "knowledge/CURRENT_STATE.md",
                "# Project knowledge status\n\n"
                + "Project: " + project.strip() + "\n\nBaseline: " + base + "\n\n"
                + ("No scientific records compiled yet. Register only real evidence as work progresses.\n"
                   if mode == "new" else "MIGRATION_REVIEW_REQUIRED: existing evidence has not yet been compiled. Inventory and review original artifacts without altering them.\n")
                + "\nCURRENT denotes version status, not scientific acceptance. Unknown is not zero.\n")
    # Keep any older notes; initialization is not a scientific event.
    history = root / "knowledge/history/CHANGELOG.md"
    previous = history.read_text(encoding="utf-8").rstrip()
    atomic_text(history, previous + "\n\n## Project bootstrap\n\nMode: " + mode + ". Baseline: " + base
                + ". Empty ledger initialized; no research execution, imported claims or human approval asserted.\n")
    return status


def refresh(root):
    root = root.resolve()
    verify_lock(root)
    state = current_state(root)
    require(state["status"] == "INITIALIZED", "initialize project knowledge first")
    l = read(root, LEDGER)
    require(l["project"] == state["project"] and l["baseline"] == state["baseline"], "ledger/state identity mismatch")
    cli(root, "validate")
    atomic_text(root / WIKI, cli(root, "render"))
    atomic_text(root / GRAPH, cli(root, "graph"))


def check(root=ROOT, base=None, template_only=False):
    root = root.resolve()
    lock = verify_lock(root)
    state = current_state(root)
    m = validate_approvals(root)
    if base is not None:
        require_git(root)
        require_ancestor(root, base)
    if state["status"] == "TEMPLATE_ONLY":
        require(all(state.get(k) is None for k in ("project","baseline","mode")) and state.get("coverage") == "NOT_INITIALIZED", "invalid template-only state")
        require(not any((root / p).exists() for p in (LEDGER,WIKI,GRAPH)), "uninitialized template must not have project ledger/views")
        require(not actual_research(root), "real project assets present but RSKMS not initialized; initialize/migrate before research PR")
        require(not m["pdfs"] and not m["code"], "template must not contain approved project PDF/code sources")
        require(not read(root, BENCH)["cases"] and not read(root, BENCH)["baseline_sources"], "template must not contain project benchmark")
        if base is not None:
            require(read_base(root, base, LEDGER) is None, "cannot revert an initialized ledger to template-only")
        if template_only:
            require("TODO_PROJECT_NAME" in (root/"config/project.yaml").read_text() and "TODO_PROJECT_OWNER" in (root/"config/project.yaml").read_text(), "not pristine generic metadata; do not publish a project")
        return {"status":"TEMPLATE_ONLY","engine_files":len(lock["files"]),"ledger":"NOT_INITIALIZED","benchmark":"NOT_CONFIGURED"}
    require(not template_only, "refusing to publish initialized project as public template")
    require_git(root)
    l = read(root, LEDGER)
    require(l.get("project") == state.get("project") and l.get("baseline") == state.get("baseline"), "ledger/state identity mismatch")
    require(state.get("mode") in {"new","migrate"} and state.get("coverage") in {"EMPTY_NEW_PROJECT","MIGRATION_REVIEW_REQUIRED"}, "invalid bootstrap metadata")
    require_ancestor(root, l["baseline"])
    for ref in sorted({s["ref"] for s in l["sources"]}):
        require_ancestor(root, ref)
    v = json.loads(cli(root, "validate"))
    require(not v["errors"], "canonical validation errors")
    for path, cmd in ((WIKI,"render"),(GRAPH,"graph")):
        require(safe_file(root,path).read_bytes() == cli(root,cmd).encode("utf-8"), "generated view missing/stale: " + path)
    n = validate_benchmark(root,l)
    if base is not None:
        old_text = read_base(root,base,LEDGER)
        old_state_text = read_base(root,base,STATE)
        if old_text is not None:
            old = json.loads(old_text)
            require(old_state_text is not None and json.loads(old_state_text) == state, "initialized project identity/bootstrap metadata is immutable")
        else:
            old = {"sources":[],"claims":[],"conflicts":[]}
        cli(root, "gate", base)
        changes = changed_paths(root,base)
        # Stronger than a simple path-existence check: a NEW note covers actual changed paths.
        research = [p for p in changes if watched(p)]
        grew = len(l["claims"]) > len(old["claims"]) or len(l["conflicts"]) > len(old["conflicts"])
        if research and not grew:
            missing = set(research) - note_coverage(root,base,changes)
            require(not missing, "research change needs claim/conflict delta or new NO_DELTA note covering: " + ", ".join(sorted(missing)))
        # Do not silently replace a previously committed return file.
        for path in research:
            if re.match(r"^phases/[^/]+/03_returns/R[0-9]+(?:[^/]*)/",path,re.I):
                require(not git(root,"ls-tree",base,"--",path).strip(),
                        "prior returned artifact changed; add a new correction return instead: " + path)
    return {"status":"INITIALIZED","mode":state["mode"],"engine_files":len(lock["files"]),
            "claims":len(l["claims"]),"sources":len(l["sources"]),"conflicts":len(l["conflicts"]),
            "warnings":len(v["warnings"]),"benchmark":"CONFIGURED" if n else "NOT_CONFIGURED","benchmark_questions":n}


def no_delta(root, base, task_id, reason):
    root = root.resolve()
    require(re.fullmatch(r"[A-Za-z0-9_.-]{1,80}",task_id), "invalid unique task ID")
    require(len(reason.strip()) >= 12, "provide substantive reason, not an empty attestation")
    require(current_state(root)["status"] == "INITIALIZED", "initialize knowledge first")
    paths = research_changes(root,base)
    require(paths,"no watched committed research paths changed")
    rel = "knowledge/history/NO_DELTA_" + task_id + ".md"
    path = root / rel
    require(not path.exists() and read_base(root,base,rel) is None, "NO_DELTA note must be new for this task")
    with path.open("x",encoding="utf-8",newline="\n") as f:
        f.write("# No knowledge delta — review required\n\nBase commit: " + base +
                "\n\n## Changed research paths\n" +
                "\n".join("- \x60"+p+"\x60" for p in paths) +
                "\n\n## Reason\n" + reason.strip() + "\n\nHuman review of this explanation remains required.\n")
    return rel


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    sub = p.add_subparsers(dest="cmd",required=True)
    init = sub.add_parser("init")
    init.add_argument("--project",required=True)
    init.add_argument("--mode",choices=["new","migrate"],required=True)
    sub.add_parser("refresh")
    chk = sub.add_parser("check")
    chk.add_argument("--base")
    chk.add_argument("--template-only",action="store_true")
    note = sub.add_parser("no-delta")
    note.add_argument("--base",required=True);note.add_argument("--id",required=True);note.add_argument("--reason",required=True)
    args=p.parse_args()
    try:
        if args.cmd=="init": out=initialize(args.root,args.project,args.mode)
        elif args.cmd=="refresh": refresh(args.root);out={"views":"REGENERATED"}
        elif args.cmd=="no-delta":out={"note":no_delta(args.root,args.base,args.id,args.reason),"review":"REVIEW_REQUIRED"}
        else:out=check(args.root,args.base,args.template_only)
        print(json.dumps(out,ensure_ascii=False,indent=2))
        return 0
    except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as e:
        print("Knowledge check failed: "+str(e),file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())

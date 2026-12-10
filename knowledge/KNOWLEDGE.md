# Repository-native scientific knowledge (RSKMS)

Read [AGENTS.md](../AGENTS.md), [data policy](../docs/DATA_POLICY.md), [phase lifecycle](../phases/PHASE_LIFECYCLE.md) and [update protocol](UPDATE_PROTOCOL.md) first.

This template ships an **empty, uninitialized** knowledge scaffold. It does not contain a project ledger, scientific claims, reference papers, vectors, real data or scores. After initializing the actual target Git repository:

- `knowledge/ledger.json`: canonical append-only claims, evidence sources and conflicts.
- [CURRENT_STATE.md](CURRENT_STATE.md): concise project handoff and coverage limitations.
- `wiki/CURRENT_CLAIMS.md` and `graph/graph.json`: generated current evidence and claim graph; never independently edit.
- [literature/INDEX.md](literature/INDEX.md): bibliography and review coverage.
- [registry/project_state.json](registry/project_state.json): actual project identity, initial commit and bootstrap mode.
- [registry/engine_lock.json](registry/engine_lock.json): pinned public upstream and exact vendored file hashes.
- [evals/cases.json](evals/cases.json): empty until actual questions and expected evidence are established.
- [Advanced local retrieval](advanced/README.md): optional E5, QMD, Graphify and authorized PDF ingestion.

## First initialization (target repository only)
Commit the copied scaffold and truthful project metadata in the target Git repository; then run:

```bash
python scripts/knowledge_manager.py init --project "ACTUAL PROJECT NAME" --mode new
python scripts/knowledge_manager.py check
```

For an existing research project install the knowledge scaffold non-destructively, commit it, and use `--mode migrate`; it creates an empty ledger marked MIGRATION_REVIEW_REQUIRED. Inventory, curate and verify real existing evidence in subsequent commits. The initialization baseline is the target's own commit, not a template or engine SHA. Do not initialize this public template itself.

## Retrieval
```bash
node scripts/knowledge/rskms/src/cli.cjs search "research question"
node scripts/knowledge/rskms/src/cli.cjs search "older conclusion" --history
node scripts/knowledge/rskms/src/cli.cjs source-search "original report"
node scripts/knowledge/rskms/src/cli.cjs neighbors "entity"
```

Read evidence source path, immutable commit/blob, anchor, scope, review and limitations. Current means not superseded; it never means accepted science. Raw-source search may expose historical material. If a client cannot run Node, it may read the ledger/Wiki directly but must explicitly report unrun checks.

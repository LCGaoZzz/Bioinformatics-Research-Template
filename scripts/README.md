# Local utilities

- `python scripts/init_phase.py --id phase-01 --title "..."` — create a planned phase with `NOT_EXECUTED` status; do not create real results.
- `python scripts/validate_repo.py` — check required files, internal Markdown links, phase index consistency, large/native file patterns and obvious credentials.
- `python -m unittest discover -s tests -v` — test template scaffolding.
- `bash scripts/publish_github.sh LCGaoZzz bioinformatics-research-template` — **optional** one-time GitHub CLI publisher from an extracted, clean folder with no `.git` history. Requires local `gh` authentication and explicit `PUBLIC` confirmation.

The validator is heuristic. A passing check cannot replace manual privacy, licensing or scientific review.

## RSKMS commands

- `python scripts/knowledge_manager.py init --project "Actual name" --mode new` — one-time target-local initialization after real commit; explicit migrate mode for existing projects.
- `python scripts/knowledge_manager.py check` — verify engine lock, project identity, source ancestry, ledger and views.
- `python scripts/knowledge_manager.py refresh` — regenerate Wiki and graph from validated ledger.
- `python scripts/knowledge_manager.py no-delta --base BASE_COMMIT --id TASK_ID --reason "actual explanation"` — fresh path-scoped explanation after a committed research change.
- `python scripts/knowledge_manager.py check --base BASE_COMMIT` — after committing, validate append-only knowledge and return history.
- `node scripts/knowledge/rskms/src/cli.cjs search "question"` — current knowledge retrieval. Advanced tools in [manual](../knowledge/advanced/README.md).

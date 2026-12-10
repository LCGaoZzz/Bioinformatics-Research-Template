# Scientific knowledge update protocol

Existing scientific design, data-use policy, human review and immutable-return rules take priority. See [upstream protocol](../scripts/knowledge/rskms/docs/PROTOCOL.md) and [knowledge entry](KNOWLEDGE.md).

## Before a task
Read current knowledge and original sources relevant to the question. Distinguish project evidence, literature, hypothesis, methods, decisions, failed/missing/negative results and review status. New projects have no claims until there is actual evidence. Existing projects must register actual source versions and import current/historical records, including contradictions; do not pretend migration is complete based on an empty ledger.

## After a task
1. Save only actual authorized scientific records under the correct design/campaign/return directories. Commit evidence on the PR branch first; record the full commit SHA and file blob SHA. Never overwrite old returns. For literature, a permitted short reference note can be the Git evidence source; preserve PDF DOI/page/hash and review limits, not full text.
2. Create a delta JSON with arrays `sources`, `claims`, `conflicts`. Register source with stable ID, repo-relative path, exact commit and blob, title and `REPO_METADATA_APPROVED` only after checking permissions. Every claim has ID, subject, predicate, precise scope, object, statement, kind, review, tags, limitations, evidence with exact source anchor and role, supersedes; revisions add reason and retain previous IDs. See the [schema](../scripts/knowledge/rskms/schema/ledger.schema.json). Use consistent subject/predicate/scope keys; unresolved conflicts are explicit, not silently adjudicated. Human-reported is not ACCEPTED.
3. Apply and regenerate:
```bash
node scripts/knowledge/rskms/src/cli.cjs apply path/to/delta.json
python scripts/knowledge_manager.py refresh
python scripts/knowledge_manager.py check
```
4. Update [CURRENT_STATE.md](CURRENT_STATE.md), [knowledge history](history/CHANGELOG.md), literature and actual project phase/run registries. Knowledge source versions, ledger and generated views belong in the same PR as the source commit. Do not mutate old ledger rows or change scientific approval.
5. If no claim/conflict changes, generate a NEW task-specific explanation after committing the actual watched-path change (including a design-only change):
```bash
python scripts/knowledge_manager.py no-delta --base BASE_COMMIT --id UNIQUE_TASK --reason "Explain why this change creates no scientific knowledge."
```
Then commit that note. A note must cover actual changed paths and still requires human review; not a blanket exemption. A source-only increment is not a claim change.
6. Run `python scripts/validate_repo.py`, `python -m unittest discover -s tests -v`, core tests, and after commits `python scripts/knowledge_manager.py check --base BASE_COMMIT`. Use the actual PR base SHA. Gate verifies old ledger prefix, required views, evidence and Git ancestry, and claim/conflict delta or fresh path-covering explanation. It rejects edits of preexisting returned files. It cannot verify semantic completeness, truth, or rights.
7. **Merge using a normal merge commit (or a true fast-forward that preserves exact commits). Do not squash/rebase PRs containing pinned evidence commits or the bootstrap baseline.** Their IDs must remain reachable in target main. Use full Git history in CI and downstream clones. Re-anchoring is a reviewed append-only revision, not a rewrite of history.
8. Rebuild optional indexes on changes to ledger/approved corpus. Old fingerprints must not be used. Run a frozen, nonempty benchmark only when registered; report NOT_CONFIGURED otherwise. Use independent held-out questions for strong performance claims. No synthetic fixture numbers are real project results.

## Data boundary
Full text, embeddings, model weights, QMD DBs, generated Graphify overlays and cache files must stay outside Git. Use explicit source-level authorization and approved execution environment; never send private content to public upstream or remote model APIs. The ledger and generated views may contain private research: their publication requires the same review as original outputs.

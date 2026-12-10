# Return-to-GitHub instructions

Return only after **actual authorized execution**. Assign a unique `Rxxx` and open a focused PR.

1. Verify the frozen design, actual run ID, environment, input identities/hashes, commands, and permissions.
2. Create `03_returns/Rxxx/` with `README.md`, `METHODS.md`, `RESULTS.md`, `AUDIT.md`, `DOWNSTREAM_HANDOFF.md`, `DATA_PATHS.tsv`, `RUN_MANIFEST.json` and applicable allowed figures/tables. A missing deliverable must be marked `NOT_AVAILABLE` with reason, not fabricated.
3. Record successes, failures, exclusions, tested denominators, uncertainties and unresolved decisions. Separate verification of file bytes from scientific review.
4. Register controlled large outputs only by authorized safe alias, hash, schema, and retrieval instructions; never commit restricted objects.
5. Update `phases/PHASE_INDEX.tsv` and `manifests/RUN_INDEX.tsv` to the **actual** status. `RETURNED` does not imply `ACCEPTED`.
6. Run local checks; create a PR including changed paths, outputs, warnings, limitations, approvals and impact on earlier returns.
7. Never overwrite older `Rxxx` files. Correct through a new return and explicit `SUPERSEDES` record.

## Knowledge return (mandatory)

Commit the real, authorized source return on the PR branch first. Then use the repository RSKMS protocol to append evidence-backed claims, sources, conflicts and revisions, refresh generated Wiki/graph and synchronize CURRENT_STATE, history and real indices. If no knowledge changes, create a fresh NO_DELTA note covering the actual paths changed. Run the knowledge gate against the actual PR base after committing. Preserve source commit IDs by merge commit/fast-forward; never squash or rebase the pinned evidence. Report technical checks and independent human scientific review separately.

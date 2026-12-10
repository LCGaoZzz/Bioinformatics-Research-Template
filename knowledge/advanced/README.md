# Optional advanced RSKMS in a research project

The vendored [upstream advanced manual](../../scripts/knowledge/rskms/advanced/README.md) is the detailed reference. Core operation needs Git + Node.js 20+; Python 3.12 is recommended for advanced, Node.js 22+ for QMD. No model, external service, dependency installation or PDF extraction is required to initialize a project. The [approval manifest](approved_sources.json) is empty by default; no project data are implicitly authorized.

From an initialized project's root:
```bash
python -m pip install -r scripts/knowledge/rskms/advanced/requirements.txt
python scripts/knowledge/rskms/advanced/rskms.py model-prepare
python scripts/knowledge/rskms/advanced/rskms.py build
python scripts/knowledge/rskms/advanced/rskms.py search "scientific question" --mode hybrid
```
E5 model downloads only public pinned weights and verifies SHA-256. Encode/query locally; keep network disabled for private operations after setup. Do not silently substitute lexical retrieval for failed dense search; explicit fallback is fine. Empty/new projects must not claim retrieval performance.

## External adapters
```bash
python -m pip install graphifyy==0.9.129
npm install -g @tobilu/qmd@2.9.0
# First explicitly approve code files in approved_sources.json with actual Git commit/blob IDs.
python scripts/knowledge/rskms/advanced/rskms.py graphify-build
python scripts/knowledge/rskms/advanced/rskms.py qmd-build
python scripts/knowledge/rskms/advanced/rskms.py qmd-search "question" --mode search
```
Graphify local AST overlay (no LLM backend) is code navigation, not a biological graph. QMD indexing and optional local vector models must stay isolated. Approve downloads, prepare models, then disable networking for private runs; do not enable remote providers or user hooks. Installing packages is not evidence of successful project indexing.

## PDF full-text text ingestion
```bash
python scripts/knowledge/rskms/advanced/rskms.py pdf-discover
# Explicitly register licensed/authorized literature or report PDFs in approved_sources.json.
python scripts/knowledge/rskms/advanced/rskms.py --pdf-root /authorized/library pdf-ingest
python scripts/knowledge/rskms/advanced/rskms.py --pdf-root /authorized/library build --include-pdf
python scripts/knowledge/rskms/advanced/rskms.py --pdf-root /authorized/library search "question" --include-pdf --scope pdf
```
Local PDF paths are relative to the approved root; commit/version, actual SHA-256, page/offset, parser and review boundaries must be recorded. Figure PDFs are not papers. Scans/complex layout, tables and math may need other tools and human verification; pypdf is text extraction, not OCR or full scientific understanding. PDF passages are UNREVIEWED_DOCUMENT, not ledger facts.

All caches must live outside the project tree, with restrictive permissions. Public-source setup and synthetic integration tests are distinct from private project processing. Never upload model weights, full text, databases, private generated graphs or raw evidence to upstream.

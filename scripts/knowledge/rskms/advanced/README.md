# Optional advanced retrieval (v0.2 extension)

This extension does not modify the canonical ledger or automatically make scientific claims. Core Node commands remain unchanged. All local cache/index/model files must be outside the project Git tree, in a private directory (0700). Do not stage or share caches. Use Python 3.12, Node 22+ for QMD, Git full history. Install into a reviewed virtual environment:

```sh
python -m pip install -r /path/to/rskms/advanced/requirements.txt
# Optional external packages; use reviewed, isolated environments
python -m pip install graphifyy==0.9.129
npm install -g @tobilu/qmd@2.9.0
```

## Local dense + hybrid
`python /path/to/rskms/advanced/rskms.py --root PROJECT model-prepare` downloads **only public model bytes**, pinned to Xenova/multilingual-e5-small revision 761b726dd34fb83930e26aab4e9ac3899aa1fa78, verifying model/tokenizer SHA-256. Query/passage prefixes, masked mean pooling, normalized 384-dimensional vectors, ONNX CPU inference, 512-token model limit. No remote model calls. Download before working with sensitive data and disconnect networking if required. `build` creates incremental vectors, reuses unchanged text, removes absent/historical records, validates model and corpus fingerprint. `search "question" --mode hybrid -k 5` combines BM25 and cosine rankings by reciprocal rank fusion; `--mode dense` and `--mode lexical` support comparisons. `evaluate --cases knowledge/evals/cases.json` compares lexical/dense/hybrid against the same frozen current claim records. No assumption that hybrid improves every query. High similarity is not evidence, probability or confidence; source anchor and review state remain mandatory.

## PDF ingestion
Use `pdf-discover` to inventory Git PDF metadata without reading PDF contents. It marks figure/archive candidates separately. No discovered path is automatically approved. Copy [approved_sources.json](approved_sources.json) into knowledge/advanced and explicitly register each authorized source. Example (placeholders, **not** actual hashes):
```json
{"schema_version":1,"pdfs":[{"id":"paper-001","title":"Article title","kind":"literature","approval":"APPROVED_LOCAL_TEXT_EXTRACTION","storage":"local","path":"paper.pdf","sha256":"<actual 64-hex SHA256>"}],"code":[]}
```
For committed PDFs use storage=git, path plus immutable ref, blob and SHA-256. External PDFs use --pdf-root /authorized/local/library, relative paths, SHA-256; reject escape/symlinks outside root and changed bytes. Run `pdf-ingest`, then `build --include-pdf`, `search "question" --include-pdf --scope pdf`. Text is page-based, retained locally in hash-identified cache; chunks preserve 1-based page, exact offsets in extracted text, page/chunk hash, parser version. Non-extractable/scanned/encrypted/failed pages do not become factual claims. pypdf extracts machine-readable text; columns, complex tables, math, figure contents, OCR and references require human/layout review. Docling/OCR may be future optional backends; no claim of full visual or table understanding. Full texts/embeddings not checked into Git. Only record approved bibliographic metadata, carefully selected evidence excerpts and reviewed claims in the ledger using core protocol; no automatic PDF-to-claim promotion.

## QMD adapter
`qmd-build` stages **current claims only** (or explicit approved PDF passages via --include-pdf) in a fingerprint-specific directory with isolated HOME/XDG/config; never uses personal collections or update hooks. `qmd-search "question" --mode search` executes actual QMD BM25 CLI and maps JSON results back to the exact current records; unsupported/unmapped output fails closed. `qmd-build --embed` explicitly enables QMD's local vector model download/inference; then use `qmd-search "question" --mode vsearch` or `--mode query`. The default QMD models may be large; keep network off for private use after preparing weights, do not configure remote models. No QMD results replace canonical evidence. RSKMS dense retrieval works independently of QMD. New corpus uses a new isolated index; old indexes may remain in private cache until owner cleans them.

## Graphify adapter
Register code-only paths in manifest with `approval: APPROVED_LOCAL_CODE_GRAPH`, path, ref, blob (full Git SHAs). `graphify-build` copies only explicitly approved pinned code blobs to isolated cache, runs real `GRAPHIFY_BACKEND=none graphify extract ... --code-only --no-dedup --no-viz`, verifies graph.json, records source versions and graph hash. No Graphify LLM backend, no paper/image semantic extraction, no automatic Git hooks or install. Use returned graph_path and Graphify's own query/path commands locally with backend none. Graphify AST graph is a navigation overlay, **not** biological evidence. Do not merge external inferred edges into ledger.

## Failure and review
A source/ledger/model change invalidates corresponding index; rebuild explicitly. No hidden network fallback or automatic claim edits. External packages are third-party code: run in an isolated environment with approved inputs, no secrets, preferably disabled network after downloads. Environment isolation is not a complete OS sandbox. Do not run adapters on an entire restricted repo without authorization. PDF ingestion does not perform OCR. Tests distinguish fixtures, real adapters and project results.

# Evaluation · 18 December 2026

## Reproduce

From the repository root in a fresh Python 3.12 environment, with Chrome installed, run

```sh
python -m pip install -r requirements-test.txt
python rag_engine/encoder.py
python -m pytest -q
PYTHONPATH=. python tests/benchmark.py
python tests/browser.py https://evidlens.vercel.app
```

The browser run rewrites the screenshots. To test a local server, start `PORT=8391 python main.py serve` and omit the browser script's URL. Rebuild the deterministic demo with `python tests/circular.py`. On Windows use the equivalent environment assignments in PowerShell.

## Scope and results

[22 questions and expected page sets and phrases](../tests/questions.json) were written before the first run. Each row contains a question, one-based pages and required substrings. Empty arrays require the exact missing-information response and zero citations. The fixture has four pages and 50 passages. The two rooms are intentional and accommodation is absent. This is a **development regression set**. Ranking was adjusted using these examples. It is small, English-only, and does not estimate general accuracy.

| Check | Observed | Meaning |
|---|---:|---|
| Page Hit Rate@3 | 18/18 | At least one gold page among the first three reranked passages for an answerable question |
| Citation page sets and phrases | 18/18 | All and only expected pages cited, all expected fragments present |
| Unsupported refusals | 4/4 | Accommodation, HR number, World Cup and capital of France |
| Structured overview | 5/5 groups with expected anchor | Date, minimum grade, transcript, amount and offer caveat found. Six recognized eligibility rules |
| Warm median question processing | 2.57 ms | 22 direct calls to the Python ask function after indexing. Excludes network, upload, PDF preview and cold start |
| Additional negative probes | 9/9 | Separate regression test after inspecting failures, excluded from the original 22 |

Measured locally on Apple Silicon, Python 3.12.16, ONNX Runtime 1.26, quantized MiniLM, CPU, batch limit 12. Hit@3 uses passages, so pages can repeat. A four-page corpus makes this an easy page-level metric. Quote containment is also checked against the normalized page for every returned reference. This cannot guarantee that a passage logically answers a question. Conflict questions can consult the full structured overview even if the initial retrieval missed one page. There is no generation-quality score.

## Defects found during development

- Initial page hits were 18/18 but only 16/18 matched answer and citation expectations. “What happens after registration?” selected the heading alone. “Where is the interview?” selected the date. A heading penalty and location cue improved both. Contradictory locations are displayed together.
- “Is the stipend taxable?” returned the amount. Asking about an online interview returned a date. A qualifier check now requires support for recognized details in selected passages. Unknown qualifiers can still slip through. Synonyms outside the small vocabulary can also cause false refusals.
- Physical line breaks truncated a definition in the original study PDF. The parser now joins lowercase continuations. Two columns, tables, unusual typography and headings can still be misread.
- After deletion a remote browser could select a new file before event handlers were ready. The start screen now waits for the database to open.

## Other evidence

The ten pytest cases exercise input and page validation, OCR and encryption errors, overlap, concurrent independent indexing, malformed contexts, ranking order, source containment, rules, lexical fallback and refusals. The pinned test stack produces a Starlette warning about future replacement of the httpx test client. The browser script tests a real sample and a second uploaded file, asks questions, opens evidence, checks a negative answer, compares a profile, reloads a checked task, opens a fresh same-profile tab, inspects retrieval and deletes both workspaces. Width checks cover 390, 800 and 1440 CSS pixels. The first observed public sample load took approximately two seconds including browser interaction. Instance warmth was unknown. This is a single observation.

The original three-page study PDF also produced **3/3 Hit@1** using the local Chroma index and cross-encoder. This separate test has fixed chunk IDs and is valid only for that original fixture. In the CLI environment, run `python main.py ingest`, `python main.py eval --k 1`, and `PYTHONPATH=. python tests/cli_checks.py`. The final command uses a simulated provider to test timeouts, malformed output, bogus references, refusal and exact quote selection. No paid Gemini request was made.

Next evaluation should use held-out notices with independently annotated spans, hard negatives and multiple qualifiers. Report per-field precision, recall, all-source coverage, refusal errors and latency percentiles under load.

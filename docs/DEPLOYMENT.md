# Serving evidlens

Production uses [Vercel Hobby](https://vercel.com/docs/plans/hobby) with GitHub main, no billing changes, external database credentials or paid inference keys. [Open production](https://evidlens.vercel.app/) · [Health](https://evidlens.vercel.app/api/health).

## Rebuild

1. Import the existing Git repository into Vercel. Keep the root at the repository root. Follow the committed `vercel.json` and `.python-version`. The build copies the static UI into public/ and maps API paths to `api/index.py`, which exposes the FastAPI ASGI app. The standard web dependency file excludes PyTorch, Chroma and Gemini.
2. No required secrets. Optional MAX_MB and MAX_PAGES default to 3 and 30. The default [Vercel request limit](https://vercel.com/docs/functions/limitations) is 4.5 MB, so keep uploads smaller. POSTs for text and vectors are separately bounded. The application also caps normalized text at 80,000 characters and 400 passages. Do not configure a public Gemini key. WEB_ENCODER=lexical disables web inference for diagnostics. Redeploy to change modes.
3. The [Python runtime](https://vercel.com/docs/functions/runtimes/python) runs in limited memory. The actual first build enforced a 225 MB optimized function limit and rejected 273.51 MB. The published build uses a smaller runtime, pinned tokenizer dependencies and on-demand weights. On first use the function downloads about 22 MB plus a tokenizer from a fixed Hugging Face revision, checks hashes and reuses those public assets in temporary storage. A missing model results in the visibly labeled lexical path. Retry after a minute and reload the PDF for a fresh index. No answers are precomputed.
4. Only the model is cached on the server. The database is in the browser, so recycling a function does not remove saved tasks. The same tab must keep its key and site data. No persistent volume or schema migration on the host is required. See [record layout](ARCHITECTURE.md).
5. Check the health endpoint, then run the [browser suite](EVALUATION.md). Health alone does not load a model. Require MiniLM status and a real question before declaring a release ready. For rollback, promote a previous known-good Vercel deployment and check a new session. Changing the site origin makes the previous browser database inaccessible.

For another Python host use `HOST=0.0.0.0 PORT=8000 python main.py serve` with the assigned port and HTTPS. Run one worker per memory budget. Use shared throttling at the edge for larger traffic. There is no guarantee of availability on a free plan.

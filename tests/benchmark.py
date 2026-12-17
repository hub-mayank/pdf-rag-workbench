import json
import statistics
import time
from pathlib import Path

from rag_engine.insights import MISSING
from rag_engine.metrics import hit_rate_at_k
from server import Query, ask, sample

if __name__ == "__main__":
    doc = sample()
    print(doc.mode, len(doc.rows), doc.overview.summary)
    cases = json.loads(Path("tests/questions.json").read_text())
    hits = correct = refused = positive = 0
    durations = []
    for question, pages, fragments in cases:
        start = time.perf_counter()
        a = ask(Query(pages=doc.pages, vectors=doc.vectors, question=question))
        durations.append((time.perf_counter() - start) * 1000)
        cited = {doc.rows[j].page for j in a.citations}
        ranked = [doc.rows[r.source].page for r in a.reranked]
        ok = cited == set(pages) and all(t in a.answer for t in fragments)
        if pages:
            positive += 1
            hits += hit_rate_at_k(ranked, pages, 3)
            correct += int(ok)
        else:
            refused += int(a.answer == MISSING and not cited)
        print(
            "OK" if ok else "MISS", question, ranked[:3], a.answer.replace("\n", " / ")
        )
    print(
        f"Hit@3 {hits}/{positive}, exact page set + fragments {correct}/{positive}, refusals {refused}/{len(cases) - positive}, median {statistics.median(durations):.2f} ms"
    )

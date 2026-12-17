"""Page-local evidence. No text produced by a language model enters a citation."""

import re

from pydantic import BaseModel

from .encoder import embed
from .ingestion import PDFDocumentProcessor

MISSING = "Not specified in the document"
GROUPS = {
    "Important dates": r"deadline|last date|(?:\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|\d{1,4}[-/]\d{1,2}[-/]\d{1,4})",
    "Eligibility": r"eligib|cgpa|backlogs?|degree|graduation year|minimum marks|percentage",
    "Required documents": r"documents? required|required documents?|transcript|résumé|resume\b|carry|bring|upload",
    "Financial details": r"stipend|salary|paid\b|fee[s]?\b|inr\b|₹|compensation",
    "Important conditions": r"\bmust\b|mandatory|prohibited|not guaranteed|compulsory|only |shall ",
}


class Passage(BaseModel):
    page: int
    text: str


class Rule(BaseModel):
    field: str
    op: str
    values: list[str]
    source: int


class Task(BaseModel):
    label: str
    source: int


class Overview(BaseModel):
    title: int
    category: str
    summary: list[int]
    groups: dict[str, list[int]]
    conflicts: list[list[int]]
    rules: list[Rule]
    tasks: list[Task]
    suggestions: list[str]


def passages(pages):
    rows = []
    processor = PDFDocumentProcessor()
    for page, text in enumerate(pages, 1):
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
            sentence = processor.sanitize_text(sentence)
            if not sentence:
                continue
            parts = (
                processor.build_chunks(
                    [{"page": page, "text": sentence}], persist=False
                )
                if len(sentence) > 500
                else [{"text": sentence}]
            )
            for part in parts:
                rows.append(Passage(page=page, text=part["text"]))
                if len(rows) > 400:
                    raise ValueError("Too many passages. Try a shorter PDF.")
    return rows


def rules_for(i, t):
    # Reject conditional or qualified clauses that need interpretation.
    if re.search(
        r"\b(if|except|unless|relaxation|not|preferred|waiver|maximum cgpa)\b",
        t,
        re.IGNORECASE,
    ):
        return []
    patterns = [
        (
            "CGPA",
            "min",
            r"(?:minimum|at least|min\.?)\s*cgpa(?:\s+of)?\s*[:=]?\s*(\d+(?:\.\d+)?)",
        ),
        ("CGPA", "min", r"(?:minimum|at least)\s*(\d+(?:\.\d+)?)\s*cgpa"),
        ("CGPA", "min", r"cgpa\s*(?:>=|≥|of at least|minimum)\s*(\d+(?:\.\d+)?)"),
        (
            "Percentage",
            "min",
            r"(?:minimum|at least)\s*(?:percentage\s*:?\s*)?(\d+(?:\.\d+)?)\s*%",
        ),
        (
            "Active backlogs",
            "max",
            r"(no|zero|0|(?:at most |maximum )\d+) active backlog",
        ),
        (
            "Graduation year",
            "one",
            r"(?:graduation year|batch of)\s*:?\s*(20\d\d)\b(?!\s*(?:or|/|, ?20))",
        ),
        (
            "Academic year",
            "one",
            r"\bonly (first|second|third|fourth|1st|2nd|3rd|4th)[ -]year",
        ),
        ("Degree", "one", r"^eligible degrees?\s*:\s*(.+)"),
        ("Branch", "one", r"^eligible branch(?:es)?\s*:\s*(.+)"),
    ]
    out = []
    for field, op, pat in patterns:
        match = re.search(pat, t, re.IGNORECASE)
        if not match:
            continue
        if field == "CGPA" and (
            "cgpa" not in t.lower() or "%" in t or ">" in t.replace(">=", "")
        ):
            continue
        value = match[1].strip().rstrip(".")
        if field == "Active backlogs":
            value = re.sub(r"\D", "", value) or "0"
        if field == "Academic year":
            value = (
                str(1 + ["first", "second", "third", "fourth"].index(value.lower()))
                if not value[0].isdigit()
                else value[0]
            )
        values = re.split(r"\s*(?:,|/|\bor\b|\band\b)\s*", value, flags=re.IGNORECASE)
        out.append(Rule(field=field, op=op, values=[v for v in values if v], source=i))
    return out


def compare(rules, profile):
    results = []
    for r in rules:
        v = profile.get(r.field, "").strip()

        def norm(x):
            return re.sub(r"[\s.]", "", x).casefold()

        verdict = "More information needed"
        if any(s.field == r.field and s.values != r.values for s in rules):
            verdict = "Conflicting information"
        elif v:
            if r.op == "one":
                ok = norm(v) in {norm(x) for x in r.values}
            else:
                if (
                    not re.fullmatch(r"\d+(?:\.\d+)?", v)
                    or float(v) > (10 if r.field == "CGPA" else 100)
                    or (r.op == "max" and not v.isdigit())
                ):
                    raise ValueError("Check your numeric inputs.")
                ok = (
                    float(v) >= float(r.values[0])
                    if r.op == "min"
                    else float(v) <= float(r.values[0])
                )
            verdict = "Meets requirement" if ok else "Does not meet requirement"
        results.append({"source": r.source, "field": r.field, "verdict": verdict})
    return results


def overview(rows, vectors):
    def find(pattern):
        return [
            i for i, s in enumerate(rows) if re.search(pattern, s.text, re.IGNORECASE)
        ]

    groups = {k: find(p)[:15] for k, p in GROUPS.items()}
    rules = [r for i, s in enumerate(rows) for r in rules_for(i, s.text)]
    conflicts = []
    for pattern in [
        r"interview venue\b",
        r"(?:application deadline|last date to apply).*\d",
        r"minimum cgpa.*\d",
        r"monthly stipend.*\d",
    ]:
        hits = find(pattern)
        if len({rows[i].text.casefold() for i in hits}) > 1:
            conflicts.append(hits[:6])
    for r in rules:
        hits = [s.source for s in rules if r.field == s.field]
        if (
            len({tuple(s.values) for s in rules if r.field == s.field}) > 1
            and hits not in conflicts
        ):
            conflicts.append(hits)
    tasks = []
    for pattern, label in [
        (GROUPS["Eligibility"], "Check your qualifications"),
        (r"required documents|transcript|resume|résumé", "Prepare the listed files"),
        (
            r"register|apply online|submit|complete the form",
            "Complete the application steps",
        ),
        (r"(deadline|last date).*\d", "Submit before the stated deadline"),
        (r"coding test.*\d", "Set a reminder for the test"),
        (r"bring|must carry", "Pack the required items"),
    ]:
        hits = find(pattern)
        if hits:
            tasks.append(Task(label=label, source=hits[0]))
    if conflicts:
        tasks.append(
            Task(
                label="Confirm conflicting instructions with the issuer",
                source=conflicts[0][0],
            )
        )
    if not tasks:
        tasks.append(Task(label="Review the source before acting", source=0))
    title = (find(r"placement circular|internship notice|policy notice") or [0])[0]
    body = [i for i, s in enumerate(rows) if len(s.text) > 35 and not s.text.isupper()]
    if vectors is not None and body:
        centre = vectors[body].mean(0)
        body = sorted(
            body, key=lambda i: float(vectors[i] @ centre) + 0.4 / (1 + i), reverse=True
        )
    summary = list(
        dict.fromkeys(
            [
                next(
                    (
                        i
                        for i, s in enumerate(rows)
                        if len(s.text) > 35 and not s.text.isupper()
                    ),
                    title,
                )
            ]
            + body
        )
    )[:2]
    suggestions = [
        q
        for p, q in [
            (r"deadline|last date", "What is the application deadline?"),
            (r"cgpa", "What is the minimum CGPA?"),
            (r"stipend", "Is there a stipend?"),
            (r"required documents", "Which documents are required?"),
            (r"after registration", "What happens after registration?"),
        ]
        if find(p)
    ]
    if conflicts:
        suggestions.append("Are there conflicting instructions?")
    category = next(
        (
            k
            for k, p in [
                ("Recruitment", r"placement|internship|hiring"),
                ("Academic", r"semester|syllabus|exam"),
                ("Policy", r"\bpolicy\b"),
            ]
            if find(p)
        ),
        "General PDF",
    )
    return Overview(
        title=title,
        category=category,
        summary=summary,
        groups=groups,
        rules=rules,
        conflicts=conflicts,
        tasks=tasks,
        suggestions=suggestions or ["What is this document about?"],
    )


STOP = set(
    "the a an about how what much is are there who do does will me can i be my of to it in at on for this which and with have after per any where when by please tell from get we they".split()
)
ALIASES = {
    "paid": "stipend",
    "pay": "stipend",
    "salary": "stipend",
    "compensation": "stipend",
    "close": "deadline",
    "closes": "deadline",
    "due": "deadline",
    "branches": "branch",
    "interviews": "interview",
    "documents": "document",
    "applications": "application",
    "backlogs": "backlog",
    "eligibility": "eligible",
    "published": "publish",
    "3rd": "third",
    "grades": "cgpa",
    "fees": "fee",
    "taxable": "tax",
    "taxes": "tax",
    "cost": "fee",
    "remote": "online",
    "laptops": "laptop",
    "lodging": "accommodation",
    "housing": "accommodation",
    "hostel": "accommodation",
    "register": "registration",
    "monthly": "month",
    "venue": "location",
}


def tokens(t):
    return {
        ALIASES.get(w, w) for w in re.findall(r"\w+", t.casefold()) if w not in STOP
    }


# Topic overlap alone does not establish a requested qualifier. In particular,
# a sentence about interview timing cannot establish whether it is online.
FACETS = set(
    "fee tax laptop accommodation travel online offline hybrid transport relocation bonus insurance extension age address phone refund deadline stipend cgpa percentage backlog interview branch degree document visa dress equipment overtime weekend".split()
)


class Rank(BaseModel):
    source: int
    similarity: float
    score: float


class Answer(BaseModel):
    mode: str
    answer: str
    citations: list[int]
    candidates: list[Rank]
    reranked: list[Rank]


def answer(rows, vectors, q):
    query = embed([q]) if vectors is not None else None
    semantic = query is not None
    words = tokens(q)
    ranks = []
    for i, s in enumerate(rows):
        terms = tokens(s.text)
        shared = len(words & terms)
        overlap = shared / max(1, len(words))
        sim = (
            float(vectors[i] @ query[0])
            if semantic
            else shared / max(1, (len(terms) * len(words)) ** 0.5)
        )
        score = (
            sim
            + 0.52 * overlap
            + 0.12 * bool(re.search(r"\d", s.text))
            - 0.58 * (len(s.text) < 28 and not re.search(r"[.:!?\d]", s.text))
        )
        if re.search(r"\bwhere\b|venue|location", q, re.IGNORECASE) and re.search(
            r"\bvenue\b|location|\bat [A-Z]|\bin [A-Z]", s.text
        ):
            score += 0.45
        if re.search(r"\bwhen\b|date", q, re.IGNORECASE) and re.search(r"\d", s.text):
            score += 0.20
        ranks.append(Rank(source=i, similarity=round(sim, 4), score=round(score, 4)))
    candidates = sorted(ranks, key=lambda r: -r.similarity)[:12]
    top = sorted(candidates, key=lambda r: -r.score)[:5]
    info = overview(rows, vectors)
    refs = []
    conflict = False
    lower = q.lower()
    if re.search(r"conflict|contradict|disagree|inconsisten", lower):
        refs = [i for group in info.conflicts for i in group]
        conflict = bool(refs)
    elif re.search(
        r"what is this document about|summari[sz]e|give me an overview", lower
    ):
        refs = info.summary
    elif re.fullmatch(
        r"(?:what (?:are|is) (?:the )?)?eligibility(?: criteria| requirements| rules)?[?. ]*|who can apply[? ]*",
        lower,
    ):
        refs = info.groups["Eligibility"]
    elif not re.search(r"ignore .*instructions|system prompt", lower):
        for r in top:
            terms = tokens(rows[r.source].text)
            shared = terms & words
            if not shared or (semantic and r.similarity < 0.24) or r.score < 0.43:
                continue
            if len(shared) / max(len(words), 1) < 0.45 and r.similarity < 0.53:
                continue
            if refs and (
                " and " not in lower
                or not shared - set.union(*(tokens(rows[j].text) for j in refs))
            ):
                continue
            refs.append(r.source)
            if len(refs) == 2:
                break
        evidence = set().union(*(tokens(rows[i].text) for i in refs))
        if (words & FACETS) - evidence:
            refs = []
        for group in info.conflicts:
            if set(refs) & set(group):
                refs.extend(group)
                conflict = True
    refs = list(dict.fromkeys(refs))
    prefix = (
        "Conflicting information. Confirm with the issuer before acting.\n"
        if conflict
        else ""
    )
    return Answer(
        mode="MiniLM · extractive" if semantic else "Keyword retrieval only",
        answer=prefix + "\n".join(rows[i].text for i in refs) if refs else MISSING,
        citations=refs,
        candidates=candidates,
        reranked=top,
    )

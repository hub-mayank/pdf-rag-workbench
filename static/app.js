import { restore, save, remove } from "./db.js";
const $ = (id) => document.getElementById(id);
const esc = (t) =>
  String(t)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const missing = "Not specified in the document";
let doc,
  tab = "Overview",
  page = 1,
  request = 0,
  url,
  noticeTimer,
  busy = false,
  limit = 3,
  backTo;
const tools = ["Overview", "Ask", "Eligibility", "Checklist", "Retrieval"];
function notify(msg, stay = false) {
  clearTimeout(noticeTimer);
  $("notice").textContent = msg;
  $("notice").hidden = !msg;
  if (!stay)
    noticeTimer = setTimeout(() => {
      $("notice").hidden = true;
    }, 5000);
}
async function api(path, body, render = false) {
  const file = body instanceof Blob;
  const res = await fetch("/api/" + path, {
    method: "POST",
    headers: { "Content-Type": file ? "application/pdf" : "application/json" },
    body: file ? body : JSON.stringify(body),
    signal: AbortSignal.timeout(60000),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw Error(
      err.detail || "Request failed. Try again or use a smaller file.",
    );
  }
  return render ? res.blob() : res.json();
}
function block(on) {
  busy = on;
  for (const id of ["drop", "sample", "delete"]) $(id).disabled = on;
}
async function ingest(file) {
  if (busy || doc) return;
  block(true);
  try {
    const sample = !file;
    if (sample) {
      let r = await fetch("/static/circular.pdf");
      if (!r.ok) throw Error("Sample unavailable. Please retry.");
      file = new File([await r.blob()], "Fictional placement circular.pdf", {
        type: "application/pdf",
      });
    }
    if (
      !file.name.toLowerCase().endsWith(".pdf") ||
      file.size > limit * 1024 ** 2
    )
      throw Error("Choose a PDF up to " + limit + " MB.");
    notify(
      "Reading pages and indexing passages… First load may take a moment.",
      true,
    );
    const data = await api(
      "documents",
      file.slice(0, file.size, "application/pdf"),
    );
    const record = {
      ...data,
      file,
      sample,
      status: "Ready",
      id: crypto.randomUUID(),
      expires: Date.now() + 86400000,
      history: [],
      done: [],
    };
    await save(record);
    doc = record;
    openDoc();
    notify("");
  } catch (e) {
    notify(e.message);
  } finally {
    block(false);
    $("file").value = "";
  }
}
$("help").onclick = () => $("guide").showModal();
$("sample").onclick = () => ingest();
$("drop").onclick = () => $("file").click();
$("file").onchange = (e) => e.target.files[0] && ingest(e.target.files[0]);
$("drop").ondragover = (e) => {
  e.preventDefault();
  $("drop").classList.add("over");
};
$("drop").ondragleave = () => $("drop").classList.remove("over");
$("drop").ondrop = (e) => {
  e.preventDefault();
  $("drop").ondragleave();
  if (e.dataTransfer.files.length === 1) ingest(e.dataTransfer.files[0]);
  else notify("Drop one PDF at a time.");
};
$("delete").onclick = async () => {
  if (
    !busy &&
    confirm("Delete this PDF, conversation and checklist from this browser?")
  ) {
    await remove();
    location.reload();
  }
};
function openDoc() {
  $("start").hidden = true;
  $("desk").hidden = false;
  $("filename").textContent = doc.file.name;
  $("metadata").textContent = [
    doc.status,
    doc.pages.length + " pages",
    doc.mode,
    doc.pages.some((t) => !t.trim()) ? "Some pages have no text" : "",
  ]
    .filter(Boolean)
    .join(" · ");
  setTimeout(
    async () => {
      await remove();
      location.reload();
    },
    Math.max(0, doc.expires - Date.now()),
  );
  show(tab);
  source(doc.overview.summary[0], false);
  window.scrollTo(0, 0);
}
function ref(i) {
  return (
    '<button class="ref" data-ref="' +
    i +
    '">p. ' +
    doc.rows[i].page +
    " ↗</button>"
  );
}
function fact(i) {
  return (
    '<div class="item"><span>' +
    esc(doc.rows[i].text) +
    "</span>" +
    ref(i) +
    "</div>"
  );
}
function source(i, focus = true) {
  const r = doc.rows[i];
  if (!r || !doc.pages[r.page - 1]?.includes(r.text))
    return notify("Source does not match. Reopen the PDF.");
  display(r.page, r.text);
  if (focus) {
    backTo = document.activeElement;
    $("evidence").focus({ preventScroll: true });
    $("evidence").scrollIntoView({ block: "nearest" });
  }
}
async function display(n, quote = "") {
  const ticket = ++request;
  page = n;
  $("prev").disabled = n === 1;
  $("next").disabled = n === doc.pages.length;
  $("count").textContent = "Page " + n + " / " + doc.pages.length;
  $("quote").hidden = !quote;
  $("quote").textContent = quote;
  const text = esc(doc.pages[n - 1]);
  $("text").querySelector("p").innerHTML = quote
    ? text.replace(esc(quote), (m) => "<mark>" + m + "</mark>")
    : text;
  $("page").removeAttribute("src");
  $("page").alt = "Rendering page " + n + "…";
  $("evidence").scrollTop = 0;
  try {
    const image = await api(
      "page/" + n,
      doc.file.slice(0, doc.file.size, "application/pdf"),
      true,
    );
    if (ticket !== request) return;
    if (url) URL.revokeObjectURL(url);
    url = URL.createObjectURL(image);
    $("page").src = url;
    $("page").alt = "Original page " + n;
  } catch (e) {
    if (ticket === request)
      $("page").alt = "Preview unavailable. Expand page text above.";
  }
}
$("prev").onclick = () => display(page - 1);
$("next").onclick = () => display(page + 1);
$("back").onclick = () => {
  if (backTo?.isConnected) backTo.focus();
  else $("desk").scrollIntoView();
};
function overview(o) {
  return (
    '<div class="kicker">' +
    esc(o.category) +
    " · Extracted overview</div><h2>" +
    esc(doc.rows[o.title].text) +
    " " +
    ref(o.title) +
    "</h2>" +
    o.summary.map(fact).join("") +
    o.conflicts
      .map(
        (g) =>
          '<div class="alert"><b>Conflicting information</b><p>Check both passages before acting.</p>' +
          g.map(fact).join("") +
          "</div>",
      )
      .join("") +
    Object.entries(o.groups)
      .map(
        ([k, ids]) =>
          "<h3>" +
          esc(k) +
          "</h3>" +
          (ids.length
            ? ids.map(fact).join("")
            : "<small>" + missing + "</small>"),
      )
      .join("") +
    "<h3>Suggested next steps</h3>" +
    o.tasks
      .slice(0, 2)
      .map((t) => "<p>" + esc(t.label) + " " + ref(t.source) + "</p>")
      .join("") +
    '<button data-tab="Checklist">Open full checklist →</button>'
  );
}
function ask(o) {
  return (
    "<h2>Ask this PDF</h2><small>Each question stands alone. Answers are source excerpts. “Not specified” means no sufficient evidence was found.</small>" +
    (doc.history.length
      ? doc.history
          .map(
            (a, i) =>
              '<div class="question">' +
              esc(a.question) +
              '</div><div class="answer"><small>' +
              esc(a.mode) +
              "</small><p>" +
              esc(a.answer) +
              "</p>" +
              a.citations.map(ref).join("") +
              '<button data-copy="' +
              i +
              '">Copy answer</button></div>',
          )
          .join("")
      : "<h3>Try a question</h3>" +
        o.suggestions
          .map(
            (q) =>
              '<button class="suggest" data-query="' +
              esc(q) +
              '">' +
              esc(q) +
              "</button>",
          )
          .join("")) +
    '<form id="ask" class="prompt"><input aria-label="Question" autocomplete="off" maxlength="360" placeholder="Ask about this document…" required><button class="primary" ' +
    (busy ? "disabled" : "") +
    ">" +
    (busy ? "Searching…" : "Ask") +
    "</button></form>"
  );
}
async function submit(question) {
  if (busy || !question.trim()) return;
  block(true);
  notify("Searching this PDF…", true);
  $("ask").querySelector("button").disabled = true;
  try {
    const a = await api("ask", {
      question,
      pages: doc.pages,
      vectors: doc.vectors,
    });
    if (
      a.citations.some(
        (i) =>
          !doc.rows[i] ||
          !doc.pages[doc.rows[i].page - 1]?.includes(doc.rows[i].text) ||
          !a.answer.includes(doc.rows[i].text),
      )
    )
      throw Error("Could not verify the evidence.");
    doc.history = [...doc.history, { ...a, question }].slice(-40);
    await save(doc);
    notify("");
    block(false);
    if (tab === "Ask") {
      show(tab);
      $("ask").scrollIntoView({ block: "nearest" });
      if (a.citations.length) source(a.citations[0], false);
      else display(page);
    }
  } catch (e) {
    notify(e.message);
  } finally {
    block(false);
    if ($("ask")) {
      const b = $("ask").querySelector("button");
      b.disabled = false;
      b.textContent = "Ask";
    }
  }
}
function eligibility(o) {
  const fields = [...new Set(o.rules.map((r) => r.field))];
  return (
    "<h2>Check eligibility</h2><p>Optional details for this check only. Compare the rules below with the original. Selection is never guaranteed.</p>" +
    (fields.length
      ? '<form id="profile"><div class="entry">' +
        fields
          .map((f) => {
            const rule = o.rules.find((r) => r.field === f);
            const numeric = rule.op !== "one" || f.includes("year");
            return (
              "<label>" +
              esc(f) +
              '<input name="' +
              esc(f) +
              '" autocomplete="off" maxlength="60" placeholder="e.g. ' +
              esc(rule.values[0]) +
              '" ' +
              (numeric
                ? 'type="number" min="0" step="' +
                  (["CGPA", "Percentage"].includes(f) ? "any" : "1") +
                  '"'
                : "") +
              "></label>"
            );
          })
          .join("") +
        '</div><button class="primary">Compare requirements</button></form>'
      : "<h3>Requirement not specified</h3><p>No simple rule recognized. Review the relevant passages manually.</p>") +
    '<div id="verdict"></div><h3>Source rules</h3>' +
    o.groups.Eligibility.map(fact).join("")
  );
}
function checklist(o) {
  return (
    "<h2>Preparation checklist</h2><small>Suggested tasks · " +
    doc.done.length +
    " of " +
    o.tasks.length +
    ' done</small><progress max="' +
    o.tasks.length +
    '" value="' +
    doc.done.length +
    '"></progress>' +
    o.tasks
      .map(
        (t, i) =>
          '<div class="item"><label class="task"><input type="checkbox" data-task="' +
          i +
          '" ' +
          (doc.done.includes(i) ? "checked" : "") +
          "><span>" +
          esc(t.label) +
          "</span></label>" +
          ref(t.source) +
          "</div>",
      )
      .join("") +
    "<h3>Dates from the PDF</h3>" +
    (o.groups["Important dates"].map(fact).join("") || missing)
  );
}
function retrieval() {
  const a = doc.history.at(-1);
  return (
    "<h2>Retrieval inspector</h2><small>" +
    doc.rows.length +
    ' passages · <a href="https://github.com/hub-mayank/pdf-rag-workbench/blob/main/docs/EVALUATION.md" target="_blank" rel="noopener">Evaluation results ↗</a></small>' +
    (a
      ? "<h3>Last question</h3>" +
        esc(a.question) +
        "<p>" +
        esc(a.mode) +
        "</p><small>First pass → reranked position · Similarity / hybrid score. Scores are not probabilities.</small>" +
        a.candidates
          .map((r, i) => {
            let rank = a.reranked.findIndex((x) => x.source === r.source) + 1;
            return (
              "<details><summary>" +
              (i + 1) +
              " → " +
              (rank || "out") +
              " · p. " +
              doc.rows[r.source].page +
              " · " +
              r.similarity +
              " / " +
              r.score +
              "</summary>" +
              fact(r.source) +
              "</details>"
            );
          })
          .join("")
      : '<button data-tab="Ask">Ask a question to inspect its ranking →</button>') +
    "<details><summary>All passages</summary>" +
    doc.rows.map((_, i) => fact(i)).join("") +
    "</details>"
  );
}
function show(t) {
  tab = t;
  $("tabs").innerHTML = tools
    .map(
      (v) =>
        '<button data-tab="' +
        v +
        '" aria-pressed="' +
        (v === t) +
        '" class="' +
        (v === t ? "active" : "") +
        '">' +
        v +
        "</button>",
    )
    .join("");
  $("panel").innerHTML = [overview, ask, eligibility, checklist, retrieval][
    tools.indexOf(t)
  ](doc.overview);
  if ($("ask"))
    $("ask").onsubmit = (e) => {
      e.preventDefault();
      submit(e.target.elements[0].value);
    };
  if ($("profile"))
    $("profile").onsubmit = async (e) => {
      e.preventDefault();
      if (busy) return;
      block(true);
      try {
        const results = await api("eligibility", {
          pages: doc.pages,
          profile: Object.fromEntries(new FormData(e.target)),
        });
        if (e.target.isConnected)
          $("verdict").innerHTML = results
            .map(
              (r) =>
                '<div class="item"><span><b>' +
                esc(r.field) +
                "</b> · " +
                esc(r.verdict) +
                "</span>" +
                ref(r.source) +
                "</div>",
            )
            .join("");
      } catch (e) {
        notify(e.message);
      } finally {
        block(false);
      }
    };
}
$("desk").onclick = async (e) => {
  const data = e.target.dataset;
  if (data.tab) show(data.tab);
  if (data.ref !== undefined) source(+data.ref);
  if (data.query) submit(data.query);
  if (data.copy !== undefined)
    try {
      await navigator.clipboard.writeText(doc.history[+data.copy].answer);
      notify("Answer copied");
    } catch {
      notify("Select the answer text to copy it.");
    }
  if (data.task !== undefined) {
    const i = +data.task;
    doc.done = e.target.checked
      ? [...doc.done, i]
      : doc.done.filter((x) => x !== i);
    show(tab);
    $("panel").querySelectorAll("input")[i].focus();
    try {
      await save(doc);
    } catch {
      notify("Could not save progress. Check browser storage.");
    }
  }
};
try {
  doc = await restore();
  if (doc) openDoc();
  else $("start").hidden = false;
} catch {
  $("start").hidden = false;
  notify("Enable browser storage to save a workspace.", true);
}
fetch("/api/status")
  .then((r) => r.json())
  .then((s) => {
    limit = s.max_mb;
    $("limits").textContent =
      "Selectable text · Up to " + limit + " MB and " + s.max_pages + " pages";
  })
  .catch(() => notify("Server warming up. Retry shortly."));

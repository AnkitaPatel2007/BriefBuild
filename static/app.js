const SAMPLE_REQUEST = "Build a modern website quickly. We need all the necessary features. Please include a contact page.";
const DRAFT_KEY = "briefready.drafts.v1";

function escapeHtml(value) {
  return String(value).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
}

function showToast(message) {
  const toast = document.querySelector("#toast");
  toast.textContent = message;
  toast.classList.add("visible");
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => toast.classList.remove("visible"), 1800);
}

function renderList(selector, items, emptyText) {
  const element = document.querySelector(selector);
  if (!items.length) {
    element.innerHTML = `<p class="requirement-card">${escapeHtml(emptyText)}</p>`;
    return;
  }
  element.innerHTML = items.map((item) => `
    <article class="requirement-card">
      <strong>${escapeHtml(item.title)}</strong>${escapeHtml(item.detail)}
    </article>`).join("");
}

function renderResults(data) {
  renderList("#confirmedList", data.confirmed, "No verified confirmed requirements.");
  renderList("#unclearList", data.unclear, "No verified unclear items.");
  renderList("#missingList", data.missing.map((item) => ({title:item.title,detail:item.detail})), "No major gaps detected.");

  const evidence = [
    ...data.confirmed.map((item) => item.evidence).filter(Boolean),
    ...data.unclear.map((item) => item.evidence).filter(Boolean),
    ...data.vague_terms.map((item) => item.evidence),
  ];
  const uniqueEvidence = [...new Map(evidence.map((item) => [`${item.start}:${item.end}`, item])).values()];
  document.querySelector("#evidenceCount").textContent = `${uniqueEvidence.length} verified quote${uniqueEvidence.length === 1 ? "" : "s"}`;
  document.querySelector("#evidenceList").innerHTML = uniqueEvidence.length
    ? uniqueEvidence.map((item) => `<div class="evidence-item"><span class="evidence-ok">Verified</span><span class="evidence-quote">"${escapeHtml(item.quote)}"</span><span class="evidence-range">${item.start}-${item.end}</span></div>`).join("")
    : '<div class="evidence-item"><span class="evidence-ok">No evidence</span><span class="evidence-quote">Add a clearer deliverable.</span></div>';
  renderSourceHighlights(data.source, uniqueEvidence);

  document.querySelector("#questionList").innerHTML = data.questions
    .sort((a,b) => a.priority-b.priority || a.question.localeCompare(b.question))
    .map((item) => `<li>${escapeHtml(item.question)}</li>`).join("");
  document.querySelector("#briefEditor").value = data.brief;

  document.querySelector("#statusRow").innerHTML =
    `<span class="status-pill">${escapeHtml(data.provider_mode === "offline" ? "Offline rule-based" : "Live AI provider")}</span>` +
    `<span>${data.confirmed.length} confirmed</span><span>${data.unclear.length} unclear</span>` +
    `<span>${data.missing.length} missing</span><span>${data.vague_terms.length} vague term${data.vague_terms.length === 1 ? "" : "s"}</span>`;

  document.querySelector("#modeBadge").textContent = data.provider_mode === "offline" ? "Offline rule-based" : "Live AI provider";
  if (data.fallback_reason) showToast(data.fallback_reason);
}

async function analyzeRequest() {
  const source = document.querySelector("#requestInput").value;
  if (!source.trim()) {
    showToast("Enter a client request first");
    document.querySelector("#requestInput").focus();
    return;
  }

  const loading = document.querySelector("#loading");
  const errorBanner = document.querySelector("#errorBanner");
  const button = document.querySelector("#analyzeButton");
  loading.hidden = false;
  errorBanner.hidden = true;
  button.disabled = true;
  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({text: source}),
    });
    if (!response.ok) {
      const body = await response.json();
      throw new Error(body.detail || "Analysis failed");
    }
    const data = await response.json();
    renderResults(data);
  } catch (error) {
    errorBanner.textContent = error.message;
    errorBanner.hidden = false;
  } finally {
    loading.hidden = true;
    button.disabled = false;
  }
}

function getDrafts() {
  try { return JSON.parse(localStorage.getItem(DRAFT_KEY) || "[]"); }
  catch { return []; }
}

function setDrafts(drafts) {
  localStorage.setItem(DRAFT_KEY, JSON.stringify(drafts));
}

function saveDraft() {
  const source = document.querySelector("#requestInput").value;
  const brief = document.querySelector("#briefEditor").value;
  if (!source.trim()) {
    showToast("Analyze a request before saving");
    return;
  }
  const drafts = getDrafts();
  const id = String(Date.now());
  drafts.unshift({
    id,
    name: source.trim().slice(0, 48) + (source.trim().length > 48 ? "..." : ""),
    source,
    brief,
    updatedAt: new Date().toISOString(),
  });
  setDrafts(drafts.slice(0, 20));
  document.querySelector("#savedStatus").textContent = "Saved just now";
  showToast("Draft saved locally");
}

function openDrafts() {
  const dialog = document.querySelector("#draftDialog");
  const list = document.querySelector("#draftList");
  const drafts = getDrafts();
  list.innerHTML = drafts.length
    ? drafts.map((draft) => `
      <div class="draft-row" data-id="${escapeHtml(draft.id)}">
        <span>${escapeHtml(draft.name)}</span>
        <button class="text-button draft-open" type="button">Reopen</button>
        <button class="text-button draft-delete" type="button">Delete</button>
      </div>`).join("")
    : '<p class="requirement-card">No saved drafts yet.</p>';
  list.querySelectorAll(".draft-open").forEach((button) => {
    button.addEventListener("click", () => {
      const id = button.closest(".draft-row").dataset.id;
      const draft = getDrafts().find((item) => item.id === id);
      if (!draft) return;
      document.querySelector("#requestInput").value = draft.source;
      document.querySelector("#briefEditor").value = draft.brief;
      updateCharacterCount();
      dialog.close();
      analyzeRequest();
    });
  });
  list.querySelectorAll(".draft-delete").forEach((button) => {
    button.addEventListener("click", () => {
      const id = button.closest(".draft-row").dataset.id;
      setDrafts(getDrafts().filter((item) => item.id !== id));
      openDrafts();
      showToast("Draft deleted");
    });
  });
  dialog.showModal();
}

function updateCharacterCount() {
  const input = document.querySelector("#requestInput");
  const length = input.value.length;
  document.querySelector("#characterCount").textContent =
    `${length} character${length === 1 ? "" : "s"}`;
}

function renderSourceHighlights(source, evidence) {
  const preview = document.querySelector("#sourcePreview");
  if (!evidence.length) {
    preview.textContent = "No verified source spans.";
    return;
  }
  const spans = [...evidence]
    .filter((item) => item.start >= 0 && item.end <= source.length)
    .sort((a,b) => a.start-b.start);
  const unique = spans.filter((item,index) => index === 0 ||
    item.start !== spans[index-1].start || item.end !== spans[index-1].end);
  let cursor = 0;
  let html = "";
  for (const span of unique) {
    if (span.start < cursor) continue;
    html += escapeHtml(source.slice(cursor, span.start));
    html += `<mark class="highlight-source">${escapeHtml(source.slice(span.start, span.end))}</mark>`;
    cursor = span.end;
  }
  html += escapeHtml(source.slice(cursor));
  preview.innerHTML = html;
}

document.addEventListener("DOMContentLoaded", () => {
  const input = document.querySelector("#requestInput");
  input.value = SAMPLE_REQUEST;
  updateCharacterCount();

  input.addEventListener("input", updateCharacterCount);
  document.querySelector("#sampleButton").addEventListener("click", () => {
    input.value = SAMPLE_REQUEST;
    updateCharacterCount();
    analyzeRequest();
  });
  document.querySelector("#analyzeButton").addEventListener("click", analyzeRequest);
  document.querySelector("#saveButton").addEventListener("click", saveDraft);
  document.querySelector("#draftsButton").addEventListener("click", openDrafts);
  document.querySelector("#closeDrafts").addEventListener("click", () => document.querySelector("#draftDialog").close());
  document.querySelector("#copyButton").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(document.querySelector("#briefEditor").value);
      showToast("Brief copied");
    } catch {
      const editor = document.querySelector("#briefEditor");
      editor.focus();
      editor.select();
      try {
        if (document.execCommand("copy")) {
          showToast("Brief copied");
          return;
        }
      } catch {
        // Keep the text selected so the user can copy it manually.
      }
      showToast("Clipboard unavailable; brief selected. Press Ctrl+C.");
    }
  });
  analyzeRequest();
});

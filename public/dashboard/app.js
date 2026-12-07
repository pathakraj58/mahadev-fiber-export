// Mahadev Fiber AI Command Centre dashboard.
// No provider API keys exist in this file or the browser. The browser only holds the
// dashboard API_TOKEN (sessionStorage) and calls this project's own backend.
"use strict";

const API = "/api/v1/ai";
const state = { token: sessionStorage.getItem("mf_api_token") || "", providers: [], lastCompare: null };
const $ = (sel) => document.querySelector(sel);

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) if (c !== null && c !== undefined) node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return node;
}

function safeLink(url, label) {
  try {
    const u = new URL(url);
    if (u.protocol !== "http:" && u.protocol !== "https:") throw new Error("bad scheme");
    return el("a", { href: u.href, target: "_blank", rel: "noopener noreferrer", text: label || u.href });
  } catch { return el("span", { text: label || String(url) }); }
}

async function api(path, { method = "GET", body } = {}) {
  const res = await fetch(API + path, {
    method,
    headers: { Authorization: `Bearer ${state.token}`, ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  let data = null;
  try { data = await res.json(); } catch { /* non-JSON */ }
  if (!res.ok) {
    const detail = data && data.detail ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : res.statusText;
    throw new Error(`${res.status}: ${detail}`);
  }
  return data;
}

function setStatus(id, msg, isError = false) {
  const node = $(id);
  node.textContent = msg;
  node.classList.toggle("error", isError);
}

const STATUS_TEXT = {
  configured: ["Key set", "ok"], online: ["Online", "ok"], not_configured: ["Not configured", "muted"],
  invalid_key: ["Invalid key", "bad"], rate_limited: ["Rate limited", "warn"], unreachable: ["Unreachable", "bad"], error: ["Error", "bad"],
};

function renderProviders() {
  const wrap = $("#providers");
  wrap.replaceChildren();
  for (const p of state.providers) {
    const [txt, cls] = STATUS_TEXT[p.status] || [p.status, "muted"];
    const select = el("select", { "data-model": p.id, "aria-label": `${p.label} model`, disabled: !p.configured });
    for (const m of p.models) select.append(el("option", { value: m, text: m }));
    const card = el("div", { class: `provider ${p.configured ? "" : "off"}` },
      el("div", { class: "provider-top" },
        el("label", {},
          el("input", { type: "checkbox", "data-provider": p.id, checked: p.configured && !["invalid_key", "unreachable"].includes(p.status), disabled: !p.configured }),
          el("span", { class: `dot ${p.status}` }), p.label),
        el("span", { class: `pill ${cls}`, title: p.status_detail || "", text: txt })),
      select,
      el("small", { text: p.configured
        ? (p.supports_web_search ? "Web search supported" : "No web search via this API")
        : `Set ${p.env_vars.join(" or ")} on the server` }));
    wrap.append(card);
  }
  renderReviewerPicks();
}

function selectedTargets() {
  return [...document.querySelectorAll("input[data-provider]:checked")].map((cb) => ({
    provider: cb.dataset.provider,
    model: document.querySelector(`select[data-model="${cb.dataset.provider}"]`).value,
  }));
}

function renderReviewerPicks() {
  const wrap = $("#reviewer-picks");
  wrap.replaceChildren();
  const configured = state.providers.filter((p) => p.configured);
  if (!configured.length) { wrap.append(el("span", { class: "muted", text: "No configured providers." })); return; }
  for (const p of configured) {
    wrap.append(el("label", { class: "chip" }, el("input", { type: "checkbox", "data-reviewer": p.id, checked: true }), p.label));
  }
}

async function loadProviders(check = false) {
  const data = await api(`/providers${check ? "?check=true" : ""}`);
  state.providers = data.providers;
  renderProviders();
  return data;
}

function enableUi(on) {
  for (const id of ["#check-keys", "#compare-btn", "#research-btn", "#search-btn"]) $(id).disabled = !on;
  $("#review-btn").disabled = !(on && state.lastCompare);
}

function fmtUsage(u, latency) {
  const parts = [`${(latency / 1000).toFixed(1)}s`];
  if (u.input_tokens != null) parts.push(`${u.input_tokens} in`);
  if (u.output_tokens != null) parts.push(`${u.output_tokens} out`);
  if (u.cost_usd != null) parts.push(`$${u.cost_usd.toFixed(4)}`);
  return parts.map((p) => el("span", { text: p }));
}

function resultCard(r) {
  const card = el("article", { class: "card" },
    el("div", { class: "card-head" },
      el("div", {}, el("h3", { text: r.label }), el("div", { class: "model", text: r.model })),
      el("span", { class: `pill ${r.ok ? "ok" : "bad"}`, text: r.ok ? "Answered" : "Failed" })));
  if (r.ok) card.append(el("div", { class: "answer", text: r.text }));
  if (r.error) card.append(el("div", { class: "error-box", text: r.error }));
  if (r.citations && r.citations.length) {
    const list = el("ol", { class: "citations" });
    for (const c of r.citations.slice(0, 12)) list.append(el("li", {}, safeLink(c.url, c.title)));
    card.append(el("div", {}, el("strong", { text: "Sources" }), list));
  }
  card.append(el("div", { class: "meta" }, fmtUsage(r.usage, r.latency_ms)));
  return card;
}

$("#auth-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  state.token = $("#token").value.trim();
  await connect();
});

async function connect() {
  const pill = $("#auth-state");
  try {
    await loadProviders(false);
    sessionStorage.setItem("mf_api_token", state.token);
    pill.textContent = "Connected"; pill.className = "pill ok";
    enableUi(true);
  } catch (err) {
    sessionStorage.removeItem("mf_api_token");
    pill.textContent = err.message.startsWith("401") ? "Wrong token" : "Connection failed";
    pill.className = "pill bad"; pill.title = err.message;
    enableUi(false);
  }
}

$("#check-keys").addEventListener("click", async () => {
  $("#check-keys").disabled = true;
  try { await loadProviders(true); } catch (err) { alert(err.message); }
  $("#check-keys").disabled = false;
});

document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach((t) => { t.classList.toggle("active", t === tab); t.setAttribute("aria-selected", t === tab); });
  document.querySelectorAll(".tab-panel").forEach((p) => { p.hidden = p.id !== `tab-${tab.dataset.tab}`; });
}));

$("#compare-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const targets = selectedTargets();
  if (!targets.length) return setStatus("#compare-status", "Select at least one configured provider.", true);
  $("#compare-btn").disabled = true;
  $("#compare-results").replaceChildren();
  setStatus("#compare-status", `Sending to ${targets.length} provider(s) in parallel…`);
  try {
    const data = await api("/compare", { method: "POST", body: {
      prompt: $("#prompt").value, targets, web_search: $("#web-search").checked,
      max_output_tokens: Number($("#max-tokens").value) || undefined,
    } });
    state.lastCompare = data;
    data.results.forEach((r) => $("#compare-results").append(resultCard(r)));
    const ok = data.results.filter((r) => r.ok).length;
    setStatus("#compare-status", `${ok} of ${data.results.length} answered · run ${data.run_id.slice(0, 8)}${data.persisted ? " · saved to database" : ""}`);
    $("#review-btn").disabled = ok < 2;
  } catch (err) { setStatus("#compare-status", err.message, true); }
  $("#compare-btn").disabled = false;
});

$("#review-btn").addEventListener("click", async () => {
  const answered = (state.lastCompare?.results || []).filter((r) => r.ok);
  if (answered.length < 2) return setStatus("#review-status", "Run a comparison with at least two successful answers first.", true);
  const reviewers = [...document.querySelectorAll("input[data-reviewer]:checked")].map((cb) => {
    const sel = document.querySelector(`select[data-model="${cb.dataset.reviewer}"]`);
    return { provider: cb.dataset.reviewer, model: sel ? sel.value : undefined };
  });
  if (!reviewers.length) return setStatus("#review-status", "Pick at least one reviewer.", true);
  $("#review-btn").disabled = true;
  $("#review-results").replaceChildren();
  setStatus("#review-status", `${reviewers.length} reviewer(s) are evaluating ${answered.length} answers…`);
  try {
    const data = await api("/review", { method: "POST", body: {
      prompt: state.lastCompare.prompt, run_id: state.lastCompare.run_id,
      exclude_self_review: $("#exclude-self").checked,
      responses: answered.map((r) => ({ provider: r.provider, model: r.model, text: r.text })),
      reviewers,
    } });
    renderReview(data);
    setStatus("#review-status", data.winner ? `Top rated: ${labelOf(data.winner.provider)} (${data.winner.average_overall}/10). ${data.note}` : data.note);
  } catch (err) { setStatus("#review-status", err.message, true); }
  $("#review-btn").disabled = false;
});

const labelOf = (id) => (state.providers.find((p) => p.id === id) || { label: id }).label;

function renderReview(data) {
  const out = $("#review-results");
  const board = el("table", {}, el("thead", {}, el("tr", {}, ["Rank", "Answer", "Model", "Avg overall", "Reviews", "Best votes"].map((h) => el("th", { text: h })))));
  const body = el("tbody");
  data.scoreboard.forEach((s, i) => body.append(el("tr", {},
    el("td", { text: String(i + 1) }), el("td", { text: `${s.label} · ${labelOf(s.provider)}` }),
    el("td", { class: "model", text: s.model }), el("td", { class: "score", text: s.average_overall ?? "–" }),
    el("td", { text: String(s.review_count) }), el("td", { text: String(s.best_votes) }))));
  board.append(body);
  out.append(el("h3", { text: "Scoreboard" }), board);

  const grid = el("div", { class: "results-grid" });
  for (const rv of data.reviews) {
    const card = el("article", { class: "card" },
      el("div", { class: "card-head" },
        el("div", {}, el("h3", { text: `Reviewer: ${rv.label || labelOf(rv.reviewer)}` }), el("div", { class: "model", text: rv.model || "" })),
        el("span", { class: `pill ${rv.ok ? "ok" : "bad"}`, text: rv.ok ? `Best: ${rv.best || "–"}` : "Failed" })));
    if (rv.error) card.append(el("div", { class: "error-box", text: rv.error }));
    if (rv.summary) card.append(el("div", { class: "answer", text: rv.summary }));
    if (rv.evaluations?.length) {
      const t = el("table", {}, el("thead", {}, el("tr", {}, ["", "Acc", "Comp", "Clar", "Evid", "Overall", "Notes"].map((h) => el("th", { text: h })))));
      const tb = el("tbody");
      for (const ev of rv.evaluations) {
        const notes = [ev.strengths && `+ ${ev.strengths}`, ev.weaknesses && `− ${ev.weaknesses}`,
          ...(ev.factual_concerns || []).map((f) => `! ${f}`)].filter(Boolean).join("\n");
        tb.append(el("tr", {}, el("td", { text: ev.label }),
          ...["accuracy", "completeness", "clarity", "evidence", "overall"].map((k) => el("td", { class: "score", text: ev[k] ?? "–" })),
          el("td", { class: "answer", text: notes })));
      }
      t.append(tb); card.append(t);
    }
    card.append(el("div", { class: "meta" }, fmtUsage(rv.usage || {}, rv.latency_ms || 0)));
    grid.append(card);
  }
  out.append(grid);
}

$("#research-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("#research-btn").disabled = true;
  $("#research-result").replaceChildren();
  setStatus("#research-status", "Perplexity is researching the web…");
  try {
    const data = await api("/research", { method: "POST", body: { query: $("#research-query").value, effort: $("#research-effort").value } });
    $("#research-result").append(resultCard(data));
    setStatus("#research-status", data.ok ? `Done · ${data.citations.length} sources` : "Research failed", !data.ok);
  } catch (err) { setStatus("#research-status", err.message, true); }
  $("#research-btn").disabled = false;
});

$("#search-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const queries = $("#search-query").value.split("\n").map((q) => q.trim()).filter(Boolean).slice(0, 5);
  if (!queries.length) return;
  $("#search-btn").disabled = true;
  $("#search-results").replaceChildren();
  setStatus("#search-status", "Searching…");
  const country = $("#search-country").value.trim().toUpperCase();
  try {
    const data = await api("/search", { method: "POST", body: {
      query: queries.length === 1 ? queries[0] : queries, search_type: $("#search-type").value,
      max_results: Number($("#search-max").value) || 10, country: country || undefined,
      search_recency_filter: $("#search-recency").value || undefined,
    } });
    for (const r of data.results) {
      $("#search-results").append(el("li", {}, safeLink(r.url, r.title),
        el("p", { text: [r.date, r.snippet].filter(Boolean).join(" · ").slice(0, 600) })));
    }
    setStatus("#search-status", `${data.results.length} result${data.results.length === 1 ? "" : "s"} · approx. $${data.estimated_cost_usd.toFixed(3)}`);
  } catch (err) { setStatus("#search-status", err.message, true); }
  $("#search-btn").disabled = false;
});

if (state.token) { $("#token").value = state.token; connect(); }

// Context Pack panel (specific skill context + plan preview before execution).
// Wraps GET /api/skills, GET /api/skills/<name> and POST /api/chat.
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var countEl = document.getElementById("c-count");
  var selectedEl = document.getElementById("c-selected");
  var tokensEl = document.getElementById("c-tokens");
  var queryEl = document.getElementById("c-query");
  var listEl = document.getElementById("c-list");
  var contentEl = document.getElementById("ctx-content");
  var taskEl = document.getElementById("c-task");
  var modelEl = document.getElementById("c-model");
  var maxEl = document.getElementById("c-max");
  var previewEl = document.getElementById("plan-preview");

  var active = "";
  var contextText = "";

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function estimateTokens(s) {
    return Math.ceil(String(s || "").length / 4);
  }

  function fetchJson(url, opts) {
    return fetch(url, opts).then(function (r) { return r.json(); });
  }

  function loadList() {
    var q = queryEl.value || "";
    fetchJson("/api/skills?q=" + encodeURIComponent(q)).then(function (d) {
      var skills = d.skills || [];
      countEl.textContent = String(skills.length);
      listEl.textContent = "";
      if (!skills.length) { listEl.textContent = "—"; return; }
      skills.slice(0, 60).forEach(function (s) {
        var b = document.createElement("button");
        b.type = "button";
        b.setAttribute("data-action", "select");
        b.setAttribute("data-skill", s.name);
        b.className = "entry";
        var k = document.createElement("div"); k.className = "k"; k.textContent = s.name;
        var v = document.createElement("div"); v.className = "v"; v.textContent = s.desc || "";
        b.appendChild(k); b.appendChild(v);
        listEl.appendChild(b);
      });
      stateEl.textContent = d.ok ? ("ready · " + skills.length + " skill(s)") : ("error: " + (d.error || "skills"));
    }).catch(function (e) {
      stateEl.textContent = "skills error: " + e.message;
    });
  }

  function select(name) {
    active = name;
    contextText = "";
    selectedEl.textContent = name;
    tokensEl.textContent = "0";
    contentEl.textContent = "loading " + name + "…";
    stateEl.textContent = "loading context…";
    fetchJson("/api/skills/" + encodeURIComponent(name)).then(function (d) {
      if (!d.ok) { contentEl.textContent = "error: " + (d.error || "unreadable"); stateEl.textContent = "error"; return; }
      contextText = String(d.content || "");
      tokensEl.textContent = String(estimateTokens(contextText));
      contentEl.textContent = contextText.slice(0, 6000) + (contextText.length > 6000 ? "\n… [truncated preview]" : "");
      stateEl.textContent = "context ready · " + estimateTokens(contextText) + " ~tokens";
      preview();
    }).catch(function (e) {
      contentEl.textContent = "error: " + e.message;
      stateEl.textContent = "error";
    });
  }

  function buildPlan() {
    var task = (taskEl.value || "").trim();
    var model = modelEl.value || "auto/best-fast";
    var maxTokens = parseInt(maxEl.value || "512", 10);
    if (!maxTokens || maxTokens < 1) maxTokens = 512;
    if (maxTokens > 8192) maxTokens = 8192;
    var messages = [
      {"role": "system", "content": "Use the skill context below to plan the task before executing:\n" + (contextText || "(no skill selected)")},
      {"role": "user", "content": task || "(no task entered)"}
    ];
    return {endpoint: "POST /api/chat", model: model, max_tokens: maxTokens,
            context_skill: active || null, context_tokens: estimateTokens(contextText),
            task_tokens: estimateTokens(task), messages: messages};
  }

  function preview() {
    var plan = buildPlan();
    var lines = [
      "endpoint: " + plan.endpoint,
      "model: " + plan.model,
      "max_tokens: " + plan.max_tokens,
      "context_skill: " + (plan.context_skill || "none"),
      "~context_tokens: " + plan.context_tokens + "  ~task_tokens: " + plan.task_tokens,
      "",
      "system (first 1200 chars):",
      plan.messages[0].content.slice(0, 1200),
      "",
      "user:",
      plan.messages[1].content
    ];
    previewEl.textContent = lines.join("\n");
  }

  function send() {
    var task = (taskEl.value || "").trim();
    if (!task) { previewEl.textContent = "error: enter a task first"; return; }
    if (!contextText) { previewEl.textContent = "error: select a skill context first"; return; }
    var plan = buildPlan();
    stateEl.textContent = "executing with " + plan.context_skill + " context…";
    previewEl.textContent = "executing…";
    fetchJson("/api/chat", {method: "POST", headers: {"content-type": "application/json"},
      body: JSON.stringify({messages: plan.messages, model: plan.model, max_tokens: plan.max_tokens})
    }).then(function (d) {
      if (!d.ok) {
        stateEl.textContent = "queued / failed";
        previewEl.textContent = "error: " + ((d.errors || []).join(" | ") || "chat failed");
        return;
      }
      stateEl.textContent = "done · via " + (d.via || "—") + " · " + (d.model || "—");
      previewEl.textContent = (d.text || "") + "\n\n[via " + (d.via || "—") + " · " + (d.model || "—") +
        " · context " + (plan.context_skill || "none") + "]";
    }).catch(function (e) {
      stateEl.textContent = "error: " + e.message;
      previewEl.textContent = "error: " + e.message;
    });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "select") select(btn.getAttribute("data-skill") || "");
    else if (action === "search" || action === "refresh") loadList();
    else if (action === "preview") preview();
    else if (action === "send") send();
  });

  loadList();
  setInterval(function () { if (active) return; loadList(); }, 5000);
})();

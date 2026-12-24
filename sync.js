// Sync dashboard: state via /api/sync/state, journal via /api/sync, push via
// POST /api/sync, CRDT merge via POST /api/sync/merge. One delegated Pointer
// Events listener on the panel (data-action dispatch).
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var rowsEl = document.getElementById("state-rows");
  var journalEl = document.getElementById("journal");
  var outputEl = document.getElementById("output");
  var busy = false;

  // Stable per-device origin id (kept in localStorage so pushes/merges
  // from this device carry a consistent origin).
  function originId() {
    var key = "deck.sync.origin";
    var id = localStorage.getItem(key);
    if (!id) {
      id = "panel-" + Math.random().toString(36).slice(2, 10);
      try { localStorage.setItem(key, id); } catch (e) {}
    }
    return id;
  }

  function val(id) {
    var el = document.getElementById(id);
    return el ? (el.value || "").trim() : "";
  }

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function jsonOr(text, fallback) {
    try { return JSON.parse(text || ""); } catch (e) { return fallback; }
  }

  function renderState(d) {
    if (!d || !d.ok) {
      stateEl.textContent = "error: " + ((d && d.error) || "unknown");
      return;
    }
    var st = d.state || {};
    var keys = Object.keys(st).sort();
    stateEl.textContent = keys.length + " key(s) · origin " + esc(originId());
    rowsEl.textContent = "";
    if (!keys.length) {
      var tr = document.createElement("tr");
      var td = document.createElement("td"); td.colSpan = 5;
      td.textContent = "—"; tr.appendChild(td); rowsEl.appendChild(tr);
      return;
    }
    keys.forEach(function (k) {
      var v = st[k] || {};
      var tr = document.createElement("tr");
      var tk = document.createElement("td"); tk.textContent = esc(k);
      var tv = document.createElement("td"); tv.className = "mono";
      tv.textContent = esc(JSON.stringify(v.value));
      var tc = document.createElement("td"); tc.textContent = esc(v.clock);
      var to = document.createElement("td"); to.textContent = esc(v.origin || "—");
      var tu = document.createElement("td"); tu.textContent = esc((v.updated || "").slice(0, 16));
      tr.appendChild(tk); tr.appendChild(tv); tr.appendChild(tc);
      tr.appendChild(to); tr.appendChild(tu); rowsEl.appendChild(tr);
    });
  }

  function renderJournal(d) {
    if (!d || !d.ok) {
      journalEl.textContent = "error: " + ((d && d.error) || "unknown");
      return;
    }
    var changes = d.changes || [];
    journalEl.textContent = "";
    if (!changes.length) { journalEl.textContent = "—"; return; }
    changes.slice().reverse().forEach(function (c) {
      var el = document.createElement("div"); el.className = "entry";
      var meta = document.createElement("div"); meta.className = "meta";
      meta.textContent = "#" + esc(c.id) + " · " + esc(c.origin || "—") + " · " +
        esc(c.kind) + " · " + esc((c.ts || "").slice(0, 16));
      var v = document.createElement("div"); v.className = "v mono";
      v.textContent = esc(JSON.stringify(c.payload));
      el.appendChild(meta); el.appendChild(v); journalEl.appendChild(el);
    });
  }

  function refresh() {
    fetch("/api/sync/state").then(function (r) { return r.json(); }).then(renderState);
    fetch("/api/sync?since=0&limit=100").then(function (r) { return r.json(); }).then(renderJournal);
  }

  async function doPost(path, body) {
    if (busy) return;
    busy = true;
    outputEl.textContent = "working…";
    try {
      var res = await fetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {})
      });
      var d = await res.json();
      outputEl.textContent = JSON.stringify(d, null, 2);
      if (d.ok) refresh();
    } catch (e) {
      outputEl.textContent = "error: " + e.message;
    } finally {
      busy = false;
    }
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh" || action === "pull") { refresh(); return; }
    if (action === "push") {
      doPost("/api/sync", { origin: originId(), changes: [{ kind: "panel", payload: { at: new Date().toISOString() } }] });
      return;
    }
    if (action === "merge") {
      var key = val("push-key"); var value = val("push-value"); var clock = val("push-clock") || "1";
      if (!key) { outputEl.textContent = "key required for merge"; return; }
      doPost("/api/sync/merge", {
        origin: originId(),
        changes: [{ key: key, value: jsonOr(value, value), clock: parseInt(clock, 10) || 1 }]
      });
      return;
    }
    if (action === "push-change") {
      var kind = val("push-kind") || "panel";
      var value = val("push-value");
      doPost("/api/sync", { origin: originId(), changes: [{ kind: kind, payload: jsonOr(value, value) }] });
      return;
    }
    if (action === "merge-change") {
      var key = val("push-key"); var value = val("push-value"); var clock = val("push-clock") || "1";
      if (!key) { outputEl.textContent = "key required for merge"; return; }
      doPost("/api/sync/merge", {
        origin: originId(),
        changes: [{ key: key, value: jsonOr(value, value), clock: parseInt(clock, 10) || 1 }]
      });
      return;
    }
  });

  refresh();
  setInterval(refresh, 5000);
})();

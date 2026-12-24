// Usage / spend dashboard: GET /api/usage (today + all_time + top_today),
// GET /api/usage/daily?days=N (per-day breakdown), GET /api/spend (budget).
// One delegated Pointer Events listener on the panel (data-action refresh).
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var todayEl = document.getElementById("today-stats");
  var spendEl = document.getElementById("spend-stats");
  var budgetBarEl = document.getElementById("budget-bar");
  var topRowsEl = document.getElementById("top-rows");
  var dailyEl = document.getElementById("daily");
  var daysEl = document.getElementById("usage-days");
  var outputEl = document.getElementById("output");
  var busy = false;

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function statChip(label, value, cls) {
    var chip = document.createElement("div"); chip.className = "stat";
    var v = document.createElement("span"); v.className = "v " + (cls || "");
    v.textContent = esc(value);
    var l = document.createElement("span"); l.className = "l";
    l.textContent = esc(label);
    chip.appendChild(v); chip.appendChild(l); return chip;
  }

  function pctClass(pct) {
    if (pct >= 100) return "over";
    if (pct >= 80) return "warn";
    return "ok";
  }

  function renderUsage(d) {
    if (!d || !d.ok) {
      stateEl.textContent = "error: " + ((d && d.error) || "unknown");
      return;
    }
    stateEl.textContent = "usage ok · today " + (d.today && d.today.calls || 0) +
      " call(s) · all_time " + (d.all_time && d.all_time.calls || 0) + " call(s)";

    todayEl.textContent = "";
    var today = d.today || {};
    todayEl.appendChild(statChip("calls today", today.calls || 0));
    todayEl.appendChild(statChip("tokens in", today.in || 0));
    todayEl.appendChild(statChip("tokens out", today.out || 0));

    var top = d.top_today || [];
    topRowsEl.textContent = "";
    if (!top.length) {
      var tr = document.createElement("tr");
      var td = document.createElement("td"); td.colSpan = 2; td.textContent = "—";
      tr.appendChild(td); topRowsEl.appendChild(tr);
    } else {
      top.forEach(function (m) {
        var tr = document.createElement("tr");
        var td1 = document.createElement("td"); td1.textContent = esc(m.model || "—");
        var td2 = document.createElement("td"); td2.textContent = esc(m.calls);
        tr.appendChild(td1); tr.appendChild(td2); topRowsEl.appendChild(tr);
      });
    }
  }

  function renderSpend(d) {
    if (!d || !d.ok) {
      spendEl.textContent = "spend error: " + ((d && d.error) || "unknown");
      budgetBarEl.textContent = "";
      return;
    }
    spendEl.textContent = "";
    var cls = pctClass(d.pct || 0);
    spendEl.appendChild(statChip("tokens used", d.tokens || 0));
    spendEl.appendChild(statChip("calls", d.calls || 0));
    spendEl.appendChild(statChip("cost USD", (d.cost_usd || 0).toFixed(4)));
    spendEl.appendChild(statChip("budget", d.budget || 0));
    spendEl.appendChild(statChip("pct used", (d.pct || 0) + "%", cls));

    budgetBarEl.textContent = "";
    var bar = document.createElement("div"); bar.className = "bar";
    var fill = document.createElement("div"); fill.className = "bar-fill " + cls;
    var pct = Math.min(100, Math.max(0, d.pct || 0));
    fill.style.width = pct + "%";
    bar.appendChild(fill);
    var lbl = document.createElement("div");
    lbl.className = "l";
    lbl.textContent = "budget used · " + esc((d.date || "")) + " · status: " +
      esc(d.status || "—") + " (" + esc((d.pct || 0)) + "% of " + esc(d.budget || 0) + ")";
    budgetBarEl.appendChild(bar);
    budgetBarEl.appendChild(lbl);
  }

  function renderDaily(d) {
    if (!d || !d.ok) {
      dailyEl.textContent = "daily error: " + ((d && d.error) || "unknown");
      return;
    }
    var rows = d.rows || [];
    dailyEl.textContent = "";
    if (!rows.length) { dailyEl.textContent = "—"; return; }
    var table = document.createElement("table");
    var thead = document.createElement("thead");
    var trh = document.createElement("tr");
    ["day", "calls", "tokens in", "tokens out"].forEach(function (h) {
      var th = document.createElement("th"); th.textContent = h; trh.appendChild(th);
    });
    thead.appendChild(trh); table.appendChild(thead);
    var tbody = document.createElement("tbody");
    rows.forEach(function (r) {
      var tr = document.createElement("tr");
      ["day", "calls", "tokens_in", "tokens_out"].forEach(function (k) {
        var td = document.createElement("td");
        td.textContent = esc(r[k] == null ? "—" : r[k]); tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    dailyEl.appendChild(table);
  }

  function fetchJson(path) {
    return fetch(path).then(function (r) { return r.json(); });
  }

  async function refresh() {
    if (busy) return;
    busy = true;
    outputEl.textContent = "working…";
    try {
      await Promise.all([
        fetchJson("/api/usage").then(renderUsage),
        fetchJson("/api/spend").then(renderSpend)
      ]);
      outputEl.textContent = "";
    } catch (e) {
      outputEl.textContent = "error: " + e.message;
    } finally {
      busy = false;
    }
  }

  async function daily() {
    var days = daysEl.value || "7";
    outputEl.textContent = "working…";
    try {
      var d = await fetchJson("/api/usage/daily?days=" + encodeURIComponent(days));
      renderDaily(d);
      outputEl.textContent = "";
    } catch (e) {
      outputEl.textContent = "error: " + e.message;
    }
  }

  async function topModels() {
    outputEl.textContent = "working…";
    try {
      var d = await fetchJson("/api/usage/models?limit=10");
      if (!d || !d.ok) { outputEl.textContent = d.error; return; }
      var rows = d.rows || [];
      outputEl.textContent = rows.map(function (r) {
        return esc(r.model || "—") + " · " + esc(r.calls) + " call(s)";
      }).join("\n") || "—";
    } catch (e) {
      outputEl.textContent = "error: " + e.message;
    }
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") { refresh(); return; }
    if (action === "daily") { daily(); return; }
    if (action === "top") { topModels(); return; }
  });

  refresh();
  setInterval(refresh, 5000);
})();

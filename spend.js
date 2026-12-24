// Spend panel: read-only GET /api/spend (today's token usage vs daily budget).
// One delegated Pointer Events listener on the panel. Auto-refresh 5s.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("spend-stats");
  var barEl = document.getElementById("budget-bar");
  var detailEl = document.getElementById("spend-detail");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function statusClass(status) {
    return status === "over" ? "over" : (status === "warn" ? "warn" : "ok");
  }
  function getJSON(path) {
    return fetch(path).then(function (r) { return r.json(); })
      .catch(function () { return null; });
  }
  function statChip(label, value, cls) {
    var chip = document.createElement("div"); chip.className = "stat";
    var v = document.createElement("span"); v.className = "v " + esc(cls);
    v.textContent = esc(value);
    var l = document.createElement("span"); l.className = "l";
    l.textContent = esc(label);
    chip.appendChild(v); chip.appendChild(l); return chip;
  }
  function entry(k, v) {
    var el = document.createElement("div"); el.className = "entry";
    var kk = document.createElement("div"); kk.className = "k";
    kk.textContent = esc(k);
    var vv = document.createElement("div"); vv.className = "v";
    vv.textContent = esc(v);
    el.appendChild(kk); el.appendChild(vv); return el;
  }

  function render(s) {
    var ok = s && s.ok;
    stateEl.textContent = ok ? ("spend · " + (s.date || "—")) : "spend unavailable";
    statsEl.textContent = "";
    if (ok) {
      var cls = statusClass(s.status);
      statsEl.appendChild(statChip("calls", s.calls, cls));
      statsEl.appendChild(statChip("tokens in", s.tokens_in, cls));
      statsEl.appendChild(statChip("tokens out", s.tokens_out, cls));
      statsEl.appendChild(statChip("tokens total", s.tokens, cls));
      statsEl.appendChild(statChip("cost", "$" + s.cost_usd, cls));
      statsEl.appendChild(statChip("budget", s.budget, cls));
      statsEl.appendChild(statChip("used", s.pct + "%", cls));
    }

    barEl.textContent = "";
    if (ok) {
      var fill = document.createElement("div"); fill.className = "bar-fill " + statusClass(s.status);
      fill.style.width = Math.min(100, Math.max(0, s.pct)) + "%";
      var bar = document.createElement("div"); bar.className = "bar";
      bar.appendChild(fill);
      var cap = document.createElement("div"); cap.className = "stat";
      var capv = document.createElement("span"); capv.className = "v " + statusClass(s.status);
      capv.textContent = (s.pct || 0) + "% of " + s.budget + " tokens";
      var capl = document.createElement("span"); capl.className = "l";
      capl.textContent = "daily budget · status: " + esc(s.status);
      cap.appendChild(capv); cap.appendChild(capl);
      barEl.appendChild(bar); barEl.appendChild(cap);
    }

    detailEl.textContent = "";
    if (ok) {
      detailEl.appendChild(entry("date", s.date));
      detailEl.appendChild(entry("status", s.status));
      detailEl.appendChild(entry("tokens_in", String(s.tokens_in)));
      detailEl.appendChild(entry("tokens_out", String(s.tokens_out)));
      detailEl.appendChild(entry("cost_usd", String(s.cost_usd)));
      detailEl.appendChild(entry("budget", String(s.budget)));
      detailEl.appendChild(entry("pct", String(s.pct) + "%"));
    } else {
      detailEl.textContent = "—";
    }
  }

  function refresh() {
    getJSON("/api/spend").then(function (s) { render(s); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

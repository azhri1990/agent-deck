// Audit dashboard: GET /api/audit (recent tool/path/risk/outcome entries).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var auditEl = document.getElementById("audit");
  var limitEl = document.getElementById("audit-limit");
  var outputEl = document.getElementById("output");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function statChip(label, value) {
    var chip = document.createElement("div"); chip.className = "stat";
    var v = document.createElement("span"); v.className = "v";
    v.textContent = esc(value);
    var l = document.createElement("span"); l.className = "l";
    l.textContent = esc(label);
    chip.appendChild(v); chip.appendChild(l); return chip;
  }

  function riskClass(r) {
    var s = String(r || "").toLowerCase();
    if (s === "denied" || s === "deny" || s === "error" || s === "failed") return "err";
    if (s === "warn" || s === "pending" || s === "allowed?") return "warn";
    if (s === "ok" || s === "allow" || s === "approved") return "ok";
    return "";
  }

  function render(d) {
    var items = (d && d.entries) || [];
    stateEl.textContent = items.length + " entry(ies)";
    statsEl.textContent = "";
    var riskCounts = {};
    items.forEach(function (it) {
      var r = String(it.risk || "unknown").toLowerCase();
      riskCounts[r] = (riskCounts[r] || 0) + 1;
    });
    Object.keys(riskCounts).sort().forEach(function (r) {
      statsEl.appendChild(statChip(r, riskCounts[r]));
    });

    auditEl.textContent = "";
    if (!items.length) { auditEl.textContent = "—"; return; }
    items.forEach(function (it) {
      var el = document.createElement("div"); el.className = "entry";
      var meta = document.createElement("div"); meta.className = "meta mono";
      meta.textContent = "#" + esc(it.id) + " · " + esc((it.ts || "").slice(0, 19)) +
        " · " + esc(it.tool || "—") + " · " + esc(it.path || "—");
      var val = document.createElement("div"); val.className = "v " + riskClass(it.risk);
      val.textContent = "risk: " + esc(it.risk || "—") + " · outcome: " + esc(it.outcome || "—");
      el.appendChild(meta); el.appendChild(val);
      auditEl.appendChild(el);
    });
  }

  function refresh() {
    var limit = limitEl.value || "50";
    outputEl.textContent = "working…";
    fetch("/api/audit?limit=" + encodeURIComponent(limit))
      .then(function (r) { return r.json(); }).then(function (d) {
        render(d);
        outputEl.textContent = "";
      }).catch(function (e) {
        stateEl.textContent = "error: " + e.message;
        outputEl.textContent = "";
      });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") { refresh(); return; }
  });

  limitEl.addEventListener("keydown", function (e) { if (e.key === "Enter") refresh(); });

  refresh();
  setInterval(refresh, 5000);
})();

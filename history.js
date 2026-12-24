// History dashboard: GET /api/history (recent chat messages).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var historyEl = document.getElementById("history");
  var qEl = document.getElementById("history-q");
  var limitEl = document.getElementById("history-limit");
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

  function render(d) {
    var msgs = (d && d.messages) || [];
    stateEl.textContent = msgs.length + " message(s)";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("shown", msgs.length));
    var roles = {};
    msgs.forEach(function (m) { roles[m.role || "?"] = (roles[m.role || "?"] || 0) + 1; });
    Object.keys(roles).forEach(function (r) { statsEl.appendChild(statChip(r, roles[r])); });

    historyEl.textContent = "";
    if (!msgs.length) { historyEl.textContent = "—"; return; }
    msgs.forEach(function (m) {
      var el = document.createElement("div");
      el.className = "entry " + (m.role || "");
      var meta = document.createElement("div"); meta.className = "meta mono";
      meta.textContent = "#" + esc(m.id) + " · " + esc(m.role || "?") + " · " +
        esc((m.ts || "").slice(0, 16)) + " · via " + esc(m.via || "—") +
        (m.model ? " · " + esc(m.model) : "");
      var body = document.createElement("div"); body.className = "v";
      body.textContent = esc(m.text || "");
      el.appendChild(meta); el.appendChild(body);
      historyEl.appendChild(el);
    });
  }

  function refresh() {
    var q = qEl.value || "";
    var limit = limitEl.value || "50";
    outputEl.textContent = "working…";
    var url = "/api/history?limit=" + encodeURIComponent(limit);
    if (q) url += "&q=" + encodeURIComponent(q);
    fetch(url).then(function (r) { return r.json(); }).then(function (d) {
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

  qEl.addEventListener("keydown", function (e) { if (e.key === "Enter") refresh(); });
  qEl.addEventListener("input", function () { refresh(); });
  limitEl.addEventListener("keydown", function (e) { if (e.key === "Enter") refresh(); });

  refresh();
  setInterval(refresh, 5000);
})();

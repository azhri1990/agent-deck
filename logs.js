// Logs dashboard: GET /api/logs (tail of deck.log).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var logListEl = document.getElementById("log-list");
  var linesEl = document.getElementById("logs-lines");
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
    if (!d || !d.ok) {
      stateEl.textContent = "error: " + ((d && d.error) || "unknown");
      statsEl.textContent = "";
      logListEl.textContent = "—";
      return;
    }
    var lines = d.lines || [];
    stateEl.textContent = (d.path || "deck.log") + " · " + lines.length + " line(s)";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("lines", lines.length));
    statsEl.appendChild(statChip("bytes", lines.reduce(function (a, l) { return a + l.length; }, 0)));

    var text = lines.join("\n");
    logListEl.textContent = text || "—";
    logListEl.scrollTop = logListEl.scrollHeight;
  }

  function refresh() {
    var lines = linesEl.value || "100";
    outputEl.textContent = "working…";
    fetch("/api/logs?lines=" + encodeURIComponent(lines))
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

  linesEl.addEventListener("keydown", function (e) { if (e.key === "Enter") refresh(); });

  refresh();
  setInterval(refresh, 5000);
})();

// Local (Ollama) dashboard: GET /api/local (installed local models).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var modelsEl = document.getElementById("models");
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
      modelsEl.textContent = "—";
      return;
    }
    var items = d.models || [];
    stateEl.textContent = (d.count || 0) + " model(s) · Ollama";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("count", d.count || 0));

    modelsEl.textContent = "";
    if (!items.length) { modelsEl.textContent = "—"; return; }
    items.forEach(function (m) {
      var el = document.createElement("div"); el.className = "entry";
      var meta = document.createElement("div"); meta.className = "meta mono";
      meta.textContent = esc(m);
      el.appendChild(meta);
      modelsEl.appendChild(el);
    });
  }

  function refresh(force) {
    outputEl.textContent = "working…";
    fetch("/api/local" + (force ? "?force=1" : ""))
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
    if (action === "refresh") { refresh(false); return; }
    if (action === "force") { refresh(true); return; }
  });

  refresh(false);
  setInterval(function () { refresh(false); }, 5000);
})();

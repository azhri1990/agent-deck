// Agents dashboard: GET /api/agents (installed agent CLIs + versions).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var agentsEl = document.getElementById("agents");
  var outputEl = document.getElementById("output");
  var busy = false;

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
      agentsEl.textContent = "—";
      return;
    }
    var items = d.agents || [];
    stateEl.textContent = (d.installed || 0) + " installed of " + items.length;
    statsEl.textContent = "";
    statsEl.appendChild(statChip("total", items.length));
    statsEl.appendChild(statChip("installed", d.installed || 0));

    agentsEl.textContent = "";
    if (!items.length) { agentsEl.textContent = "—"; return; }
    items.forEach(function (a) {
      var el = document.createElement("div");
      el.className = "entry" + (a.installed ? "" : " missing");
      var meta = document.createElement("div"); meta.className = "meta mono";
      meta.textContent = esc(a.name || "—") + " · " + esc(a.command || "");
      var title = document.createElement("div"); title.className = "v";
      title.textContent = a.installed ? (a.version || "(no version)") : "not installed";
      var pathLine = document.createElement("div"); pathLine.className = "meta mono";
      pathLine.textContent = a.path || "—";
      el.appendChild(meta); el.appendChild(title); el.appendChild(pathLine);
      agentsEl.appendChild(el);
    });
  }

  function refresh(force) {
    outputEl.textContent = "working…";
    fetch("/api/agents" + (force ? "?force=1" : ""))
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

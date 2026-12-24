// Companion briefing panel: read-only GET /api/companion/briefing.
// One delegated Pointer Events listener on the panel. Auto-refresh 5s.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var briefingEl = document.getElementById("cb-briefing");
  var topicsEl = document.getElementById("cb-topics");
  var modelsEl = document.getElementById("cb-models");
  var detailEl = document.getElementById("cb-detail");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function getJSON(path) {
    return fetch(path).then(function (r) { return r.json(); })
      .catch(function () { return null; });
  }
  function entry(k, v) {
    var el = document.createElement("div"); el.className = "entry";
    var kk = document.createElement("div"); kk.className = "k";
    kk.textContent = esc(k);
    var vv = document.createElement("div"); vv.className = "v";
    vv.textContent = esc(v);
    el.appendChild(kk); el.appendChild(vv); return el;
  }

  function render(d) {
    var ok = d && d.ok;
    stateEl.textContent = ok ? "companion briefing" : "companion briefing unavailable";
    if (!ok) {
      briefingEl.textContent = "—";
      topicsEl.textContent = "—";
      modelsEl.textContent = "—";
      detailEl.textContent = "—";
      return;
    }
    briefingEl.textContent = esc(d.briefing || "—");

    topicsEl.textContent = "";
    var topics = d.topics || [];
    for (var t = 0; t < topics.length; t++) {
      var chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = esc(topics[t]);
      topicsEl.appendChild(chip);
    }
    if (!topics.length) topicsEl.textContent = "—";

    modelsEl.textContent = "";
    var models = d.models || [];
    for (var m = 0; m < models.length; m++) {
      var mc = document.createElement("span");
      mc.className = "chip";
      mc.textContent = esc(models[m]);
      modelsEl.appendChild(mc);
    }
    if (!models.length) modelsEl.textContent = "—";

    detailEl.textContent = "";
    detailEl.appendChild(entry("briefing", d.briefing || "—"));
    detailEl.appendChild(entry("topics", topics.join(", ") || "—"));
    detailEl.appendChild(entry("models", models.join(", ") || "—"));
  }

  function refresh() {
    getJSON("/api/companion/briefing").then(function (d) { render(d); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

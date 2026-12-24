// Companion digest panel: read-only GET /api/companion/digest.
// One delegated Pointer Events listener on the panel. Auto-refresh 5s.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var summaryEl = document.getElementById("cd-summary");
  var countsEl = document.getElementById("cd-counts");
  var topicsEl = document.getElementById("cd-topics");
  var modelsEl = document.getElementById("cd-models");
  var detailEl = document.getElementById("cd-detail");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function getJSON(path) {
    return fetch(path).then(function (r) { return r.json(); })
      .catch(function () { return null; });
  }
  function statChip(label, value) {
    var chip = document.createElement("div"); chip.className = "stat";
    var v = document.createElement("span"); v.className = "v ok";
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

  function render(d) {
    var ok = d && d.ok;
    stateEl.textContent = ok ? "companion digest" : "companion digest unavailable";
    if (!ok) {
      summaryEl.textContent = "—";
      countsEl.textContent = "";
      topicsEl.textContent = "—";
      modelsEl.textContent = "—";
      detailEl.textContent = "—";
      return;
    }
    summaryEl.textContent = "";
    var sk = document.createElement("div"); sk.className = "k";
    sk.textContent = "summary";
    var sv = document.createElement("div"); sv.className = "v";
    sv.textContent = esc(d.summary || "—");
    summaryEl.appendChild(sk); summaryEl.appendChild(sv);

    countsEl.textContent = "";
    var counts = d.counts || {};
    var keys = Object.keys(counts);
    for (var i = 0; i < keys.length; i++) {
      countsEl.appendChild(statChip(keys[i], counts[keys[i]]));
    }
    if (!keys.length) countsEl.textContent = "—";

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
    detailEl.appendChild(entry("summary", d.summary || "—"));
    detailEl.appendChild(entry("topics", topics.join(", ") || "—"));
    detailEl.appendChild(entry("models", models.join(", ") || "—"));
    for (var c = 0; c < keys.length; c++) {
      detailEl.appendChild(entry(keys[c], String(counts[keys[c]])));
    }
  }

  function refresh() {
    getJSON("/api/companion/digest").then(function (d) { render(d); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

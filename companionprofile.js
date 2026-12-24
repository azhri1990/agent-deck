// Companion profile panel: read-only GET /api/companion/profile.
// One delegated Pointer Events listener on the panel. Auto-refresh 5s.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("cp-stats");
  var rangeEl = document.getElementById("cp-range");
  var topicsEl = document.getElementById("cp-topics");
  var modelsEl = document.getElementById("cp-models");
  var detailEl = document.getElementById("cp-detail");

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
    var topics = (ok && d.topics) ? d.topics : [];
    var models = (ok && d.models) ? d.models : [];
    stateEl.textContent = ok ? "companion profile" : "companion profile unavailable";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("topics", topics.length));
    statsEl.appendChild(statChip("models", models.length));
    statsEl.appendChild(statChip("events", ok ? String(d.events || 0) : "—"));

    rangeEl.textContent = "";
    if (ok && d.since && d.until) {
      rangeEl.appendChild(entry("range", d.since + " .. " + d.until));
    } else {
      rangeEl.textContent = "—";
    }

    topicsEl.textContent = "";
    for (var t = 0; t < topics.length; t++) {
      var chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = esc(topics[t].topic || "?");
      topicsEl.appendChild(chip);
    }
    if (!topics.length) topicsEl.textContent = "—";

    modelsEl.textContent = "";
    for (var m = 0; m < models.length; m++) {
      var mc = document.createElement("span");
      mc.className = "chip";
      mc.textContent = esc(models[m].model || "?") + " (" + (models[m].hits || 0) + ")";
      modelsEl.appendChild(mc);
    }
    if (!models.length) modelsEl.textContent = "—";

    detailEl.textContent = "";
    if (ok) {
      for (var i = 0; i < topics.length; i++) {
        detailEl.appendChild(entry(topics[i].topic,
          (topics[i].confidence || 0) + " conf · " + (topics[i].hits || 0) + " hits"));
      }
      for (var j = 0; j < models.length; j++) {
        detailEl.appendChild(entry(models[j].model,
          (models[j].hits || 0) + " hits"));
      }
    } else {
      detailEl.textContent = "—";
    }
  }

  function refresh() {
    getJSON("/api/companion/profile").then(function (d) { render(d); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

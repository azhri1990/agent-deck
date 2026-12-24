// Usage models panel: read-only GET /api/usage/models (top models by message count).
// One delegated Pointer Events listener on the panel. Auto-refresh 5s.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("um-stats");
  var listEl = document.getElementById("um-list");
  var detailEl = document.getElementById("um-detail");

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
    var models = (ok && d.models) ? d.models : [];
    stateEl.textContent = ok ? ("usage models · " + models.length) : "usage models unavailable";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("models", models.length));
    var total = 0;
    for (var i = 0; i < models.length; i++) total += (models[i].messages || 0);
    statsEl.appendChild(statChip("messages", total));

    listEl.textContent = "";
    if (ok && models.length) {
      var max = models[0].messages || 1;
      for (var j = 0; j < models.length; j++) {
        var m = models[j];
        var el = document.createElement("div"); el.className = "entry";
        var kk = document.createElement("div"); kk.className = "k";
        kk.textContent = esc(m.model || "—");
        var bar = document.createElement("div"); bar.className = "bar";
        var fill = document.createElement("div"); fill.className = "bar-fill";
        fill.style.width = Math.min(100, Math.round(((m.messages || 0) / max) * 100)) + "%";
        bar.appendChild(fill);
        var vv = document.createElement("div"); vv.className = "v";
        vv.textContent = (m.messages || 0) + " messages";
        el.appendChild(kk); el.appendChild(bar); el.appendChild(vv);
        listEl.appendChild(el);
      }
    } else {
      listEl.textContent = "—";
    }

    detailEl.textContent = "";
    if (ok && models.length) {
      for (var k = 0; k < models.length; k++) {
        detailEl.appendChild(entry(models[k].model || "—", String(models[k].messages || 0) + " messages"));
      }
    } else {
      detailEl.textContent = "—";
    }
  }

  function refresh() {
    getJSON("/api/usage/models").then(function (d) { render(d); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

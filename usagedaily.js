// Usage daily panel: read-only GET /api/usage/daily (per-day message counts).
// One delegated Pointer Events listener on the panel. Auto-refresh 5s.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("ud-stats");
  var listEl = document.getElementById("ud-list");
  var detailEl = document.getElementById("ud-detail");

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
    var days = (ok && d.days) ? d.days : [];
    stateEl.textContent = ok ? ("usage daily · " + days.length + " days") : "usage daily unavailable";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("days", days.length));
    var total = 0;
    for (var i = 0; i < days.length; i++) total += (days[i].calls || 0);
    statsEl.appendChild(statChip("calls", total));

    listEl.textContent = "";
    if (ok && days.length) {
      var max = 1;
      for (var j = 0; j < days.length; j++) {
        if ((days[j].calls || 0) > max) max = days[j].calls;
      }
      for (var k = 0; k < days.length; k++) {
        var day = days[k];
        var el = document.createElement("div"); el.className = "entry";
        var kk = document.createElement("div"); kk.className = "k";
        kk.textContent = esc(day.date || "—");
        var bar = document.createElement("div"); bar.className = "bar";
        var fill = document.createElement("div"); fill.className = "bar-fill";
        fill.style.width = Math.min(100, Math.round(((day.calls || 0) / max) * 100)) + "%";
        bar.appendChild(fill);
        var vv = document.createElement("div"); vv.className = "v";
        vv.textContent = (day.calls || 0) + " calls · " + (day.chars || 0) + " chars";
        el.appendChild(kk); el.appendChild(bar); el.appendChild(vv);
        listEl.appendChild(el);
      }
    } else {
      listEl.textContent = "—";
    }

    detailEl.textContent = "";
    if (ok && days.length) {
      for (var m = 0; m < days.length; m++) {
        detailEl.appendChild(entry(days[m].date || "—",
          (days[m].calls || 0) + " calls · " + (days[m].chars || 0) + " chars"));
      }
    } else {
      detailEl.textContent = "—";
    }
  }

  function refresh() {
    getJSON("/api/usage/daily").then(function (d) { render(d); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

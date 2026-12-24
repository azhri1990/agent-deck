// SelfHeal status panel: read-only GET /api/selfheal/status.
// One delegated Pointer Events listener on the panel. Auto-refresh 5s.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("ss-stats");
  var scoreEl = document.getElementById("ss-score");
  var listEl = document.getElementById("ss-list");
  var detailEl = document.getElementById("ss-detail");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function getJSON(path) {
    return fetch(path).then(function (r) { return r.json(); })
      .catch(function () { return null; });
  }
  function statChip(label, value, cls) {
    var chip = document.createElement("div"); chip.className = "stat";
    var v = document.createElement("span"); v.className = "v " + esc(cls || "");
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
    var score = ok ? (typeof d.score === "number" ? d.score : 100) : null;
    var cls = score == null ? "over" : (score >= 80 ? "ok" : (score >= 60 ? "warn" : "over"));
    stateEl.textContent = ok ? ("selfheal status · score " + score) : "selfheal status unavailable";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("score", score == null ? "—" : String(score), cls));
    statsEl.appendChild(statChip("checks", ok ? String((d.checks || []).length) : "—", "ok"));
    statsEl.appendChild(statChip("elapsed_ms", ok && d.elapsed_ms ? String(d.elapsed_ms) : "—"));

    scoreEl.textContent = "";
    scoreEl.appendChild(entry("score", String(score == null ? "—" : score)));
    scoreEl.appendChild(entry("elapsed_ms", ok && d.elapsed_ms ? String(d.elapsed_ms) : "—"));
    scoreEl.appendChild(entry("status", ok ? "ok" : "degraded"));

    listEl.textContent = "";
    if (ok && d.checks) {
      for (var i = 0; i < d.checks.length; i++) {
        var c = d.checks[i];
        var el = document.createElement("div"); el.className = "entry";
        var kk = document.createElement("div"); kk.className = "k";
        kk.textContent = esc(c.name || "—");
        var vv = document.createElement("div"); vv.className = "v";
        vv.textContent = (c.ok ? "ok" : "FAIL") + " · " + esc(c.detail || "");
        el.appendChild(kk); el.appendChild(vv);
        listEl.appendChild(el);
      }
    } else {
      listEl.textContent = "—";
    }

    detailEl.textContent = "";
    if (ok && d.checks) {
      for (var k = 0; k < d.checks.length; k++) {
        detailEl.appendChild(entry(d.checks[k].name || "—",
          (d.checks[k].ok ? "ok" : "FAIL") + " · " + esc(d.checks[k].detail || "") +
          (d.checks[k].critical ? " · critical" : "")));
      }
    } else {
      detailEl.textContent = "—";
    }
  }

  function refresh() {
    getJSON("/api/selfheal/status").then(function (d) { render(d); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

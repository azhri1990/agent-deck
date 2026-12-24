// SelfHeal errors panel: read-only GET /api/selfheal/errors.
// One delegated Pointer Events listener on the panel. Auto-refresh 5s.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("sh-stats");
  var listEl = document.getElementById("sh-list");
  var detailEl = document.getElementById("sh-detail");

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
    var errors = (ok && d.errors) ? d.errors : [];
    stateEl.textContent = ok ? ("selfheal errors · " + errors.length) : "selfheal errors unavailable";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("errors", errors.length));
    statsEl.appendChild(statChip("oldest", errors.length ? (errors[errors.length - 1].ts || "—") : "—"));

    listEl.textContent = "";
    if (ok && errors.length) {
      for (var i = 0; i < errors.length; i++) {
        var e = errors[i];
        var el = document.createElement("div"); el.className = "entry";
        var kk = document.createElement("div"); kk.className = "k";
        kk.textContent = esc(e.ts || "—");
        var bar = document.createElement("div"); bar.className = "v";
        bar.textContent = esc(e.kind || "—");
        var vv = document.createElement("div"); vv.className = "v";
        vv.textContent = esc(e.detail || "—");
        var hint = document.createElement("div"); hint.className = "v";
        hint.textContent = e.hint ? ("hint: " + esc(e.hint)) : "";
        el.appendChild(kk); el.appendChild(bar); el.appendChild(vv);
        if (hint.textContent) el.appendChild(hint);
        listEl.appendChild(el);
      }
    } else {
      listEl.textContent = "—";
    }

    detailEl.textContent = "";
    if (ok && errors.length) {
      for (var k = 0; k < errors.length; k++) {
        detailEl.appendChild(entry(errors[k].ts || "—",
          errors[k].kind + " · " + (errors[k].detail || "")));
      }
    } else {
      detailEl.textContent = "—";
    }
  }

  function refresh() {
    getJSON("/api/selfheal/errors").then(function (d) { render(d); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

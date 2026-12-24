// SelfHeal last panel: read-only GET /api/selfheal/last.
// One delegated Pointer Events listener on the panel. Auto-refresh 5s.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var lastEl = document.getElementById("sl-last");
  var infoEl = document.getElementById("sl-info");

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
    var last = ok ? d.last : null;
    stateEl.textContent = ok ? "selfheal last" : "selfheal last unavailable";
    lastEl.textContent = "";
    infoEl.textContent = "";
    if (ok) {
      infoEl.appendChild(entry("interval_s", d.interval != null ? String(d.interval) : "—"));
      if (last) {
        lastEl.appendChild(entry("last", last));
      } else {
        lastEl.textContent = "—";
      }
    } else {
      lastEl.textContent = "—";
    }
  }

  function refresh() {
    getJSON("/api/selfheal/last").then(function (d) { render(d); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

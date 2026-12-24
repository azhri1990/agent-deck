// Version panel: read-only GET /api/version.
// One delegated Pointer Events listener on the panel. Auto-refresh 5s.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var infoEl = document.getElementById("v-info");
  var detailEl = document.getElementById("v-detail");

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
    var ok = d && d.version;
    stateEl.textContent = ok ? ("version · " + d.version) : "version unavailable";
    infoEl.textContent = "";
    detailEl.textContent = "";
    if (ok) {
      infoEl.appendChild(entry("version", d.version));
      infoEl.appendChild(entry("python", d.python || "—"));
      infoEl.appendChild(entry("pid", d.pid != null ? String(d.pid) : "—"));
      infoEl.appendChild(entry("uptime_s", d.uptime_s != null ? String(d.uptime_s) : "—"));
      infoEl.appendChild(entry("app_dir", d.app_dir || "—"));
      detailEl.textContent = "app version " + esc(d.version);
    } else {
      infoEl.textContent = "—";
      detailEl.textContent = "—";
    }
  }

  function refresh() {
    getJSON("/api/version").then(function (d) { render(d); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

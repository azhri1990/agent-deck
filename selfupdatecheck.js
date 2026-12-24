// SelfUpdate check panel: read-only GET /api/selfupdate/check.
// One delegated Pointer Events listener on the panel. Auto-refresh 5s.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("su-stats");
  var updateEl = document.getElementById("su-update");
  var bundlesEl = document.getElementById("su-bundles");
  var detailEl = document.getElementById("su-detail");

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
    var v = document.createElement("span"); v.className = "v " + (cls || "ok");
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
    var ok = d && d.current != null;
    var avail = ok ? !!d.update_available : null;
    stateEl.textContent = ok ? ("current " + d.current) : "selfupdate check unavailable";

    statsEl.textContent = "";
    statsEl.appendChild(statChip("current", ok ? d.current : "—", "ok"));
    statsEl.appendChild(statChip("update available", ok ? (avail ? "yes" : "no") : "—",
      avail ? "warn" : "ok"));
    statsEl.appendChild(statChip("bundles", ok && d.bundles ? String(d.bundles.length) : "—", "ok"));

    updateEl.textContent = "";
    if (ok) {
      if (avail) {
        updateEl.appendChild(entry("update_available", "yes — a newer bundle is available"));
      } else {
        updateEl.appendChild(entry("update_available", "no — current version is up to date"));
      }
    } else {
      updateEl.textContent = "—";
    }

    bundlesEl.textContent = "";
    if (ok && d.bundles && d.bundles.length) {
      for (var i = 0; i < d.bundles.length; i++) {
        bundlesEl.appendChild(entry("bundle " + (i + 1), JSON.stringify(d.bundles[i])));
      }
    } else {
      bundlesEl.textContent = "—";
    }

    detailEl.textContent = "";
    if (ok) {
      detailEl.appendChild(entry("current", d.current));
      detailEl.appendChild(entry("update_available", String(!!d.update_available)));
      detailEl.appendChild(entry("bundle_count", d.bundles ? String(d.bundles.length) : "0"));
    } else {
      detailEl.textContent = "—";
    }
  }

  function refresh() {
    getJSON("/api/selfupdate/check").then(function (d) { render(d); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

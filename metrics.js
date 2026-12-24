// Metrics dashboard: GET /api/metrics (operational snapshot).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var latencyEl = document.getElementById("latency");
  var breakersEl = document.getElementById("breakers");
  var outputEl = document.getElementById("output");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function statChip(label, value) {
    var chip = document.createElement("div"); chip.className = "stat";
    var v = document.createElement("span"); v.className = "v";
    v.textContent = esc(value);
    var l = document.createElement("span"); l.className = "l";
    l.textContent = esc(label);
    chip.appendChild(v); chip.appendChild(l); return chip;
  }

  function render(d) {
    if (!d || !d.ok) {
      stateEl.textContent = "error: " + ((d && d.error) || "unknown");
      statsEl.textContent = "";
      latencyEl.textContent = "—";
      breakersEl.textContent = "—";
      return;
    }
    stateEl.textContent = "v" + esc(d.version || "—") + " · up " + esc(d.uptime_s || 0) + "s";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("requests", Object.keys(d.requests || {}).length));
    statsEl.appendChild(statChip("pending queue", d.queue_pending || 0));
    statsEl.appendChild(statChip("pty sessions", d.pty_sessions || 0));
    statsEl.appendChild(statChip("models cached", d.models_cached ? "yes" : "no"));
    statsEl.appendChild(statChip("cache age s", d.models_cache_age_s != null ? d.models_cache_age_s : "—"));

    latencyEl.textContent = "";
    var lat = d.latency || {};
    var latKeys = Object.keys(lat);
    if (!latKeys.length) { latencyEl.textContent = "—"; }
    latKeys.slice(0, 10).forEach(function (k) {
      var e = lat[k] || {};
      var entry = document.createElement("div"); entry.className = "entry";
      var key = document.createElement("div"); key.className = "k mono";
      key.textContent = esc(k);
      var val = document.createElement("div"); val.className = "v";
      val.textContent = esc(e.n + " calls · " + esc(e.avg_ms) + " ms avg");
      entry.appendChild(key); entry.appendChild(val);
      latencyEl.appendChild(entry);
    });

    breakersEl.textContent = "";
    var br = d.provider_breakers || {};
    var brKeys = Object.keys(br);
    if (!brKeys.length) { breakersEl.textContent = "—"; }
    brKeys.forEach(function (k) {
      var el = document.createElement("div");
      el.className = "entry " + (br[k] === "open" ? "open" : "closed");
      var key = document.createElement("div"); key.className = "k mono";
      key.textContent = esc(k) + " · " + esc(br[k]);
      el.appendChild(key);
      breakersEl.appendChild(el);
    });
  }

  function refresh() {
    outputEl.textContent = "working…";
    fetch("/api/metrics").then(function (r) { return r.json(); }).then(function (d) {
      render(d);
      outputEl.textContent = "";
    }).catch(function (e) {
      stateEl.textContent = "error: " + e.message;
      outputEl.textContent = "";
    });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") { refresh(); return; }
  });

  refresh();
  setInterval(refresh, 5000);
})();

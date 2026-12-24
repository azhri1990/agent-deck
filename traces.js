// Trace dashboard: recent OmniRoute call logs via GET /api/traces.
// One delegated Pointer Events listener on the panel (data-action refresh).
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var rowsEl = document.getElementById("trace-rows");
  var limitEl = document.getElementById("traces-limit");
  var outputEl = document.getElementById("output");
  var busy = false;

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function statusColor(s) {
    var n = parseInt(s, 10);
    if (n >= 200 && n < 300) return "ok";
    if (n >= 400) return "err";
    return "";
  }

  function render(d) {
    if (!d || !d.ok) {
      stateEl.textContent = "error: " + ((d && d.error) || "unknown");
      statsEl.textContent = "";
      rowsEl.textContent = "";
      return;
    }
    var stats = d.stats || {};
    var traces = d.traces || [];
    stateEl.textContent = (d.count || 0) + " trace(s) · limit " +
      esc(limitEl.value || "20");

    // Stats chips.
    statsEl.textContent = "";
    var chips = [
      { v: stats.calls, l: "calls" },
      { v: stats.errors, l: "errors", cls: stats.errors ? "err" : "" },
      { v: stats.avg_ms, l: "avg ms" },
      { v: (d.count || 0), l: "returned" }
    ];
    chips.forEach(function (c) {
      var chip = document.createElement("div"); chip.className = "stat";
      var v = document.createElement("span"); v.className = "v " + (c.cls || "");
      v.textContent = esc(c.v);
      var l = document.createElement("span"); l.className = "l";
      l.textContent = esc(c.l);
      chip.appendChild(v); chip.appendChild(l); statsEl.appendChild(chip);
    });

    var top = stats.top_models || [];
    if (top.length) {
      var tm = document.createElement("div"); tm.className = "stat";
      var tv = document.createElement("span"); tv.className = "v mono";
      tv.textContent = top.map(function (m) { return m.model + "×" + m.calls; }).join("  ·  ");
      var tl = document.createElement("span"); tl.className = "l";
      tl.textContent = "top models";
      tm.appendChild(tv); tm.appendChild(tl); statsEl.appendChild(tm);
    }

    rowsEl.textContent = "";
    if (!traces.length) {
      var tr = document.createElement("tr");
      var td = document.createElement("td"); td.colSpan = 8; td.textContent = "—";
      tr.appendChild(td); rowsEl.appendChild(tr);
      return;
    }
    traces.forEach(function (t) {
      var tr = document.createElement("tr");
      var cls = statusColor(t.status);
      function cell(v, c) { var td = document.createElement("td");
        if (c) td.className = c; td.textContent = esc(v); return td; }
      tr.appendChild(cell((t.timestamp || "").slice(0, 16)));
      tr.appendChild(cell(t.status, cls));
      tr.appendChild(cell(t.method));
      tr.appendChild(cell(t.path, "mono"));
      tr.appendChild(cell(t.model || "—", "mono"));
      tr.appendChild(cell(t.provider || "—"));
      tr.appendChild(cell(t.duration != null ? t.duration : "—"));
      tr.appendChild(cell((t.tokens_in || 0) + "+" + (t.tokens_out || 0),
                          t.tokens_cache_read ? "+cache" : ""));
      rowsEl.appendChild(tr);
    });
  }

  function refresh() {
    var limit = limitEl.value || "20";
    fetch("/api/traces?limit=" + encodeURIComponent(limit))
      .then(function (r) { return r.json(); }).then(render)
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") { refresh(); return; }
    if (action === "limit") { refresh(); return; }
  });

  refresh();
  setInterval(refresh, 5000);
})();

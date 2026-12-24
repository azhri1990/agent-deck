// Queue dashboard: GET /api/queue (recent retry items) + POST
// /api/queue/flush and /api/queue/clear. One delegated Pointer Events listener.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var queueEl = document.getElementById("queue");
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
    var items = (d && d.items) || [];
    stateEl.textContent = items.length + " item(s)";
    statsEl.textContent = "";
    var pending = 0, done = 0, failed = 0;
    items.forEach(function (it) {
      if (it.status === "pending") pending++;
      else if (it.status === "done") done++;
      else failed++;
    });
    statsEl.appendChild(statChip("total", items.length));
    statsEl.appendChild(statChip("pending", pending));
    statsEl.appendChild(statChip("done", done));
    statsEl.appendChild(statChip("failed", failed));

    queueEl.textContent = "";
    if (!items.length) { queueEl.textContent = "—"; return; }
    items.forEach(function (it) {
      var el = document.createElement("div");
      el.className = "entry " + (it.status || "");
      var meta = document.createElement("div"); meta.className = "meta mono";
      meta.textContent = "#" + esc(it.id) + " · " + esc(it.status || "?") + " · " +
        esc((it.ts || "").slice(0, 16));
      var body = document.createElement("div"); body.className = "v";
      var p = it.payload || {};
      body.textContent = esc(JSON.stringify(p) !== "undefined" ? JSON.stringify(p) : "");
      el.appendChild(meta); el.appendChild(body);
      queueEl.appendChild(el);
    });
  }

  function refresh() {
    outputEl.textContent = "working…";
    fetch("/api/queue").then(function (r) { return r.json(); }).then(function (d) {
      render(d);
      outputEl.textContent = "";
    }).catch(function (e) {
      stateEl.textContent = "error: " + e.message;
      outputEl.textContent = "";
    });
  }

  function post(path, okMsg) {
    outputEl.textContent = "working…";
    fetch(path, { method: "POST" }).then(function (r) { return r.json(); })
      .then(function (d) {
        outputEl.textContent = esc(okMsg) + "\n" + esc(JSON.stringify(d, null, 2));
        refresh();
      }).catch(function (e) {
        outputEl.textContent = "error: " + e.message;
      });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") { refresh(); return; }
    if (action === "flush") { post("/api/queue/flush", "flushed"); return; }
    if (action === "clear") { post("/api/queue/clear", "cleared"); return; }
  });

  refresh();
  setInterval(refresh, 5000);
})();

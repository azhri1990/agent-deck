// Wake watch panel: GET/POST /api/voice/wake-watch (status/start/stop/reset/feed).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var textEl = document.getElementById("ww-text");
  var dtEl = document.getElementById("ww-dt");
  var statusEl = document.getElementById("ww-status");
  var outputEl = document.getElementById("output");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function show(msg, isErr) {
    outputEl.textContent = msg;
    outputEl.className = isErr ? "err" : "ok";
  }

  function render(d) {
    if (!d || !d.ok) { stateEl.textContent = "error: " + ((d && d.error) || "unknown"); statusEl.textContent = "—"; return; }
    stateEl.textContent = "wake watch status";
    statusEl.textContent = "";
    var el = document.createElement("div"); el.className = "entry";
    var k = document.createElement("div"); k.className = "k"; k.textContent = "state";
    var v = document.createElement("div"); v.className = "v mono"; v.textContent = JSON.stringify(d, null, 2);
    el.appendChild(k); el.appendChild(v);
    statusEl.appendChild(el);
  }

  function call(action) {
    outputEl.textContent = "working…";
    var payload = { action: action };
    if (action === "feed") {
      payload.transcript = textEl.value || "";
      payload.dt = parseFloat(dtEl.value) || 1;
    }
    fetch("/api/voice/wake-watch", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify(payload)
    }).then(function (r) { return r.json(); }).then(function (d) {
      render(d);
      show("ok", false);
    }).catch(function (e) { show("error: " + e.message, true); });
  }

  function refresh() {
    fetch("/api/voice/wake-watch", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ action: "status" }) })
      .then(function (r) { return r.json(); }).then(render)
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "feed") { call("feed"); return; }
    if (action === "start") { call("start"); return; }
    if (action === "stop") { call("stop"); return; }
    if (action === "reset") { call("reset"); return; }
    if (action === "refresh") { refresh(); return; }
  });

  refresh();
})();

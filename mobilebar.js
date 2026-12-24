// Mobile bar panel: GET /api/mobile-bar (action list) + POST /api/mobile-bar (perform).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var actionsEl = document.getElementById("actions");
  var actionEl = document.getElementById("mb-action");
  var ctxEl = document.getElementById("mb-ctx");
  var resultEl = document.getElementById("mb-result");
  var outputEl = document.getElementById("output");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function renderActions(d) {
    actionsEl.textContent = "";
    if (!d || !d.ok) { actionsEl.textContent = "error: " + ((d && d.error) || "unknown"); return; }
    stateEl.textContent = "mobile bar ready";
    (d.actions || []).forEach(function (a) {
      var el = document.createElement("div"); el.className = "entry";
      var k = document.createElement("div"); k.className = "k";
      k.textContent = esc(a.id) + " · " + esc(a.label);
      var v = document.createElement("div"); v.className = "v mono";
      v.textContent = esc(a.genre) + " · cooldown " + esc(a.cooldown) + "s · score " + esc(a.score) +
        " · deck: " + esc(a.deck);
      el.appendChild(k); el.appendChild(v);
      actionsEl.appendChild(el);
    });
    if (!(d.actions || []).length) actionsEl.textContent = "—";
  }

  function show(msg, isErr) {
    outputEl.textContent = msg;
    outputEl.className = isErr ? "err" : "ok";
  }

  function perform() {
    outputEl.textContent = "working…";
    var ctx = {};
    try { if (ctxEl.value.trim()) ctx = JSON.parse(ctxEl.value.trim()); } catch (e) { show("error: bad ctx json", true); return; }
    fetch("/api/mobile-bar", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ action: actionEl.value || "", ctx: ctx })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (!d || !d.ok) { show("error: " + ((d && d.error) || "unknown"), true); resultEl.textContent = "—"; return; }
      stateEl.textContent = "performed: " + (d.action || actionEl.value);
      resultEl.textContent = "";
      var el = document.createElement("div"); el.className = "entry";
      var k = document.createElement("div"); k.className = "k"; k.textContent = "result";
      var v = document.createElement("div"); v.className = "v mono"; v.textContent = JSON.stringify(d, null, 2);
      el.appendChild(k); el.appendChild(v);
      resultEl.appendChild(el);
      show("ok", false);
    }).catch(function (e) { show("error: " + e.message, true); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "perform") { perform(); return; }
  });

  fetch("/api/mobile-bar", { method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({}) })
    .then(function (r) { return r.json(); }).then(renderActions)
    .catch(function (e) { stateEl.textContent = "error: " + e.message; });
})();

// Voice turn panel: POST /api/voice/turn (VAD->STT->LLM->TTS).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var textEl = document.getElementById("vt-text");
  var modelEl = document.getElementById("vt-model");
  var ttsEl = document.getElementById("vt-tts");
  var outEl = document.getElementById("vt-output");
  var outputEl = document.getElementById("output");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function show(msg, isErr) {
    outputEl.textContent = msg;
    outputEl.className = isErr ? "err" : "ok";
  }

  function run() {
    outputEl.textContent = "working…";
    fetch("/api/voice/turn", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ text: textEl.value || "", model: modelEl.value || "auto/best-fast",
        tts_mode: ttsEl.value || "none" })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (!d || !d.ok) { show("error: " + ((d && d.error) || "unknown"), true); outEl.textContent = "—"; return; }
      stateEl.textContent = "turn ok · model " + (d.model || "—");
      outEl.textContent = "";
      var el = document.createElement("div"); el.className = "entry";
      var k = document.createElement("div"); k.className = "k"; k.textContent = "turn";
      var v = document.createElement("div"); v.className = "v mono";
      v.textContent = JSON.stringify(d, null, 2);
      el.appendChild(k); el.appendChild(v);
      outEl.appendChild(el);
      show("ok", false);
    }).catch(function (e) { show("error: " + e.message, true); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "run") { run(); return; }
  });

  textEl.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) run();
  });
})();

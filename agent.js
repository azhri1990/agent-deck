// Agent dispatch panel: POST /api/agent (prompt/model/max_steps/approve).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var stepsEl = document.getElementById("ag-steps");
  var outputEl = document.getElementById("output");

  var promptEl = document.getElementById("ag-prompt");
  var modelEl = document.getElementById("ag-model");
  var stepsElInput = document.getElementById("ag-steps");
  var approveEl = document.getElementById("ag-approve");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function show(msg, isErr) {
    outputEl.textContent = msg;
    outputEl.className = isErr ? "err" : "ok";
  }

  function renderSteps(steps, answer) {
    stepsEl.textContent = "";
    (steps || []).forEach(function (s, i) {
      var el = document.createElement("div"); el.className = "entry";
      var k = document.createElement("div"); k.className = "k";
      k.textContent = "step " + (i + 1) + " · " + esc(s.model || "—") + " · via " + esc(s.via || "—");
      var v = document.createElement("div"); v.className = "v mono";
      if (s.tools && s.tools.length) {
        v.textContent = s.tools.map(function (t) { return esc(t); }).join("\n");
      } else {
        v.textContent = esc(s.text || "");
      }
      el.appendChild(k); el.appendChild(v);
      stepsEl.appendChild(el);
    });
    if (answer) {
      var a = document.createElement("div"); a.className = "entry";
      var ak = document.createElement("div"); ak.className = "k"; ak.textContent = "answer";
      var av = document.createElement("div"); av.className = "v mono"; av.textContent = esc(answer);
      a.appendChild(ak); a.appendChild(av);
      stepsEl.appendChild(a);
    }
    if (!(steps || []).length && !answer) stepsEl.textContent = "—";
  }

  function run() {
    var prompt = promptEl.value || "";
    if (!prompt) { show("error: prompt required", true); return; }
    var steps = parseInt(stepsElInput.value || "3", 10);
    if (!steps || steps < 1) steps = 3;
    if (steps > 6) steps = 6;
    stateEl.textContent = "running…";
    outputEl.textContent = "";
    stepsEl.textContent = "running…";
    fetch("/api/agent", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({
        prompt: prompt,
        model: modelEl.value || "auto/best-fast",
        max_steps: steps,
        approve: approveEl.checked
      })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (!d.ok) { stateEl.textContent = "error: " + ((d.errors && d.errors[0]) || "agent failed");
        stepsEl.textContent = "—"; show("error: " + ((d.errors && d.errors[0]) || "unknown"), true); return; }
      stateEl.textContent = "done · " + ((d.steps || []).length) + " step(s)";
      renderSteps(d.steps, d.answer);
      show("ok · " + ((d.steps || []).length) + " step(s)", false);
    }).catch(function (e) {
      stateEl.textContent = "error: " + e.message;
      stepsEl.textContent = "—";
      show("error: " + e.message, true);
    });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "run") { run(); return; }
  });

  promptEl.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) run();
  });
})();

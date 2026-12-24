// Model test panel: POST /api/models/test (ping one model with "Reply with OK.").
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var modelEl = document.getElementById("mt-model");
  var statsEl = document.getElementById("mt-stats");
  var outEl = document.getElementById("mt-output");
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

  function show(msg, isErr) {
    outputEl.textContent = msg;
    outputEl.className = isErr ? "err" : "ok";
  }

  function render(d) {
    if (!d || !d.ok) { stateEl.textContent = "error: " + ((d && d.error) || "unknown"); outEl.textContent = "—"; return; }
    stateEl.textContent = "model test: " + (d.model || "—") + " · " + (d.ms || 0) + " ms · via " + esc(d.via || "—");
    statsEl.textContent = "";
    statsEl.appendChild(statChip("ok", d.ok ? "yes" : "no"));
    statsEl.appendChild(statChip("ms", d.ms || 0));
    statsEl.appendChild(statChip("via", d.via || "—"));
    outEl.textContent = "";
    var el = document.createElement("div"); el.className = "entry";
    var k = document.createElement("div"); k.className = "k"; k.textContent = esc(d.model || "—") + " · " + (d.ms || 0) + " ms";
    var v = document.createElement("div"); v.className = "v mono"; v.textContent = esc(d.text || "");
    el.appendChild(k); el.appendChild(v);
    outEl.appendChild(el);
    if (d.error) {
      var e = document.createElement("div"); e.className = "entry";
      var ev = document.createElement("div"); ev.className = "v err"; ev.textContent = "error: " + esc(d.error);
      e.appendChild(ev); outEl.appendChild(e);
    }
  }

  function test() {
    outputEl.textContent = "working…";
    fetch("/api/models/test", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ model: modelEl.value || "auto/best-fast" })
    }).then(function (r) { return r.json(); }).then(render)
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "test") { test(); return; }
  });

  modelEl.addEventListener("keydown", function (e) {
    if (e.key === "Enter") test();
  });

  test();
})();

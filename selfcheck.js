// Selfcheck dashboard: POST /api/selfcheck (runs the test suite in a subprocess,
// reports ok / tests / summary / tail). One delegated Pointer Events listener.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var resultEl = document.getElementById("result");
  var outputEl = document.getElementById("output");
  var running = false;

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
      stateEl.textContent = "selfcheck: " + ((d && d.error) || "failed");
      statsEl.textContent = "";
      resultEl.textContent = "—";
      return;
    }
    stateEl.textContent = "selfcheck: pass (" + (d.tests || 0) + " tests)";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("ok", "yes"));
    statsEl.appendChild(statChip("tests", d.tests || 0));
    statsEl.appendChild(statChip("summary", d.summary || "—"));

    resultEl.textContent = "";
    var head = document.createElement("div"); head.className = "entry";
    var k = document.createElement("div"); k.className = "k";
    k.textContent = "ok: " + (d.ok ? "true" : "false") + " · tests: " + (d.tests || 0);
    var v = document.createElement("div"); v.className = "v";
    v.textContent = esc(d.summary || "");
    head.appendChild(k); head.appendChild(v);
    resultEl.appendChild(head);

    var tail = (d.tail || "");
    if (tail) {
      var t = document.createElement("div"); t.className = "entry mono";
      var tk = document.createElement("div"); tk.className = "k";
      tk.textContent = "output tail";
      var tv = document.createElement("div"); tv.className = "v";
      tv.textContent = esc(tail);
      t.appendChild(tk); t.appendChild(tv);
      resultEl.appendChild(t);
    }
  }

  function run() {
    if (running) return;
    running = true;
    outputEl.textContent = "running tests…";
    fetch("/api/selfcheck", { method: "POST" })
      .then(function (r) { return r.json(); }).then(function (d) {
        render(d);
        outputEl.textContent = "";
        running = false;
      }).catch(function (e) {
        stateEl.textContent = "error: " + e.message;
        outputEl.textContent = "";
        running = false;
      });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "run") { run(); return; }
  });

  refresh();
  setInterval(refresh, 5000);

  function refresh() {
    outputEl.textContent = "working…";
    fetch("/api/selfcheck", { method: "POST" })
      .then(function (r) { return r.json(); }).then(function (d) {
        render(d);
        outputEl.textContent = "";
      }).catch(function (e) {
        stateEl.textContent = "error: " + e.message;
        outputEl.textContent = "";
      });
  }
})();

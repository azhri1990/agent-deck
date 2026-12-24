// OpenCode passthrough: POST/GET /api/oc/<path> forwarded to local OpenCode server.
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var pathEl = document.getElementById("oc-path");
  var bodyEl = document.getElementById("oc-body");
  var statsEl = document.getElementById("oc-stats");
  var outEl = document.getElementById("oc-output");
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

  function render(code, d) {
    stateEl.textContent = "status " + code;
    statsEl.textContent = "";
    statsEl.appendChild(statChip("status", code));
    outEl.textContent = "";
    var el = document.createElement("div"); el.className = "entry";
    var k = document.createElement("div"); k.className = "k"; k.textContent = "response";
    var v = document.createElement("div"); v.className = "v mono";
    v.textContent = typeof d === "string" ? d : JSON.stringify(d, null, 2);
    el.appendChild(k); el.appendChild(v);
    outEl.appendChild(el);
    show(code >= 200 && code < 400 ? "ok" : "non-ok status", code >= 400);
  }

  function go(method) {
    var path = pathEl.value || "";
    if (!path.startsWith("/")) path = "/" + path;
    outputEl.textContent = "working…";
    var init = { method: method };
    var bodyText = bodyEl.value.trim();
    if (method === "POST" && bodyText) {
      init.headers = { "content-type": "application/json" };
      init.body = bodyText;
    }
    fetch("/api/oc" + path, init)
      .then(function (r) {
        var status = r.status;
        return r.json().catch(function () { return {}; }).then(function (d) { render(status, d); });
      })
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "get") { go("GET"); return; }
    if (action === "post") { go("POST"); return; }
  });

  pathEl.addEventListener("keydown", function (e) {
    if (e.key === "Enter") go("GET");
  });
})();

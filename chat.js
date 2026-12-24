// Chat panel: POST /api/chat (non-stream, fallback chain) + GET /api/history.
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var countEl = document.getElementById("ch-count");
  var viaEl = document.getElementById("ch-via");
  var modelEl = document.getElementById("ch-model");
  var threadEl = document.getElementById("ch-thread");
  var detailEl = document.getElementById("detail");
  var promptEl = document.getElementById("ch-prompt");
  var modelIn = document.getElementById("ch-model-in");
  var maxIn = document.getElementById("ch-max");

  var busy = false;

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function show(msg, isErr) {
    detailEl.textContent = msg;
    detailEl.className = isErr ? "err" : "ok";
  }

  function refresh() {
    if (busy) return;
    fetch("/api/history?limit=50").then(function (r) { return r.json(); }).then(function (d) {
      var msgs = d.messages || [];
      countEl.textContent = String(msgs.length);
      threadEl.textContent = "";
      if (!msgs.length) { threadEl.textContent = "—"; return; }
      msgs.slice().reverse().forEach(function (m) {
        var el = document.createElement("div"); el.className = "entry";
        var k = document.createElement("div"); k.className = "k";
        k.textContent = esc(m.role || "?") + (m.model ? " · " + esc(m.model) : "") +
                        (m.via ? " · via " + esc(m.via) : "");
        var v = document.createElement("div"); v.className = "v";
        v.textContent = typeof m.content === "string" ? m.content : JSON.stringify(m.content || "");
        el.appendChild(k); el.appendChild(v);
        threadEl.appendChild(el);
      });
      var last = msgs[msgs.length - 1] || {};
      viaEl.textContent = last.via || "—";
      modelEl.textContent = last.model || "—";
    }).catch(function (e) {
      stateEl.textContent = "history error: " + e.message;
    });
  }

  function send() {
    var prompt = promptEl.value || "";
    if (!prompt.trim()) { show("error: prompt required", true); return; }
    var maxTokens = parseInt(maxIn.value || "512", 10);
    if (!maxTokens || maxTokens < 1) maxTokens = 512;
    if (maxTokens > 8192) maxTokens = 8192;
    busy = true;
    stateEl.textContent = "sending…";
    show("sending…", false);
    fetch("/api/chat", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ prompt: prompt, model: modelIn.value || "auto/best-fast",
                            max_tokens: maxTokens })
    }).then(function (r) { return r.json(); }).then(function (d) {
      busy = false;
      if (!d.ok) {
        stateEl.textContent = "queued / failed";
        show("error: " + ((d.errors || []).join(" | ") || "chat failed"), true);
      } else {
        stateEl.textContent = "done · via " + (d.via || "—");
        viaEl.textContent = d.via || "—";
        modelEl.textContent = d.model || "—";
        show((d.text || "") + "\n" +
             "[via " + (d.via || "—") + " · " + (d.model || "—") + "]" +
             (d.fallback_chain && d.fallback_chain.length ? "\nfallback: " + d.fallback_chain.join(" | ") : "") +
             (d.companion ? "\ncompanion: " + d.companion : ""), false);
        promptEl.value = "";
      }
      refresh();
    }).catch(function (e) {
      busy = false;
      stateEl.textContent = "error: " + e.message;
      show("error: " + e.message, true);
    });
  }

  function clear() {
    fetch("/api/history/clear", { method: "POST", headers: { "content-type": "application/json" },
      body: "{}"
    }).then(function (r) { return r.json(); }).then(function (d) {
      show("history cleared: " + JSON.stringify(d), false);
      refresh();
    }).catch(function (e) {
      show("error: " + e.message, true);
    });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "send") send();
    else if (action === "refresh") refresh();
    else if (action === "clear") clear();
  });

  refresh();
  setInterval(refresh, 5000);
})();

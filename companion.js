// Companion panel: state from /api/companion/state, ask via /api/companion/ask.
// One delegated Pointer Events listener on the panel (data-action dispatch).
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var orbEl = document.getElementById("orb");
  var orbInfoEl = document.getElementById("orb-info");
  var eventsEl = document.getElementById("events");
  var topicsEl = document.getElementById("topics");
  var outputEl = document.getElementById("output");
  var busy = false;
  var current = {};

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function render(d) {
    current = d || {};
    if (!d || !d.ok) {
      stateEl.textContent = "error: " + ((d && d.error) || "unknown");
      return;
    }
    var orb = d.orb || {};
    stateEl.textContent = "companion " + (d.ok ? "ok" : "error") +
      " · mood " + esc(orb.mood || "—") +
      " · intensity " + esc(orb.intensity || "—") +
      " · pulse " + esc(orb.pulse || "—");

    // Orb visual: color + breath animation when not idle.
    orbEl.style.backgroundColor = esc(orb.color || "#6b7280");
    var info = [];
    if (orb.mood) info.push("mood=" + esc(orb.mood));
    if (orb.intensity != null) info.push("intensity=" + esc(orb.intensity));
    if (orb.pulse != null) info.push("pulse=" + esc(orb.pulse));
    orbInfoEl.textContent = info.join("  ·  ") || "—";
    if (orb.mood && orb.mood !== "idle") orbEl.classList.add("live");
    else orbEl.classList.remove("live");

    var last = orb.last_event;
    var lastHtml = last ? esc((last.kind || "") + ": " + (last.detail || "")) : "—";
    stateEl.textContent += " · last: " + lastHtml;

    eventsEl.textContent = "";
    var events = d.events || [];
    if (!events.length) eventsEl.textContent = "—";
    events.forEach(function (e) {
      var el = document.createElement("div");
      el.className = "entry";
      var k = document.createElement("div"); k.className = "k";
      k.textContent = (e.kind || "event") + " · " + esc((e.ts || "").slice(0, 16));
      var v = document.createElement("div"); v.className = "v";
      v.textContent = esc(e.detail || "");
      el.appendChild(k); el.appendChild(v); eventsEl.appendChild(el);
    });

    topicsEl.textContent = "";
    var topics = d.topics || [];
    if (!topics.length) topicsEl.textContent = "—";
    topics.forEach(function (t) {
      var chip = document.createElement("span");
      chip.className = "entry"; chip.style.padding = "6px 10px";
      chip.style.margin = "0 6px 6px 0"; chip.style.display = "inline-block";
      chip.textContent = esc(t);
      topicsEl.appendChild(chip);
    });
  }

  function refresh() {
    fetch("/api/companion/state").then(function (r) { return r.json(); }).then(render)
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  async function ask() {
    if (busy) return;
    busy = true;
    var questionEl = document.getElementById("question");
    var modelEl = document.getElementById("ask-model");
    var question = (questionEl && questionEl.value || "").trim();
    if (!question) { outputEl.textContent = "question required"; busy = false; return; }
    try {
      var res = await fetch("/api/companion/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question, model: modelEl.value || "auto/best-fast" })
      });
      var d = await res.json();
      outputEl.textContent = JSON.stringify(d, null, 2);
      if (d.ok && d.answer) outputEl.textContent = d.answer;
      refresh();
    } catch (e) {
      outputEl.textContent = "error: " + e.message;
    } finally {
      busy = false;
    }
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") refresh();
    else if (action === "ask") ask();
  });

  refresh();
  setInterval(refresh, 5000);
})();

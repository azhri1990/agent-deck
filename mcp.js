// MCP registry panel: GET /api/mcp (cached official MCP registry snapshot).
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var listEl = document.getElementById("list");
  var countEl = document.getElementById("count");
  var sourceEl = document.getElementById("source");
  var qEl = document.getElementById("q");
  var all = [];

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function render() {
    var q = (qEl.value || "").trim().toLowerCase();
    var items = all;
    if (q) {
      items = all.filter(function (n) { return n.toLowerCase().indexOf(q) !== -1; });
    }
    countEl.textContent = items.length + " / " + all.length + " servers";
    listEl.textContent = "";
    var max = 400;
    items.slice(0, max).forEach(function (name) {
      var div = document.createElement("div");
      div.className = "item";
      var n = document.createElement("div");
      n.className = "name";
      n.textContent = name;
      div.appendChild(n);
      listEl.appendChild(div);
    });
    if (items.length > max) {
      var more = document.createElement("div");
      more.className = "meta";
      more.textContent = "Showing first " + max + " of " + items.length + " matches.";
      listEl.appendChild(more);
    }
    if (!items.length) {
      var empty = document.createElement("div");
      empty.className = "meta";
      empty.textContent = "No matches.";
      listEl.appendChild(empty);
    }
  }

  function refresh() {
    stateEl.textContent = "loading…";
    fetch("/api/mcp").then(function (r) { return r.json(); }).then(function (d) {
      if (!d || !d.ok) {
        stateEl.textContent = "error: " + ((d && d.error) || "unknown");
        return;
      }
      all = d.servers || [];
      stateEl.textContent = "ok";
      sourceEl.textContent = "Source: " + (d.source || "—") + " · count: " + (d.count || all.length);
      render();
    }).catch(function (e) {
      stateEl.textContent = "error: " + e.message;
    });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") refresh();
  });
  qEl.addEventListener("input", render);

  refresh();
})();

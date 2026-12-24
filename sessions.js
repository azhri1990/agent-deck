// Sessions dashboard: GET /api/sessions/graph (recent OpenCode sessions,
// parent/child graph, cost + tokens). One delegated Pointer Events listener.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var sessionsEl = document.getElementById("sessions");
  var limitEl = document.getElementById("sessions-limit");
  var outputEl = document.getElementById("output");
  var busy = false;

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
      stateEl.textContent = "error: " + ((d && d.error) || "unknown");
      statsEl.textContent = "";
      sessionsEl.textContent = "—";
      return;
    }
    var nodes = d.nodes || [];
    stateEl.textContent = (d.count || 0) + " session(s) · " +
      (d.roots || 0) + " root(s) · " + (d.children || 0) + " child(ren)";

    statsEl.textContent = "";
    statsEl.appendChild(statChip("count", d.count || 0));
    statsEl.appendChild(statChip("roots", d.roots || 0));
    statsEl.appendChild(statChip("children", d.children || 0));
    statsEl.appendChild(statChip("edges", (d.edges || []).length));

    // Build parent -> children map.
    var byId = {};
    nodes.forEach(function (n) { byId[n.id] = n; });
    var childrenOf = {};
    nodes.forEach(function (n) {
      if (n.parent && byId[n.parent]) {
        childrenOf[n.parent] = childrenOf[n.parent] || [];
        childrenOf[n.parent].push(n);
      }
    });

    sessionsEl.textContent = "";
    if (!nodes.length) { sessionsEl.textContent = "—"; return; }

    // Render roots first, then recurse children.
    var roots = nodes.filter(function (n) { return !n.parent || !byId[n.parent]; });
    function renderNode(n, depth, visited) {
      visited = visited || {};
      var el = document.createElement("div");
      el.className = "entry" + (depth > 0 ? " child" : "") + (n.orphan ? " orphan" : "");
      var meta = document.createElement("div"); meta.className = "meta";
      meta.textContent = "#" + esc((n.id || "").slice(0, 8)) + " · " +
        esc(n.agent || "—") + " · " + esc(n.model || "—") +
        " · cost " + esc(n.cost) + " · in " + esc(n.tokens_in) + " / out " + esc(n.tokens_out) +
        " · " + esc((n.created || "").slice(0, 16));
      if (n.orphan) meta.textContent += " · orphan";
      var title = document.createElement("div");
      title.className = "v";
      title.textContent = esc(n.title || "(untitled)");
      el.appendChild(meta); el.appendChild(title);
      sessionsEl.appendChild(el);

      var kids = childrenOf[n.id] || [];
      if (visited[n.id]) return; // guard against cycles
      visited[n.id] = true;
      kids.forEach(function (c) { renderNode(c, depth + 1, visited); });
    }
    roots.forEach(function (n) { renderNode(n, 0, {}); });
  }

  function refresh() {
    var limit = limitEl.value || "80";
    outputEl.textContent = "working…";
    fetch("/api/sessions/graph?limit=" + encodeURIComponent(limit))
      .then(function (r) { return r.json(); }).then(function (d) {
        render(d);
        outputEl.textContent = "";
      }).catch(function (e) {
        stateEl.textContent = "error: " + e.message;
        outputEl.textContent = "";
      });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") { refresh(); return; }
  });

  refresh();
  setInterval(refresh, 5000);
})();

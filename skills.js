// Skills dashboard: GET /api/skills (installed opencode skills + descriptions).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var skillsEl = document.getElementById("skills");
  var qEl = document.getElementById("skills-q");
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

  function render(d) {
    if (!d || !d.ok) {
      stateEl.textContent = "error: " + ((d && d.error) || "unknown");
      statsEl.textContent = "";
      skillsEl.textContent = "—";
      return;
    }
    var items = d.skills || [];
    stateEl.textContent = (d.count || 0) + " skill(s) · root: " + (d.root || "—");
    statsEl.textContent = "";
    statsEl.appendChild(statChip("count", d.count || 0));

    skillsEl.textContent = "";
    if (!items.length) { skillsEl.textContent = "—"; return; }
    items.forEach(function (s) {
      var el = document.createElement("div"); el.className = "entry";
      var meta = document.createElement("div"); meta.className = "meta mono";
      meta.textContent = esc(s.name || "—");
      var title = document.createElement("div"); title.className = "v";
      title.textContent = esc(s.desc || "(no description)");
      el.appendChild(meta); el.appendChild(title);
      skillsEl.appendChild(el);
    });
  }

  function refresh() {
    var q = qEl.value || "";
    outputEl.textContent = "working…";
    fetch("/api/skills" + (q ? "?q=" + encodeURIComponent(q) : ""))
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

  qEl.addEventListener("keydown", function (e) {
    if (e.key === "Enter") { refresh(); }
  });
  qEl.addEventListener("input", function () { refresh(); });

  refresh();
  setInterval(refresh, 5000);
})();

// Settings dashboard: GET /api/settings (read) + POST /api/settings (save patch).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var settingsEl = document.getElementById("settings");
  var outputEl = document.getElementById("output");
  var themeEl = document.getElementById("set-theme");
  var modelEl = document.getElementById("set-model");
  var promptEl = document.getElementById("set-prompt");
  var loaded = null;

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

  function fill(d) {
    var s = (d && d.settings) || {};
    themeEl.value = s.theme || "";
    modelEl.value = s.model || "";
    promptEl.value = s.system_prompt || "";
  }

  function render(d) {
    if (!d || !d.ok) {
      stateEl.textContent = "error: " + ((d && d.error) || "unknown");
      statsEl.textContent = "";
      settingsEl.textContent = "—";
      return;
    }
    var s = d.settings || {};
    stateEl.textContent = "settings ok";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("keys", Object.keys(s).length));
    statsEl.appendChild(statChip("theme", s.theme || "—"));
    statsEl.appendChild(statChip("model", s.model || "—"));

    settingsEl.textContent = "";
    Object.keys(s).sort().forEach(function (k) {
      var el = document.createElement("div"); el.className = "entry";
      var key = document.createElement("div"); key.className = "k mono";
      key.textContent = esc(k);
      var val = document.createElement("div"); val.className = "v";
      val.textContent = esc(s[k] || "");
      el.appendChild(key); el.appendChild(val);
      settingsEl.appendChild(el);
    });
  }

  function refresh() {
    outputEl.textContent = "working…";
    fetch("/api/settings").then(function (r) { return r.json(); }).then(function (d) {
      render(d);
      fill(d);
      loaded = d;
      outputEl.textContent = "";
    }).catch(function (e) {
      stateEl.textContent = "error: " + e.message;
      outputEl.textContent = "";
    });
  }

  function save() {
    var patch = {
      theme: themeEl.value || "",
      model: modelEl.value || "",
      system_prompt: promptEl.value || ""
    };
    outputEl.textContent = "working…";
    fetch("/api/settings", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify(patch) })
      .then(function (r) { return r.json(); }).then(function (d) {
        outputEl.textContent = d.ok ? "saved" : ("error: " + (d.error || "unknown"));
        refresh();
      }).catch(function (e) {
        outputEl.textContent = "error: " + e.message;
      });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") { refresh(); return; }
    if (action === "save") { save(); return; }
  });

  refresh();
  setInterval(refresh, 5000);
})();

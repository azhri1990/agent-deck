// Models dashboard: GET /api/models (OmniRoute catalog + keyless + extra providers).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("stats");
  var familiesEl = document.getElementById("families");
  var keylessEl = document.getElementById("keyless");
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
      stateEl.textContent = "error: " + ((d && d.error) || "unknown") + (d && d.stale ? " (stale)" : "");
      statsEl.textContent = "";
      familiesEl.textContent = "—";
      keylessEl.textContent = "—";
      return;
    }
    var families = d.families || {};
    var famKeys = Object.keys(families);
    var meta = d.meta || {};
    var total = d.count || 0;
    stateEl.textContent = (d.source || "omniroute") + " · " + total + " model(s)" +
      (d.stale ? " · stale" : "");
    statsEl.textContent = "";
    statsEl.appendChild(statChip("count", total));
    statsEl.appendChild(statChip("families", famKeys.length));
    statsEl.appendChild(statChip("keyless", (d.keyless || []).length));

    familiesEl.textContent = "";
    if (!famKeys.length) { familiesEl.textContent = "—"; }
    famKeys.forEach(function (fam) {
      var ids = families[fam] || [];
      var entry = document.createElement("div"); entry.className = "entry";
      var key = document.createElement("div"); key.className = "k";
      key.textContent = esc(fam) + " (" + ids.length + ")";
      var val = document.createElement("div"); val.className = "v mono";
      val.textContent = ids.map(function (id) {
        var m = meta[id] || {};
        return id + (m.tools ? " [tools]" : "") + (m.vision ? " [vision]" : "") +
          (m.reason ? " [reason]" : "") + (m.ctx ? " ctx=" + m.ctx : "");
      }).join("\n");
      entry.appendChild(key); entry.appendChild(val);
      familiesEl.appendChild(entry);
    });

    keylessEl.textContent = "";
    var kl = d.keyless || [];
    if (!kl.length) { keylessEl.textContent = "—"; }
    kl.forEach(function (k) {
      var el = document.createElement("div"); el.className = "entry";
      var v = document.createElement("div"); v.className = "v mono";
      v.textContent = esc(k);
      el.appendChild(v);
      keylessEl.appendChild(el);
    });
  }

  function refresh(force) {
    outputEl.textContent = "working…";
    fetch("/api/models" + (force ? "?force=1" : ""))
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
    if (action === "refresh") { refresh(false); return; }
    if (action === "force") { refresh(true); return; }
  });

  refresh(false);
  setInterval(function () { refresh(false); }, 5000);
})();

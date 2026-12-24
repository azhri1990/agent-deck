// Mining dashboard: GET /api/mining (report list + sweep-registry summary).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var registryEl = document.getElementById("registry");
  var reportsEl = document.getElementById("reports");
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
      registryEl.textContent = "—";
      reportsEl.textContent = "—";
      return;
    }
    stateEl.textContent = (d.reports || []).length + " report(s)";
    var reg = d.registry || {};
    registryEl.textContent = "";
    var gen = document.createElement("div"); gen.className = "entry";
    var gv = document.createElement("div"); gv.className = "v";
    gv.textContent = "generated: " + esc(reg.generated || "—") +
      " · counts: " + esc(JSON.stringify(reg.counts || {})) +
      " · repo_channels: " + esc(JSON.stringify(reg.repo_channels || {}));
    gen.appendChild(gv);
    registryEl.appendChild(gen);

    reportsEl.textContent = "";
    (d.reports || []).forEach(function (name) {
      var el = document.createElement("button");
      el.type = "button";
      el.dataset.action = "open";
      el.dataset.doc = name;
      el.className = "entry";
      var k = document.createElement("div"); k.className = "k";
      k.textContent = esc(name);
      var v = document.createElement("div"); v.className = "v";
      v.textContent = "open via /api/docs";
      el.appendChild(k); el.appendChild(v);
      reportsEl.appendChild(el);
    });
    if (!(d.reports || []).length) reportsEl.textContent = "—";
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") {
      outputEl.textContent = "working…";
      fetch("/api/mining")
        .then(function (r) { return r.json(); }).then(function (d) {
          render(d); outputEl.textContent = "";
        }).catch(function (err) { stateEl.textContent = "error: " + err.message; });
      return;
    }
    if (action === "open") {
      var name = btn.getAttribute("data-doc") || "MINING-INDEX";
      location.href = "/docs.html?name=" + encodeURIComponent(name);
    }
  });

  outputEl.textContent = "working…";
  fetch("/api/mining")
    .then(function (r) { return r.json(); }).then(function (d) {
      render(d); outputEl.textContent = "";
    }).catch(function (e) { stateEl.textContent = "error: " + e.message; });
})();

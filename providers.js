// Providers dashboard: GET /api/providers (configured providers + catalog).
// One delegated Pointer Events listener on the panel (data-action refresh).
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var rowsEl = document.getElementById("providers-rows");
  var catalogEl = document.getElementById("catalog");
  var outputEl = document.getElementById("output");
  var busy = false;

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function render(d) {
    if (!d || !d.ok) {
      stateEl.textContent = "error: " + ((d && d.error) || "unknown");
      return;
    }
    stateEl.textContent = "providers ok";
    var provs = d.providers || {};
    var keys = Object.keys(provs).filter(function (k) { return k !== "catalog"; }).sort();
    rowsEl.textContent = "";
    if (!keys.length) {
      var tr = document.createElement("tr");
      var td = document.createElement("td"); td.colSpan = 5; td.textContent = "—";
      tr.appendChild(td); rowsEl.appendChild(tr);
    }
    keys.forEach(function (pid) {
      var e = provs[pid] || {};
      var configured = !!e.configured;
      var cls = configured ? "ok" : "err";
      var pm = e.public_models;
      var tr = document.createElement("tr");
      tr.appendChild(cell(pid));
      tr.appendChild(cell(e.base || "—", "mono"));
      tr.appendChild(cell(configured ? "yes" : "no", cls));
      tr.appendChild(cell(e.prefix || "—"));
      tr.appendChild(cell(pm != null ? pm : "—"));
      rowsEl.appendChild(tr);
    });

    catalogEl.textContent = "";
    var cat = provs.catalog;
    if (!cat) {
      catalogEl.textContent = "no catalog";
      return;
    }
    var info = document.createElement("div"); info.className = "entry";
    var k = document.createElement("div"); k.className = "k";
    k.textContent = "catalog · source: " + esc(cat.source || "—") +
      " · generated: " + esc(cat.generated || "—") +
      " · count: " + esc(cat.count || 0);
    info.appendChild(k);
    var plist = document.createElement("div"); plist.className = "v mono";
    var plistHtml = "";
    (cat.providers || []).forEach(function (p) {
      var name = p.name || p.id || p.provider || "—";
      var models = p.models;
      plistHtml += esc(name) + (models != null ? " (" + esc(models.length) + " models)" : "") + "\n";
    });
    plist.textContent = plistHtml || "—";
    info.appendChild(plist);
    catalogEl.appendChild(info);
  }

  function cell(v, cls) {
    var td = document.createElement("td");
    if (cls) td.className = cls;
    td.textContent = esc(v); return td;
  }

  function refresh() {
    outputEl.textContent = "working…";
    fetch("/api/providers").then(function (r) { return r.json(); }).then(function (d) {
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

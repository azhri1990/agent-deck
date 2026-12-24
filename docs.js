// Docs dashboard: GET /api/docs?name=... (allowlisted docs; name=LIST gives names).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var selectEl = document.getElementById("doc-name");
  var contentEl = document.getElementById("content");
  var outputEl = document.getElementById("output");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function populateNames(names) {
    selectEl.textContent = "";
    (names || []).forEach(function (n) {
      var opt = document.createElement("option");
      opt.value = n; opt.textContent = n;
      selectEl.appendChild(opt);
    });
  }

  function renderDoc(d) {
    if (!d || !d.ok) {
      stateEl.textContent = "error: " + ((d && d.error) || "unknown");
      contentEl.textContent = "—";
      return;
    }
    stateEl.textContent = "loaded: " + (d.name || "");
    contentEl.textContent = "";
    var entry = document.createElement("div");
    entry.className = "entry";
    var key = document.createElement("div");
    key.className = "k";
    key.textContent = esc(d.name || "");
    var val = document.createElement("div");
    val.className = "v mono";
    val.textContent = esc(d.content || "");
    entry.appendChild(key);
    entry.appendChild(val);
    contentEl.appendChild(entry);
  }

  function load() {
    outputEl.textContent = "working…";
    var name = selectEl.value || "README";
    fetch("/api/docs?name=" + encodeURIComponent(name))
      .then(function (r) { return r.json(); }).then(function (d) {
        renderDoc(d);
        outputEl.textContent = "";
      }).catch(function (e) {
        stateEl.textContent = "error: " + e.message;
        outputEl.textContent = "";
      });
  }

  function init() {
    var q = new URLSearchParams(location.search);
    var wanted = q.get("name");
    fetch("/api/docs?name=LIST")
      .then(function (r) { return r.json(); }).then(function (d) {
        populateNames(d && d.docs);
        if (wanted && Array.prototype.some.call(selectEl.options, function (o) {
          return o.value === wanted;
        })) selectEl.value = wanted;
        if (selectEl.options.length) load();
      }).catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "load") { load(); return; }
  });

  selectEl.addEventListener("change", load);

  init();
})();

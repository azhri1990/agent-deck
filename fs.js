// Filesystem browser: GET /api/fs/list?path, /api/fs/read?path, /api/fs/search?q&path,
// POST /api/fs/write|mkdir|rename. One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var pathEl = document.getElementById("fs-path");
  var statsEl = document.getElementById("fs-stats");
  var listEl = document.getElementById("fs-list");
  var qEl = document.getElementById("fs-q");
  var searchEl = document.getElementById("fs-search");
  var newpathEl = document.getElementById("fs-newpath");
  var renameFromEl = document.getElementById("fs-rename-from");
  var renameToEl = document.getElementById("fs-rename-to");
  var writePathEl = document.getElementById("fs-writepath");
  var contentEl = document.getElementById("fs-content");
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

  function entryHtml(it) {
    return '<div class="entry" data-action="open" data-name="' + esc(it.name) + '">' +
      '<div class="meta mono">' + (it.dir ? "DIR" : "FILE") + " · " + esc(it.name) +
      (it.size != null ? " · " + esc(it.size) + " B" : "") + "</div>" +
      '<div class="v">' + (it.dir ? "open folder" : "open file") + "</div></div>";
  }

  function renderList(d) {
    if (!d || !d.ok) { stateEl.textContent = "error: " + ((d && d.error) || "unknown"); listEl.textContent = "—"; return; }
    stateEl.textContent = d.path + " · " + (d.entries || []).length + " entries";
    statsEl.textContent = "";
    statsEl.appendChild(statChip("entries", (d.entries || []).length));
    statsEl.appendChild(statChip("root", d.root || ""));
    listEl.textContent = "";
    (d.entries || []).forEach(function (it) {
      var el = document.createElement("div");
      el.innerHTML = entryHtml(it);
      listEl.appendChild(el);
    });
    if (!(d.entries || []).length) listEl.textContent = "—";
  }

  function renderSearch(d) {
    searchEl.textContent = "";
    if (!d || !d.ok) { searchEl.textContent = "error: " + ((d && d.error) || "unknown"); return; }
    stateEl.textContent = "search: " + ((d.hits || []).length) + " hit(s)";
    (d.hits || []).forEach(function (h) {
      var el = document.createElement("div"); el.className = "entry";
      var k = document.createElement("div"); k.className = "meta mono";
      k.textContent = esc(h.path) + ":" + esc(h.line);
      var v = document.createElement("div"); v.className = "v";
      v.textContent = esc(h.text);
      el.appendChild(k); el.appendChild(v);
      searchEl.appendChild(el);
    });
    if (!(d.hits || []).length) searchEl.textContent = "no hits";
  }

  function show(msg, isErr) {
    outputEl.textContent = msg;
    outputEl.className = isErr ? "err" : "ok";
  }

  function browse() {
    outputEl.textContent = "working…";
    fetch("/api/fs/list?path=" + encodeURIComponent(pathEl.value || "."))
      .then(function (r) { return r.json(); }).then(renderList)
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  function openEntry(name) {
    outputEl.textContent = "working…";
    var path = pathEl.value === "." ? name : (pathEl.value.replace(/\/$/, "") + "/" + name);
    fetch("/api/fs/read?path=" + encodeURIComponent(path))
      .then(function (r) { return r.json(); }).then(function (d) {
        if (!d || !d.ok) { show("error: " + ((d && d.error) || "unknown"), true); return; }
        show("read: " + d.path + " (" + (d.content || "").length + " chars)");
        listEl.textContent = "";
        listEl.innerHTML = '<div class="entry"><div class="meta mono">read</div>' +
          '<div class="v mono">' + esc(d.content || "") + "</div></div>";
      }).catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  function search() {
    outputEl.textContent = "working…";
    fetch("/api/fs/search?q=" + encodeURIComponent(qEl.value || "") +
          "&path=" + encodeURIComponent(pathEl.value || "."))
      .then(function (r) { return r.json(); }).then(renderSearch)
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  function post(path, body) {
    return fetch(path, { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify(body || {}) })
      .then(function (r) { return r.json(); });
  }

  function mkdir() {
    outputEl.textContent = "working…";
    post("/api/fs/mkdir", { path: newpathEl.value || "." })
      .then(function (d) {
        show((d.ok ? "created: " : "error: ") + (d.path || d.error || ""), !d.ok);
        browse();
      }).catch(function (e) { show("error: " + e.message, true); });
  }

  function rename() {
    outputEl.textContent = "working…";
    post("/api/fs/rename", { from: renameFromEl.value, to: renameToEl.value })
      .then(function (d) {
        show((d.ok ? "renamed: " : "error: ") + (d.path || d.error || ""), !d.ok);
        browse();
      }).catch(function (e) { show("error: " + e.message, true); });
  }

  function write() {
    outputEl.textContent = "working…";
    post("/api/fs/write", { path: writePathEl.value || "", content: contentEl.value })
      .then(function (d) {
        show((d.ok ? "wrote: " : "error: ") + (d.path || d.error || ""), !d.ok);
      }).catch(function (e) { show("error: " + e.message, true); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "browse") { browse(); return; }
    if (action === "home") { pathEl.value = "."; browse(); return; }
    if (action === "search") { search(); return; }
    if (action === "mkdir") { mkdir(); return; }
    if (action === "rename") { rename(); return; }
    if (action === "write") { write(); return; }
    var open = e.target.closest && e.target.closest('[data-action="open"]');
    if (open && listEl.contains(open)) { openEntry(open.getAttribute("data-name")); return; }
  });

  browse();
})();

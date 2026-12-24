// Remote hosts/exec/mosh panel: GET /api/remote/hosts, POST /api/remote/hosts,
// POST /api/remote/hosts/remove, POST /api/remote/exec, POST /api/remote/mosh.
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var statsEl = document.getElementById("hosts-stats");
  var hostsEl = document.getElementById("hosts");
  var outputEl = document.getElementById("output");

  var aliasEl = document.getElementById("rh-alias");
  var hostEl = document.getElementById("rh-host");
  var userEl = document.getElementById("rh-user");
  var keyEl = document.getElementById("rh-key");
  var portEl = document.getElementById("rh-port");
  var removeEl = document.getElementById("rh-remove");
  var execHostEl = document.getElementById("re-host");
  var execCmdEl = document.getElementById("re-cmd");
  var moshAliasEl = document.getElementById("rm-alias");
  var moshSessionEl = document.getElementById("rm-session");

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

  function show(msg, isErr) {
    outputEl.textContent = msg;
    outputEl.className = isErr ? "err" : "ok";
  }

  function render(d) {
    if (!d || !d.ok) { stateEl.textContent = "error: " + ((d && d.error) || "unknown"); hostsEl.textContent = "—"; return; }
    var saved = d.saved || [];
    stateEl.textContent = "saved: " + saved.length + " · known_hosts: " + (d.known_hosts_entries || 0);
    statsEl.textContent = "";
    statsEl.appendChild(statChip("saved", saved.length));
    statsEl.appendChild(statChip("known_hosts", d.known_hosts_entries || 0));

    hostsEl.textContent = "";
    (d.ssh_config || []).forEach(function (h) {
      var el = document.createElement("div"); el.className = "entry";
      var k = document.createElement("div"); k.className = "k"; k.textContent = esc(h);
      var v = document.createElement("div"); v.className = "v"; v.textContent = "from ~/.ssh/config";
      el.appendChild(k); el.appendChild(v);
      hostsEl.appendChild(el);
    });
    saved.forEach(function (h) {
      var el = document.createElement("div"); el.className = "entry";
      var k = document.createElement("div"); k.className = "k";
      k.textContent = esc(h.alias) + " -> " + esc((h.user ? h.user + "@" : "") + h.host + ":" + (h.port || 22));
      var v = document.createElement("div"); v.className = "v";
      v.textContent = "key: " + esc(h.key || "default");
      el.appendChild(k); el.appendChild(v);
      hostsEl.appendChild(el);
    });
    if (!saved.length && !(d.ssh_config || []).length) hostsEl.textContent = "no hosts";
  }

  function refresh() {
    outputEl.textContent = "working…";
    fetch("/api/remote/hosts")
      .then(function (r) { return r.json(); }).then(render)
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  function post(path, body) {
    return fetch(path, { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify(body || {}) })
      .then(function (r) { return r.json(); });
  }

  function addHost() {
    outputEl.textContent = "working…";
    post("/api/remote/hosts", {
      alias: aliasEl.value, host: hostEl.value, user: userEl.value,
      key: keyEl.value, port: parseInt(portEl.value || "22", 10)
    }).then(function (d) {
      show((d.ok ? "added: " : "error: ") + (d.saved ? (d.saved.length) + " host(s)" : (d.error || "")), !d.ok);
      refresh();
    }).catch(function (e) { show("error: " + e.message, true); });
  }

  function removeHost() {
    outputEl.textContent = "working…";
    post("/api/remote/hosts/remove", { alias: removeEl.value })
      .then(function (d) {
        show((d.ok ? "removed: " : "error: ") + (d.saved ? (d.saved.length) + " host(s)" : (d.error || "")), !d.ok);
        refresh();
      }).catch(function (e) { show("error: " + e.message, true); });
  }

  function exec() {
    outputEl.textContent = "working…";
    post("/api/remote/exec", { host: execHostEl.value, command: execCmdEl.value })
      .then(function (d) {
        if (!d.ok) { show("error: " + (d.error || ("code " + d.code)), true); return; }
        show("exit " + d.code + "\n" + (d.stdout || "") + (d.stderr ? "\n" + d.stderr : ""), false);
      }).catch(function (e) { show("error: " + e.message, true); });
  }

  function mosh() {
    outputEl.textContent = "working…";
    post("/api/remote/mosh", { alias: moshAliasEl.value, session: moshSessionEl.value })
      .then(function (d) {
        show((d.ok ? "mosh command:\n" : "error: ") + (d.command || d.error || ""), !d.ok);
      }).catch(function (e) { show("error: " + e.message, true); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") { refresh(); return; }
    if (action === "add-host") { addHost(); return; }
    if (action === "remove-host") { removeHost(); return; }
    if (action === "exec") { exec(); return; }
    if (action === "mosh") { mosh(); return; }
  });

  refresh();
})();

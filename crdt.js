// CRDT panel: state from /api/crdt, merges via /api/crdt/merge.
// One delegated Pointer Events listener on the panel (data-action dispatch).
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var listEl = document.getElementById("list");
  var outputEl = document.getElementById("output");
  var busy = false;
  var currentState = {};

  function val(id) {
    var el = document.getElementById(id);
    return el ? (el.value || "").trim() : "";
  }

  function members(v) {
    var tomb = {};
    (v.tombstones || []).forEach(function (t) { tomb[t] = true; });
    var out = [];
    var seen = {};
    (v.elements || []).forEach(function (e) {
      if (tomb[e.tag] || seen[e.element]) return;
      seen[e.element] = true;
      out.push(e.element);
    });
    return out;
  }

  function render(d) {
    currentState = (d && d.state) || {};
    var keys = Object.keys(currentState).sort();
    stateEl.textContent = keys.length + " CRDT key(s) · persisted in sync_state as crdt:<mode>:<key>";
    listEl.textContent = "";
    if (!keys.length) {
      listEl.textContent = "—";
      return;
    }
    keys.forEach(function (k) {
      var v = currentState[k] || {};
      var entry = document.createElement("div");
      entry.className = "entry";
      var title = document.createElement("div");
      title.className = "k";
      var body = document.createElement("div");
      body.className = "b";
      if (v.elements) {
        title.textContent = k + " · OR-Set";
        body.textContent = "members: " + (members(v).join(", ") || "—") +
          "  (tombstones: " + (v.tombstones || []).length + ")";
      } else {
        title.textContent = k + " · MVReg";
        body.textContent = "values: " + ((v.values || []).join(" | ") || "—") +
          "  vc: " + JSON.stringify(v.vc || {});
      }
      entry.appendChild(title);
      entry.appendChild(body);
      listEl.appendChild(entry);
    });
  }

  function refresh() {
    fetch("/api/crdt").then(function (r) { return r.json(); }).then(render)
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  async function post(payload) {
    if (busy) return;
    busy = true;
    try {
      var res = await fetch("/api/crdt/merge", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      var d = await res.json();
      outputEl.textContent = JSON.stringify(d, null, 2);
      refresh();
    } catch (e) {
      outputEl.textContent = "error: " + e.message;
    } finally {
      busy = false;
    }
  }

  function mergeMVReg() {
    var origin = val("origin") || "web";
    var key = val("mv-key");
    if (!key) { outputEl.textContent = "MVReg key required"; return; }
    // Bump this origin's counter past the current register's clock so the
    // write happens-after (replaces) instead of landing concurrent.
    var vc = {};
    var cur = currentState[key];
    if (cur && cur.vc) {
      Object.keys(cur.vc).forEach(function (o) { vc[o] = cur.vc[o]; });
    }
    vc[origin] = (vc[origin] || 0) + 1;
    post({ mode: "mvreg", origin: origin,
           changes: [{ key: key, value: val("mv-value"), vc: vc }] });
  }

  function orset(action) {
    var origin = val("origin") || "web";
    var key = val("set-key");
    if (!key) { outputEl.textContent = "OR-Set key required"; return; }
    var change = { key: key, value: val("set-element") };
    if (action === "orset-add") change.tag = origin + ":" + Date.now();
    else change.delete = true;
    post({ mode: "orset", origin: origin, changes: [change] });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") refresh();
    else if (action === "mvreg") mergeMVReg();
    else if (action === "orset-add" || action === "orset-remove") orset(action);
  });

  refresh();
  setInterval(refresh, 5000);
})();

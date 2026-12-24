// Hub landing panel: read-only GET /api/health, /api/usage, /api/agents, /api/queue.
// One delegated Pointer Events listener on the panel (data-action dispatch).
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var greetingEl = document.getElementById("greeting");
  var sublineEl = document.getElementById("subline");
  var orbEl = document.getElementById("orb");
  var statsEl = document.getElementById("stats");
  var nowEl = document.getElementById("now");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function getJSON(path) {
    return fetch(path).then(function (r) { return r.json(); })
      .catch(function () { return null; });
  }
  function statChip(label, value) {
    var chip = document.createElement("div"); chip.className = "stat";
    var v = document.createElement("span"); v.className = "v";
    v.textContent = esc(value);
    var l = document.createElement("span"); l.className = "l";
    l.textContent = esc(label);
    chip.appendChild(v); chip.appendChild(l); return chip;
  }
  function entry(k, v) {
    var el = document.createElement("div"); el.className = "entry";
    var kk = document.createElement("div"); kk.className = "k";
    kk.textContent = esc(k);
    var vv = document.createElement("div"); vv.className = "v";
    vv.textContent = esc(v);
    el.appendChild(kk); el.appendChild(vv); return el;
  }

  function render(h, u, a, q) {
    var sources = [h, u, a, q];
    var offline = sources.filter(function (x) { return !x; }).length;
    var healthy = !!(h && h.ok);

    orbEl.className = "orb " + (healthy ? "live" : "off");
    greetingEl.textContent = healthy ? "Your deck is ready"
      : (h ? "Deck needs attention" : "Deck unreachable");
    sublineEl.textContent = [
      h && h.version ? "v" + h.version : "",
      h && h.workspace ? h.workspace : ""
    ].filter(Boolean).join(" · ");

    var agents = (a && a.agents) || [];
    var installed = (a && a.installed != null) ? a.installed
      : agents.filter(function (x) { return x.installed; }).length;
    var items = (q && q.items) || [];
    var pending = items.filter(function (x) { return x.status === "pending"; });
    var failed = items.filter(function (x) {
      return x.status !== "pending" && x.status !== "done";
    }).length;
    var provs = (h && h.providers) || {};
    var provKeys = Object.keys(provs);
    var provOn = provKeys.filter(function (k) { return provs[k]; }).length;
    var today = (u && u.today) || {};

    statsEl.textContent = "";
    statsEl.appendChild(statChip("agents", a ? installed + "/" + agents.length : "—"));
    statsEl.appendChild(statChip("queue pending", q ? pending.length : "—"));
    statsEl.appendChild(statChip("calls today", u && today.calls != null ? today.calls : "—"));
    statsEl.appendChild(statChip("providers", h && provKeys.length ? provOn + "/" + provKeys.length : "—"));

    nowEl.textContent = "";
    var top = u && (u.top_today || [])[0];
    if (top) nowEl.appendChild(entry("Top model today",
      esc(top.model) + " · " + esc(top.calls != null ? top.calls : top.count) + " calls"));
    if (q) nowEl.appendChild(entry("Queue",
      pending.length + " pending" + (failed ? " · " + failed + " failed" : "")));
    if (pending.length) nowEl.appendChild(entry("Next in queue",
      "#" + esc(pending[0].id) + " · " + esc((pending[0].ts || "").slice(0, 16))));
    if (a) nowEl.appendChild(entry("Agents",
      installed + "/" + agents.length + " installed" +
      (agents.length - installed > 0 ? " · " + (agents.length - installed) + " missing" : "")));
    if (h) nowEl.appendChild(entry("Remote",
      (h.remote ? "ssh ready" : "ssh unavailable") + " · " +
      (h.mosh ? "mosh ready" : "mosh unavailable")));
    if (h && h.apk) nowEl.appendChild(entry("Android app",
      esc(h.apk.versionName) + " (" + esc(h.apk.versionCode) + ")"));
    if (!nowEl.childNodes.length) nowEl.textContent = "—";

    stateEl.textContent = (offline ? offline + " of 4 sources offline · " : "All sources live · ") +
      "updated " + new Date().toLocaleTimeString();
  }

  function refresh() {
    Promise.all([
      getJSON("/api/health"), getJSON("/api/usage"),
      getJSON("/api/agents"), getJSON("/api/queue")
    ]).then(function (res) { render(res[0], res[1], res[2], res[3]); });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    var action = btn.getAttribute("data-action");
    if (action === "refresh") { refresh(); return; }
    if (action === "go") {
      var href = btn.getAttribute("href");
      if (href) window.location.assign(href);
    }
  });

  refresh();
  setInterval(function () { if (!document.hidden) refresh(); }, 5000);
})();

// Voice pipeline status: GET /api/voice/status (stage -> backend mapping).
// One delegated Pointer Events listener on the panel.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var stagesEl = document.getElementById("stages");
  var outputEl = document.getElementById("output");

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function render(d) {
    if (!d || !d.ok) { stateEl.textContent = "error: " + ((d && d.error) || "unknown"); stagesEl.textContent = "—"; return; }
    stateEl.textContent = "voice pipeline status";
    stagesEl.textContent = "";
    (d.stages || []).forEach(function (s) {
      var el = document.createElement("div"); el.className = "entry";
      var k = document.createElement("div"); k.className = "k"; k.textContent = esc(s.name || "—");
      var v = document.createElement("div"); v.className = "v mono"; v.textContent = esc(s.backend || "—");
      el.appendChild(k); el.appendChild(v);
      stagesEl.appendChild(el);
    });
    if (!(d.stages || []).length) stagesEl.textContent = "—";
    if (d.note) {
      var n = document.createElement("div"); n.className = "entry";
      var nv = document.createElement("div"); nv.className = "v mono"; nv.textContent = esc(d.note);
      n.appendChild(nv); stagesEl.appendChild(n);
    }
  }

  function refresh() {
    outputEl.textContent = "working…";
    fetch("/api/voice/status")
      .then(function (r) { return r.json(); }).then(render)
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !panel.contains(btn)) return;
    if (btn.getAttribute("data-action") === "refresh") { refresh(); return; }
  });

  refresh();

  // Companion orb overlay (contract: AvatarOverlay.mount + setMood).
  var MOODS = {
    idle:     { core: "#10b981", speed: 0.03 },
    thinking: { core: "#3b82f6", speed: 0.07 },
    alert:    { core: "#ef4444", speed: 0.12 }
  };
  var DEFAULT = { core: "#8BA3C7", speed: 0.03 };

  function mount(el, opts) {
    if (!el) return null;
    opts = opts || {};
    var canvas = document.createElement("canvas");
    var size = opts.size || 96;
    var dpr = window.devicePixelRatio || 1;
    canvas.width = size * dpr;
    canvas.height = size * dpr;
    canvas.style.width = size + "px";
    canvas.style.height = size + "px";
    el.appendChild(canvas);
    var ctx = canvas.getContext("2d");
    var state = { mood: opts.mood || "idle", color: null, pulse: 0.3, intensity: 0.5 };
    var t = 0;

    function colors() {
      var m = MOODS[state.mood] || DEFAULT;
      return { core: state.color || m.core, speed: m.speed };
    }

    function hexToRgba(hex, a) {
      var h = (hex || "").replace("#", "");
      if (h.length !== 6) return "rgba(139,163,199," + a + ")";
      return "rgba(" + parseInt(h.slice(0, 2), 16) + "," +
        parseInt(h.slice(2, 4), 16) + "," + parseInt(h.slice(4, 6), 16) + "," + a + ")";
    }

    function draw() {
      var c = colors();
      t += c.speed;
      var w = canvas.width, h = canvas.height;
      var cx = w / 2, cy = h / 2;
      var amp = 0.03 + 0.05 * (state.intensity || 0.5);
      var r = (Math.min(w, h) / 2) * (0.52 + amp * Math.sin(t * 1.7));
      ctx.clearRect(0, 0, w, h);
      var g = ctx.createRadialGradient(cx, cy, r * 0.2, cx, cy, r * 1.8);
      g.addColorStop(0, hexToRgba(c.core, 0.30 + 0.25 * (state.pulse || 0)));
      g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(cx, cy, r * 1.8, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = c.core;
      ctx.lineWidth = 2 * dpr;
      ctx.globalAlpha = 0.45;
      ctx.beginPath();
      ctx.arc(cx, cy, r * 1.25, t % (Math.PI * 2), (t % (Math.PI * 2)) + Math.PI * 1.4);
      ctx.stroke();
      ctx.globalAlpha = 1;
      var core = ctx.createRadialGradient(cx - r * 0.3, cy - r * 0.3, r * 0.1, cx, cy, r);
      core.addColorStop(0, "#FFFFFF");
      core.addColorStop(0.35, c.core);
      core.addColorStop(1, "#0B1220");
      ctx.fillStyle = core;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fill();
      requestAnimationFrame(draw);
    }
    draw();

    function refreshOrb() {
      fetch("/api/companion/state").then(function (r) { return r.json(); }).then(function (d) {
        if (!d) return;
        var o = d.orb || d;
        if (o.mood) state.mood = o.mood;
        state.color = o.color || null;
        state.pulse = typeof o.pulse === "number" ? o.pulse : 0.3;
        state.intensity = typeof o.intensity === "number" ? o.intensity : 0.5;
      }).catch(function () {});
    }
    refreshOrb();
    var iv = setInterval(refreshOrb, opts.refreshMs || 15000);
    return {
      setMood: function (m) { state.mood = m; state.color = null; },
      state: state,
      destroy: function () { clearInterval(iv); el.innerHTML = ""; }
    };
  }

  window.AvatarOverlay = { mount: mount, moods: Object.keys(MOODS) };
  AvatarOverlay.mount(document.getElementById("overlay"));
})();

// 8-action cross-genre command bar: one delegated Pointer Events listener on data-action.
(function () {
  "use strict";
  var actionsEl = document.getElementById("actions");
  var stateEl = document.getElementById("state");
  var outputEl = document.getElementById("output");
  var focusBar = document.querySelector("#focus > i");
  var structBar = document.querySelector("#structure > i");
  var totalsEl = document.getElementById("totals");
  var busy = false;

  function render(st) {
    focusBar.style.width = (st.focus || 0) + "%";
    structBar.style.width = (st.structure || 0) + "%";
    totalsEl.textContent = (st.total_points || 0) + " / " + (st.total_heat || 0);
    stateEl.textContent = (st.bullet_time ? "FOCUS MODE · " : "") +
      "combo x" + (st.combo || 0) + " · " + (st.actions || []).filter(function (a) { return a.ready; }).length + "/8 ready";
    var list = st.actions || [];
    if (!actionsEl.children.length) {
      list.forEach(function (a) {
        var b = document.createElement("button");
        b.setAttribute("data-action", a.id);
        b.innerHTML = '<span class="label"></span><span class="genre"></span><span class="cd"></span>';
        b.querySelector(".label").textContent = a.label;
        b.querySelector(".genre").textContent = a.genre;
        actionsEl.appendChild(b);
      });
    }
    list.forEach(function (a, i) {
      var b = actionsEl.children[i];
      if (!b) return;
      b.classList.toggle("cool", !a.ready);
      b.querySelector(".cd").textContent = a.ready ? a.deck : ("cooldown " + a.remaining + "s");
    });
  }

  function refresh() {
    fetch("/api/mobile-bar").then(function (r) { return r.json(); }).then(render)
      .catch(function (e) { stateEl.textContent = "error: " + e.message; });
  }

  async function perform(id) {
    if (busy) return;
    busy = true;
    stateEl.textContent = "running " + id + "…";
    try {
      var cell = Math.floor(Math.random() * 40) + ":" + Math.floor(Math.random() * 40);
      var ctx = id === "salvage" ? { cell: cell, x: parseInt(cell.split(":")[0], 10), z: parseInt(cell.split(":")[1], 10) }
        : id === "interrogate" ? { q: "which model should I use for coding" }
        : id === "takedown" ? { witnesses: 0 }
        : {};
      var res = await fetch("/api/mobile-bar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: id, dt: 0.2, ctx: ctx })
      });
      var d = await res.json();
      if (d.status) render(d.status);
      outputEl.textContent = d.ok
        ? (d.label + " (" + d.genre + ")  +" + d.points + " pts · heat +" + d.heat +
           (d.effect ? "\n" + JSON.stringify(d.effect) : ""))
        : (id + ": " + (d.error || "failed"));
    } catch (e) {
      outputEl.textContent = "error: " + e.message;
    } finally {
      busy = false;
    }
  }

  actionsEl.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest && e.target.closest("[data-action]");
    if (!btn || !actionsEl.contains(btn)) return;
    perform(btn.getAttribute("data-action"));
  });

  refresh();
  setInterval(refresh, 4000);
})();

// Work board panel: reads /api/work, mutates via POST actions.
// One delegated Pointer Events listener on #panel (data-action dispatch);
// the two forms handle their own submits so Enter works without double-firing.
(function () {
  "use strict";
  var panel = document.getElementById("panel");
  var stateEl = document.getElementById("state");
  var projectsEl = document.getElementById("projects");
  var tasksEl = document.getElementById("tasks");
  var projectSelect = document.getElementById("task-project");
  var NEXT = { todo: "active", active: "done", done: "cancelled", cancelled: "todo" };
  var data = { projects: [], tasks: [], counts: {} };

  function esc(t) {
    return String(t == null ? "" : t)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function getJSON(path) {
    return fetch(path).then(function (r) { return r.json(); });
  }

  function postJSON(path, body) {
    return fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    }).then(function (r) { return r.json(); });
  }

  function fillProjectSelect() {
    projectSelect.innerHTML = data.projects.map(function (p) {
      return '<option value="' + p.id + '">' + esc(p.name) + "</option>";
    }).join("");
  }

  function renderProjects() {
    if (!data.projects.length) {
      projectsEl.innerHTML = '<span class="empty">No projects yet.</span>';
      return;
    }
    projectsEl.innerHTML = data.projects.map(function (p) {
      var n = data.tasks.filter(function (t) { return t.project_id === p.id; }).length;
      return '<span class="chip">' + esc(p.name) + " · " + n + " task" + (n === 1 ? "" : "s") + "</span>";
    }).join("");
  }

  function badge(text, cls) {
    var el = document.createElement("span");
    el.className = "badge" + (cls ? " " + cls : "");
    el.textContent = text;
    return el;
  }

  function taskNode(t) {
    var card = document.createElement("div");
    card.className = "task" + (t.due && t.due < new Date().toISOString().slice(0, 10) && t.status !== "done" ? " overdue" : "");
    var top = document.createElement("div");
    top.className = "top";
    var title = document.createElement("span");
    title.className = "title";
    title.textContent = t.title;
    top.appendChild(title);
    top.appendChild(badge(t.status));
    if (t.priority && t.priority !== "normal") top.appendChild(badge(t.priority, t.priority));
    if (t.assignee) top.appendChild(badge("@" + t.assignee));
    card.appendChild(top);
    var meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = (t.project || "") + (t.due ? " · due " + t.due : "");
    card.appendChild(meta);
    var actions = document.createElement("div");
    actions.className = "actions";
    var statusBtn = document.createElement("button");
    statusBtn.textContent = "Status → " + NEXT[t.status];
    statusBtn.dataset.action = "status";
    statusBtn.dataset.id = t.id;
    actions.appendChild(statusBtn);
    var assignBtn = document.createElement("button");
    assignBtn.textContent = "Assign";
    assignBtn.dataset.action = "assign";
    assignBtn.dataset.id = t.id;
    actions.appendChild(assignBtn);
    var delBtn = document.createElement("button");
    delBtn.textContent = "Delete";
    delBtn.dataset.action = "delete";
    delBtn.dataset.id = t.id;
    actions.appendChild(delBtn);
    card.appendChild(actions);
    return card;
  }

  function renderTasks() {
    tasksEl.innerHTML = "";
    if (!data.tasks.length) {
      var empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = "No tasks yet. Add one below.";
      tasksEl.appendChild(empty);
      return;
    }
    data.tasks.forEach(function (t) { tasksEl.appendChild(taskNode(t)); });
  }

  function render() {
    stateEl.textContent = data.counts.tasks + " task" + (data.counts.tasks === 1 ? "" : "s") +
      " · " + data.counts.open + " open · " + data.counts.overdue + " overdue";
    renderProjects();
    fillProjectSelect();
    renderTasks();
  }

  function load() {
    return getJSON("/api/work").then(function (d) {
      if (!d || !d.ok) throw new Error("work board unavailable");
      data = d;
      render();
    }).catch(function (e) {
      stateEl.textContent = "error: " + e.message;
    });
  }

  function runAction(action, el) {
    var id = parseInt(el.dataset.id || "0", 10);
    if (action === "refresh") return load();
    if (action === "create-project") {
      var name = document.getElementById("project-name").value.trim();
      if (!name) { stateEl.textContent = "Project name is required"; return; }
      return postJSON("/api/work/create-project", { name: name }).then(function () {
        document.getElementById("project-name").value = "";
        return load();
      });
    }
    if (action === "create-task") {
      var projectId = parseInt(projectSelect.value, 10);
      var title = document.getElementById("task-title").value.trim();
      if (!projectId || !title) { stateEl.textContent = "Choose a project and enter a title"; return; }
      return postJSON("/api/work/create-task", {
        project_id: projectId,
        title: title,
        priority: document.getElementById("task-priority").value,
        due: document.getElementById("task-due").value || "",
      }).then(function () {
        document.getElementById("task-title").value = "";
        document.getElementById("task-due").value = "";
        return load();
      });
    }
    if (action === "status") {
      var task = data.tasks.filter(function (t) { return t.id === id; })[0];
      if (!task) return load();
      return postJSON("/api/work/update-task", { id: id, status: NEXT[task.status] }).then(load);
    }
    if (action === "assign") {
      var who = window.prompt("Assignee name:", "");
      if (who === null) return;
      who = who.trim();
      if (!who) return;
      return postJSON("/api/work/assign", { task_id: id, assignee: who }).then(load);
    }
    if (action === "delete") {
      if (!window.confirm("Delete task #" + id + "?")) return;
      return postJSON("/api/work/delete-task", { id: id }).then(load);
    }
    return undefined;
  }

  panel.addEventListener("pointerdown", function (e) {
    var btn = e.target && e.target.closest ? e.target.closest("[data-action]") : null;
    if (!btn || !panel.contains(btn)) return;
    if (btn.closest("form")) return; // forms submit instead (single action per gesture)
    runAction(btn.getAttribute("data-action"), btn);
  });

  document.getElementById("project-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var btn = panel.querySelector('[data-action="create-project"]');
    if (btn) runAction("create-project", btn);
  });
  document.getElementById("task-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var btn = panel.querySelector('[data-action="create-task"]');
    if (btn) runAction("create-task", btn);
  });

  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) load();
  });
  setInterval(function () { if (!document.hidden) load(); }, 5000);
  load();
})();
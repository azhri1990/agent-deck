"""Work board: projects, tasks and assignments.

Local-first storage in the existing ``deck.db``. The module is intentionally
small and pure where possible so it can be pinned by unit tests; the HTTP
layer in ``api_routes.py`` only translates payloads and errors.
"""

import datetime
import sqlite3


STATUSES = ("todo", "active", "done", "cancelled")
PRIORITIES = ("low", "normal", "high")

MAX_PROJECT_NAME = 120
MAX_TITLE = 200
MAX_NOTES = 4000
MAX_ASSIGNEE = 80

SCHEMA = """
create table if not exists work_projects (
    id integer primary key autoincrement,
    name text not null,
    notes text default '',
    created text default current_timestamp,
    updated text default current_timestamp
);
create table if not exists work_tasks (
    id integer primary key autoincrement,
    project_id integer not null references work_projects(id) on delete cascade,
    title text not null,
    notes text default '',
    status text default 'todo',
    priority text default 'normal',
    assignee text default '',
    due text default '',
    created text default current_timestamp,
    updated text default current_timestamp
);
create index if not exists idx_work_tasks_project on work_tasks(project_id);
create index if not exists idx_work_tasks_status on work_tasks(status);
"""


class WorkError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _connect():
    import server

    con = server.db()
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def _text(payload, key, limit, required=False):
    value = payload.get(key, "")
    value = "" if value is None else str(value).strip()
    if required and not value:
        raise WorkError(key + " is required")
    if len(value) > limit:
        raise WorkError(key + " is too long (max " + str(limit) + ")")
    return value


def _int(payload, key):
    value = payload.get(key)
    if value is None or value == "":
        raise WorkError(key + " is required")
    try:
        return int(value)
    except (TypeError, ValueError):
        raise WorkError(key + " must be an integer")


def _choice(payload, key, allowed, default):
    value = str(payload.get(key, default) or default).strip().lower()
    if value not in allowed:
        raise WorkError(key + " must be one of: " + ", ".join(allowed))
    return value


def _date(value):
    value = "" if value is None else str(value).strip()
    if not value:
        return ""
    try:
        return datetime.date.fromisoformat(value).isoformat()
    except ValueError:
        raise WorkError("due must be YYYY-MM-DD")


def _project_row(con, project_id):
    row = con.execute("select * from work_projects where id = ?", (project_id,)).fetchone()
    if row is None:
        raise WorkError("project not found", 404)
    return dict(row)


def _task_dict(con, row):
    data = dict(row)
    data["project"] = data.get("project_name") or ""
    return data


def _load_task(con, task_id):
    row = con.execute(
        "select t.*, p.name as project_name from work_tasks t "
        "left join work_projects p on p.id = t.project_id where t.id = ?",
        (task_id,),
    ).fetchone()
    if row is None:
        raise WorkError("task not found", 404)
    return _task_dict(con, row)


def _sort_tasks(rows):
    return sorted(
        rows,
        key=lambda r: (
            0 if r["status"] in ("todo", "active") else 1,
            0 if r["priority"] == "high" else 1 if r["priority"] == "normal" else 2,
            -int(r["id"]),
        ),
    )


def payload():
    """Return the full board: projects, tasks and aggregate counts."""
    con = _connect()
    try:
        projects = [dict(r) for r in con.execute(
            "select * from work_projects order by lower(name), id"
        )]
        rows = con.execute(
            "select t.*, p.name as project_name from work_tasks t "
            "left join work_projects p on p.id = t.project_id"
        ).fetchall()
        tasks = _sort_tasks([_task_dict(con, r) for r in rows])
        today = datetime.date.today().isoformat()
        counts = {
            "projects": len(projects),
            "tasks": len(tasks),
            "open": len([t for t in tasks if t["status"] in ("todo", "active")]),
            "done": len([t for t in tasks if t["status"] == "done"]),
            "cancelled": len([t for t in tasks if t["status"] == "cancelled"]),
            "unassigned": len([t for t in tasks if not t["assignee"]]),
            "overdue": len([
                t for t in tasks
                if t["due"] and t["due"] < today
                and t["status"] in ("todo", "active")
            ]),
        }
        return {"ok": True, "projects": projects, "tasks": tasks, "counts": counts}
    finally:
        con.close()


def create_project(payload):
    name = _text(payload, "name", MAX_PROJECT_NAME, required=True)
    notes = _text(payload, "notes", MAX_NOTES)
    con = _connect()
    try:
        cur = con.execute(
            "insert into work_projects(name, notes) values (?, ?)", (name, notes)
        )
        con.commit()
        row = con.execute(
            "select * from work_projects where id = ?", (cur.lastrowid,)
        ).fetchone()
        return {"ok": True, "project": dict(row)}
    finally:
        con.close()


def create_task(payload):
    project_id = _int(payload, "project_id")
    title = _text(payload, "title", MAX_TITLE, required=True)
    notes = _text(payload, "notes", MAX_NOTES)
    status = _choice(payload, "status", STATUSES, "todo")
    priority = _choice(payload, "priority", PRIORITIES, "normal")
    assignee = _text(payload, "assignee", MAX_ASSIGNEE)
    due = _date(payload.get("due"))
    con = _connect()
    try:
        _project_row(con, project_id)
        cur = con.execute(
            "insert into work_tasks"
            "(project_id, title, notes, status, priority, assignee, due) "
            "values (?, ?, ?, ?, ?, ?, ?)",
            (project_id, title, notes, status, priority, assignee, due),
        )
        con.commit()
        row = con.execute(
            "select t.*, p.name as project_name from work_tasks t "
            "left join work_projects p on p.id = t.project_id where t.id = ?",
            (cur.lastrowid,),
        ).fetchone()
        return {"ok": True, "task": _task_dict(con, row)}
    finally:
        con.close()


def update_task(payload):
    task_id = _int(payload, "id")
    allowed = {
        "project_id", "title", "notes", "status", "priority", "assignee", "due",
    }
    fields = []
    values = []
    for key in sorted(allowed):
        if key not in payload:
            continue
        if key == "project_id":
            project_id = _int(payload, key)
            con = _connect()
            try:
                _project_row(con, project_id)
            finally:
                con.close()
            fields.append("project_id = ?")
            values.append(project_id)
        elif key == "title":
            fields.append("title = ?")
            values.append(_text(payload, key, MAX_TITLE, required=True))
        elif key == "notes":
            fields.append("notes = ?")
            values.append(_text(payload, key, MAX_NOTES))
        elif key == "status":
            fields.append("status = ?")
            values.append(_choice(payload, key, STATUSES, None))
        elif key == "priority":
            fields.append("priority = ?")
            values.append(_choice(payload, key, PRIORITIES, None))
        elif key == "assignee":
            fields.append("assignee = ?")
            values.append(_text(payload, key, MAX_ASSIGNEE))
        elif key == "due":
            fields.append("due = ?")
            values.append(_date(payload.get(key)))
    if not fields:
        raise WorkError("no updatable fields")
    fields.append("updated = ?")
    values.append(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    values.append(task_id)
    con = _connect()
    try:
        _load_task(con, task_id)
        con.execute(
            "update work_tasks set " + ", ".join(fields) + " where id = ?",
            values,
        )
        con.commit()
        row = con.execute(
            "select t.*, p.name as project_name from work_tasks t "
            "left join work_projects p on p.id = t.project_id where t.id = ?",
            (task_id,),
        ).fetchone()
        return {"ok": True, "task": _task_dict(con, row)}
    finally:
        con.close()


def delete_task(payload):
    task_id = _int(payload, "id")
    con = _connect()
    try:
        _load_task(con, task_id)
        con.execute("delete from work_tasks where id = ?", (task_id,))
        con.commit()
        return {"ok": True, "deleted": task_id}
    finally:
        con.close()


def assign_task(payload):
    task_id = _int(payload, "task_id")
    assignee = _text(payload, "assignee", MAX_ASSIGNEE)
    con = _connect()
    try:
        _load_task(con, task_id)
        con.execute(
            "update work_tasks set assignee = ?, updated = ? where id = ?",
            (assignee, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), task_id),
        )
        con.commit()
        row = con.execute(
            "select t.*, p.name as project_name from work_tasks t "
            "left join work_projects p on p.id = t.project_id where t.id = ?",
            (task_id,),
        ).fetchone()
        return {"ok": True, "task": _task_dict(con, row)}
    finally:
        con.close()
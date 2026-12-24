"""Work-board unit tests: projects, tasks, assignments and API dispatch."""

import os
import tempfile
import unittest

import api_routes
import server
import work


class FakeHandler:
    def __init__(self):
        self.sent = []

    def _send(self, code, body, ctype=None):
        self.sent.append((code, body))


class WorkBoardTest(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.old_db = server.DECK_DB
        server.DECK_DB = self.path
        self.addCleanup(self._restore)

    def _restore(self):
        server.DECK_DB = self.old_db
        try:
            os.unlink(self.path)
        except OSError:
            pass

    def _project(self, name="Alpha"):
        out = work.create_project({"name": name})
        self.assertEqual(out["ok"], True)
        return out["project"]["id"]

    def test_payload_starts_empty(self):
        d = work.payload()
        self.assertTrue(d["ok"])
        self.assertEqual(d["projects"], [])
        self.assertEqual(d["tasks"], [])
        self.assertEqual(d["counts"]["tasks"], 0)

    def test_create_project_and_task(self):
        pid = self._project()
        out = work.create_task({"project_id": pid, "title": "Write tests", "priority": "high"})
        self.assertEqual(out["ok"], True)
        task = out["task"]
        self.assertEqual(task["title"], "Write tests")
        self.assertEqual(task["project"], "Alpha")
        self.assertEqual(task["status"], "todo")
        self.assertEqual(task["priority"], "high")
        d = work.payload()
        self.assertEqual(len(d["projects"]), 1)
        self.assertEqual(len(d["tasks"]), 1)
        self.assertEqual(d["counts"]["open"], 1)

    def test_create_task_validates_title_and_project(self):
        with self.assertRaises(work.WorkError) as ctx:
            work.create_task({"project_id": 1, "title": "  "})
        self.assertEqual(ctx.exception.status, 400)
        with self.assertRaises(work.WorkError) as ctx:
            work.create_task({"project_id": 99999, "title": "x"})
        self.assertEqual(ctx.exception.status, 404)

    def test_update_task_status_priority_and_assignee(self):
        pid = self._project("Beta")
        task_id = work.create_task({"project_id": pid, "title": "Ship it"})["task"]["id"]
        out = work.update_task({"id": task_id, "status": "done", "priority": "low", "assignee": "ana"})
        self.assertEqual(out["ok"], True)
        self.assertEqual(out["task"]["status"], "done")
        self.assertEqual(out["task"]["priority"], "low")
        self.assertEqual(out["task"]["assignee"], "ana")
        d = work.payload()
        self.assertEqual(d["counts"]["done"], 1)
        self.assertEqual(d["counts"]["open"], 0)

    def test_assign_task_endpoint_shape(self):
        pid = self._project("Gamma")
        task_id = work.create_task({"project_id": pid, "title": "Assign me"})["task"]["id"]
        out = work.assign_task({"task_id": task_id, "assignee": "bo"})
        self.assertEqual(out["ok"], True)
        self.assertEqual(out["task"]["assignee"], "bo")

    def test_delete_task_removes_it(self):
        pid = self._project("Delta")
        task_id = work.create_task({"project_id": pid, "title": "Remove me"})["task"]["id"]
        out = work.delete_task({"id": task_id})
        self.assertEqual(out["ok"], True)
        self.assertEqual(work.payload()["counts"]["tasks"], 0)
        with self.assertRaises(work.WorkError) as ctx:
            work.delete_task({"id": task_id})
        self.assertEqual(ctx.exception.status, 404)

    def test_validation_errors(self):
        pid = self._project("Epsilon")
        with self.assertRaises(work.WorkError) as ctx:
            work.create_task({"project_id": pid, "title": "x", "status": "blocked"})
        self.assertEqual(ctx.exception.status, 400)
        with self.assertRaises(work.WorkError) as ctx:
            work.create_task({"project_id": pid, "title": "x", "due": "2026-13-40"})
        self.assertEqual(ctx.exception.status, 400)

    def test_overdue_and_unassigned_counts(self):
        pid = self._project("Zeta")
        work.create_task({"project_id": pid, "title": "Late", "due": "2020-01-01"})
        d = work.payload()
        self.assertEqual(d["counts"]["overdue"], 1)
        self.assertEqual(d["counts"]["unassigned"], 1)

    def test_routes_dispatch_get(self):
        h = FakeHandler()
        self.assertTrue(api_routes.handle_get(h, "/api/work", {}))
        self.assertEqual(h.sent[0][0], 200)
        self.assertTrue(h.sent[0][1]["ok"])

    def test_routes_dispatch_post(self):
        pid = self._project("Eta")
        h = FakeHandler()
        self.assertTrue(api_routes.handle_post(h, "/api/work/create-task",
                                               {"project_id": pid, "title": "Via API"}))
        self.assertEqual(h.sent[0][0], 200)
        self.assertEqual(h.sent[0][1]["task"]["title"], "Via API")
        h2 = FakeHandler()
        self.assertTrue(api_routes.handle_post(h2, "/api/work/update-task", {"id": 999999, "status": "done"}))
        self.assertEqual(h2.sent[0][0], 404)


if __name__ == "__main__":
    unittest.main()
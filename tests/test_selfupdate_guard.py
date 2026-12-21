"""Self-update guard: a bundle that is not newer than VERSION must be
rejected without touching disk."""

import io
import os
import shutil
import tarfile
import tempfile
import unittest

import selfheal


class SelfUpdateGuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="deck-update-")
        self.ws = os.path.join(self.tmp, "workspace")
        os.makedirs(self.ws)
        self.dest = os.path.join(self.tmp, "dest")
        self._old_ws = selfheal.WORKSPACE
        selfheal.WORKSPACE = self.ws

    def tearDown(self):
        selfheal.WORKSPACE = self._old_ws
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _bundle(self, version):
        name = "agent-deck-%s.tar.gz" % version
        payload = b"# rebuilt deck\n"
        info = tarfile.TarInfo("README-deck.md")
        info.size = len(payload)
        with tarfile.open(os.path.join(self.ws, name), "w:gz") as tf:
            tf.addfile(info, io.BytesIO(payload))
        return name

    def test_update_apply_rejects_not_newer(self):
        name = self._bundle(selfheal.VERSION)
        out = selfheal.update_apply(name, dest=self.dest)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "not newer")
        self.assertFalse(os.path.exists(os.path.join(self.dest, "README-deck.md")))

    def test_update_apply_rejects_older(self):
        name = self._bundle("0.0.1")
        out = selfheal.update_apply(name, dest=self.dest)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "not newer")

    def test_update_check_flags_newer(self):
        self._bundle(selfheal.VERSION)
        newer = self._bundle("99.0.0")
        out = selfheal.update_check()
        by_file = {b["file"]: b for b in out["bundles"]}
        self.assertFalse(by_file["agent-deck-%s.tar.gz" % selfheal.VERSION]["newer"])
        self.assertTrue(by_file[newer]["newer"])
        self.assertTrue(out["update_available"])
        self.assertEqual(out["current"], selfheal.VERSION)


if __name__ == "__main__":
    unittest.main()

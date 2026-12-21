"""Shape tests for the rebuilt single-file UI (index.html).

These are deliberately lightweight: parse the document with html.parser and
assert the contracts the rebuild promised - required views/ids, the view
router and render helpers, CSP compliance (hash-pinned inline script, no
inline event handlers, no ``.on*`` property handlers), and a single debug
global ``window.__deck``.
"""

import base64
import hashlib
import os
import re
import unittest
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(HERE, "index.html")

REQUIRED_VIEWS = [
    "view-chat",
    "view-companion",
    "view-selfheal",
    "view-terminal",
    "view-settings",
]
REQUIRED_IDS = REQUIRED_VIEWS + ["orb", "orb-pulse", "counsel-output"]
REQUIRED_FUNCS = [
    "switchView",
    "renderOrb",
    "renderCounsel",
    "renderHealth",
    "appendTerminalLine",
    "closeSheet",
]


class _IndexParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.inline_handlers = []
        self.metas = []
        self.scripts = []  # list of (attrs, text)
        self._script_attrs = None
        self._script_text = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            self.ids.append(d["id"])
        for key, value in attrs:
            if key.startswith("on"):
                self.inline_handlers.append((tag, key, value))
            if key in ("href", "src", "action") and value and value.strip().lower().startswith("javascript:"):
                self.inline_handlers.append((tag, key, value))
        if tag == "meta":
            self.metas.append(d)
        if tag == "script":
            self._script_attrs = d
            self._script_text = []

    def handle_data(self, data):
        if self._script_attrs is not None:
            self._script_text.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._script_attrs is not None:
            self.scripts.append((self._script_attrs, "".join(self._script_text)))
            self._script_attrs = None


def _parse():
    with open(INDEX, encoding="utf-8") as fh:
        source = fh.read()
    parser = _IndexParser()
    parser.feed(source)
    return source, parser


class IndexShapeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, cls.doc = _parse()
        cls.script = "\n".join(text for _, text in cls.doc.scripts)

    def test_index_has_required_views(self):
        for wanted in REQUIRED_IDS:
            self.assertIn(wanted, self.doc.ids, "missing required id #" + wanted)

    def test_index_has_required_functions(self):
        for fn in REQUIRED_FUNCS:
            self.assertRegex(
                self.script,
                r"function\s+" + re.escape(fn) + r"\s*\(",
                "missing function " + fn + "()",
            )

    def test_index_no_inline_event_handlers(self):
        self.assertEqual(self.doc.inline_handlers, [])

    def test_index_no_property_handlers(self):
        found = re.findall(
            r"\.\s*on(?:click|change|input|submit|load|error|keydown|keyup|keypress|"
            r"focus|blur|scroll|result|end|pointer\w+)\b",
            self.script,
        )
        self.assertEqual(found, [], "use addEventListener instead of .on* handlers")

    def test_index_only_debug_global(self):
        assigned = re.findall(r"window\.([A-Za-z_$][\w$]*)\s*=", self.script)
        self.assertEqual(assigned, ["__deck"])
        self.assertIn("window.__deck", self.script)

    def test_index_single_inline_script(self):
        self.assertEqual(len(self.doc.scripts), 1)
        attrs, _ = self.doc.scripts[0]
        self.assertNotIn("src", attrs)

    def test_index_csp_hash_matches_script(self):
        metas = [m for m in self.doc.metas if m.get("http-equiv") == "Content-Security-Policy"]
        self.assertEqual(len(metas), 1, "exactly one CSP meta expected")
        csp = metas[0].get("content", "")
        digest = base64.b64encode(hashlib.sha256(self.script.encode("utf-8")).digest()).decode()
        self.assertIn("sha256-" + digest, csp, "CSP hash does not match the inline script")
        self.assertIn("script-src 'sha256-", csp)
        self.assertIn("object-src 'none'", csp)
        self.assertIn("base-uri 'none'", csp)


if __name__ == "__main__":
    unittest.main()

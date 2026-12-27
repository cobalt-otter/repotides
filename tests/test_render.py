import json
import re
import subprocess
import sys
import unittest

from tests.test_cli import ROOT, Repository


class PortableReport(Repository):
    def test_distributable_html_carries_its_license(self):
        page = self.cli("-o", "-").stdout.decode()
        self.assertIn((ROOT / "LICENSE").read_text(encoding="utf-8").strip(), page)

    def test_json_inside_html_cannot_break_out_or_expose_absolute_paths(self):
        name = "evil<tab>\t&\nfile"
        subject = '</script><img src="https://example.invalid/" onerror="alert(1)"> & \u2028'
        self.commit(subject, name)
        page = self.cli("-o", "-").stdout.decode()
        self.assertNotIn("</script><img", page)
        self.assertNotIn(str(self.base), page)
        self.assertNotIn("nora@example.invalid", page)
        embedded = re.search(r'<script id="history" type="application/json">(.*?)</script>', page)
        self.assertIsNotNone(embedded)
        data = json.loads(embedded[1])
        self.assertEqual(data["commits"][0]["subject"], subject)
        self.assertEqual(data["commits"][0]["changes"][0]["path"], name)

    def test_empty_report_is_portable_and_cli_refuses_overwrite(self):
        path = self.base / "history.html"
        self.cli("-o", path)
        first = path.read_bytes()
        self.assertIn(b"<!doctype html>", first.lower())
        self.commit("next", "a")
        self.cli("-o", path, ok=False)
        self.assertEqual(path.read_bytes(), first)
        self.cli("-o", path, "--force")
        self.assertNotEqual(path.read_bytes(), first)


class Demo(unittest.TestCase):
    def test_demo_reproducible_without_repository_or_git(self):
        command = [sys.executable, "-m", "repotides", "demo", "--format", "json"]
        first = subprocess.check_output(command, cwd=ROOT, env={"PATH": ""})
        self.assertEqual(subprocess.check_output(command, cwd=ROOT), first)
        data = json.loads(first)
        self.assertTrue(data["synthetic"])
        self.assertGreater(len(data["files"]), 70)
        self.assertGreater(len(data["commits"]), 500)
        self.assertEqual(data["head"], data["commits"][0]["id"])
        self.assertGreater(data["bulk"], 0)
        self.assertGreater(len(set(c["subject"] for c in data["commits"])), 200)
        self.assertTrue(any(f["binary"] for f in data["files"]))
        self.assertTrue(any("previous" in x for c in data["commits"] for x in c["changes"]))

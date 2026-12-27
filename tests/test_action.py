"""Exercise the Action with real branches and runner-style output files."""

import subprocess
import sys

from tests.test_cli import ROOT, Repository


class PullRequestSummary(Repository):
    def run_action(self, base, head, ok=True):
        log = self.base / "summary"
        output = self.base / "outputs"
        log.write_text("Prior step\n", encoding="utf-8")
        output.write_bytes(b"")
        result = subprocess.run(
            [sys.executable, "-I", ROOT / "scripts" / "review_summary.py"],
            cwd=self.repo,
            capture_output=True,
            env={
                **self.env,
                "REPOTIDES_BASE": base,
                "REPOTIDES_HEAD": head,
                "GITHUB_STEP_SUMMARY": str(log),
                "GITHUB_OUTPUT": str(output),
            },
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(b"Traceback", result.stderr)
            self.assertEqual(log.read_text(), "Prior step\n")
        return log.read_text(encoding="utf-8"), output.read_text()

    def test_uses_only_common_ancestor_and_preserves_existing_summary(self):
        first = self.commit("Initial subject", "billing.py", "billing_test.py")
        fork = self.commit("Second subject", "billing.py", "billing_test.py")
        self.git("switch", "-qc", "candidate")
        head = self.commit("Change only billing", "billing.py")
        self.git("switch", "-q", "main")
        self.commit("Ahead on base", "billing.py", "checkout.py")
        base = self.commit("Still ahead", "billing.py", "checkout.py")
        body, outputs = self.run_action(base, head)
        self.assertTrue(body.startswith("Prior step\n"))
        self.assertIn("billing_test.py", body)
        self.assertIn("2/2", body)
        self.assertIn(first[:12], body)
        self.assertIn(fork[:12], body)
        self.assertNotIn("checkout.py", body)
        self.assertNotIn("Nora Gray", body)
        self.assertNotIn("Initial subject", body)
        self.assertIn("count=1\n", outputs)

    def test_paths_are_inert_and_control_characters_cannot_add_rows(self):
        odd = "view\n<img src=sample>&.test"
        self.commit("Secret title", "view.py", odd)
        base = self.commit("Confidential", "view.py", odd)
        head = self.commit("Just the source", "view.py")
        body, _ = self.run_action(base, head)
        self.assertIn(r"view\n&lt;img src=sample&gt;&amp;.test", body)
        self.assertNotIn("<img", body)
        self.assertNotIn("Confidential", body)

    def test_empty_reviews_and_large_pull_requests_are_distinguishable(self):
        base = self.commit("Create file", "app.py")
        head = self.commit("No matches", "app.py")
        _, out = self.run_action(base, head)
        self.assertIn("coverage=complete\n", out)
        self.assertIn("count=0\n", out)
        huge = self.commit("Generated changes", *(f"generated/{n}" for n in range(201)))
        body, out = self.run_action(head, huge)
        self.assertIn("201", body)
        self.assertIn("coverage=skipped\n", out)
        self.assertIn("count=0\n", out)

    def test_historical_status_never_becomes_part_of_the_path(self):
        self.commit("Initial", "main", "test", "test (historical only)")
        self.commit("Update", "main", "test", "test (historical only)")
        (self.repo / "test").unlink()
        base = self.commit("Remove old test")
        head = self.commit("Update main", "main")
        body, _ = self.run_action(base, head)
        self.assertIn("<code>test</code>", body)
        self.assertEqual(body.count("<code>test (historical only)</code>"), 1)

    def test_rejects_symbolic_revisions_in_runner_inputs(self):
        base = self.commit("Setup", "a.txt")
        self.run_action(base, "HEAD", ok=False)
        self.run_action("", base, ok=False)


class PortableCLI(Repository):
    def test_downloaded_archive_runs_outside_the_checkout_and_contains_its_assets(self):
        from scripts.build_zipapp import build

        path = self.base / "portable cli.pyz"
        build(path)
        first = path.read_bytes()
        build(path)
        self.assertEqual(first, path.read_bytes())
        self.commit("History", "README.md")
        result = subprocess.run(
            [sys.executable, "-I", path, "report", self.repo, "-o", "-"],
            cwd=self.base,
            env=self.env,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"README.md", result.stdout)
        self.assertIn(b"Content-Security-Policy", result.stdout)
        self.assertNotIn(b"{{script}}", result.stdout)

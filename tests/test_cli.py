"""End-to-end contracts against throwaway Git repositories, never this checkout."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Repository(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.repo = self.base / "paper lantern"
        self.repo.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_DATE="2026-01-09T01:00:00+08:00",
            GIT_COMMITTER_DATE="2026-01-09T01:00:00+08:00",
        )
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Nora Gray")
        self.git("config", "user.email", "nora@example.invalid")

    def git(self, *args):
        return (
            subprocess.check_output(["git", "-C", self.repo, *args], env=self.env).decode().strip()
        )

    def commit(self, subject, *paths):
        for path in paths:
            f = self.repo / path
            f.parent.mkdir(parents=True, exist_ok=True)
            with f.open("ab") as dest:
                dest.write(b"one line\n")
        self.git("add", "-A")
        self.git("commit", "-qm", subject, "--allow-empty")
        return self.git("rev-parse", "HEAD")

    def cli(self, *args, command="report", ok=True, repo=None):
        result = subprocess.run(
            [sys.executable, "-m", "repotides", command, repo or self.repo, *args],
            capture_output=True,
            cwd=ROOT,
            env=self.env,
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(b"Traceback", result.stderr)
        return result

    def data(self, *args, **kw):
        return json.loads(self.cli("--format", "json", *args, **kw).stdout)

    def review(self, *args):
        return self.data(*args, command="review")


class History(Repository):
    def test_empty_unborn_and_empty_commit_are_distinct(self):
        report = self.data()
        self.assertIsNone(report["head"])
        self.assertEqual(report["commits"], [])
        head = self.commit("empty")
        self.assertEqual(
            self.data()["commits"],
            [dict(id=head, day="2026-01-08", author="Nora Gray", subject="empty", changes=[])],
        )

    def test_nul_framing_preserves_binary_tabs_whitespace_and_rename(self):
        strange = " -\nold\tfile "
        self.commit("first", strange)
        self.git("mv", "--", strange, "new")
        (self.repo / "asset").write_bytes(b"abc\0def")
        self.commit("rename")
        log = self.data()["commits"]
        self.assertEqual(log[1]["changes"], [{"path": strange, "added": 1, "deleted": 0}])
        self.assertCountEqual(
            log[0]["changes"],
            [
                dict(path="new", previous=strange, added=0, deleted=0),
                dict(path="asset", added=None, deleted=None),
            ],
        )

    def test_bad_utf8_does_not_collapse_distinct_paths(self):
        paths = [os.fsdecode(b"file-\xfe"), os.fsdecode(b"file-\xff")]
        # Bypass host filesystem normalization. Write raw path bytes to Git.
        subprocess.run(
            ["git", "-C", self.repo, "fast-import", "--quiet"],
            env=self.env,
            check=True,
            input=(
                b"commit refs/heads/main\ncommitter Nora <n@example.invalid> 1700000000 +0000\n"
                b"data 3\ntwo\nM 100644 inline file-\xfe\ndata 1\nx\n"
                b"M 100644 inline file-\xff\ndata 1\ny\n\n"
            ),
        )
        self.assertCountEqual([f["path"] for f in self.data()["files"]], paths)

    def test_ignores_merge_but_keeps_both_sides_and_uses_utc(self):
        self.commit("base", "same")
        self.git("switch", "-qc", "topic")
        self.commit("feature", "topic/code")
        self.git("switch", "-q", "main")
        self.commit("hotfix", "same")
        self.git("merge", "-q", "--no-ff", "topic", "-m", "merge")
        result = self.data()
        self.assertEqual({c["subject"] for c in result["commits"]}, {"base", "feature", "hotfix"})
        self.assertEqual(result["head"], self.git("rev-parse", "HEAD"))
        self.assertEqual(
            result["files"][0],
            dict(
                path="same", touches=2, added=2, deleted=0, binary=0, authors=1, last="2026-01-08"
            ),
        )

    def test_shallow_boundary_does_not_invent_additions(self):
        self.commit("first", "ancient")
        self.commit("boundary", "second")
        self.commit("latest", "third")
        clone = self.base / "shallow"
        self.git("clone", "-q", "--depth=2", self.repo.as_uri(), str(clone))
        result = self.data(repo=clone)
        self.assertTrue(result["shallow"])
        self.assertEqual([c["subject"] for c in result["commits"]], ["latest"])

    def test_prefix_limit_and_identity_redaction(self):
        self.commit("secret", "a")
        head = self.commit("secret again", "b")
        result = self.data("--max-commits", "1", "--anonymize")
        self.assertEqual(result["head"], head)
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["commits"]), 1)
        self.assertNotIn("Nora", str(result))
        self.assertNotIn("secret", str(result))
        self.assertNotIn("example.invalid", str(result))
        self.assertFalse(self.data("--max-commits", "2")["truncated"])

    def test_no_filters_textconv_or_index_writes(self):
        self.git("config", "diff.trap.textconv", "false")
        self.git("config", "diff.external", "false")
        self.git("config", "log.showSignature", "true")
        (self.repo / ".gitattributes").write_text("file diff=trap\n")
        self.commit("first", "file")
        self.commit("second", "file")
        index = (self.repo / ".git/index").read_bytes()
        self.assertEqual(len(self.data()["commits"]), 2)
        self.assertEqual((self.repo / ".git/index").read_bytes(), index)

    def test_bad_input_cannot_turn_into_options_or_destroy_output(self):
        self.commit("x", "file")
        target = self.base / "keep"
        target.write_text("unchanged")
        for args in [
            ("--ref", "missing"),
            ("--max-commits", "0"),
            ("--ref=--output=" + str(target),),
            ("--format", "json", "-o", target),
        ]:
            self.cli(*args, ok=False)
        self.cli(repo=self.base, ok=False)
        self.assertEqual(target.read_text(), "unchanged")


class Review(Repository):
    def test_exact_evidence_bulk_and_conditional_strength(self):
        self.commit("bulk", "a", "b", "c", "d")
        older = self.commit("both", "a", "b")
        newer = self.commit("again", "a", "b")
        self.commit("just a", "a")
        self.commit("just b", "b")
        report = self.review("--file", "a", "--bulk-limit", "3")
        self.assertEqual(report["bulk"], 1)
        self.assertEqual(len(report["suggestions"]), 1)
        pick = report["suggestions"][0]
        self.assertEqual((pick["path"], pick["source"], pick["shared"]), ("b", "a", 2))
        self.assertAlmostEqual(pick["confidence"], 2 / 3, places=5)
        self.assertAlmostEqual(pick["score"], 0.25, places=5)
        self.assertEqual(pick["commits"], [newer, older])
        self.assertEqual(report["evidence"][older]["subject"], "both")
        self.assertEqual(len(report["evidence"]), 2)
        text = self.cli("--file", "a", "--bulk-limit", "3", command="review").stdout
        self.assertIn(newer[:12].encode(), text)
        self.assertIn(b"again", text)

    def test_review_excludes_changed_paths_and_cannot_train_on_change(self):
        self.commit("one", "a", "b", "c", "once")
        base = self.commit("two", "a", "b", "c")
        self.commit("in review", "a", "b", "other")
        self.commit("also in review", "a", "b", "other")
        result = self.review("--diff", "HEAD~2..HEAD")
        self.assertEqual(result["head"], base)
        self.assertCountEqual(result["changed"], ["a", "b", "other"])
        self.assertEqual([p["path"] for p in result["suggestions"]], ["c"])
        self.assertEqual(result["suggestions"][0]["shared"], 2)

    def test_three_dots_follow_merge_base_and_diff_rename_uses_old_path(self):
        self.commit("one", "old", "test")
        fork = self.commit("two", "old", "test")
        self.git("switch", "-qc", "topic")
        self.git("mv", "old", "current")
        self.commit("move")
        self.git("switch", "-q", "main")
        self.commit("unrelated", "extra")
        report = self.review("--diff", "main...topic")
        self.assertEqual(report["head"], fork)
        self.assertCountEqual(report["changed"], ["old", "current"])
        self.assertEqual(report["suggestions"][0]["path"], "test")

    def test_staged_ignores_unstaged_and_honors_threshold(self):
        self.commit("first", "a", "b")
        (self.repo / "a").write_text("staged")
        self.git("add", "a")
        (self.repo / "b").write_text("unstaged")
        self.assertEqual(self.review("--staged")["suggestions"], [])
        result = self.review("--staged", "--min-shared", "1")
        self.assertEqual(result["changed"], ["a"])
        self.assertEqual(result["suggestions"][0]["path"], "b")

    def test_invalid_and_unbounded_review_requests_fail_cleanly(self):
        self.commit("first", "a")
        for args in [
            (),
            ("--diff", "..HEAD"),
            ("--diff", "HEAD"),
            ("--staged", "--file", "a"),
            ("--limit", "0", "--file", "a"),
            ("--diff", "HEAD..--stat"),
            ("--file", "a", "--ref", "missing"),
        ]:
            self.cli(*args, command="review", ok=False)


class Boundaries(Repository):
    def test_incomplete_commit_cannot_bias_file_totals(self):
        from repotides.history import scan

        self.commit("old", "b", "c")
        head = self.commit("new", "a")
        result = scan(self.repo, max_touches=2)
        self.assertTrue(result["truncated"])
        self.assertEqual([c["id"] for c in result["commits"]], [head])
        result = scan(self.repo, max_bytes=60)
        self.assertTrue(result["truncated"])
        self.assertEqual(result["commits"], [])

    def test_more_than_200_changed_paths_fails_without_partial_rank(self):
        self.commit("base", "a")
        self.commit("big", *(f"f{i}" for i in range(201)))
        self.cli("--diff", "HEAD~..HEAD", command="review", ok=False)

    def test_text_output_quotes_control_characters(self):
        self.commit("nasty \x1b[31mterm", "a", "hidden\nname")
        out = self.cli("--file", "a", "--min-shared", "1", command="review").stdout
        self.assertNotIn(b"\x1b", out)
        self.assertIn(b"hidden\\nname", out)


class GitIsolation(Repository):
    def test_configured_helpers_and_presentation_settings_are_never_used(self):
        marker = self.base / "helper-ran"
        trap = f"touch '{marker}' && false"
        (self.repo / ".gitattributes").write_text("a diff=trap filter=trap\n")
        self.commit("first", "a", "b")
        self.commit("again", "a", "b")
        (self.repo / "a").write_bytes(b"new\n")
        self.git("add", "a")
        for key in [
            "diff.trap.textconv",
            "diff.trap.command",
            "diff.external",
            "core.fsmonitor",
            "filter.trap.clean",
            "filter.trap.smudge",
            "core.pager",
            "gpg.program",
            "core.alternateRefsCommand",
        ]:
            self.git("config", key, trap)
        self.git("config", "diff.orderFile", "nonexistent-order-file")
        self.assertEqual(self.review("--staged")["suggestions"][0]["path"], "b")
        self.assertEqual(self.review("--diff", "HEAD~..HEAD")["changed"], ["a", "b"])
        self.assertEqual(len(self.data()["files"]), 3)
        self.assertFalse(marker.exists())

    def test_bare_and_linked_worktrees_can_find_shared_objects(self):
        head = self.commit("first", "a")
        bare = self.base / "bare.git"
        worktree = self.base / "linked"
        self.git("clone", "-q", "--bare", str(self.repo), str(bare))
        self.git("worktree", "add", "-q", "--detach", str(worktree))
        for repo in [bare, worktree]:
            self.assertEqual(self.data(repo=repo)["head"], head)
        (worktree / "a").write_bytes(b"new\n")
        self.git("-C", str(worktree), "add", "a")
        self.assertEqual(self.data("--staged", repo=worktree, command="review")["changed"], ["a"])


class Audit(Repository):
    def test_empty_arguments_never_fall_back_to_default_repository_ref_or_file(self):
        self.commit("Private changes", "x")
        fallback = self.repo / "repotides.html"
        fallback.write_bytes(b"preserve")
        for args in (
            ("report", "", "--format", "json"),
            ("report", "--ref", "", "--format", "json"),
            ("report", "--output", "", "--force"),
            ("review", "--file", "x", "--output", "", "--format", "json"),
            ("demo", "--output=", "--force"),
        ):
            with self.subTest(args=args):
                proc = subprocess.run(
                    [sys.executable, "-m", "repotides", *args],
                    cwd=self.repo,
                    capture_output=True,
                    env={**self.env, "PYTHONPATH": str(ROOT)},
                )
                self.assertEqual((proc.returncode, proc.stdout), (2, b""))
                self.assertEqual(fallback.read_bytes(), b"preserve")
                self.assertNotIn(b"Traceback", proc.stderr)

    def test_terminal_scores_round_thousandth_halves_up(self):
        for i in range(16):
            self.commit(str(i), *(["a", "b"] if i < 2 else ["a"]))
        result = self.cli("--file", "a", command="review")
        self.assertIn("2/16 together (13%) · score 0.063", result.stdout.decode())

    def test_admin_subdirectories_cannot_select_enclosing_worktree_or_bare_repo(self):
        head = self.commit("Private history", "x")
        bare = self.base / "mirror.git"
        self.git("clone", "--quiet", "--bare", str(self.repo), str(bare))
        self.assertEqual(self.data(repo=bare)["head"], head)
        for path in (self.repo / ".git", self.repo / ".git" / "objects", bare / "objects"):
            with self.subTest(directory=path):
                self.assertFalse(self.cli("--format", "json", ok=False, repo=path).stdout)

    def test_missing_head_object_is_not_an_empty_repository(self):
        self.assertIsNone(self.data()["head"])
        # Import the reference without its object to simulate an incomplete local store.
        ref = self.repo / ".git" / "refs" / "heads" / "main"
        ref.parent.mkdir(exist_ok=True, parents=True)
        ref.write_text("7" * 40 + "\n", encoding="ascii")
        self.cli("--format", "json", ok=False)
        self.cli("--file", "x", command="review", ok=False)

    def test_global_git_attributes_cannot_change_analyzed_line_counts(self):
        self.commit("Text", "visible.txt")
        expected = self.data()["files"]
        folder = self.base / "xdg" / "git"
        folder.mkdir(parents=True)
        (folder / "attributes").write_text("visible.txt -diff\n", encoding="ascii")
        self.env["XDG_CONFIG_HOME"] = str(folder.parent)
        self.assertEqual(self.data()["files"], expected)
        self.assertEqual(expected[0]["added"], 1)

    def test_equal_ratios_rank_the_pair_with_more_evidence_first(self):
        for index in range(9):
            paths = ["strong"]
            if index < 3:
                paths.append("source")
            if index in (0, 1, 3, 4):
                paths.append("weak")
            self.commit(str(index), *paths)
        matches = self.review("--file", "source")["suggestions"]
        self.assertEqual(
            [(p["path"], p["score"]) for p in matches], [("strong", 0.2), ("weak", 0.2)]
        )
        self.assertEqual(
            self.review("--file", "source", "--limit", "1")["suggestions"][0]["shared"], 3
        )

    def test_terminal_shares_round_halves_up_as_in_the_report(self):
        for index in range(8):
            files = ["a", "b"] if index < 5 else ["a"]
            self.commit("rounding", *files)
        result = self.cli("--file", "a", command="review")
        self.assertIn(b"5/8 together (63%)", result.stdout)

    def test_tied_non_ascii_files_are_ordered_by_unicode_code_point(self):
        self.commit("start", "anchor", "🦊", "Ｚ")
        self.commit("again", "anchor", "🦊", "Ｚ")
        pairs = self.review("--file", "anchor")["suggestions"]
        self.assertEqual([p["path"] for p in pairs], ["Ｚ", "🦊"])

    def test_does_not_walk_up_to_an_unrequested_parent_repository(self):
        self.commit("secret", "project/other")
        self.cli("--format", "json", ok=False, repo=self.repo / "project")

    def test_historical_suggestions_check_literal_paths_against_the_baseline(self):
        self.commit("before", "x", "retired", "[a]", "-option", "folder/a")
        self.commit("after", "x", "retired", "[a]", "-option", "folder/a")
        self.git("rm", "-q", "retired")
        self.commit("remove", "a")
        result = self.review("--file", "x")
        status = {p["path"]: p["presentAtBaseline"] for p in result["suggestions"]}
        self.assertEqual(status, {"retired": False, "[a]": True, "-option": True, "folder/a": True})
        text = self.cli("--file", "x", command="review").stdout
        self.assertIn(b"historical only", text)

    def test_sha256_repositories_keep_the_full_object_identity(self):
        path = self.base / "sha256"
        try:
            self.git("init", "-q", "-b", "main", "--object-format=sha256", str(path))
        except subprocess.CalledProcessError:
            self.skipTest("Git build lacks SHA-256 object support")
        self.repo = path
        self.git("config", "user.name", "Nora Gray")
        self.git("config", "user.email", "nora@example.invalid")
        first = self.commit("one", "x", "y")
        second = self.commit("two", "x", "y")
        self.assertEqual(len(first), 64)
        self.assertEqual(self.review("--file", "x")["suggestions"][0]["commits"], [second, first])

    def test_limits_very_long_identity_and_subject_metadata(self):
        self.git("config", "user.name", "Z" * 2000)
        self.commit("R" * 2000, "x")
        item = self.data()["commits"][0]
        self.assertLessEqual(len(item["author"]), 256)
        self.assertLessEqual(len(item["subject"]), 240)

    def test_diff_ref_cannot_override_automatic_baseline(self):
        self.commit("one", "x")
        self.cli("--ref", "HEAD", "--diff", "HEAD..HEAD", command="review", ok=False)

    def test_identical_names_and_distinct_emails_are_one_display_identity(self):
        self.commit("before", "a")
        self.git("config", "user.email", "other@example.invalid")
        self.commit("after", "a")
        data = self.data("--anonymize")
        self.assertEqual(data["files"][0]["authors"], 1)
        self.assertEqual(data["commits"][0]["author"], data["commits"][1]["author"])


class Reviewers(Repository):
    def test_contributors_come_from_the_supporting_commits_only(self):
        self.commit("one", "x", "y")
        self.commit("two", "x", "y")
        self.git("config", "user.name", "Ada Snow")
        self.commit("three", "x", "y")
        self.git("config", "user.name", "Not a match")
        self.commit("other", "y")
        report = self.review("--file", "x")
        self.assertEqual(
            report["suggestions"][0]["contributors"],
            [{"name": "Nora Gray", "commits": 2}, {"name": "Ada Snow", "commits": 1}],
        )
        redacted = self.review("--file", "x", "--anonymize")
        self.assertNotIn("Nora", str(redacted))
        self.assertNotIn("Ada", str(redacted))

    @unittest.skipIf(os.name == "nt", "POSIX permissions")
    def test_reports_created_for_owner_only(self):
        self.commit("private", "a")
        output = self.base / "private.json"
        self.cli("--format", "json", "-o", output)
        self.assertEqual(output.stat().st_mode & 0o077, 0)

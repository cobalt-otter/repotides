"""Read committed numstat data without checking out revisions or running a shell."""

import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import __version__


class GitError(ValueError):
    """Expected repository, argument or Git failures."""


DEFAULT_COMMITS = 5000
DEFAULT_BULK = 40
MAX_PATHS = 200
DIFF_FLAGS = ("--no-ext-diff", "--no-textconv", "--no-color", "--ignore-submodules=dirty")


def _git(repo, *args, limit=65536, optional=False, partial=False, extra_env=None):
    # Don't inherit a caller's GIT_DIR, alternate index, config injection, etc.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_OPTIONAL_LOCKS="0",
        GIT_NO_LAZY_FETCH="1",
        GIT_ALLOW_PROTOCOL="",
        GIT_TERMINAL_PROMPT="0",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        LC_ALL="C",
    )
    env.update(extra_env or {})
    cmd = [
        "git",
        "--no-pager",
        "--no-replace-objects",
        "--literal-pathspecs",
        "-C",
        os.fspath(repo),
        "-c",
        "core.hooksPath=" + os.devnull,
        "-c",
        "core.fsmonitor=false",
        "-c",
        "core.attributesFile=" + os.devnull,
        "-c",
        "log.showSignature=false",
        "-c",
        "log.showRoot=true",
        "-c",
        "diff.submodule=short",
        *args,
    ]
    # Keep untrusted control characters from Git diagnostics off the terminal.
    try:
        with subprocess.Popen(
            cmd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as proc:
            try:
                data = proc.stdout.read(limit + 1)
                if len(data) > limit:
                    proc.kill()
                    if partial:
                        return data
                    raise GitError(f"git {args[0]} exceeded its output limit")
                if proc.wait():
                    if optional:
                        return None
                    raise GitError(
                        f"git {args[0]} failed. Check the local repository, "
                        "Git version and availability of objects."
                    )
                return data
            finally:
                if proc.poll() is None:
                    proc.kill()
    except FileNotFoundError as error:
        raise GitError("Git executable not found on PATH") from error


def _git_path(repo, part):
    raw = _git(repo, "rev-parse", "--path-format=absolute", "--git-path", part)
    return Path(os.fsdecode(raw.removesuffix(b"\n")))


def _isolated(repo, *args, staged=False, **options):
    """Use only the original object store, shallow boundary and optional index.

    Git has no switch to ignore every local diff driver and filter. A temporary
    bare gitdir gives history operations a clean config and no working tree.
    Only absolute object IDs are passed to those commands.
    """
    with tempfile.TemporaryDirectory(prefix="repotides-") as temp:
        directory = Path(temp)
        (directory / "refs").mkdir()
        (directory / "HEAD").write_bytes(b"ref: refs/heads/unused\n")
        config = "[core]\n bare = true\n"
        if _git(repo, "rev-parse", "--show-object-format").strip() == b"sha256":
            config += " repositoryFormatVersion = 1\n[extensions]\n objectFormat = sha256\n"
        (directory / "config").write_text(config, encoding="ascii")
        env = {
            "GIT_DIR": temp,
            "GIT_OBJECT_DIRECTORY": str(_git_path(repo, "objects")),
            "GIT_ATTR_NOSYSTEM": "1",
        }
        if staged:
            if _git(repo, "rev-parse", "--is-bare-repository").strip() == b"true":
                raise GitError("--staged requires a working tree")
            env["GIT_INDEX_FILE"] = str(_git_path(repo, "index"))
        shallow = _git_path(repo, "shallow")
        if shallow.exists():
            with shallow.open("rb") as source:
                data = source.read(6_500_001)
            if len(data) > 6_500_000:
                raise GitError("too many shallow boundary commits")
            (directory / "shallow").write_bytes(data)
        return _git(directory, *args, extra_env=env, **options)


def check_root(repo):
    # An empty --show-prefix can also mean a path inside .git or a bare
    # object store. Require the selected directory to be the actual root.
    bare = _git(repo, "rev-parse", "--is-bare-repository").strip() == b"true"
    option = "--absolute-git-dir" if bare else "--show-toplevel"
    actual = _git(repo, "rev-parse", option, optional=True)
    if not actual or not Path(repo).samefile(os.fsdecode(actual.removesuffix(b"\n"))):
        raise GitError("choose the repository root, not a directory within it")


def mark_presence(repo, report):
    """Check only the final picks, as literal paths, without a tree-wide listing."""
    picks = report["suggestions"]
    if not picks:
        return
    candidates = [p["path"] for p in picks]
    present = set()
    while candidates:
        batch = []
        size = 0
        while candidates and size < 16_000:
            path = candidates.pop()
            size += len(path.encode("utf-8", "surrogateescape")) + 1
            batch.append(path)
        result = _isolated(
            repo, "ls-tree", "-z", "--full-tree", report["head"], "--", *batch, limit=1024 * 1024
        )
        for record in _fields(result):
            meta, path = record.split(b"\t", 1)
            if meta.split()[1] != b"tree":
                present.add(path.decode("utf-8", "surrogateescape"))
    for pick in picks:
        pick["presentAtBaseline"] = pick["path"] in present


def resolve(repo, ref, *, unborn=False):
    if not ref or ref.startswith("-") or ".." in ref or ":" in ref:
        raise GitError("expected a single commit or ref")
    value = _git(
        repo,
        "rev-parse",
        "--verify",
        "--quiet",
        "--end-of-options",
        f"{ref}^{{commit}}",
        optional=True,
    )
    if value and re.fullmatch(rb"(?:[0-9a-f]{40}|[0-9a-f]{64})\n", value):
        return value.decode().strip()
    if unborn and ref == "HEAD":
        target = _git(repo, "symbolic-ref", "-q", "HEAD", optional=True)
        if target and target.startswith(b"refs/heads/"):
            # A ref can name a missing object. Resolve its raw ID without
            # peeling the object before calling the branch unborn.
            raw = _git(
                repo,
                "rev-parse",
                "--verify",
                "--quiet",
                "--end-of-options",
                os.fsdecode(target.removesuffix(b"\n")),
                optional=True,
            )
            if raw is None:
                return None
    raise GitError("could not resolve a revision to a local commit")


def diff_paths(repo, diff):
    """Return the training revision and both sides of every changed path."""
    check_root(repo)
    if diff is None:
        base = resolve(repo, "HEAD")
        ends = ["--cached", base]
    else:
        match = re.fullmatch(r"(.+?)(\.{2,3})(.+)", diff)
        if not match:
            raise GitError("--diff requires BASE..TIP or BASE...TIP")
        left, dots, right = match.groups()
        base, tip = resolve(repo, left), resolve(repo, right)
        if dots == "...":
            forks = _isolated(repo, "merge-base", "--all", base, tip).splitlines()
            if len(forks) != 1:
                raise GitError("expected one merge base. Use an explicit BASE..TIP")
            base = forks[0].decode()
        ends = [base, tip]
    raw = _isolated(
        repo,
        "diff",
        *DIFF_FLAGS,
        "--no-renames",
        "--name-only",
        "-z",
        *ends,
        "--",
        staged=diff is None,
        limit=2 * 1024 * 1024,
    )
    return base, [p.decode("utf-8", "surrogateescape") for p in raw.split(b"\0") if p]


def _fields(raw):
    """Iterate NUL-terminated tokens, ignoring any incomplete final token."""
    offset = 0
    while True:
        end = raw.find(b"\0", offset)
        if end < 0:
            return
        yield raw[offset:end]
        offset = end + 1


def _records(raw, cut, remaining):
    # Each commit starts with an empty field. A rename has an empty path
    # after the counts and two further NUL fields, even for unusual names.
    fields = iter(_fields(raw))
    start = next(fields, None)
    while start is not None:
        if start != b"":
            raise GitError("unexpected Git log header")
        try:
            oid, stamp, author, subject = (next(fields), next(fields), next(fields), next(fields))
            day = datetime.fromtimestamp(int(stamp), timezone.utc).date().isoformat()
            changes = []
            while True:
                record = next(fields, None)
                if record is None:
                    if cut:
                        return
                    break
                if not record:
                    break
                if remaining == 0:
                    yield None  # Don't retain a partial commit, even for one huge import.
                    return
                remaining -= 1
                added, deleted, path = record.lstrip(b"\n").split(b"\t", 2)
                change = {}
                if not path:
                    change["previous"] = next(fields).decode("utf-8", "surrogateescape")
                    path = next(fields)
                if len(path) > 8192:
                    raise GitError("Git path longer than 8192 bytes")
                change.update(
                    path=path.decode("utf-8", "surrogateescape"),
                    added=None if added == b"-" else int(added),
                    deleted=None if deleted == b"-" else int(deleted),
                )
                changes.append(change)
            yield dict(
                id=oid.decode("ascii"),
                day=day,
                author=author.decode("utf-8", "replace"),
                subject=subject.decode("utf-8", "replace"),
                changes=changes,
            )
            start = record
        except StopIteration as error:
            if cut:
                return
            raise GitError("incomplete Git log record") from error
        except (ValueError, OverflowError, OSError) as error:
            raise GitError("unexpected Git metadata or numstat output") from error


def scan(
    repo,
    ref="HEAD",
    *,
    max_commits=DEFAULT_COMMITS,
    bulk_limit=DEFAULT_BULK,
    anonymize=False,
    max_touches=100_000,
    max_bytes=32 * 1024 * 1024,
):
    repo = Path(repo).resolve()
    check_root(repo)
    shallow = _git(repo, "rev-parse", "--is-shallow-repository").strip() == b"true"
    head = resolve(repo, ref, unborn=True)
    info = dict(
        schema=1,
        version=__version__,
        name=repo.name,
        ref=ref,
        head=head,
        shallow=shallow,
        truncated=False,
        anonymized=anonymize,
        maxCommits=max_commits,
        bulkLimit=bulk_limit,
        bulk=0,
        commits=[],
    )
    if not head:
        return info
    boundaries = set()
    if shallow:
        # Git presents shallow boundaries as roots. Suppress their invented
        # whole-tree additions instead of counting them as real changes.
        with _git_path(repo, "shallow").open("rb") as stream:
            for index, line in enumerate(stream):
                if index >= 100_000:
                    raise GitError("too many shallow boundary commits")
                boundaries.add(line.strip().decode("ascii"))
    raw = _isolated(
        repo,
        "log",
        *DIFF_FLAGS,
        "--no-merges",
        "--no-notes",
        "--no-show-signature",
        "--encoding=UTF-8",
        "--numstat",
        "-z",
        "--find-renames=50%",
        "-l200",
        "--format=%x00%H%x00%ct%x00%an%x00%s",
        f"--max-count={max_commits + 1}",
        head,
        "--",
        limit=max_bytes,
        partial=True,
    )
    cut = len(raw) > max_bytes
    info["truncated"] = cut
    names = {}
    for index, commit in enumerate(_records(raw, cut, max_touches)):
        if index == max_commits or commit is None:
            info["truncated"] = True
            break
        if commit["id"] in boundaries:
            continue
        if anonymize:
            commit["author"] = names.setdefault(commit["author"], f"Author {len(names) + 1}")
            commit["subject"] = ""
        else:
            if len(commit["author"]) > 256:
                commit["author"] = commit["author"][:255] + "…"
            if len(commit["subject"]) > 240:
                commit["subject"] = commit["subject"][:239] + "…"
        info["commits"].append(commit)
        info["bulk"] += int(len(commit["changes"]) > bulk_limit)
    return info

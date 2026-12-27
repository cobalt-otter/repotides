"""Command-line entry point for python -m repotides and the installed script."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from . import __version__
from .analysis import file_totals, quote, review, review_text
from .history import DEFAULT_BULK, DEFAULT_COMMITS, diff_paths, mark_presence, scan


def nonempty(value):
    if not value:
        raise argparse.ArgumentTypeError("an explicit argument cannot be empty")
    return value


def repo_path(value):
    return Path(nonempty(value))


def positive(ceiling):
    def bounded(value):
        number = int(value)
        if not 1 <= number <= ceiling:
            raise argparse.ArgumentTypeError(f"expected 1 to {ceiling}")
        return number

    return bounded


def parser():
    root = argparse.ArgumentParser(
        prog="repotides", description="Explore local Git history offline.", allow_abbrev=False
    )
    root.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = root.add_subparsers(dest="command", required=True)
    for name, help_text in [
        ("report", "explore a local repository"),
        ("review", "find related paths and their supporting commits"),
        ("demo", "generate a fictional sample without accessing Git"),
    ]:
        sub = commands.add_parser(name, help=help_text, allow_abbrev=False)
        if name != "demo":
            sub.add_argument(
                "repo",
                type=repo_path,
                default=Path("."),
                nargs="?",
                help="local repository (default current directory)",
            )
            sub.add_argument(
                "--ref", type=nonempty, help="history tip (default HEAD, automatic for diffs)"
            )
            sub.add_argument(
                "--max-commits",
                type=positive(20000),
                default=DEFAULT_COMMITS,
                help=f"limit non-merge log entries (default {DEFAULT_COMMITS})",
            )
            sub.add_argument(
                "--bulk-limit",
                type=positive(100),
                default=DEFAULT_BULK,
                help=f"exclude larger edits from pairing (default {DEFAULT_BULK})",
            )
            sub.add_argument(
                "--anonymize",
                action="store_true",
                help="replace author names and omit subjects. Paths and IDs remain",
            )
        if name == "review":
            mode = sub.add_mutually_exclusive_group(required=True)
            mode.add_argument(
                "--diff", type=nonempty, metavar="BASE..TIP", help="compare endpoints or BASE...TIP"
            )
            mode.add_argument("--staged", action="store_true", help="compare the index to HEAD")
            mode.add_argument(
                "--file",
                type=nonempty,
                action="append",
                help="exact repo-relative path (repeatable)",
            )
            sub.add_argument(
                "--min-shared",
                type=positive(20000),
                default=2,
                help="minimum supporting commits (default 2)",
            )
            sub.add_argument(
                "--limit", type=positive(50), default=10, help="maximum suggestions (default 10)"
            )
        default = "text" if name == "review" else "html"
        sub.add_argument("--format", choices=[default, "json"], default=default)
        sub.add_argument(
            "-o",
            "--output",
            type=nonempty,
            help="output path or - for stdout (default for JSON/text)",
        )
        sub.add_argument("--force", action="store_true", help="replace an existing output file")
    return root


def generate(args):
    if args.command == "demo":
        from .sample import sample

        history = sample()
    else:
        ref = args.ref or "HEAD"
        if args.command == "review":
            if args.file:
                changed = args.file
            else:
                if args.ref:
                    raise ValueError("--ref applies only to report or review --file")
                ref, changed = diff_paths(args.repo, args.diff)
        history = scan(
            args.repo,
            ref,
            max_commits=args.max_commits,
            bulk_limit=args.bulk_limit,
            anonymize=args.anonymize,
        )
    if args.command == "review":
        data = review(history, changed, limit=args.limit, min_shared=args.min_shared)
        mark_presence(args.repo, data)
        if args.format == "text":
            return review_text(data)
    elif args.format == "html":
        from .render import html

        return html(history)
    else:
        data = dict(history, files=file_totals(history))
    return json.dumps(data, ensure_ascii=True, separators=(",", ":")) + "\n"


def write(path, value, force):
    if path == "-":
        sys.stdout.buffer.write(value.encode("utf-8"))
        return
    target = Path(path)
    if force:
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
            temp = Path(stream.name)
            try:
                stream.write(value.encode("utf-8"))
                stream.close()
                os.replace(temp, target)
            finally:
                temp.unlink(missing_ok=True)
    else:
        try:
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(value.encode("utf-8"))
        except FileExistsError as error:
            raise ValueError("output exists. Use another path or --force to replace it") from error
    print(f"Wrote {quote(path)}", file=sys.stderr)


def main():
    args = parser().parse_args()
    path = args.output or ("repotides.html" if args.format == "html" else "-")
    try:
        write(path, generate(args), args.force)
    except BrokenPipeError:
        return 1
    except (OSError, ValueError) as error:
        print(f"repotides: {quote(str(error))}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

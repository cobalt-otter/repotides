"""Write a bounded, read-only GitHub Actions summary from the checked-out history."""

import os
import re
import sys
from html import escape
from pathlib import Path

# Run with -I. Import the installed action, never a module in the pull request.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from repotides.analysis import quote, review  # noqa: E402
from repotides.history import MAX_PATHS, diff_paths, mark_presence, scan  # noqa: E402


def commit(name):
    value = os.getenv(name, "")
    if not re.fullmatch(r"[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?", value):
        raise ValueError("Provide full base and head commit IDs.")
    return value


def path_cell(path, *, historical=False):
    status = " <em>historical only</em>" if historical else ""
    return f"<td><code>{escape(quote(path))}</code>{status}</td>"


def summary(repo, base, head):
    fork, changed = diff_paths(repo, f"{base}...{head}")
    title = "## RepoTides · Related files\n\n"
    if len(changed) > MAX_PATHS:
        return (
            title + f"Skipped {len(changed)} paths. Review up to {MAX_PATHS} at once.\n",
            0,
            "skipped",
        )
    history = scan(repo, fork, anonymize=True)
    report = review(history, changed, limit=5)
    mark_presence(repo, report)
    picks = report["suggestions"]
    coverage = "partial" if history["truncated"] or history["shallow"] else "complete"
    lines = [
        title + f"{len(changed)} changed paths · {report['scanned']} commits scanned · "
        f"{report['bulk']} bulk edits excluded · baseline <code>{fork[:12]}</code>\n"
    ]
    if coverage == "partial":
        lines.append("**Partial history.** A scan limit or shallow clone restricts evidence.\n")
    if not picks:
        lines.append("No other paths met the minimum of two shared commits.")
    else:
        lines.extend(
            [
                "The fraction counts eligible edits to the changed file which also touched "
                "the suggested file. Check these relationships before merging.\n",
                "<table><thead><tr><th>Changed</th><th>Also review</th><th>Together</th>"
                "<th>Sample commits</th></tr></thead><tbody>",
            ]
        )
        for pick in picks:
            examples = " ".join(f"<code>{sha[:12]}</code>" for sha in pick["commits"][:3])
            lines.append(
                "<tr>"
                + path_cell(pick["source"])
                + path_cell(pick["path"], historical=not pick["presentAtBaseline"])
                + f"<td>{pick['shared']}/{pick['sourceTouches']}</td><td>{examples}</td></tr>"
            )
        lines.append("</tbody></table>")
    return "\n".join(lines) + "\n", len(picks), coverage


def main():
    try:
        body, count, coverage = summary(
            Path.cwd(), commit("REPOTIDES_BASE"), commit("REPOTIDES_HEAD")
        )
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as step:
            step.write(body)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as outputs:
            outputs.write(f"count={count}\ncoverage={coverage}\n")
    except (KeyError, OSError, ValueError) as error:
        print(f"RepoTides: {quote(str(error))} Check fetch-depth and revisions.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

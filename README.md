# RepoTides

[简体中文](README.zh-CN.md) · [Interactive sample](https://cobalt-otter.github.io/repotides/) · [Watch the quick tour](https://cobalt-otter.github.io/repotides/tour/) · [Contributing](CONTRIBUTING.md)

**What else should I check before merging this change?** RepoTides reads local Git history and ranks files that often changed with yours. Inspect the exact commits behind a suggestion, see who worked on them, or open a single offline HTML report to explore the whole repository.

In the [fictional trail planner](docs/index.html), `core/routing/router.ts` changed in 217 eligible commits. **154 also changed `tests/routing/router.test.ts`**. Select the 71% row to read the evidence, then inspect the test file or another path from any shared commit.

[![RepoTides showing a year of activity, file hotspots and the evidence for a router test](docs/preview.png)](https://cobalt-otter.github.io/repotides/)

## Try it locally

Use Python 3.10+ and Git 2.36+ on Linux or macOS. The CLI uses the Python standard library and the local Git executable. No GitHub account, server, JavaScript toolchain or Python runtime packages are required.

[Download the standalone CLI](https://github.com/cobalt-otter/repotides/releases/latest/download/repotides.pyz) and run it with Python. The archive includes all report assets. You can also [download the sample HTML](https://github.com/cobalt-otter/repotides/releases/latest/download/repotides-demo.html) and open it offline.

```sh
python3 -I repotides.pyz review /path/to/repository --staged
python3 -I repotides.pyz report /path/to/repository -o history.html
```

### Run from source

```sh
# From this checkout. The demo needs only Python.
python3 -m repotides demo -o sample.html
python3 -m repotides report /path/to/repository -o history.html
python3 -m repotides review /path/to/repository --staged
```

Open the HTML file directly in a modern browser. Everything runs locally, including filters and the evidence viewer. To install the `repotides` command, run `python3 -m pip install .` in a virtual environment or `pipx install .`. The examples below use the installed command. You can substitute `python3 -m repotides` from this checkout.

## Review a change

```sh
# Run at the repository root or pass the root after "review".
repotides review --staged
repotides review --diff 'main...HEAD' --limit 5
repotides review --diff 'HEAD~1..HEAD' --format json -o review.json
repotides review --file src/router.ts --file src/graph.ts --ref main
```

| Input | Paths under review | History used for evidence |
| --- | --- | --- |
| `--staged` | Index vs. HEAD, excluding unstaged and untracked files | HEAD, which must exist |
| `--diff A..B` | Net tree differences between two local commits | A |
| `--diff A...B` | Net changes from the unique merge base to B | The merge base |
| `--file PATH` | Exact repo-relative path, repeatable, no globbing | `--ref` or HEAD |

Use three dots for a branch review to avoid counting its own changes as evidence. Two dots use A even if A already includes B. Both names of a moved path count as reviewed. Paths in the change are never proposed as companions. Use `--file=-odd` for a leading dash. There is no checkout or fetch.

Each suggestion identifies the strongest source path, observed share, ranking score, up to three frequent authors of shared commits, and **all supporting commit IDs**. Terminal output abbreviates IDs to 12 characters. JSON stores full IDs with a deduplicated `evidence` map. `presentAtBaseline: false` marks historical paths absent at the evidence revision. Matching names can still refer to different files over time. Check the actual change before acting.

For automation, `--format json` writes to stdout by default. This example lists paths still present in the baseline and their evidence counts.

```sh
repotides review --diff 'main...HEAD' --format json |
  python3 -c 'import json,sys
for p in json.load(sys.stdin)["suggestions"]:
    if p["presentAtBaseline"]:
        print(repr(p["path"]), p["shared"])'
```

An empty list is a successful result. Missing revisions, ambiguous merge bases, invalid arguments and output conflicts produce nonzero exits. Run `repotides review -h` for the full option list.

## Check pull requests in GitHub Actions

Add this to `.github/workflows/related.yml`. The job summary shows up to five suggested paths, their shared change counts and sample commit IDs. It requires no token input, comments or write permissions.

```yaml
name: Related files
on: pull_request
permissions:
  contents: read
jobs:
  related:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6.1.0
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: cobalt-otter/repotides@v0.1.0
```

The action uses the merge base of the two pull request commits and their local history. You can supply full commit IDs as `base` and `head` on other events. Use a root checkout with Python 3.10+ and Git 2.36+. For reproducible CI, pin the action to the commit of the release you reviewed.

The `count` output is the number shown. The `coverage` output is `complete`, `partial` for a shallow or capped scan, or `skipped` for changes above 200 paths within the diff size limit. Missing commits and ambiguous merge bases fail the step. **Paths and short commit IDs appear in the job summary.** Author names and commit subjects stay out of it.

## Explore the report

```sh
repotides report . --ref main --max-commits 8000 -o history.html
repotides report . --anonymize --format json -o history.json
```

- **Activity** · Band thickness represents file touches or churn per time bucket. Curves interpolate up to 52 buckets. Hover, or focus the chart and use the arrow keys for counts. Click or press Enter to zoom. Date presets end at the newest scanned UTC commit date. Custom ranges include both endpoints.
- **Hotspots** · Open a folder from the legend or Folders list. Sort by commits, churn, recency or name. Press `/` to search the active list. Mini charts show commit counts scaled independently per row. A touch is a path entry in a commit. Churn adds inserted and deleted lines.
- **Also review** · Select a file and open a pairing for the exact evidence. Expand a commit for its full ID and changed paths. Folder filters narrow the chart and list. Pairing crosses directories within the selected dates, so a test elsewhere stays discoverable.
- **People** · Browse authored commits and recent file contributors. Names are grouped literally without email addresses or mailmap resolution. Aliases, shared names and bots affect the totals. Use this to find context. It cannot establish ownership, availability or performance.
- **JSON** · The report command returns schema version 1, coverage metadata, `commits` with per-path `changes`, and a `files` summary. Binary line counts are `null`. Export JSON in the browser saves the complete embedded history, independent of filters, without the derived `files` table.

HTML defaults to `repotides.html`. Use `-o -` for stdout. Existing outputs are protected unless you pass `--force`. Prefer an output directory outside the repository when working with sensitive history.

## How related files are ranked

Count non-merge commits touching the selected file A, candidate B, and both. Write the counts as `a`, `b` and `s`. Ignore a commit entirely for pairing if it has more than `--bulk-limit` path entries (default 40, maximum 100). It still counts in the activity report.

| Quantity | Calculation |
| --- | --- |
| Displayed share / JSON `confidence` | `s / a` |
| Jaccard similarity | `s / (a + b − s)` |
| Ranking score | `Jaccard × s / (s + 2)` |

A file changed everywhere has a larger union. The final factor discounts small samples. If `a = 3`, `b = 3` and `s = 2`, the share is 67% and the score is 0.25. A high percentage may rank below a better-supported pair. This is a historical association, with no calibrated probability or proof of dependency.

The minimum is two shared commits. The HTML inspector offers up to 20 pairs. CLI review supports `--min-shared` and `--limit` (default 10, maximum 50). For multiple source paths, only the strongest pair explains each candidate. Ties prefer more shared commits, then path order.

## Scope, privacy and limits

- **Local data stays in the output.** HTML contains the repository basename, revision, full commit IDs, UTC days, author names, subjects, paths and counts. No file contents, patches or dedicated email fields are exported. Names or subjects can themselves contain private information. `--anonymize` assigns report-local author labels and drops subjects. Paths and IDs still identify work. Review the complete file before sharing.
- **Read-only scan.** Specify a repository root, linked worktree root or bare repo. Git resolves local refs in the source repository. Log, diff, merge-base and path checks use a disposable bare Git directory with the original object store and, for staged reviews, the index. External diffs, text conversion, optional locks, hooks and lazy fetching are disabled. Local diff drivers and working-tree attributes may therefore produce different numbers in other tools. Use trusted repositories and an updated Git. This tool is not a sandbox for malicious object databases.
- **Coverage.** History follows the chosen tip through all parents, omitting merge commits and merge-only resolutions. Shallow boundary commits are omitted to avoid fabricated additions. Incomplete partial clones may fail. Empty repositories produce an empty report. No unstaged file contents or nested submodule histories are analyzed.
- **Paths.** Git detects renames at 50% similarity with a 200-candidate fallback limit. A detected rename counts at the destination with a previous-name link. Histories are never silently combined. Binary entries can participate in pairings. NUL-delimited paths preserve whitespace. Non-UTF-8 bytes use surrogate escapes in JSON, which some consumers reject. Display labels escape control characters. Author names are capped at 256 characters and subjects at 240.
- **Bounds.** The default is the first 5,000 non-merge entries in Git log order, configurable up to 20,000. Scans stop at 100,000 change entries or 32 MiB of log output and keep complete commits only. Check `truncated` and `shallow`. A single oversized import can leave no usable history. Reviews accept at most 200 distinct input paths and 2 MiB of diff names. Extremely long paths over 8 KiB are unsupported. Git's own CPU, memory and object reads depend on the repository.

## Reproduce and contribute

```sh
python3 -m unittest discover -v
python3 -m repotides demo -o docs/index.html --force
uv build
```

The checked-in page works at `/repotides/` or as a local file. The deterministic demo uses 1,344 invented commits and never reads a Git repository. See [CONTRIBUTING.md](CONTRIBUTING.md) for browser tests and wheel checks. [MIT](LICENSE) © 2026 cobalt-otter.

"""File totals and focused, auditable co-change suggestions."""

from collections import Counter, defaultdict

from .history import MAX_PATHS


def file_totals(history):
    files = {}
    for commit in history["commits"]:
        for change in commit["changes"]:
            path = change["path"]
            if path not in files:
                files[path] = dict(
                    path=path,
                    touches=0,
                    added=0,
                    deleted=0,
                    binary=0,
                    authors=set(),
                    last=commit["day"],
                )
            row = files[path]
            row["touches"] += 1
            row["added"] += change["added"] or 0
            row["deleted"] += change["deleted"] or 0
            row["binary"] += int(change["added"] is None)
            row["authors"].add(commit["author"])
            row["last"] = max(row["last"], commit["day"])
    for row in files.values():
        row["authors"] = len(row["authors"])
    return sorted(files.values(), key=lambda f: (-f["touches"], f["path"]))


def review(history, changed, *, limit=10, min_shared=2):
    sources = set(changed)
    if len(sources) > MAX_PATHS:
        raise ValueError(f"review at most {MAX_PATHS} changed paths at once")
    if "" in sources:
        raise ValueError("expected non-empty repo-relative file paths")
    counts = Counter()
    by_source = defaultdict(list)
    for commit in history["commits"]:
        if len(commit["changes"]) > history["bulkLimit"]:
            continue
        paths = {change["path"] for change in commit["changes"]}
        counts.update(paths)
        for source in paths & sources:
            by_source[source].append(commit)

    # Score only pairs involving a selected path, one source at a time.
    # Keep just the strongest explanation for each suggested file.
    best = {}
    for source in sorted(by_source):
        pairs = Counter(
            change["path"]
            for commit in by_source[source]
            for change in commit["changes"]
            if change["path"] not in sources
        )
        for path, shared in pairs.items():
            if shared < min_shared:
                continue
            union = counts[source] + counts[path] - shared
            # Do one division so an algebraic tie reaches the support tie-break.
            score = shared**2 / (union * (shared + 2))
            if path in best and (best[path]["score"], best[path]["shared"]) >= (score, shared):
                continue
            best[path] = dict(
                path=path,
                source=source,
                shared=shared,
                sourceTouches=counts[source],
                candidateTouches=counts[path],
                confidence=shared / counts[source],
                score=score,
            )
    picks = sorted(best.values(), key=lambda p: (-p["score"], -p["shared"], p["path"]))[:limit]
    evidence = {}
    for pick in picks:
        pick["commits"] = []
        for commit in by_source[pick["source"]]:
            if any(c["path"] == pick["path"] for c in commit["changes"]):
                pick["commits"].append(commit["id"])
                evidence[commit["id"]] = {k: commit[k] for k in ("day", "subject", "author")}
        authors = Counter(evidence[oid]["author"] for oid in pick["commits"])
        pick["contributors"] = [
            {"name": name, "commits": count} for name, count in authors.most_common(3)
        ]
    return dict(
        {k: v for k, v in history.items() if k != "commits"},
        scanned=len(history["commits"]),
        changed=sorted(sources),
        suggestions=picks,
        evidence=evidence,
        minShared=min_shared,
    )


def quote(value):
    """Preserve Unicode while making control, bidi and undecodable bytes visible."""
    return "".join(
        ch
        if ch.isprintable()
        else (
            {"\n": r"\n", "\t": r"\t", "\r": r"\r"}.get(ch)
            or ch.encode("unicode_escape").decode("ascii")
        )
        for ch in value.replace("\\", "\\\\")
    ).replace('"', r"\"")


def review_text(report):
    lines = [
        f"RepoTides · {report['scanned']} commits · {report['bulk']} bulk excluded "
        f"· {len(report['changed'])} paths in review"
    ]
    if report["truncated"] or report["shallow"]:
        lines.append("Partial history (shallow clone or scan limit reached).")
    lines.append(
        f"Baseline {report['head'] or 'empty'} · minimum {report['minShared']} shared commits"
    )
    for index, pick in enumerate(report["suggestions"], 1):
        lines.append(f'\n{index}. "{quote(pick["path"])}" with "{quote(pick["source"])}"')
        denominator = pick["sourceTouches"]
        shared = pick["shared"]
        percent = (200 * shared + denominator) // (2 * denominator)
        divisor = (denominator + pick["candidateTouches"] - shared) * (shared + 2)
        millis = (2000 * shared**2 + divisor) // (2 * divisor)
        lines.append(f"   {shared}/{denominator} together ({percent}%) · score {millis / 1000:.3f}")
        if not pick["presentAtBaseline"]:
            lines.append("   historical only · path missing at baseline")
        names = ", ".join(f"{quote(a['name'])} ({a['commits']})" for a in pick["contributors"])
        lines.append(f"   Frequent authors on shared commits · {names}")
        for oid in pick["commits"]:
            item = report["evidence"][oid]
            lines.append(
                f"   {oid[:12]}  {item['day']}  {quote(item['author'])}  {quote(item['subject'])}"
            )
    if not report["suggestions"]:
        lines.append("No other paths met the evidence threshold.")
    return "\n".join(lines) + "\n"

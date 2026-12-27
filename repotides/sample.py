"""A deterministic, fictional year of work on a trail planning app. No Git."""

import hashlib
import random
from datetime import date, timedelta

from . import __version__

PEOPLE = (
    "Mina Chen",
    "Ari Sol",
    "Lina Park",
    "Theo Diaz",
    "Ivy Reed",
    "Noa Mori",
    "Zuri Kay",
    "Alex Finch",
    "Cleo Shah",
    "Sora Bell",
    "Kai Ward",
)
# Primary file, frequent companion, occasional adjacent path and release notes.
WORK = [
    (
        "core/routing/router.ts",
        "tests/routing/router.test.ts",
        "core/routing/cost.ts",
        "Reject steep trail segments|Preserve waypoints on reroute|Prefer shaded routes",
    ),
    (
        "core/routing/router.ts",
        "core/routing/graph.ts",
        "api/routes/plan.ts",
        "Skip closed bridges|Handle disconnected trailheads|Reuse the route graph",
    ),
    (
        "web/map/MapView.tsx",
        "web/map/markers.ts",
        "tests/map/pins.test.ts",
        "Snap pins to trailheads|Restore viewport after search|Group nearby trail markers",
    ),
    (
        "api/routes/plan.ts",
        "tests/api/plan.test.ts",
        "core/routing/router.ts",
        "Validate via points|Report elevation gain|Return alternate trailheads",
    ),
    (
        "core/tiles/cache.ts",
        "tests/tiles/cache.test.ts",
        "worker/prefetch.ts",
        "Expire stale tiles|Deduplicate tile requests|Respect storage budget",
    ),
    (
        "worker/elevation.ts",
        "core/terrain/profile.ts",
        "api/routes/profile.ts",
        "Smooth height samples|Handle gaps in elevation data|Batch terrain reads",
    ),
    (
        "web/search/SearchBox.tsx",
        "web/search/usePlaces.ts",
        "api/routes/search.ts",
        "Rank recent searches|Resolve trail aliases|Cancel stale place lookups",
    ),
    (
        "api/storage/trips.ts",
        "api/db/schema.sql",
        "tests/api/trips.test.ts",
        "Persist draft routes|Migrate archived trips|Index trip timestamps",
    ),
    (
        "web/trips/TripCard.tsx",
        "web/trips/TripList.tsx",
        "web/trips/trips.css",
        "Show trip duration|Improve contrast on saved cards|Add compact trip rows",
    ),
    (
        "docs/offline.md",
        "docs/trails.md",
        "web/help/Offline.tsx",
        "Explain offline packs|Document GPX imports|Clarify offline limits",
    ),
    (
        "worker/queue.ts",
        "tests/worker/retry.test.ts",
        "worker/sync.ts",
        "Back off on slow links|Resume interrupted sync|Retry failed pack jobs",
    ),
    (
        "tests/fixtures/route.json",
        "tests/routing/graph.test.ts",
        "core/routing/graph.ts",
        "Cover a detour loop|Check one-way paths|Add river crossing fixtures",
    ),
    (
        "core/gpx/parse.ts",
        "tests/gpx/parse.test.ts",
        "web/trips/Import.tsx",
        "Preserve waypoint names|Handle missing track times|Report malformed GPX",
    ),
    (
        "docs/guide.md",
        "docs/assets/guide.png",
        "docs/quickstart.md",
        "Refresh the trail guide|Update map examples|Explain trip sharing",
    ),
    (
        "api/auth/session.ts",
        "tests/auth/session.test.ts",
        "web/account/Profile.tsx",
        "Rotate session cookies|Restore session on reload|Handle expired invites",
    ),
    (
        "web/map/LayerMenu.tsx",
        "web/map/layers.ts",
        "web/map/MapView.tsx",
        "Switch terrain overlays|Improve trail legend|Remember layer preferences",
    ),
]


def sample():
    rng = random.Random(7026)
    details = random.Random(813)
    commits = []
    start = date(2026, 1, 1)
    # Vary the dominant feature area and pace over sprints.
    velocity = [
        14,
        19,
        27,
        21,
        16,
        21,
        37,
        42,
        29,
        19,
        13,
        16,
        18,
        24,
        32,
        26,
        22,
        24,
        42,
        48,
        39,
        21,
        15,
        12,
        17,
        26,
        34,
        31,
        22,
        14,
        17,
        25,
        41,
        44,
        35,
        23,
        19,
        21,
        30,
        35,
        26,
        16,
        19,
        22,
        36,
        47,
        39,
        30,
        22,
        14,
        17,
        25,
    ]
    for week, count in enumerate(velocity):
        for i in range(count):
            index = rng.randrange(len(WORK))
            if rng.random() < 0.35:
                index = (week // 3 + rng.randrange(3)) % len(WORK)
            primary, companion, adjacent, verbs = WORK[index]
            who = PEOPLE[(index + rng.choice([0, 0, 0, 1, 2, 4, 6])) % len(PEOPLE)]
            topic = primary.rsplit("/", 1)[0]
            subject = f"{topic.split('/')[-1]}: {rng.choice(verbs.split('|'))}"
            context = details.choice(
                [
                    "",
                    "",
                    "",
                    " on mobile",
                    " in offline mode",
                    " for guest trips",
                    " in saved itineraries",
                    " for shared trips",
                    " on slow connections",
                    " for winter routes",
                    " in the field preview",
                ]
            )
            subject += context
            if details.random() < 0.42:
                subject += f" (#{120 + len(commits)})"
            paths = [primary]
            if rng.random() < 0.69:
                paths.append(companion)
            if (
                primary == "core/routing/router.ts"
                and companion == "core/routing/graph.ts"
                and details.random() < 0.86
            ):
                paths.append("tests/routing/router.test.ts")
            if rng.random() < 0.31:
                paths.append(adjacent)
            if rng.random() < 0.21:
                paths.append(
                    f"{topic}/{rng.choice(['types.ts', 'config.ts', 'index.ts', 'README.md'])}"
                )
            if i == 0 and week in (4, 27, 39):
                subject = "style: apply workspace formatting rules"
                paths = sorted({p for item in WORK for p in item[:3]})
            changes = []
            for path in paths:
                binary = path.endswith(".png")
                added = rng.randrange(1, 12) + int(rng.random() ** 3 * 38)
                change = dict(
                    path=path,
                    added=None if binary else added,
                    deleted=None if binary else rng.randrange(added + 5),
                )
                if week < 16 and path == "worker/queue.ts":
                    change["path"] = "worker/jobs.ts"
                changes.append(change)
            if week == 16 and i == 1:
                subject = "worker: clarify queue module name"
                changes = [
                    dict(path="worker/queue.ts", previous="worker/jobs.ts", added=0, deleted=0)
                ]
            day = start + timedelta(days=min(360, week * 7 + i * 7 // count))
            oid = hashlib.sha256(f"harbor-kit demo {len(commits)}".encode()).hexdigest()[:40]
            commits.append(
                dict(id=oid, day=day.isoformat(), author=who, subject=subject, changes=changes)
            )
    commits.reverse()
    return dict(
        schema=1,
        version=__version__,
        name="harbor-kit",
        ref="main",
        head=commits[0]["id"],
        shallow=False,
        truncated=False,
        anonymized=False,
        synthetic=True,
        maxCommits=5000,
        bulkLimit=40,
        bulk=sum(len(c["changes"]) > 40 for c in commits),
        commits=commits,
    )

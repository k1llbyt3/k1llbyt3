#!/usr/bin/env python3
"""Verify K1LLBYT3 profile files, live-data rendering and animation behaviour."""
from __future__ import annotations

import datetime as dt
import hashlib
import re
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
ERRORS: list[str] = []
README = (ROOT / "README.md").read_text(encoding="utf-8")

REQUIRED = [
    "README.md",
    "SETUP.md",
    "PACKAGE_CONTENTS.md",
    "SHA256SUMS.txt",
    ".gitignore",
    "requirements.txt",
    ".github/workflows/sync-profile.yml",
    "assets/banner.png",
    "assets/banner.gif",
    "assets/intro-typewriter.gif",
    "assets/terminal-note.gif",
    "assets/toolbox-terminal.gif",
    "assets/footer-endcap.gif",
    "profile/contributions.json",
    "profile/contributions.gif",
    "profile/activity-overview.json",
    "profile/activity-overview-animated.gif",
    "profile/github-stats.json",
    "profile/github-stats.gif",
    "profile/achievements.json",
    "profile/repositories.json",
    "scripts/sync_profile.py",
    "scripts/build_profile_animations.py",
]
for relative in REQUIRED:
    if not (ROOT / relative).is_file():
        ERRORS.append(f"Missing required file: {relative}")

for match in re.findall(r'src="((?:assets|profile)/[^"]+)"', README):
    path = ROOT / match.split("?", 1)[0]
    if not path.is_file():
        ERRORS.append(f"README asset does not exist: {match}")

if "profile/activity-overview.png" in README or "profile/activity-overview.gif" in README:
    ERRORS.append("README still references legacy static/old activity overview asset")
if "profile/activity-overview-animated.gif" not in README:
    ERRORS.append("README must reference profile/activity-overview-animated.gif")
if "assets/banner.gif" not in README:
    ERRORS.append("README must reference animated assets/banner.gif")
if "assets/toolbox-terminal.gif" not in README:
    ERRORS.append("README must reference animated assets/toolbox-terminal.gif")

sys.path.insert(0, str(ROOT / "scripts"))
try:
    from build_profile_animations import build_activity_overview, build_contribution_animation, rolling_year
    from sync_profile import AchievementImageParser, achievement_markup, select_featured_repositories

    fixture_repos = [
        {"name": "CodeLens", "full_name": "k1llbyt3/CodeLens", "stars": 50},
        {"name": "citewise", "full_name": "k1llbyt3/citewise", "stars": 0},
        {"name": "trustwrite-ai", "full_name": "k1llbyt3/trustwrite-ai", "fork": True, "stars": 0},
    ]
    selected = select_featured_repositories(fixture_repos, ["citewise", "trustwrite-ai"])
    if [repo["name"] for repo in selected] != ["citewise", "trustwrite-ai"]:
        ERRORS.append("Pinned order or pinned-fork inclusion failed")
    if select_featured_repositories(fixture_repos, []) != []:
        ERRORS.append("Unpinned fallback repositories must not be inserted")

    parser = AchievementImageParser("k1llbyt3")
    parser.feed(
        '<div class="achievement-card">'
        '<a href="/k1llbyt3?achievement=pull-shark&amp;tab=achievements">'
        '<img src="https://github.githubassets.com/assets/pull-shark-default-498c279a747d.png" alt="Achievement: Pull Shark">'
        '<h3 class="f4">Pull Shark</h3>'
        '<span class="achievement-tier-label">x2</span>'
        "</a></div>"
    )
    if "pull-shark" not in parser.badges or parser.badges["pull-shark"]["tier"] != "x2":
        ERRORS.append("Achievement parser did not extract modern achievement-card badge and tier")
    if "tab=achievements" not in achievement_markup([]):
        ERRORS.append("Empty achievements state should link to the public Achievements page")

    with tempfile.TemporaryDirectory() as tmp:
        temporary = Path(tmp)
        activity_file = temporary / "activity.gif"
        build_activity_overview(
            {"data_source": "github_graphql", "counts": {"commits": 208, "issues": 4, "pull_requests": 20, "code_review": 1}},
            activity_file,
        )
        with Image.open(activity_file) as image:
            if image.format != "GIF" or image.n_frames < 72:
                ERRORS.append("Activity overview is not an 80-frame animated GIF")
            image.seek(0)
            first = image.convert("RGB").tobytes()
            image.seek(12)
            later = image.convert("RGB").tobytes()
            if first == later:
                ERRORS.append("Activity GIF frames are identical")

        start, end = rolling_year(dt.date(2026, 12, 14))
        contribution_days = []
        current = start
        idx = 0
        while current <= end:
            c = (idx % 4) + 1 if idx % 3 == 0 else 0
            contribution_days.append({"date": current.isoformat(), "count": c, "level": min(4, c)})
            current += dt.timedelta(days=1)
            idx += 1
        c_file = temporary / "contributions.gif"
        build_contribution_animation({"data_source": "github_graphql", "contributions": contribution_days}, c_file, dt.date(2026, 12, 14))
        with Image.open(c_file) as image:
            if image.format != "GIF" or image.n_frames < 60:
                ERRORS.append("Contribution heatmap animation check failed")

except Exception as error:
    ERRORS.append(f"Dynamic tests failed: {type(error).__name__}: {error}")

manifest = ROOT / "SHA256SUMS.txt"
if manifest.is_file():
    for line_number, line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            ERRORS.append(f"Malformed checksum entry at line {line_number}")
            continue
        expected, relative = match.groups()
        target = ROOT / relative.removeprefix("./")
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            ERRORS.append(f"Checksum mismatch: {relative}")

print(f"Errors: {ERRORS}")
if ERRORS:
    sys.exit(1)
print("All profile checks passed.")

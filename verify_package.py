#!/usr/bin/env python3
"""Verify K1LLBYT3 profile files, live-data rendering and animation behaviour."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
ERRORS: list[str] = []
README = (ROOT / "README.md").read_text(encoding="utf-8")

REQUIRED = [
    "README.md", "SETUP.md", "PACKAGE_CONTENTS.md", "SHA256SUMS.txt",
    ".gitignore", "requirements.txt", ".github/workflows/sync-profile.yml",
    "assets/banner.png", "assets/intro-typewriter.gif", "assets/terminal-note.gif",
    "assets/footer-endcap.gif", "profile/contributions.json", "profile/contributions.gif",
    "profile/activity-overview.json", "profile/activity-overview.gif",
    "profile/achievements.json", "profile/repositories.json",
    "scripts/sync_profile.py", "scripts/build_profile_animations.py",
]
for relative in REQUIRED:
    if not (ROOT / relative).is_file():
        ERRORS.append(f"Missing required file: {relative}")

for match in re.findall(r'src="((?:assets|profile)/[^"]+)"', README):
    path = ROOT / match.split("?", 1)[0]
    if not path.is_file():
        ERRORS.append(f"README asset does not exist: {match}")

if len(re.findall(r"<details\b", README, flags=re.IGNORECASE)) != 1:
    ERRORS.append("README should contain exactly one expandable toolbox")
if "Each repository includes a detailed overview and setup instructions." not in README:
    ERRORS.append("Selected builds introduction is missing the approved wording")
if 'href="#contributions"' not in README:
    ERRORS.append("Contribution image must link back to its README section")
if 'href="#activity-overview"' not in README:
    ERRORS.append("Activity image must link back to its README section")
if "profile/activity-overview.png" in README:
    ERRORS.append("README still references the static activity PNG")

sys.path.insert(0, str(ROOT / "scripts"))
try:
    from build_profile_animations import build_activity_overview, build_contribution_animation, rolling_year
    from sync_profile import AchievementImageParser, achievement_markup, select_featured_repositories, update_asset_versions

    # Exact-order pin selection must retain explicitly pinned forks and never use a fallback.
    fixture_repos = [
        {"name": "top-stars", "full_name": "k1llbyt3/top-stars", "stars": 50},
        {"name": "citewise", "full_name": "k1llbyt3/citewise", "stars": 0},
        {"name": "trustwrite-ai", "full_name": "k1llbyt3/trustwrite-ai", "fork": True, "stars": 0},
    ]
    selected = select_featured_repositories(fixture_repos, ["citewise", "trustwrite-ai"])
    if [repo["name"] for repo in selected] != ["citewise", "trustwrite-ai"]:
        ERRORS.append("Pinned order or pinned-fork inclusion failed")
    if select_featured_repositories(fixture_repos, []) != []:
        ERRORS.append("Unpinned fallback repositories must not be inserted")

    # The scraper accepts GitHub's official paths and lazy-loaded attributes only.
    parser = AchievementImageParser()
    parser.feed(
        '<img data-src="https://github.githubassets.com/images/modules/profile/achievements/pull-shark-default.png" alt="Pull Shark">'
        '<source srcset="https://github.githubassets.com/images/modules/profile/achievements/quickdraw-default.svg 1x">'
        '<img src="https://example.com/images/modules/profile/achievements/fake.png" alt="Fake">'
    )
    if set(parser.badges) != {"pull-shark-default", "quickdraw-default"}:
        ERRORS.append("Achievement parser did not accept official lazy-loaded assets or rejected an external host")
    if "View achievements on GitHub" not in achievement_markup([]):
        ERRORS.append("Empty achievements state should link to the public Achievements page")

    stamped = update_asset_versions(
        '<img src="profile/activity-overview.gif?v=old"><img src="profile/contributions.gif">',
        dt.date(2026, 12, 2),
    )
    if "profile/activity-overview.gif?v=20261202" not in stamped:
        ERRORS.append("Activity GIF cache-busting failed")

    with tempfile.TemporaryDirectory() as tmp:
        temporary = Path(tmp)
        activity_file = temporary / "activity.gif"
        activity_data = {
            "data_source": "github_graphql",
            "counts": {"commits": 208, "issues": 4, "pull_requests": 20, "code_review": 1},
        }
        build_activity_overview(activity_data, activity_file)
        with Image.open(activity_file) as image:
            if image.format != "GIF" or image.n_frames < 48:
                ERRORS.append("Activity overview is not a multi-frame GIF")
            if image.size != (760, 372):
                ERRORS.append("Activity overview dimensions changed unexpectedly")
            image.seek(0)
            first = image.convert("RGB").tobytes()
            image.seek(min(5, image.n_frames - 1))
            middle = image.convert("RGB").tobytes()
            if first == middle:
                ERRORS.append("Activity GIF frames are identical; no visible animation was generated")

        empty_activity = temporary / "empty-activity.gif"
        build_activity_overview({"data_source": None, "counts": {}}, empty_activity)
        with Image.open(empty_activity) as image:
            if image.format != "GIF" or image.n_frames != 1:
                ERRORS.append("Empty activity data must remain a single still frame")

        start, end = rolling_year(dt.date(2026, 12, 2))
        contribution_days = []
        current = start
        index = 0
        while current <= end:
            count = (index % 4) + 1 if index % 3 == 0 else 0
            contribution_days.append({"date": current.isoformat(), "count": count, "level": min(4, count) if count else 0})
            current += dt.timedelta(days=1)
            index += 1
        contribution_file = temporary / "contributions.gif"
        build_contribution_animation(
            {"data_source": "github_graphql", "contributions": contribution_days},
            contribution_file,
            dt.date(2026, 12, 2),
        )
        with Image.open(contribution_file) as image:
            if image.format != "GIF" or image.n_frames < 60:
                ERRORS.append("Contribution heatmap regression: expected the existing animation to remain intact")

    # If live files have already been populated, ensure the selected projects still match the pins.
    repository_file = ROOT / "profile/repositories.json"
    if repository_file.is_file():
        repository_data = json.loads(repository_file.read_text(encoding="utf-8"))
        pins = repository_data.get("pinned_names_detected") or []
        featured = [repo.get("name") for repo in repository_data.get("featured", [])]
        if pins and featured != pins[:6]:
            ERRORS.append("Saved featured repositories do not match the detected pin order")

except Exception as error:  # noqa: BLE001
    ERRORS.append(f"Dynamic tests failed: {type(error).__name__}: {error}")

workflow_file = ROOT / ".github/workflows/sync-profile.yml"
if workflow_file.is_file():
    workflow = workflow_file.read_text(encoding="utf-8")
    for marker in ("workflow_dispatch:", "schedule:", "GITHUB_TOKEN:", "python scripts/sync_profile.py", "contents: write", "git push"):
        if marker not in workflow:
            ERRORS.append(f"Workflow is missing: {marker}")

# SHA256SUMS is refreshed by the repair script and again by the sync job.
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

wavy_divider_count = len(re.findall(r"assets/wave-divider\.png", README))
local_image_count = len(re.findall(r'src="((?:assets|profile)/[^"]+)"', README))
print(f"README local image references: {local_image_count}")
print(f"Wave dividers: {wavy_divider_count}")
print(f"Activity overview: GIF animation tested")
print(f"Achievements: official GitHub image paths tested")
print(f"Errors: {ERRORS}")
if ERRORS:
    sys.exit(1)
print("All profile checks passed.")

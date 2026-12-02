#!/usr/bin/env python3
"""Verify the profile package, artwork outputs and data-driven generators."""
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
errors: list[str] = []
readme = (ROOT / "README.md").read_text(encoding="utf-8")

# Every README-local image must exist.
local_refs = re.findall(r'src="((?:assets|profile)/[^\"]+)"', readme)
for ref in local_refs:
    target = ROOT / ref.split("?", 1)[0]
    if not target.is_file():
        errors.append(f"README image is missing: {ref}")

required = [
    "README.md", "SETUP.md", "PACKAGE_CONTENTS.md", "SHA256SUMS.txt", "requirements.txt",
    ".gitignore", "verify_package.py", ".github/workflows/sync-profile.yml",
    "assets/banner.png", "assets/intro-typewriter.gif", "assets/footer-background.png", "assets/footer-endcap.png",
    "profile/contributions.json", "profile/contributions.gif", "profile/activity-overview.json", "profile/activity-overview.png",
    "profile/repositories.json", "scripts/sync_profile.py", "scripts/build_profile_animations.py",
]
for item in required:
    if not (ROOT / item).is_file():
        errors.append(f"Required file is missing: {item}")
for idx in range(1, 7):
    path = ROOT / f"profile/repositories/repo-{idx:02d}.gif"
    if not path.is_file():
        errors.append(f"Featured repository card is missing: {path.relative_to(ROOT)}")

for forbidden in [
    "arcade", "site", "assets/byte-lock-preview.gif", "assets/dev-quote.gif", "assets/footer-endcap.svg",
    "assets/topographic-detail.svg", "assets/section-rule.svg", "profile/achievements.png", "profile/activity-graph.png",
    "profile/contribution-snake.gif", ".github/workflows/deploy-arcade.yml",
]:
    if (ROOT / forbidden).exists():
        errors.append(f"Removed item is still present: {forbidden}")
if list(ROOT.rglob("*.svg")):
    errors.append("Unexpected SVG remains in the package")

if len(re.findall(r"<details>", readme, flags=re.IGNORECASE)) != 1:
    errors.append("README should contain exactly one dropdown")
if len(re.findall(r"<a href=\"https://github\.com/k1llbyt3/", readme)) != 6:
    errors.append("README should link exactly six featured repository cards")
if "VIEW ALL 15 REPOSITORIES" not in readme:
    errors.append("README is missing the View All repositories link")
if "profile/activity-overview.png" not in readme:
    errors.append("Four-way activity overview is missing")
if "profile/activity-graph.png" in readme or "month by month" in readme.casefold():
    errors.append("Old monthly activity graph remains")
if "recent commit" in readme.casefold() or "BEGIN ACTIVITY" in readme:
    errors.append("Recent commit feed remains")
if "k1llbyt3@dev:~$ cat /dev/notes" not in readme or "k1llbyt3@dev:~$ _" not in readme:
    errors.append("Terminal-style daily note is missing")
if "profile/achievements.png" in readme:
    errors.append("Generated achievement artwork is still referenced")

# The original approved banner must remain byte-for-byte unchanged.
banner_hash = hashlib.sha256((ROOT / "assets/banner.png").read_bytes()).hexdigest()
expected_banner = "c3dfc0cdd73177911847aa6f638e1f37fc38e68fb71acbb3b3fa9986a203ee9a"
if banner_hash != expected_banner:
    errors.append("The approved original banner has changed")

sys.path.insert(0, str(ROOT / "scripts"))
try:
    from build_profile_animations import build_activity_overview, build_contribution_animation, build_repository_cards, rolling_year
    from sync_profile import AchievementImageParser, contribution_window, featured_markup, update_asset_versions

    for day, expected in [
        (dt.date(2026, 12, 2), (dt.date(2025, 12, 2), dt.date(2026, 12, 2))),
        (dt.date(2027, 1, 2), (dt.date(2026, 1, 2), dt.date(2027, 1, 2))),
    ]:
        if contribution_window(day) != expected or rolling_year(day) != expected:
            errors.append(f"Rolling year is wrong for {day}")

    stamped = update_asset_versions(
        '<img src="profile/contributions.gif?v=old"><img src="profile/activity-overview.png">',
        dt.date(2026, 12, 2),
    )
    if 'profile/contributions.gif?v=20261202' not in stamped or 'profile/activity-overview.png?v=20261202' not in stamped:
        errors.append("Daily image cache versioning failed")

    # Only official GitHub achievement image URLs are accepted by the parser.
    parser = AchievementImageParser()
    parser.feed('''<img src="https://github.githubassets.com/images/modules/profile/achievements/pull-shark-default.png" alt="Pull Shark"><img src="https://example.com/fake-badge.png" alt="Fake">''')
    if len(parser.badges) != 1 or "pull-shark-default" not in next(iter(parser.badges)):
        errors.append("Achievement parser did not restrict itself to GitHub's official artwork")

    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        start, end = rolling_year(dt.date(2026, 12, 2))
        fixture_days = []
        cursor = start
        i = 0
        while cursor <= end:
            count = (i % 5) + 1 if i % 4 in (0, 1) else 0
            level = min(4, count) if count else 0
            fixture_days.append({"date": cursor.isoformat(), "count": count, "level": level})
            cursor += dt.timedelta(days=1)
            i += 1
        fixture = {"data_source": "github_graphql", "contributions": fixture_days}
        heatmap = temp / "contributions.gif"
        build_contribution_animation(fixture, heatmap, dt.date(2026, 12, 2))
        with Image.open(heatmap) as im:
            if im.n_frames < 60:
                errors.append("The GitHub-data heatmap did not animate")
            im.seek(30)
            colors = im.convert("RGB").get_flattened_data()
            orange = sum(1 for r, g, b in colors if r > 160 and r > g * 1.30 and r > b * 1.20)
            if orange < 100:
                errors.append("The heatmap does not highlight active days in orange")

        empty_heatmap = temp / "empty.gif"
        build_contribution_animation({"data_source": None, "contributions": []}, empty_heatmap, dt.date(2026, 12, 2))
        with Image.open(empty_heatmap) as im:
            if im.n_frames != 1:
                errors.append("An empty contribution feed must not fabricate animation")

        activity_img = temp / "activity.png"
        build_activity_overview({"data_source": "github_graphql", "counts": {"commits": 93, "issues": 1, "pull_requests": 6, "code_review": 0}}, activity_img)
        with Image.open(activity_img) as im:
            if im.size != (760, 372):
                errors.append("Activity overview chart size is incorrect")

        empty_activity = temp / "empty-activity.png"
        build_activity_overview({"counts": {}}, empty_activity)
        with Image.open(empty_activity) as im:
            if im.size != (760, 372):
                errors.append("Empty activity overview did not render")

        repos = json.loads((ROOT / "profile/repositories.json").read_text(encoding="utf-8")).get("repositories", [])[:6]
        if len(build_repository_cards(repos, temp / "cards")) != 6:
            errors.append("Repository card builder did not create six cards")
        with Image.open(temp / "cards/repo-01.gif") as im:
            if im.format != "GIF" or im.n_frames < 20:
                errors.append("Repository cards are not animated")

    repo_data = json.loads((ROOT / "profile/repositories.json").read_text(encoding="utf-8"))
    if repo_data.get("public_repository_count") != 15 or len(repo_data.get("repositories", [])) != 15:
        errors.append("Starter public repository list is incomplete")
    if "VIEW ALL 15 REPOSITORIES" not in featured_markup(repo_data["repositories"], "20261202"):
        errors.append("View All repositories count generation failed")
except Exception as exc:  # noqa: BLE001
    errors.append(f"Dynamic checks failed: {type(exc).__name__}: {exc}")

workflow = (ROOT / ".github/workflows/sync-profile.yml").read_text(encoding="utf-8")
for marker in ("GITHUB_TOKEN: ${{ github.token }}", "python scripts/sync_profile.py", "contents: write", "git push"):
    if marker not in workflow:
        errors.append(f"Workflow is missing {marker}")

# SHA file must match every listed file.
sha_file = ROOT / "SHA256SUMS.txt"
if sha_file.exists():
    for line_no, line in enumerate(sha_file.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            errors.append(f"Malformed checksum at line {line_no}")
            continue
        expected, rel = match.groups()
        target = ROOT / rel
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            errors.append(f"Checksum mismatch or missing file: {rel}")

print(f"README local images: {len(local_refs)}")
print(f"Featured repository cards: {sum((ROOT / f'profile/repositories/repo-{i:02d}.gif').is_file() for i in range(1, 7))}")
print(f"Expandable sections: {len(re.findall(r'<details>', readme, flags=re.IGNORECASE))}")
print(f"Achievements: official GitHub profile artwork only")
print(f"Activity graph: four-way GitHub contribution overview")
print(f"Errors: {errors}")
if errors:
    sys.exit(1)
print("All profile package checks passed.")

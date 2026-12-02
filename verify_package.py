#!/usr/bin/env python3
"""Verify the GitHub profile package, live-data generators and generated artwork."""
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

local_refs = re.findall(r'src="((?:assets|profile)/[^\"]+)"', readme)
for ref in local_refs:
    target = ROOT / ref.split("?", 1)[0]
    if not target.is_file():
        errors.append(f"README image is missing: {ref}")

required = [
    "README.md", "SETUP.md", "PACKAGE_CONTENTS.md", "SHA256SUMS.txt", "requirements.txt",
    ".gitignore", "verify_package.py", ".github/workflows/sync-profile.yml",
    "assets/banner.png", "assets/intro-typewriter.gif", "assets/terminal-note.gif",
    "assets/footer-endcap.png", "assets/footer-endcap.gif", "assets/wave-divider.png",
    "profile/contributions.json", "profile/contributions.gif",
    "profile/activity-overview.json", "profile/activity-overview.png",
    "profile/repositories.json", "profile/achievements.json", "profile/quote.json",
    "scripts/sync_profile.py", "scripts/build_profile_animations.py",
]
for item in required:
    if not (ROOT / item).is_file():
        errors.append(f"Required file is missing: {item}")

for forbidden in [
    "arcade", "site", "assets/byte-lock-preview.gif", "assets/topographic-detail.svg",
    "assets/section-rule.svg", "profile/achievements.png", "profile/activity-graph.png",
    "profile/contribution-snake.gif", "assets/footer-background.png",
    ".github/workflows/deploy-arcade.yml",
]:
    if (ROOT / forbidden).exists():
        errors.append(f"Removed item is still present: {forbidden}")
if list(ROOT.rglob("*.svg")):
    errors.append("Unexpected SVG remains in the package")

if len(re.findall(r"<details>", readme, flags=re.IGNORECASE)) != 1:
    errors.append("README should contain exactly one expandable toolbox")
if len(re.findall(r"assets/wave-divider\.png", readme)) != 2:
    errors.append("README should use exactly two wavy section dividers")
if "CodeLens" in readme:
    errors.append("README has a hand-picked CodeLens reference instead of dynamic GitHub ordering")
if "VIEW ALL REPOSITORIES" not in readme:
    errors.append("README is missing the View All repositories link")
if "profile/activity-overview.png" not in readme:
    errors.append("Four-way activity overview is missing")
if "profile/activity-graph.png" in readme or "monthly activity" in readme.casefold():
    errors.append("Unrequested monthly activity graph remains")
if "recent commit" in readme.casefold() or "BEGIN ACTIVITY" in readme:
    errors.append("Recent commit feed remains")
if "assets/terminal-note.gif" not in readme or "assets/footer-endcap.gif" not in readme:
    errors.append("Animated terminal or footer is missing from README")
if "Things I keep checking" not in readme:
    errors.append("The original engineering-notes section is missing")
if "sample activity" in readme.casefold() or "awaiting first sync" in readme.casefold():
    errors.append("Debug or sample-data wording remains in the visible README")

banner_hash = hashlib.sha256((ROOT / "assets/banner.png").read_bytes()).hexdigest()
expected_banner = "c3dfc0cdd73177911847aa6f638e1f37fc38e68fb71acbb3b3fa9986a203ee9a"
if banner_hash != expected_banner:
    errors.append("The approved original banner has changed")

sys.path.insert(0, str(ROOT / "scripts"))
try:
    from build_profile_animations import (
        build_activity_overview,
        build_contribution_animation,
        build_footer_animation,
        build_repository_cards,
        build_terminal_animation,
        build_wave_divider,
        rolling_year,
    )
    from sync_profile import (
        AchievementImageParser,
        PinnedRepositoryParser,
        contribution_window,
        featured_markup,
        pinned_repository_names,
        pinned_names_from_graphql,
        select_featured_repositories,
        update_asset_versions,
    )

    for day, expected in [
        (dt.date(2026, 12, 2), (dt.date(2025, 12, 2), dt.date(2026, 12, 2))),
        (dt.date(2027, 1, 2), (dt.date(2026, 1, 2), dt.date(2027, 1, 2))),
    ]:
        if contribution_window(day) != expected or rolling_year(day) != expected:
            errors.append(f"Rolling year is wrong for {day}")

    stamped = update_asset_versions(
        '<img src="profile/contributions.gif?v=old"><img src="assets/terminal-note.gif"><img src="assets/footer-endcap.gif">',
        dt.date(2026, 12, 2),
    )
    for path in ("profile/contributions.gif", "assets/terminal-note.gif", "assets/footer-endcap.gif"):
        if f'{path}?v=20261202' not in stamped:
            errors.append(f"Daily image cache versioning failed for {path}")

    achievement_parser = AchievementImageParser()
    achievement_parser.feed('''
      <img src="https://github.githubassets.com/images/modules/profile/achievements/pull-shark-default.png" alt="Pull Shark">
      <img src="https://example.com/fake-badge.png" alt="Fake">
    ''')
    if len(achievement_parser.badges) != 1 or "pull-shark-default" not in next(iter(achievement_parser.badges)):
        errors.append("Achievement parser accepted non-GitHub artwork or missed GitHub artwork")

    profile_fixture = '''
      <div class="pinned-items">
        <li><div class="pinned-item-list-item-content"><span class="repo"><a href="/k1llbyt3/KindConnect">KindConnect</a></span></div></li>
        <li><div class="pinned-item-list-item-content"><span class="repo"><a href="/k1llbyt3/citewise">citewise</a></span></div></li>
      </div>
      <a href="/k1llbyt3/CodeLens">not pinned</a>
    '''
    if pinned_repository_names("k1llbyt3", profile_fixture) != ["KindConnect", "citewise"]:
        errors.append("Pinned repository order could not be read from the profile page")

    graphql_pins = pinned_names_from_graphql({"data": {"user": {"pinnedItems": {"nodes": [
        {"nameWithOwner": "k1llbyt3/KindConnect"},
        {"nameWithOwner": "k1llbyt3/citewise"},
        {"nameWithOwner": "someoneelse/external"},
    ]}}}}, "k1llbyt3")
    if graphql_pins != ["KindConnect", "citewise"]:
        errors.append("GraphQL pinned repositories were not read in GitHub's exact order")

    repo_fixture = [
        {"name": "MostStars", "full_name": "k1llbyt3/MostStars", "stars": 12, "pushed_at": "2026-01-01"},
        {"name": "KindConnect", "full_name": "k1llbyt3/KindConnect", "stars": 1, "pushed_at": "2026-01-02"},
        {"name": "citewise", "full_name": "k1llbyt3/citewise", "stars": 2, "pushed_at": "2026-01-03"},
        {"name": "Other", "full_name": "k1llbyt3/Other", "stars": 0, "pushed_at": "2026-01-04"},
    ]
    selected = select_featured_repositories(repo_fixture, ["KindConnect", "citewise"])
    if [item["name"] for item in selected[:2]] != ["KindConnect", "citewise"]:
        errors.append("Pinned repositories did not stay ahead of the star ranking")
    if [item["name"] for item in select_featured_repositories(repo_fixture, [])[:2]] != ["MostStars", "citewise"]:
        errors.append("Fallback repository ranking is not by stars")

    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        start, end = rolling_year(dt.date(2026, 12, 2))
        fixture_days = []
        cursor = start
        index = 0
        while cursor <= end:
            count = (index % 5) + 1 if index % 4 in (0, 1) else 0
            fixture_days.append({"date": cursor.isoformat(), "count": count, "level": min(4, count) if count else 0})
            cursor += dt.timedelta(days=1)
            index += 1
        fixture = {"data_source": "github_graphql", "contributions": fixture_days}
        heatmap = temp / "contributions.gif"
        build_contribution_animation(fixture, heatmap, dt.date(2026, 12, 2))
        with Image.open(heatmap) as image:
            if image.n_frames < 60:
                errors.append("The real-data contribution heatmap did not animate")
            image.seek(30)
            colors = image.convert("RGB").get_flattened_data()
            orange = sum(1 for red, green, blue in colors if red > 160 and red > green * 1.30 and red > blue * 1.20)
            if orange < 100:
                errors.append("The heatmap did not turn active contribution days orange")

        empty_heatmap = temp / "empty.gif"
        build_contribution_animation({"data_source": None, "contributions": []}, empty_heatmap, dt.date(2026, 12, 2))
        with Image.open(empty_heatmap) as image:
            if image.n_frames != 1:
                errors.append("An empty contribution feed must not fabricate animation")

        activity_img = temp / "activity.png"
        build_activity_overview({"data_source": "github_graphql", "counts": {"commits": 93, "issues": 1, "pull_requests": 6, "code_review": 0}}, activity_img)
        with Image.open(activity_img) as image:
            if image.size != (760, 372):
                errors.append("Four-way activity overview size is incorrect")

        cards = [
            {"name": f"Build{i}", "description": f"Official description for featured build {i}.", "language": "Python", "stars": i, "forks": 0}
            for i in range(1, 7)
        ]
        if len(build_repository_cards(cards, temp / "cards")) != 6:
            errors.append("Repository-card generator did not create six cards")
        with Image.open(temp / "cards/repo-01.gif") as image:
            if image.format != "GIF" or image.n_frames < 20:
                errors.append("Repository cards are not animated")

        build_terminal_animation("Make the failure reproducible before making the fix clever.", temp / "terminal.gif")
        with Image.open(temp / "terminal.gif") as image:
            if image.format != "GIF" or image.n_frames < 25:
                errors.append("Terminal note is not an animated GIF")

        build_footer_animation(ROOT / "assets/footer-endcap.png", temp / "footer.gif")
        with Image.open(temp / "footer.gif") as image:
            if image.format != "GIF" or image.n_frames < 8:
                errors.append("Footer ember animation did not render")

        build_wave_divider(temp / "wave.png")
        with Image.open(temp / "wave.png") as image:
            if image.size != (1200, 46):
                errors.append("Wavy section divider size is incorrect")

    repo_data = json.loads((ROOT / "profile/repositories.json").read_text(encoding="utf-8"))
    if repo_data.get("repositories") or repo_data.get("featured"):
        errors.append("Starter repository data must be empty rather than invented")
    if "VIEW ALL 15 REPOSITORIES" not in featured_markup(repo_fixture, "20261202", 15):
        errors.append("View All repository link/count generation failed")
    description_fixture = [{"name": "DescriptionCheck", "url": "https://github.com/k1llbyt3/DescriptionCheck", "description": "Official description for featured build 1."}]
    generated_featured = featured_markup(description_fixture, "20261202", 15)
    if "<p>Official description for featured build 1.</p>" not in generated_featured:
        errors.append("Official repository descriptions are not visible at normal README text size")
    if "<sub>Official description" in generated_featured:
        errors.append("Featured repository descriptions are still rendered as tiny captions")
except Exception as exc:  # noqa: BLE001
    errors.append(f"Dynamic checks failed: {type(exc).__name__}: {exc}")

workflow = (ROOT / ".github/workflows/sync-profile.yml").read_text(encoding="utf-8")
for marker in ("workflow_dispatch:", "schedule:", "push:", "GITHUB_TOKEN: ${{ github.token }}", "python scripts/sync_profile.py", "contents: write", "git push"):
    if marker not in workflow:
        errors.append(f"Workflow is missing {marker}")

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
print(f"Animated terminal and footer: checked")
print(f"Wavy dividers: {len(re.findall(r'assets/wave-divider\.png', readme))}")
print(f"Expandable sections: {len(re.findall(r'<details>', readme, flags=re.IGNORECASE))}")
print(f"Starter repo data: empty until GitHub Action fetches official metadata")
print(f"Errors: {errors}")
if errors:
    sys.exit(1)
print("All profile package checks passed.")

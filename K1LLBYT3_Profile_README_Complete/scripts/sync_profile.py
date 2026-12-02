#!/usr/bin/env python3
"""Fetch real public GitHub profile data and rebuild README assets."""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from build_profile_animations import (
    build_activity_overview,
    build_contribution_animation,
    build_repository_cards,
    build_intro_animation,
)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
PROFILE = ROOT / "profile"
GITHUB_API = "https://api.github.com"
USERNAME = os.environ.get("GITHUB_USERNAME") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "k1llbyt3"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def request(url: str, *, method: str = "GET", body: bytes | None = None, github: bool = False) -> bytes:
    headers = {"User-Agent": "k1llbyt3-profile/3.0"}
    if github:
        headers.update({"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    if TOKEN and github:
        headers["Authorization"] = f"Bearer {TOKEN}"
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=35) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub request failed ({exc.code}): {detail[:350]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network request failed: {exc.reason}") from exc


def gh(path: str) -> Any:
    data = request(path if path.startswith("https://") else GITHUB_API + path, github=True)
    return json.loads(data.decode("utf-8"))


def contribution_window(today: dt.date | None = None) -> tuple[dt.date, dt.date]:
    end = today or dt.datetime.now(dt.timezone.utc).date()
    try:
        start = end.replace(year=end.year - 1)
    except ValueError:
        start = end.replace(year=end.year - 1, day=28)
    return start, end


def fetch_github_contributions(username: str, today: dt.date | None = None) -> tuple[dict[str, Any], dict[str, int]]:
    """Fetch the official contribution calendar and four activity categories via GitHub GraphQL."""
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is unavailable; run this through the repository's GitHub Action.")
    start, end = contribution_window(today)
    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          totalCommitContributions
          totalIssueContributions
          totalPullRequestContributions
          totalPullRequestReviewContributions
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    variables = {
        "login": username,
        "from": f"{start.isoformat()}T00:00:00Z",
        "to": f"{end.isoformat()}T23:59:59Z",
    }
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    raw = request("https://api.github.com/graphql", method="POST", body=payload, github=True)
    response = json.loads(raw.decode("utf-8"))
    if response.get("errors"):
        raise RuntimeError("GitHub GraphQL: " + "; ".join(str(e.get("message", "unknown")) for e in response["errors"]))
    user = response.get("data", {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user {username!r} was not returned by GraphQL.")
    collection = user.get("contributionsCollection") or {}
    calendar = collection.get("contributionCalendar") or {}
    days = []
    for week in calendar.get("weeks") or []:
        for day in week.get("contributionDays") or []:
            days.append({
                "date": day.get("date"),
                "count": int(day.get("contributionCount") or 0),
                "level": day.get("contributionLevel") or "NONE",
            })
    contribution_data = {
        "username": username,
        "range_start": start.isoformat(),
        "range_end": end.isoformat(),
        "total_contributions": int(calendar.get("totalContributions") or 0),
        "data_source": "github_graphql",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "contributions": days,
    }
    counts = {
        "commits": int(collection.get("totalCommitContributions") or 0),
        "issues": int(collection.get("totalIssueContributions") or 0),
        "pull_requests": int(collection.get("totalPullRequestContributions") or 0),
        "code_review": int(collection.get("totalPullRequestReviewContributions") or 0),
        "total": int(calendar.get("totalContributions") or 0),
    }
    return contribution_data, counts


def fetch_repositories(username: str) -> list[dict[str, Any]]:
    encoded = urllib.parse.quote(username)
    raw = gh(f"/users/{encoded}/repos?type=owner&sort=updated&per_page=100")
    if not isinstance(raw, list):
        raise RuntimeError("GitHub returned an unexpected repository list.")
    repos = []
    for repo in raw:
        owner = str((repo.get("owner") or {}).get("login") or username)
        if repo.get("private") or repo.get("fork") or repo.get("archived") or owner.casefold() != username.casefold():
            continue
        if str(repo.get("name") or "").casefold() == username.casefold():
            continue
        repos.append({
            "name": str(repo.get("name") or ""),
            "full_name": str(repo.get("full_name") or ""),
            "url": str(repo.get("html_url") or ""),
            "description": str(repo.get("description") or ""),
            "language": repo.get("language"),
            "stars": int(repo.get("stargazers_count") or 0),
            "forks": int(repo.get("forks_count") or 0),
            "pushed_at": repo.get("pushed_at"),
            "updated_at": repo.get("updated_at"),
            "default_branch": repo.get("default_branch"),
            "size_kb": int(repo.get("size") or 0),
        })
    repos.sort(key=lambda item: (int(item.get("stars") or 0), str(item.get("pushed_at") or ""), str(item.get("updated_at") or "")), reverse=True)
    return repos


class AchievementImageParser(HTMLParser):
    """Collect only badge images actually present on the public GitHub profile."""
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.badges: dict[str, dict[str, str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "img":
            return
        values = {key.lower(): value or "" for key, value in attrs}
        src = html.unescape(values.get("src") or values.get("data-src") or "")
        if not src and values.get("srcset"):
            src = html.unescape(values["srcset"].split(",", 1)[0].strip().split(" ", 1)[0])
        match = re.search(r"(?:github\.githubassets\.com|github\.com)/images/modules/profile/achievements/([a-z0-9-]+\.(?:png|svg))", src, re.IGNORECASE)
        if not match:
            return
        filename = match.group(1)
        slug = filename.rsplit(".", 1)[0]
        title = values.get("title") or values.get("alt") or slug.replace("-", " ").title()
        if not src.startswith("https://"):
            src = "https://github.githubassets.com/images/modules/profile/achievements/" + filename
        self.badges[slug] = {"name": title.strip(), "url": src, "slug": slug}


def fetch_actual_achievements(username: str) -> list[dict[str, str]] | None:
    """Scrape official GitHub badge art only when GitHub renders it on the public profile."""
    try:
        page = request(f"https://github.com/{urllib.parse.quote(username)}?tab=achievements")
        page_text = page.decode("utf-8", errors="replace")
        parser = AchievementImageParser()
        parser.feed(page_text)
        # GitHub sometimes places lazily-loaded achievement URLs in page data
        # rather than a conventional img src. Keep the same strict official-host
        # and achievement-path filter when reading those URLs.
        pattern = re.compile(
            r"https://github\.githubassets\.com/images/modules/profile/achievements/([a-z0-9-]+\.(?:png|svg))",
            re.IGNORECASE,
        )
        for filename in pattern.findall(page_text):
            slug = filename.rsplit(".", 1)[0]
            parser.badges.setdefault(slug, {
                "name": slug.replace("-", " ").title(),
                "url": "https://github.githubassets.com/images/modules/profile/achievements/" + filename,
                "slug": slug,
            })
        return sorted(parser.badges.values(), key=lambda badge: badge["name"].casefold())
    except (RuntimeError, OSError, ValueError) as exc:
        print(f"GitHub achievement page could not be read: {exc}", file=sys.stderr)
        return None


def achievement_markup(badges: list[dict[str, str]]) -> str:
    if not badges:
        return ""
    images = [f'<img src="{html.escape(b["url"], quote=True)}" alt="{html.escape(b["name"], quote=True)}" title="{html.escape(b["name"], quote=True)}" width="68" />' for b in badges]
    return '<p align="center">' + " &nbsp; ".join(images) + "</p>"


def featured_markup(repositories: list[dict[str, Any]], date_stamp: str) -> str:
    top = repositories[:6]
    if not top:
        return "<p><sub>No public repositories were returned by GitHub.</sub></p>"
    cards = []
    for index, repo in enumerate(top, start=1):
        url = html.escape(str(repo.get("url") or "https://github.com"), quote=True)
        name = html.escape(str(repo.get("name") or "Repository"), quote=True)
        src = f"profile/repositories/repo-{index:02d}.gif?v={date_stamp}"
        cards.append(f'<a href="{url}"><img src="{src}" alt="{name}" width="100%" /></a>')
    rows = []
    for i in range(0, len(cards), 2):
        right = cards[i + 1] if i + 1 < len(cards) else ""
        rows.append(f"<tr><td width=\"50%\">{cards[i]}</td><td width=\"50%\">{right}</td></tr>")
    count = len(repositories)
    return "<table>\n" + "\n".join(rows) + "\n</table>\n<p align=\"center\"><a href=\"https://github.com/" + html.escape(USERNAME) + "?tab=repositories\"><strong>VIEW ALL " + str(count) + " REPOSITORIES &nbsp;→</strong></a></p>"


def quote_for_day(today: dt.date | None = None) -> str:
    notes = [
        "Make the failure reproducible before making the fix clever.",
        "A useful tool explains what happened, not just what succeeded.",
        "Keep the moving parts proportional to the problem.",
        "If a result cannot be traced, it is not evidence yet.",
        "Measure the slow path. The happy path is usually obvious.",
        "Readable code is a kindness to the next person debugging it.",
    ]
    day = today or dt.datetime.now(dt.timezone.utc).date()
    return notes[day.toordinal() % len(notes)]


def quote_markup(quote: str) -> str:
    return "```console\nk1llbyt3@dev:~$ cat /dev/notes\n" + quote + "\nk1llbyt3@dev:~$ _\n```"


def replace_marker(text: str, marker: str, replacement: str) -> str:
    begin, end = f"<!-- BEGIN {marker} -->", f"<!-- END {marker} -->"
    start = text.find(begin)
    finish = text.find(end, start + len(begin))
    if start < 0 or finish < 0:
        raise RuntimeError(f"README is missing marker {marker}.")
    return text[:start] + begin + "\n" + replacement + "\n" + end + text[finish + len(end):]


def update_asset_versions(text: str, today: dt.date | None = None) -> str:
    stamp = (today or dt.datetime.now(dt.timezone.utc).date()).strftime("%Y%m%d")
    paths = [
        "profile/contributions.gif", "profile/activity-overview.png", "assets/intro-typewriter.gif",
    ] + [f"profile/repositories/repo-{i:02d}.gif" for i in range(1, 7)]
    for path in paths:
        pattern = re.compile(rf'(src="{re.escape(path)})(?:\?v=[^\"]*)?(\")')
        text = pattern.sub(lambda m: f"{m.group(1)}?v={stamp}{m.group(2)}", text)
    return text


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    PROFILE.mkdir(parents=True, exist_ok=True)
    today = dt.datetime.now(dt.timezone.utc).date()
    stamp = today.strftime("%Y%m%d")
    readme = README.read_text(encoding="utf-8")

    # Public repository details are refreshed through GitHub REST.
    repositories = fetch_repositories(USERNAME)
    write_json(PROFILE / "repositories.json", {
        "username": USERNAME,
        "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "public_repository_count": len(repositories),
        "repositories": repositories,
    })
    build_repository_cards(repositories[:6])
    readme = replace_marker(readme, "FEATURED_BUILDS", featured_markup(repositories, stamp))

    # GraphQL returns the actual daily calendar and the four categories in the reference chart.
    try:
        contributions, activity = fetch_github_contributions(USERNAME, today)
        write_json(PROFILE / "contributions.json", contributions)
        write_json(PROFILE / "activity-overview.json", {"data_source": "github_graphql", "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(), "counts": activity})
    except RuntimeError as exc:
        print(f"Contribution data could not be refreshed: {exc}", file=sys.stderr)
        contribution_path = PROFILE / "contributions.json"
        activity_path = PROFILE / "activity-overview.json"
        contributions = json.loads(contribution_path.read_text(encoding="utf-8")) if contribution_path.exists() else {}
        activity = json.loads(activity_path.read_text(encoding="utf-8")) if activity_path.exists() else {}
    build_contribution_animation(contributions, today=today)
    build_activity_overview(activity)

    # GitHub does not publish achievements through its public API. Only include
    # official badge images if they are actually rendered on this public profile.
    badges = fetch_actual_achievements(USERNAME)
    badge_path = PROFILE / "achievements.json"
    if badges is not None:
        write_json(badge_path, {"source": "public_github_profile_html", "badges": badges, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat()})
    elif badge_path.exists():
        badges = (json.loads(badge_path.read_text(encoding="utf-8")) or {}).get("badges", [])
    else:
        badges = []
    readme = replace_marker(readme, "ACHIEVEMENTS", achievement_markup(badges))

    quote = quote_for_day(today)
    write_json(PROFILE / "quote.json", {"date": today.isoformat(), "quote": quote})
    readme = replace_marker(readme, "TERMINAL_NOTE", quote_markup(quote))

    build_intro_animation()
    readme = update_asset_versions(readme, today)
    README.write_text(readme, encoding="utf-8")
    print(f"Refreshed {len(repositories)} public repositories, GitHub contributions, activity overview, earned achievements and terminal note.")


if __name__ == "__main__":
    main()

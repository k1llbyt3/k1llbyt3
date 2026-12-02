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
    build_terminal_animation,
    build_footer_animation,
    build_wave_divider,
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


def pinned_names_from_graphql(response: dict[str, Any], username: str) -> list[str]:
    """Extract up to six owned repositories in the exact order shown on GitHub."""
    if response.get("errors"):
        raise RuntimeError("GitHub pinned repositories: " + "; ".join(str(e.get("message", "unknown")) for e in response["errors"]))
    user = response.get("data", {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user {username!r} was not returned by GraphQL.")
    nodes = ((user.get("pinnedItems") or {}).get("nodes") or [])
    names: list[str] = []
    for node in nodes:
        full_name = str((node or {}).get("nameWithOwner") or "")
        owner, separator, name = full_name.partition("/")
        if separator and owner.casefold() == username.casefold() and name and name.casefold() not in {item.casefold() for item in names}:
            names.append(name)
    return names[:6]


def fetch_pinned_repositories(username: str) -> list[str]:
    """Read the exact pinned-repository order from GitHub's public profile GraphQL field."""
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is unavailable; run this through the repository's GitHub Action.")
    query = """
    query($login: String!) {
      user(login: $login) {
        pinnedItems(first: 6, types: [REPOSITORY]) {
          nodes {
            ... on Repository { nameWithOwner }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    raw = request("https://api.github.com/graphql", method="POST", body=payload, github=True)
    return pinned_names_from_graphql(json.loads(raw.decode("utf-8")), username)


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



class PinnedRepositoryParser(HTMLParser):
    """Read repository order from the pinned-project section of a public profile."""

    def __init__(self, username: str) -> None:
        super().__init__(convert_charrefs=True)
        self.username = username.casefold()
        self.stack: list[tuple[str, bool]] = []
        self.names: list[str] = []

    @property
    def in_pinned_section(self) -> bool:
        return any(flag for _, flag in self.stack)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value or "" for key, value in attrs}
        classes = values.get("class", "").casefold().split()
        is_container = any("pinned-item" in token or token == "pinned-items" for token in classes)
        parent_pinned = self.in_pinned_section
        self.stack.append((tag.lower(), parent_pinned or is_container))
        if tag.lower() != "a" or not self.in_pinned_section:
            return
        href = html.unescape(values.get("href", ""))
        match = re.fullmatch(r"/([^/]+)/([^/?#]+)", href)
        if not match or match.group(1).casefold() != self.username:
            return
        name = urllib.parse.unquote(match.group(2))
        if name.casefold() not in {item.casefold() for item in self.names}:
            self.names.append(name)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break


def fetch_public_profile_html(username: str, achievements: bool = False) -> str | None:
    """Read GitHub's public profile page for pinned projects or earned badges."""
    suffix = "?tab=achievements" if achievements else ""
    try:
        data = request(f"https://github.com/{urllib.parse.quote(username)}{suffix}")
        return data.decode("utf-8", errors="replace")
    except (RuntimeError, OSError, ValueError) as exc:
        print(f"GitHub profile page could not be read: {exc}", file=sys.stderr)
        return None


def pinned_repository_names(username: str, profile_html: str | None) -> list[str]:
    if not profile_html:
        return []
    parser = PinnedRepositoryParser(username)
    parser.feed(profile_html)
    return parser.names[:6]


def select_featured_repositories(repositories: list[dict[str, Any]], pinned_names: list[str]) -> list[dict[str, Any]]:
    """Prefer the owner's pinned order; otherwise use GitHub star/activity ranking."""
    by_name = {str(repo.get("name", "")).casefold(): repo for repo in repositories}
    featured: list[dict[str, Any]] = []
    used: set[str] = set()
    for name in pinned_names:
        repo = by_name.get(name.casefold())
        if repo and repo.get("full_name", "").casefold() not in used:
            featured.append(repo)
            used.add(repo.get("full_name", "").casefold())
    fallback = sorted(
        repositories,
        key=lambda item: (
            int(item.get("stars") or 0),
            str(item.get("pushed_at") or ""),
            str(item.get("updated_at") or ""),
        ),
        reverse=True,
    )
    for repo in fallback:
        key = str(repo.get("full_name") or repo.get("name") or "").casefold()
        if key not in used:
            featured.append(repo)
            used.add(key)
        if len(featured) >= 6:
            break
    return featured[:6]

def fetch_actual_achievements(username: str, profile_html: str | None = None) -> list[dict[str, str]] | None:
    """Scrape official GitHub badge art only when GitHub renders it on this public profile."""
    page_text = profile_html if profile_html is not None else fetch_public_profile_html(username)
    if page_text is None:
        return None
    parser = AchievementImageParser()
    parser.feed(page_text)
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


def achievement_markup(badges: list[dict[str, str]]) -> str:
    if not badges:
        return ""
    images = [f'<img src="{html.escape(b["url"], quote=True)}" alt="{html.escape(b["name"], quote=True)}" title="{html.escape(b["name"], quote=True)}" width="68" />' for b in badges]
    return '<p align="center">' + " &nbsp; ".join(images) + "</p>"


def featured_markup(featured_repositories: list[dict[str, Any]], date_stamp: str, total_count: int) -> str:
    if not featured_repositories:
        cards_markup = '<p align="center"><sub>Featured projects are selected from my public GitHub work.</sub></p>'
    else:
        cells = []
        for index, repo in enumerate(featured_repositories[:6], start=1):
            url = html.escape(str(repo.get("url") or "https://github.com"), quote=True)
            name = html.escape(str(repo.get("name") or "Repository"), quote=True)
            description = html.escape(str(repo.get("description") or "").strip())
            src = f"profile/repositories/repo-{index:02d}.gif?v={date_stamp}"
            image = f'<a href="{url}"><img src="{src}" alt="{name} repository card" width="100%" /></a>'
            desc = f'<p>{description}</p>' if description else ""
            cells.append(f"<td width=\"50%\">{image}{desc}</td>")
        rows = []
        for index in range(0, len(cells), 2):
            right = cells[index + 1] if index + 1 < len(cells) else '<td width="50%"></td>'
            rows.append("<tr>" + cells[index] + right + "</tr>")
        cards_markup = "<table>\n" + "\n".join(rows) + "\n</table>"
    view_all = f'<p align="center"><a href="https://github.com/{html.escape(USERNAME, quote=True)}?tab=repositories"><strong>VIEW ALL {total_count} REPOSITORIES &nbsp;→</strong></a></p>'
    return cards_markup + "\n" + view_all


def quote_for_day(today: dt.date | None = None) -> str:
    """Choose one original terminal note per day from the editable quote bank."""
    quote_file = PROFILE / "quotes.json"
    try:
        payload = json.loads(quote_file.read_text(encoding="utf-8"))
        notes = payload.get("quotes", []) if isinstance(payload, dict) else []
        notes = [str(item).strip() for item in notes if isinstance(item, str) and str(item).strip()]
    except (OSError, json.JSONDecodeError, TypeError):
        notes = []
    if not notes:
        notes = ["Make the failure reproducible before making the fix clever."]
    day = today or dt.datetime.now(dt.timezone.utc).date()
    # Sequential daily rotation guarantees no repeats until the entire bank cycles.
    return notes[day.toordinal() % len(notes)]


def quote_markup(quote: str, date_stamp: str) -> str:
    return f'<p align="center"><img src="assets/terminal-note.gif?v={date_stamp}" alt="Animated terminal note: {html.escape(quote, quote=True)}" width="100%" /></p>'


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
        "assets/terminal-note.gif", "assets/footer-endcap.gif", "assets/wave-divider.png",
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

    # Fetch public repositories and preserve the pinned order from the live profile.
    repositories = fetch_repositories(USERNAME)
    achievement_html = fetch_public_profile_html(USERNAME, achievements=True)
    try:
        pinned_names = fetch_pinned_repositories(USERNAME)
        selection_source = "github_graphql_pinned_order" if pinned_names else "stars_then_recent_activity"
    except RuntimeError as exc:
        print(f"Pinned repositories could not be read through GraphQL; using the public profile page as fallback: {exc}", file=sys.stderr)
        pinned_names = []
        selection_source = "stars_then_recent_activity"
    if not pinned_names:
        profile_html = fetch_public_profile_html(USERNAME)
        html_pins = pinned_repository_names(USERNAME, profile_html)
        if html_pins:
            pinned_names = html_pins
            selection_source = "public_profile_pinned_order"
    featured = select_featured_repositories(repositories, pinned_names)
    write_json(PROFILE / "repositories.json", {
        "username": USERNAME,
        "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "public_repository_count": len(repositories),
        "featured_order_source": selection_source,
        "pinned_names_detected": pinned_names,
        "repositories": repositories,
        "featured": featured,
    })
    build_repository_cards(featured)
    readme = replace_marker(readme, "FEATURED_BUILDS", featured_markup(featured, stamp, len(repositories)))

    # GitHub GraphQL supplies real daily contributions and the four activity categories.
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

    # Only official achievement badges rendered on GitHub's public profile are included.
    badges = fetch_actual_achievements(USERNAME, achievement_html)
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
    build_terminal_animation(quote)
    build_footer_animation()
    build_wave_divider()
    readme = replace_marker(readme, "TERMINAL_NOTE", quote_markup(quote, stamp))
    build_intro_animation()
    readme = update_asset_versions(readme, today)
    README.write_text(readme, encoding="utf-8")
    print(f"Refreshed {len(repositories)} public repositories ({selection_source}), contributions, activity overview, earned achievements and terminal note.")


if __name__ == "__main__":
    main()

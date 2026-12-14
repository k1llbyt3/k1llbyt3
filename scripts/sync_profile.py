#!/usr/bin/env python3
"""Fetch real public GitHub profile data and rebuild README assets."""
from __future__ import annotations

import datetime as dt
import hashlib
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
    build_achievement_cards,
    build_activity_overview,
    build_banner_animation,
    build_contribution_animation,
    build_footer_animation,
    build_github_stats_card,
    build_intro_animation,
    build_repository_cards,
    build_terminal_animation,
    build_toolbox_animation,
    build_wave_divider,
)

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
PROFILE = ROOT / "profile"
GITHUB_API = "https://api.github.com"
USERNAME = os.environ.get("GITHUB_USERNAME") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "k1llbyt3"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

EXPECTED_PINNED_REPOS = [
    "citewise",
    "onehealth",
    "Syntriage",
    "trustwrite-ai",
    "KindConnect",
    "AlgoTix",
]

KNOWN_ACHIEVEMENT_SLUGS = {
    "pull-shark": "Pull Shark",
    "quickdraw": "Quickdraw",
    "yolo": "YOLO",
    "pair-extraordinaire": "Pair Extraordinaire",
    "starstruck": "Starstruck",
    "galaxy-brain": "Galaxy Brain",
    "heart-on-your-sleeve": "Heart on Your Sleeve",
    "open-sourcer": "Open Sourcer",
    "public-sponsor": "Public Sponsor",
    "arctic-code-vault-contributor": "Arctic Code Vault Contributor",
    "mars-2020-contributor": "Mars 2020 Contributor",
}


def request(url: str, *, method: str = "GET", body: bytes | None = None, github: bool = False) -> bytes:
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) k1llbyt3-profile/4.0",
        "Accept-Language": "en-US,en;q=0.9",
    }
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
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is unavailable; run this through the repository's GitHub Action.")
    start, end = contribution_window(today)
    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        followers { totalCount }
        contributionsCollection(from: $from, to: $to) {
          totalCommitContributions
          totalIssueContributions
          totalPullRequestContributions
          totalPullRequestReviewContributions
          restrictedContributionsCount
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
        "followers": int((user.get("followers") or {}).get("totalCount") or 0),
    }
    return contribution_data, counts


def pinned_names_from_graphql(response: dict[str, Any], username: str) -> list[str]:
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
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is unavailable; run this through the repository's GitHub Action.")
    query = """
    query($login: String!) {
      user(login: $login) {
        pinnedItems(first: 6, types: [REPOSITORY]) {
          nodes {
            ... on Repository { nameWithOwner isFork }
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
        if repo.get("private") or owner.casefold() != username.casefold():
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
            "fork": bool(repo.get("fork")),
            "archived": bool(repo.get("archived")),
            "pushed_at": repo.get("pushed_at"),
            "updated_at": repo.get("updated_at"),
            "default_branch": repo.get("default_branch"),
            "size_kb": int(repo.get("size") or 0),
        })
    return repos


class AchievementImageParser(HTMLParser):
    """Parse modern GitHub achievement links, achievement-card elements, alt attributes, and legacy URLs."""

    def __init__(self, username: str = USERNAME) -> None:
        super().__init__(convert_charrefs=True)
        self.username = username
        self.badges: dict[str, dict[str, str]] = {}
        self._in_card = False
        self._card_depth = 0
        self._card_slug = ""
        self._card_url = ""
        self._card_img = ""
        self._card_alt = ""
        self._in_tier = False
        self._in_title = False
        self._title_buf: list[str] = []
        self._tier_buf: list[str] = []

    @staticmethod
    def _clean_url(raw: str) -> str:
        value = html.unescape(raw.strip().strip('"').strip("'"))
        value = value.replace("\\/", "/").replace("\\u0026", "&")
        if value.startswith("//"):
            return "https:" + value
        if value.startswith("/"):
            return "https://github.com" + value
        return value

    def _is_official_asset(self, url: str) -> bool:
        parsed = urllib.parse.urlsplit(url)
        host = (parsed.hostname or "").casefold()
        if host and host not in {"github.githubassets.com", "github.com", "assets.githubassets.com"}:
            return False
        path = parsed.path
        return bool(
            re.search(r"/images/modules/profile/achievements/[a-z0-9-]+\.(?:png|svg)$", path, re.I)
            or re.search(r"/assets/[a-z0-9._-]+-(?:default|bronze|silver|gold|x\d+|[0-9a-f]{8,})\.(?:png|svg|webp)$", path, re.I)
            or ("achievement" in path.casefold() and re.search(r"\.(?:png|svg|webp)$", path, re.I))
        )

    def _register_direct_img(self, src: str, attrs: dict[str, str]) -> None:
        url = self._clean_url(src)
        if not url or not self._is_official_asset(url):
            return
        alt = (attrs.get("alt") or attrs.get("title") or "").strip()
        parsed = urllib.parse.urlsplit(url)
        path = parsed.path

        # Legacy path /images/modules/profile/achievements/<slug>.png
        m_leg = re.search(r"(?:^|/)images/modules/profile/achievements/([a-z0-9-]+)\.(?:png|svg)$", path, re.I)
        if m_leg:
            slug = m_leg.group(1)
            title = re.sub(r"^Achievement:\s*", "", alt, flags=re.I).strip() or slug.replace("-", " ").title()
            self.badges.setdefault(slug, {
                "name": title,
                "tier": "",
                "url": "https://github.githubassets.com/images/modules/profile/achievements/" + Path(path).name,
                "detail_url": f"https://github.com/{urllib.parse.quote(self.username)}?achievement={urllib.parse.quote(slug)}&tab=achievements",
                "slug": slug,
            })
            return

        # Modern /assets/<slug>-default-<hash>.png or alt="Achievement: <Name>"
        if alt.lower().startswith("achievement:"):
            title = re.sub(r"^Achievement:\s*", "", alt, flags=re.I).strip()
            slug = re.sub(r"[^a-z0-9-]+", "-", title.casefold()).strip("-")
            if slug:
                self.badges.setdefault(slug, {
                    "name": title,
                    "tier": "",
                    "url": url,
                    "detail_url": f"https://github.com/{urllib.parse.quote(self.username)}?achievement={urllib.parse.quote(slug)}&tab=achievements",
                    "slug": slug,
                })
                return

        for known_slug, known_title in KNOWN_ACHIEVEMENT_SLUGS.items():
            if f"/{known_slug}-" in path.lower():
                self.badges.setdefault(known_slug, {
                    "name": known_title,
                    "tier": "",
                    "url": url,
                    "detail_url": f"https://github.com/{urllib.parse.quote(self.username)}?achievement={urllib.parse.quote(known_slug)}&tab=achievements",
                    "slug": known_slug,
                })

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        values = {key.lower(): html.unescape(value or "") for key, value in attrs}
        classes = values.get("class", "")
        href = values.get("href", "")
        void_tags = {"img", "source", "br", "hr", "meta", "link", "input"}

        is_ach_link = t == "a" and bool(re.search(r"[?&]achievement=([^&#]+)", href))
        is_ach_card = "achievement-card" in classes.split() or "achievement-card" in classes

        if not self._in_card and (is_ach_card or is_ach_link):
            self._in_card = True
            self._card_depth = 1
            self._card_slug = ""
            self._card_url = ""
            self._card_img = ""
            self._card_alt = ""
            self._title_buf = []
            self._tier_buf = []
        elif self._in_card and t not in void_tags:
            self._card_depth += 1

        if self._in_card:
            if t == "a":
                m = re.search(r"[?&]achievement=([^&#]+)", href)
                if m:
                    self._card_slug = urllib.parse.unquote(m.group(1))
                    self._card_url = self._clean_url(href)
            elif t == "img":
                src = values.get("src") or values.get("data-src") or ""
                cleaned = self._clean_url(src)
                if cleaned and self._is_official_asset(cleaned):
                    self._card_img = cleaned
                    self._card_alt = values.get("alt") or values.get("title") or ""
            elif "achievement-tier-label" in classes:
                self._in_tier = True
            elif t in {"h3", "h4", "span", "div"} and (
                "f4" in classes.split() or "ws-normal" in classes.split() or "achievement-title" in classes
            ):
                self._in_title = True

        if t in {"img", "source"}:
            for key in ("src", "data-src", "data-lazy-src", "data-original", "srcset", "data-srcset", "data-lazy-srcset"):
                raw = values.get(key, "")
                if not raw:
                    continue
                candidates = raw.split(",") if "srcset" in key else [raw]
                for candidate in candidates:
                    self._register_direct_img(candidate.strip().split(" ", 1)[0], values)

    def handle_data(self, data: str) -> None:
        if not self._in_card:
            return
        text = data.strip()
        if not text:
            return
        if self._in_tier:
            self._tier_buf.append(text)
        elif self._in_title:
            self._title_buf.append(text)
        elif re.fullmatch(r"x\d+|bronze|silver|gold", text, re.I):
            self._tier_buf.append(text)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in {"img", "source", "br", "hr", "meta", "link", "input"}:
            return
        if self._in_tier and t in {"span", "div"}:
            self._in_tier = False
        if self._in_title and t in {"h3", "h4", "span", "div"}:
            self._in_title = False
        if self._in_card:
            self._card_depth -= 1
            if self._card_depth <= 0:
                self._in_card = False
                if self._card_img:
                    alt_clean = re.sub(r"^Achievement:\s*", "", self._card_alt, flags=re.IGNORECASE).strip()
                    slug_title = KNOWN_ACHIEVEMENT_SLUGS.get(self._card_slug.lower()) or self._card_slug.replace("-", " ").title()
                    name = (" ".join(self._title_buf).strip() or alt_clean or slug_title).strip()
                    tier = " ".join(self._tier_buf).strip()
                    slug = self._card_slug or re.sub(r"[^a-z0-9-]+", "-", name.casefold()).strip("-")
                    if slug:
                        self.badges[slug] = {
                            "name": name,
                            "tier": tier,
                            "url": self._card_img,
                            "detail_url": self._card_url or f"https://github.com/{urllib.parse.quote(self.username)}?achievement={urllib.parse.quote(slug)}&tab=achievements",
                            "slug": slug,
                        }


class PinnedRepositoryParser(HTMLParser):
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


def select_featured_repositories(
    repositories: list[dict[str, Any]],
    pinned_names: list[str],
    *,
    strict: bool = False,
) -> list[dict[str, Any]]:
    by_name = {str(repo.get("name", "")).casefold(): repo for repo in repositories}
    featured: list[dict[str, Any]] = []
    missing: list[str] = []
    seen: set[str] = set()
    for name in pinned_names[:6]:
        repo = by_name.get(str(name).casefold())
        if repo is None:
            missing.append(name)
            continue
        key = str(repo.get("full_name") or repo.get("name") or "").casefold()
        if key and key not in seen:
            featured.append(repo)
            seen.add(key)
    if missing and strict:
        raise RuntimeError(f"Pinned repositories missing from fetched owner repositories: {', '.join(missing)}")
    return featured


def fetch_actual_achievements(username: str, profile_html: str | list[str | None] | None = None) -> list[dict[str, str]] | None:
    if profile_html is None:
        pages: list[str | None] = [
            fetch_public_profile_html(username, achievements=True),
            fetch_public_profile_html(username, achievements=False),
        ]
    elif isinstance(profile_html, str):
        pages = [profile_html]
    else:
        pages = list(profile_html)

    pages = [page for page in pages if page is not None]
    if not pages:
        return None

    parser = AchievementImageParser(username)
    embedded_pattern = re.compile(
        r"(?:https?://(?:github\.githubassets\.com|github\.com))?/images/modules/profile/achievements/([a-z0-9-]+\.(?:png|svg))",
        re.IGNORECASE,
    )
    modern_asset_pattern = re.compile(
        r"https://github\.githubassets\.com/assets/([a-z0-9-]+)-(?:default|bronze|silver|gold)-[0-9a-f]+\.(?:png|svg|webp)",
        re.IGNORECASE,
    )
    for page in pages:
        normalized = html.unescape(page).replace("\\/", "/").replace("\\u0026", "&")
        parser.feed(normalized)
        for filename in embedded_pattern.findall(normalized):
            slug = filename.rsplit(".", 1)[0]
            parser.badges.setdefault(slug, {
                "name": slug.replace("-", " ").title(),
                "tier": "",
                "url": "https://github.githubassets.com/images/modules/profile/achievements/" + filename,
                "detail_url": f"https://github.com/{urllib.parse.quote(username)}?achievement={urllib.parse.quote(slug)}&tab=achievements",
                "slug": slug,
            })
        for match in modern_asset_pattern.finditer(normalized):
            slug = match.group(1).lower()
            if slug in KNOWN_ACHIEVEMENT_SLUGS:
                parser.badges.setdefault(slug, {
                    "name": KNOWN_ACHIEVEMENT_SLUGS[slug],
                    "tier": "",
                    "url": match.group(0),
                    "detail_url": f"https://github.com/{urllib.parse.quote(username)}?achievement={urllib.parse.quote(slug)}&tab=achievements",
                    "slug": slug,
                })
    return sorted(parser.badges.values(), key=lambda badge: badge["name"].casefold())


def achievement_markup(badges: list[dict[str, str]], version_stamp: str = "20261214r2") -> str:
    if not badges:
        profile_url = "https://github.com/" + urllib.parse.quote(USERNAME) + "?tab=achievements"
        return (
            '<table align="center">\n<tr><td align="center">'
            f'<a href="{html.escape(profile_url, quote=True)}">'
            "<strong>VIEW ACHIEVEMENTS ON GITHUB &nbsp;→</strong></a>"
            "</td></tr>\n</table>"
        )
    cells = []
    for index, badge in enumerate(badges, start=1):
        name = html.escape(badge.get("name") or badge.get("slug") or "Achievement", quote=True)
        detail_url = html.escape(
            badge.get("detail_url") or f"https://github.com/{urllib.parse.quote(USERNAME)}?tab=achievements",
            quote=True,
        )
        local_card = f"profile/achievements/badge-{index:02d}.png?v={version_stamp}"
        cells.append(
            f'<td align="center" valign="top" width="224">'
            f'<a href="{detail_url}"><img src="{local_card}" alt="{name}" title="{name}" width="212" /></a>'
            f"</td>"
        )
    rows = []
    for idx in range(0, len(cells), 3):
        rows.append("<tr>" + "".join(cells[idx:idx + 3]) + "</tr>")
    return '<table align="center">\n' + "\n".join(rows) + "\n</table>"


def featured_markup(featured_repositories: list[dict[str, Any]], version_stamp: str, total_count: int) -> str:
    if not featured_repositories:
        cards_markup = '<p align="center"><sub>Pin public repositories on GitHub to feature them here.</sub></p>'
    else:
        cells = []
        for index, repo in enumerate(featured_repositories[:6], start=1):
            url = html.escape(str(repo.get("url") or "https://github.com"), quote=True)
            name = html.escape(str(repo.get("name") or "Repository"), quote=True)
            description = html.escape(str(repo.get("description") or "").strip())
            src = f"profile/repositories/repo-{index:02d}.gif?v={version_stamp}"
            image = f'<a href="{url}"><img src="{src}" alt="{name} repository card" width="100%" /></a>'
            desc = f"<p>{description}</p>" if description else ""
            cells.append(f'<td width="50%" valign="top">{image}{desc}</td>')
        rows = []
        for index in range(0, len(cells), 2):
            right = cells[index + 1] if index + 1 < len(cells) else '<td width="50%"></td>'
            rows.append("<tr>" + cells[index] + right + "</tr>")
        cards_markup = "<table>\n" + "\n".join(rows) + "\n</table>"
    view_all = (
        f'<p align="center"><a href="https://github.com/{html.escape(USERNAME, quote=True)}?tab=repositories">'
        f"<strong>VIEW ALL {total_count} REPOSITORIES &nbsp;→</strong></a></p>"
    )
    return cards_markup + "\n" + view_all


def compute_github_stats(
    repositories: list[dict[str, Any]],
    contributions: dict[str, Any],
    activity: dict[str, Any],
) -> dict[str, Any]:
    total_stars = sum(int(r.get("stars") or 0) for r in repositories)
    total_forks = sum(int(r.get("forks") or 0) for r in repositories)
    days = contributions.get("contributions") or []
    active_days = sum(1 for d in days if int(d.get("count") or 0) > 0)
    lang_counts: dict[str, int] = {}
    for repo in repositories:
        lang = str(repo.get("language") or "").strip()
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
    top_languages = [name for name, _ in sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:4]]
    return {
        "username": USERNAME,
        "public_repos": len(repositories),
        "total_stars": total_stars,
        "total_forks": total_forks,
        "rolling_contributions": int(contributions.get("total_contributions") or activity.get("total") or 0),
        "active_days": active_days,
        "commits": int(activity.get("commits") or 0),
        "pull_requests": int(activity.get("pull_requests") or 0),
        "issues": int(activity.get("issues") or 0),
        "code_reviews": int(activity.get("code_review") or 0),
        "top_languages": top_languages,
    }


def quote_for_day(today: dt.date | None = None) -> str:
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
    return notes[day.toordinal() % len(notes)]


def quote_markup(quote: str, version_stamp: str) -> str:
    return (
        f'<p align="center"><img src="assets/terminal-note.gif?v={version_stamp}" '
        f'alt="Animated terminal note: {html.escape(quote, quote=True)}" width="100%" /></p>'
    )


def replace_marker(text: str, marker: str, replacement: str) -> str:
    begin, end = f"<!-- BEGIN {marker} -->", f"<!-- END {marker} -->"
    start = text.find(begin)
    finish = text.find(end, start + len(begin))
    if start < 0 or finish < 0:
        raise RuntimeError(f"README is missing marker {marker}.")
    return text[:start] + begin + "\n" + replacement + "\n" + end + text[finish + len(end):]


def update_asset_versions(text: str, version_stamp: str) -> str:
    paths = [
        "assets/banner.gif",
        "assets/banner.png",
        "profile/contributions.gif",
        "profile/activity-overview-animated.gif",
        "profile/github-stats.gif",
        "assets/intro-typewriter.gif",
        "assets/terminal-note.gif",
        "assets/toolbox-terminal.gif",
        "assets/footer-endcap.gif",
        "assets/wave-divider.png",
    ] + [f"profile/repositories/repo-{i:02d}.gif" for i in range(1, 7)]
    for path in paths:
        pattern = re.compile(rf'(src="{re.escape(path)})(?:\?v=[^\"]*)?(\")')
        text = pattern.sub(lambda m: f"{m.group(1)}?v={version_stamp}{m.group(2)}", text)
    return text


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def refresh_checksums() -> None:
    manifest = ROOT / "SHA256SUMS.txt"
    entries: list[str] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path == manifest:
            continue
        relative = path.relative_to(ROOT)
        if ".git" in relative.parts or "__pycache__" in relative.parts or path.suffix == ".pyc":
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        entries.append(f"{digest}  ./{relative.as_posix()}")
    manifest.write_text("\n".join(entries) + "\n", encoding="utf-8")


def main() -> None:
    PROFILE.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)
    today = now.date()
    version_stamp = now.strftime("%Y%m%d%H%M%S")
    readme = README.read_text(encoding="utf-8")

    repositories = fetch_repositories(USERNAME)
    profile_html = fetch_public_profile_html(USERNAME, achievements=False)
    achievement_html = fetch_public_profile_html(USERNAME, achievements=True)
    try:
        pinned_names = fetch_pinned_repositories(USERNAME)
        selection_source = "github_graphql_pinned_order" if pinned_names else "no_pins_detected"
    except RuntimeError as exc:
        print(f"Pinned repositories GraphQL unavailable; reading profile HTML: {exc}", file=sys.stderr)
        pinned_names = []
        selection_source = "no_pins_detected"
    if not pinned_names:
        html_pins = pinned_repository_names(USERNAME, profile_html)
        if html_pins:
            pinned_names = html_pins
            selection_source = "public_profile_pinned_order"
    if not pinned_names:
        pinned_names = list(EXPECTED_PINNED_REPOS)
        selection_source = "configured_pinned_order"

    featured = select_featured_repositories(repositories, pinned_names, strict=True)
    write_json(PROFILE / "repositories.json", {
        "username": USERNAME,
        "updated_at": now.isoformat(),
        "public_repository_count": len(repositories),
        "featured_order_source": selection_source,
        "pinned_names_detected": pinned_names,
        "repositories": repositories,
        "featured": featured,
    })
    build_repository_cards(featured)
    readme = replace_marker(readme, "FEATURED_BUILDS", featured_markup(featured, version_stamp, len(repositories)))

    try:
        contributions, activity = fetch_github_contributions(USERNAME, today)
        write_json(PROFILE / "contributions.json", contributions)
        write_json(
            PROFILE / "activity-overview.json",
            {"data_source": "github_graphql", "updated_at": now.isoformat(), "counts": activity},
        )
    except RuntimeError as exc:
        print(f"Contribution data could not be refreshed: {exc}", file=sys.stderr)
        contribution_path = PROFILE / "contributions.json"
        activity_path = PROFILE / "activity-overview.json"
        contributions = json.loads(contribution_path.read_text(encoding="utf-8")) if contribution_path.exists() else {}
        activity_payload = json.loads(activity_path.read_text(encoding="utf-8")) if activity_path.exists() else {}
        activity = activity_payload.get("counts") or activity_payload

    build_contribution_animation(contributions, today=today)
    build_activity_overview({"data_source": "github_graphql", "counts": activity})
    for legacy in (PROFILE / "activity-overview.png", PROFILE / "activity-overview.gif"):
        if legacy.exists():
            legacy.unlink()

    stats = compute_github_stats(repositories, contributions, activity)
    write_json(PROFILE / "github-stats.json", stats)
    build_github_stats_card(stats)

    badges = fetch_actual_achievements(USERNAME, [achievement_html, profile_html])
    badge_path = PROFILE / "achievements.json"
    existing_badges: list[dict[str, str]] = []
    if badge_path.exists():
        try:
            existing_badges = (json.loads(badge_path.read_text(encoding="utf-8")) or {}).get("badges") or []
        except (OSError, json.JSONDecodeError):
            existing_badges = []
    if badges:
        write_json(badge_path, {"source": "public_github_profile_html", "badges": badges, "checked_at": now.isoformat()})
    elif existing_badges:
        badges = existing_badges
    elif badges is not None:
        write_json(badge_path, {"source": "public_github_profile_html", "badges": [], "checked_at": now.isoformat()})
    build_achievement_cards(badges)
    readme = replace_marker(readme, "ACHIEVEMENTS", achievement_markup(badges, version_stamp))

    quote = quote_for_day(today)
    write_json(PROFILE / "quote.json", {"date": today.isoformat(), "quote": quote})
    build_banner_animation()
    build_intro_animation()
    build_terminal_animation(quote)
    build_toolbox_animation()
    build_footer_animation()
    build_wave_divider()
    readme = replace_marker(readme, "TERMINAL_NOTE", quote_markup(quote, version_stamp))
    readme = update_asset_versions(readme, version_stamp)
    README.write_text(readme, encoding="utf-8")
    refresh_checksums()
    print(f"Refreshed {len(repositories)} repositories ({selection_source}), contributions, activity overview, stats, achievements, banner, and terminal note.")


if __name__ == "__main__":
    main()

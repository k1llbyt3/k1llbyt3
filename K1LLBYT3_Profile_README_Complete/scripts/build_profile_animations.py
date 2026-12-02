#!/usr/bin/env python3
"""Build the profile's GitHub-data-driven visual assets."""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
PROFILE = ROOT / "profile"
INTRO_OUT = ASSETS / "intro-typewriter.gif"
CONTRIBUTIONS_OUT = PROFILE / "contributions.gif"
ACTIVITY_OUT = PROFILE / "activity-overview.png"
BG = (10, 11, 13)
PANEL = (16, 17, 19)
CREAM = (242, 221, 194)
PALE = (169, 155, 139)
ORANGE = (235, 91, 31)
RUST = (143, 58, 31)
GRID = (66, 47, 36)
MUTED = (85, 77, 69)
ORANGE_LEVELS = [(29, 24, 20), (91, 43, 24), (153, 61, 25), (211, 83, 27), (255, 126, 55)]


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationMono-Regular.ttf",
        "C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf",
        "/System/Library/Fonts/Menlo.ttc",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _normalise_days(payload: dict[str, Any]) -> list[tuple[dt.date, int, int]]:
    result: list[tuple[dt.date, int, int]] = []
    for item in payload.get("contributions") or []:
        try:
            day = dt.date.fromisoformat(str(item.get("date")))
            count = max(0, int(item.get("count") or 0))
            raw_level = item.get("level", 0)
            if isinstance(raw_level, str):
                raw_level = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}.get(raw_level.upper(), 0)
            level = max(0, min(4, int(raw_level or 0)))
            if count > 0:
                level = max(1, level)
            result.append((day, count, level))
        except (TypeError, ValueError):
            continue
    return sorted(result, key=lambda item: item[0])


def rolling_year(today: dt.date | None = None) -> tuple[dt.date, dt.date]:
    end = today or dt.datetime.now(dt.timezone.utc).date()
    try:
        start = end.replace(year=end.year - 1)
    except ValueError:
        start = end.replace(year=end.year - 1, day=28)
    return start, end


def build_intro_animation() -> None:
    width, height = 1120, 74
    phrase = "Build systems. Understand behaviour. Make it useful."
    typeface = font(26, True)
    frames: list[Image.Image] = []
    reveal = list(range(0, len(phrase) + 1, 2))
    if reveal[-1] != len(phrase):
        reveal.append(len(phrase))
    for visible in reveal:
        frame = Image.new("RGB", (width, height), BG)
        draw = ImageDraw.Draw(frame)
        draw.text((30, 17), phrase[:visible], font=typeface, fill=CREAM)
        draw.line((30, 60, width - 30, 60), fill=GRID, width=1)
        progress = int((width - 60) * visible / len(phrase))
        draw.line((30, 60, 30 + progress, 60), fill=ORANGE, width=2)
        if visible < len(phrase):
            cursor_x = 33 + int(draw.textlength(phrase[:visible], font=typeface))
            draw.rectangle((cursor_x, 20, cursor_x + 3, 47), fill=ORANGE)
        frames.append(frame)
    for blink in range(4):
        frame = Image.new("RGB", (width, height), BG)
        draw = ImageDraw.Draw(frame)
        draw.text((30, 17), phrase, font=typeface, fill=CREAM)
        draw.line((30, 60, width - 30, 60), fill=ORANGE, width=2)
        if blink % 2 == 0:
            cursor_x = 33 + int(draw.textlength(phrase, font=typeface))
            draw.rectangle((cursor_x, 20, cursor_x + 3, 47), fill=ORANGE)
        frames.append(frame)
    INTRO_OUT.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(INTRO_OUT, save_all=True, append_images=frames[1:], duration=[55] * (len(frames) - 4) + [500, 500, 500, 900], loop=0, optimize=True, disposal=2)


def build_contribution_animation(payload: dict[str, Any], output_path: Path | None = None, today: dt.date | None = None) -> None:
    """Render a rolling-year heatmap; animate only real supplied contribution days."""
    destination = output_path or CONTRIBUTIONS_OUT
    width, height = 1120, 302
    start_date, end_date = rolling_year(today)
    source = {day: (count, level) for day, count, level in _normalise_days(payload) if start_date <= day <= end_date}
    has_source = bool(payload.get("data_source") == "github_graphql" and source)
    has_activity = has_source and any(count > 0 for count, _ in source.values())
    cursor = start_date
    values: dict[dt.date, tuple[int, int]] = {}
    while cursor <= end_date:
        values[cursor] = source.get(cursor, (0, 0))
        cursor += dt.timedelta(days=1)
    total = sum(count for count, _ in values.values()) if has_source else 0
    active_days = sum(count > 0 for count, _ in values.values()) if has_source else 0
    best_date = max(values, key=lambda day: values[day][0]) if has_source else end_date
    best_count = values.get(best_date, (0, 0))[0] if has_source else 0
    grid_start = start_date - dt.timedelta(days=(start_date.weekday() + 1) % 7)
    grid_end = end_date + dt.timedelta(days=(6 - ((end_date.weekday() + 1) % 7)))
    weeks = ((grid_end - grid_start).days // 7) + 1
    x0, y0, step, cell = 145, 139, 17, 13
    cells: list[tuple[int, int, int, tuple[int, int, int], bool]] = []
    cursor = grid_start
    while cursor <= grid_end:
        week = (cursor - grid_start).days // 7
        row = (cursor.weekday() + 1) % 7
        count, level = values.get(cursor, (0, 0)) if start_date <= cursor <= end_date else (0, 0)
        x, y = x0 + week * step, y0 + row * step
        cells.append((week, x, y, ORANGE_LEVELS[level if count else 0], count > 0))
        cursor += dt.timedelta(days=1)

    frame_count = 84 if has_activity else 1
    frames: list[Image.Image] = []
    f8, f9, f10, f12, f22 = font(8), font(9), font(10), font(12, True), font(22, True)
    for frame_index in range(frame_count):
        canvas = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 0, width - 1, height - 1), outline=GRID, width=1)
        d.text((28, 18), "CONTRIBUTIONS / 365 DAYS", font=f12, fill=CREAM)
        d.text((28, 41), f"{start_date:%d %b %Y}  —  {end_date:%d %b %Y}".upper(), font=f8, fill=PALE)
        d.line((28, 62, width - 28, 62), fill=GRID, width=1)
        if has_source:
            d.text((28, 75), f"{total:,}", font=f22, fill=ORANGE)
            d.text((28, 103), "CONTRIBUTIONS", font=f8, fill=PALE)
            d.text((285, 82), f"{active_days:,} ACTIVE DAYS", font=f10, fill=CREAM)
            d.text((590, 82), f"BEST DAY  {best_count:,}", font=f10, fill=CREAM)
            d.text((850, 82), best_date.strftime("%d %b %Y").upper() if best_count else "—", font=f8, fill=PALE)
        else:
            d.text((28, 81), "Your GitHub days, one square at a time.", font=f10, fill=CREAM)

        prev_month = None
        cursor = grid_start
        while cursor <= grid_end:
            if cursor.month != prev_month and cursor >= start_date:
                week = (cursor - grid_start).days // 7
                d.text((x0 + week * step, 121), cursor.strftime("%b").upper(), font=f8, fill=PALE)
                prev_month = cursor.month
            cursor += dt.timedelta(days=1)
        for weekday, label in ((1, "M"), (3, "W"), (5, "F")):
            row = (weekday + 1) % 7
            d.text((116, y0 + row * step + 2), label, font=f8, fill=MUTED)

        if has_activity:
            phase = (frame_index / frame_count) * weeks
            glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            gx = x0 + phase * step + cell / 2
            gd.rounded_rectangle((gx - 19, y0 - 7, gx + 19, y0 + 7 * step - 3), radius=12, fill=(255, 103, 38, 76))
            glow = glow.filter(ImageFilter.GaussianBlur(11))
            canvas = Image.alpha_composite(canvas.convert("RGBA"), glow).convert("RGB")
            d = ImageDraw.Draw(canvas)

        for week, x, y, color, active in cells:
            d.rounded_rectangle((x, y, x + cell, y + cell), radius=3, fill=color)
            if active and has_activity:
                distance = abs(week + 0.5 - phase)
                distance = min(distance, weeks - distance)
                strength = max(0.0, 1.0 - distance / 3.0)
                if strength > 0:
                    hot = (255, 177, 119)
                    blend = 0.20 + strength * 0.80
                    lit = tuple(round(color[k] * (1 - blend) + hot[k] * blend) for k in range(3))
                    pad = 1 if strength < 0.55 else 2
                    d.rounded_rectangle((x - pad, y - pad, x + cell + pad, y + cell + pad), radius=4, fill=lit,
                                        outline=CREAM if strength > 0.8 else None, width=1)
        if has_activity:
            beam_x = int(x0 + phase * step)
            d.line((beam_x, y0 - 8, beam_x, y0 + 7 * step - 1), fill=(255, 127, 64), width=1)

        legend_y = 276
        d.text((x0, legend_y), "QUIET", font=f8, fill=PALE)
        for idx, color in enumerate(ORANGE_LEVELS):
            d.rounded_rectangle((x0 + 42 + idx * 18, legend_y - 5, x0 + 56 + idx * 18, legend_y + 8), radius=3, fill=color)
        d.text((x0 + 42 + 5 * 18 + 8, legend_y), "BUSY", font=f8, fill=PALE)
        d.text((width - 180, legend_y), "PUBLIC GITHUB DATA", font=f8, fill=MUTED)
        frames.append(canvas)

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=95 if has_activity else 1000,
                   loop=0, optimize=True, disposal=2)


def build_activity_overview(data: dict[str, Any], output_path: Path | None = None) -> None:
    """Draw the four-way GitHub activity overview in the layout requested."""
    destination = output_path or ACTIVITY_OUT
    width, height = 760, 372
    canvas = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, fill=PANEL, outline=GRID, width=1)
    f8, f9, f10, f11, f16 = font(8), font(9), font(10), font(11, True), font(16, True)
    d.text((28, 21), "ACTIVITY OVERVIEW", font=f11, fill=CREAM)
    d.text((width - 185, 22), "PAST YEAR", font=f8, fill=PALE)
    d.line((28, 48, width - 28, 48), fill=GRID, width=1)

    raw_counts = data.get("counts") or {}
    counts = {
        key: max(0, int(raw_counts.get(key, 0) or 0))
        for key in ("code_review", "commits", "issues", "pull_requests")
    }
    total = sum(counts.values())
    has_data = data.get("data_source") == "github_graphql"

    cx, cy, arm = width // 2, 205, 105
    endpoints = {
        "code_review": (cx, cy - arm),
        "commits": (cx - arm, cy),
        "issues": (cx + arm, cy),
        "pull_requests": (cx, cy + arm),
    }
    labels = {
        "code_review": "CODE REVIEW",
        "commits": "COMMITS",
        "issues": "ISSUES",
        "pull_requests": "PULL REQUESTS",
    }

    # Equal-length arms preserve the four-way shape; only the labels carry the proportions.
    for key, (ex, ey) in endpoints.items():
        d.line((cx, cy, ex, ey), fill=(117, 73, 46), width=2)
        d.ellipse((ex - 4, ey - 4, ex + 4, ey + 4), fill=ORANGE)

    def share_label(key: str, box: tuple[int, int, int, int], align: str = "left") -> None:
        count = counts[key]
        label = labels[key]
        x, y, max_w, _ = box
        if has_data and total > 0 and count > 0:
            pct = round((count / total) * 100)
            percent_text = f"{pct}%"
            if align == "right":
                d.text((x + max_w - d.textlength(percent_text, font=f16), y), percent_text, font=f16, fill=CREAM)
                d.text((x + max_w - d.textlength(label, font=f8), y + 22), label, font=f8, fill=PALE)
                d.text((x + max_w - d.textlength(f"{count:,}", font=f8), y + 36), f"{count:,}", font=f8, fill=ORANGE)
            elif align == "center":
                d.text((x + (max_w - d.textlength(percent_text, font=f16)) / 2, y), percent_text, font=f16, fill=CREAM)
                d.text((x + (max_w - d.textlength(label, font=f8)) / 2, y + 22), label, font=f8, fill=PALE)
                d.text((x + (max_w - d.textlength(f"{count:,}", font=f8)) / 2, y + 36), f"{count:,}", font=f8, fill=ORANGE)
            else:
                d.text((x, y), percent_text, font=f16, fill=CREAM)
                d.text((x, y + 22), label, font=f8, fill=PALE)
                d.text((x, y + 36), f"{count:,}", font=f8, fill=ORANGE)
        else:
            if align == "right":
                d.text((x + max_w - d.textlength(label, font=f8), y + 7), label, font=f8, fill=PALE)
            elif align == "center":
                d.text((x + (max_w - d.textlength(label, font=f8)) / 2, y + 7), label, font=f8, fill=PALE)
            else:
                d.text((x, y + 7), label, font=f8, fill=PALE)

    # The zero-count code-review label remains a label only, as in the reference image.
    share_label("code_review", (cx - 78, 57, 156, 52), "center")
    share_label("commits", (102, cy - 27, 155, 58), "right")
    share_label("issues", (503, cy - 27, 155, 58), "left")
    share_label("pull_requests", (cx - 100, 316, 200, 52), "center")

    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((cx - 19, cy - 19, cx + 19, cy + 19), fill=(235, 91, 31, 82))
    glow = glow.filter(ImageFilter.GaussianBlur(9))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), glow).convert("RGB")
    d = ImageDraw.Draw(canvas)
    d.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=CREAM, outline=ORANGE, width=2)

    destination.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(destination, optimize=True)


def _fit_text(draw: ImageDraw.ImageDraw, text: str, typeface: ImageFont.ImageFont, max_width: int) -> str:
    value = " ".join(str(text or "").split())
    if not value:
        return ""
    while value and draw.textlength(value, font=typeface) > max_width:
        value = value[:-2].rstrip() + "…"
    return value


def build_repository_cards(repositories: list[dict[str, Any]], output_dir: Path | None = None) -> list[Path]:
    """Create restrained animated cards from the live repository metadata."""
    directory = output_dir or (PROFILE / "repositories")
    directory.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    for index, repo in enumerate(repositories[:6], start=1):
        width, height = 540, 166
        name = str(repo.get("name") or "Repository")
        description = str(repo.get("description") or "")
        language = str(repo.get("language") or "—")
        stars = repo.get("stars")
        forks = repo.get("forks")
        if stars is None and forks is None and not repo.get("language"):
            stats = "PUBLIC REPOSITORY"
        else:
            stats = f"STARS {stars if stars is not None else '—'}     FORKS {forks if forks is not None else '—'}     {language.upper()}"
        nf, df, sf, small = font(22, True), font(12), font(10, True), font(8)
        base = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(base)
        d.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, fill=PANEL, outline=GRID, width=1)
        d.text((25, 19), f"{index:02d} / BUILD", font=small, fill=ORANGE)
        d.text((25, 42), _fit_text(d, name, nf, width - 50), font=nf, fill=CREAM)
        desc = _fit_text(d, description, df, width - 50)
        d.text((25, 82), desc or "Public repository", font=df, fill=PALE)
        d.line((25, 116, width - 25, 116), fill=GRID, width=1)
        d.text((25, 131), stats, font=sf, fill=CREAM)
        # A restrained progress rail provides a motion detail without neon/gloss effects.
        rail_y = height - 5
        d.line((25, rail_y, width - 25, rail_y), fill=(50, 35, 27), width=2)
        frames: list[Image.Image] = []
        for frame_index in range(24):
            frame = base.copy()
            fd = ImageDraw.Draw(frame)
            pos = 25 + int((width - 50) * frame_index / 23)
            fd.line((25, rail_y, pos, rail_y), fill=ORANGE, width=2)
            fd.ellipse((pos - 3, rail_y - 3, pos + 3, rail_y + 3), fill=CREAM, outline=ORANGE, width=1)
            frames.append(frame)
        path = directory / f"repo-{index:02d}.gif"
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=70, loop=0, optimize=True, disposal=2)
        outputs.append(path)
    # Remove stale cards beyond the current six.
    for stale in directory.glob("repo-*.gif"):
        try:
            if stale not in outputs:
                stale.unlink()
        except OSError:
            pass
    return outputs


def build_all() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    PROFILE.mkdir(parents=True, exist_ok=True)
    build_intro_animation()
    contributions = json.loads((PROFILE / "contributions.json").read_text(encoding="utf-8")) if (PROFILE / "contributions.json").exists() else {}
    build_contribution_animation(contributions)
    activity = json.loads((PROFILE / "activity-overview.json").read_text(encoding="utf-8")) if (PROFILE / "activity-overview.json").exists() else {}
    build_activity_overview(activity)
    repos = json.loads((PROFILE / "repositories.json").read_text(encoding="utf-8")) if (PROFILE / "repositories.json").exists() else {}
    build_repository_cards(repos.get("repositories") or [])


if __name__ == "__main__":
    build_all()
    print("Profile artwork refreshed.")

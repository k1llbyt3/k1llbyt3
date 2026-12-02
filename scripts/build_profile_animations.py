#!/usr/bin/env python3
"""Build the profile's GitHub-data-driven visual assets."""
from __future__ import annotations

import datetime as dt
import json
import math
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
PROFILE = ROOT / "profile"
INTRO_OUT = ASSETS / "intro-typewriter.gif"
TERMINAL_OUT = ASSETS / "terminal-note.gif"
FOOTER_OUT = ASSETS / "footer-endcap.gif"
WAVE_OUT = ASSETS / "wave-divider.png"
CONTRIBUTIONS_OUT = PROFILE / "contributions.gif"
ACTIVITY_OUT = PROFILE / "activity-overview.gif"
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



def _wrap_for_pixel_width(draw: ImageDraw.ImageDraw, text: str, typeface: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = str(text or "").split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textlength(candidate, font=typeface) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def build_terminal_animation(quote: str, output_path: Path | None = None) -> None:
    """Render a restrained animated terminal note in the profile palette."""
    destination = output_path or TERMINAL_OUT
    width, height = 1120, 166
    outer = (17, 16, 15)
    panel = (13, 14, 16)
    border = (91, 54, 36)
    command_font, output_font, tiny_font = font(15, True), font(15), font(9, True)
    command = "cat /dev/notes"
    output_lines = _wrap_for_pixel_width(ImageDraw.Draw(Image.new("RGB", (1, 1))), quote, output_font, 1040)
    output_lines = output_lines[:2] or [""]

    def base_frame() -> tuple[Image.Image, ImageDraw.ImageDraw]:
        frame = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(frame)
        d.rounded_rectangle((1, 1, width - 2, height - 2), radius=12, fill=outer, outline=border, width=1)
        d.rounded_rectangle((7, 7, width - 8, height - 8), radius=8, fill=panel, outline=(48, 37, 29), width=1)
        d.line((8, 43, width - 9, 43), fill=border, width=1)
        for index, color in enumerate((RUST, ORANGE, CREAM)):
            x = 25 + index * 18
            d.ellipse((x, 21, x + 8, 29), fill=color)
        d.text((width - 250, 18), "K1LLBYT3  /  DAILY NOTE", font=tiny_font, fill=PALE)
        d.text((26, 56), "k1llbyt3@dev:~$", font=command_font, fill=CREAM)
        command_x = 180
        d.text((command_x, 56), command, font=command_font, fill=ORANGE)
        return frame, d

    full_text = "  ".join(output_lines)
    steps = list(range(0, len(full_text) + 1, 2))
    if steps[-1] != len(full_text):
        steps.append(len(full_text))
    frames: list[Image.Image] = []
    for visible in steps:
        frame, d = base_frame()
        shown = full_text[:visible]
        # Preserve the wrap position so the cursor advances naturally over the second line.
        first_line = output_lines[0]
        first_visible = shown[:len(first_line)]
        second_visible = shown[len(first_line) + 2:] if len(shown) > len(first_line) else ""
        d.text((26, 94), first_visible, font=output_font, fill=CREAM)
        if len(output_lines) > 1:
            d.text((26, 119), second_visible, font=output_font, fill=CREAM)
        cursor_y = 96 if visible <= len(first_line) else 121
        cursor_text = first_visible if visible <= len(first_line) else second_visible
        cursor_x = 28 + int(d.textlength(cursor_text, font=output_font))
        if visible < len(full_text):
            d.rounded_rectangle((cursor_x + 2, cursor_y, cursor_x + 9, cursor_y + 17), radius=1, fill=ORANGE)
        d.text((26, 145), "// keep the work inspectable", font=tiny_font, fill=MUTED)
        frames.append(frame)
    for blink in range(6):
        frame, d = base_frame()
        d.text((26, 94), output_lines[0], font=output_font, fill=CREAM)
        if len(output_lines) > 1:
            d.text((26, 119), output_lines[1], font=output_font, fill=CREAM)
        last_line = output_lines[-1]
        y = 121 if len(output_lines) > 1 else 96
        x = 28 + int(d.textlength(last_line, font=output_font))
        if blink % 2 == 0:
            d.rounded_rectangle((x + 2, y, x + 9, y + 17), radius=1, fill=ORANGE)
        d.text((26, 145), "// keep the work inspectable", font=tiny_font, fill=MUTED)
        frames.append(frame)
    destination.parent.mkdir(parents=True, exist_ok=True)
    durations = [62] * len(steps) + [460, 460, 460, 460, 460, 700]
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True, disposal=2)


def build_footer_animation(background_path: Path | None = None, output_path: Path | None = None) -> None:
    """Add a smooth terminal-style light sweep without changing the approved footer art."""
    source = background_path or (ASSETS / "footer-endcap.png")
    destination = output_path or FOOTER_OUT
    base = Image.open(source).convert("RGB")
    base.thumbnail((1120, 270), Image.Resampling.LANCZOS)
    width, height = base.size

    # These coordinates follow the orange rule and terminal cursor already drawn in
    # footer-endcap.png. The landscape, folds, text and typography remain untouched.
    line_start = int(width * 0.055)
    line_end = int(width * 0.16)
    line_y = int(height * 0.435)
    cursor_x = int(width * 0.181)
    cursor_y = int(height * 0.566)

    # A single palette keeps unchanged mountain/background pixels identical between
    # frames, allowing Pillow to store only the small animated region in the GIF.
    shared_palette = base.quantize(colors=96, method=Image.Quantize.MEDIANCUT,
                                   dither=Image.Dither.NONE)
    frames: list[Image.Image] = []
    frame_count = 36
    for index in range(frame_count):
        # A cosine ping-pong makes the sweep reverse smoothly instead of snapping
        # from the end of the line back to its beginning.
        phase = index / frame_count
        travel = 0.5 - 0.5 * math.cos(2 * math.pi * phase)
        head_x = int(line_start + (line_end - line_start) * travel)
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * phase - math.pi / 2)

        frame = base.convert("RGBA")
        light = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(light)

        # Broad, feathered ribbon: a warm leading edge with a softer trailing glow.
        tail_x = max(line_start, head_x - 25)
        lead_x = min(line_end, head_x + 5)
        draw.line((tail_x, line_y, lead_x, line_y), fill=(235, 91, 31, 150), width=9)
        draw.ellipse((head_x - 4, line_y - 5, head_x + 5, line_y + 5), fill=(255, 177, 119, 190))
        light = light.filter(ImageFilter.GaussianBlur(5.5))
        frame = Image.alpha_composite(frame, light)

        # A fine cream glint sits inside the moving light; this reads as a sweep,
        # not as a detached dot travelling over the line.
        glint = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glint)
        gd.line((max(line_start, head_x - 7), line_y, min(line_end, head_x + 2), line_y),
                fill=(255, 218, 185, 215), width=2)
        frame = Image.alpha_composite(frame, glint)

        # The existing terminal cursor receives a gentle glow. No new text or icons.
        cursor_glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        cg = ImageDraw.Draw(cursor_glow)
        radius = 4 + int(2 * pulse)
        alpha = int(24 + 48 * pulse)
        cg.ellipse((cursor_x - radius, cursor_y - radius, cursor_x + radius, cursor_y + radius),
                   fill=(235, 91, 31, alpha))
        cursor_glow = cursor_glow.filter(ImageFilter.GaussianBlur(4.5))
        frame = Image.alpha_composite(frame, cursor_glow)

        frames.append(frame.convert("RGB").quantize(palette=shared_palette,
                                                      dither=Image.Dither.NONE))

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=78,
                   loop=0, optimize=True, disposal=1)


def build_wave_divider(output_path: Path | None = None) -> None:
    """Create a subtle two-stroke wave break; intentionally not a topographic motif."""
    destination = output_path or WAVE_OUT
    width, height = 1200, 46
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(image)
    points_a = []
    points_b = []
    for x in range(width):
        t = x / (width - 1)
        envelope = 0.25 + 0.75 * math.sin(math.pi * t) ** 0.7
        y_a = 22 + math.sin(t * math.pi * 3.2) * 7.0 * envelope
        y_b = 24 + math.sin(t * math.pi * 3.2 + 0.7) * 4.0 * envelope
        points_a.append((x, y_a))
        points_b.append((x, y_b))
    d.line(points_b, fill=(242, 221, 194, 70), width=1)
    d.line(points_a, fill=(235, 91, 31, 190), width=2)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, optimize=True)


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
    """Render the four-way activity overview as a looping GIF.

    The statistics remain grounded in GitHub GraphQL totals. When there is real
    activity, a restrained orange marker travels around the four arms. Empty
    data produces one still frame rather than fabricated motion.
    """
    destination = output_path or ACTIVITY_OUT
    width, height = 760, 372
    canvas = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, fill=PANEL, outline=GRID, width=1)

    f8, f11, f16 = font(8), font(11, True), font(16, True)
    d.text((28, 21), "ACTIVITY OVERVIEW", font=f11, fill=CREAM)
    d.text((width - 185, 22), "PAST YEAR", font=f8, fill=PALE)
    d.line((28, 48, width - 28, 48), fill=GRID, width=1)

    raw_counts = data.get("counts") or {}
    keys = ("code_review", "commits", "issues", "pull_requests")
    counts = {key: max(0, int(raw_counts.get(key, 0) or 0)) for key in keys}
    total = sum(counts.values())
    has_data = data.get("data_source") == "github_graphql" and total > 0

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

    # Keep the reference's four-direction layout and its real count proportions.
    for key, (ex, ey) in endpoints.items():
        d.line((cx, cy, ex, ey), fill=(117, 73, 46), width=2)
        d.ellipse((ex - 4, ey - 4, ex + 4, ey + 4), fill=ORANGE)

    def draw_label(key: str, box: tuple[int, int, int, int], align: str = "left") -> None:
        count = counts[key]
        label = labels[key]
        x, y, max_width, _ = box
        if has_data and count > 0:
            percentage = f"{round(count / total * 100)}%"
            count_text = f"{count:,}"
            if align == "right":
                d.text((x + max_width - d.textlength(percentage, font=f16), y), percentage, font=f16, fill=CREAM)
                d.text((x + max_width - d.textlength(label, font=f8), y + 22), label, font=f8, fill=PALE)
                d.text((x + max_width - d.textlength(count_text, font=f8), y + 36), count_text, font=f8, fill=ORANGE)
            elif align == "center":
                d.text((x + (max_width - d.textlength(percentage, font=f16)) / 2, y), percentage, font=f16, fill=CREAM)
                d.text((x + (max_width - d.textlength(label, font=f8)) / 2, y + 22), label, font=f8, fill=PALE)
                d.text((x + (max_width - d.textlength(count_text, font=f8)) / 2, y + 36), count_text, font=f8, fill=ORANGE)
            else:
                d.text((x, y), percentage, font=f16, fill=CREAM)
                d.text((x, y + 22), label, font=f8, fill=PALE)
                d.text((x, y + 36), count_text, font=f8, fill=ORANGE)
        else:
            if align == "right":
                d.text((x + max_width - d.textlength(label, font=f8), y + 7), label, font=f8, fill=PALE)
            elif align == "center":
                d.text((x + (max_width - d.textlength(label, font=f8)) / 2, y + 7), label, font=f8, fill=PALE)
            else:
                d.text((x, y + 7), label, font=f8, fill=PALE)

    draw_label("code_review", (cx - 78, 57, 156, 52), "center")
    draw_label("commits", (102, cy - 27, 155, 58), "right")
    draw_label("issues", (503, cy - 27, 155, 58), "left")
    draw_label("pull_requests", (cx - 100, 316, 200, 52), "center")

    # Soft centre light is static; only the marker moves, so the numbers stay legible.
    centre_glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(centre_glow)
    gd.ellipse((cx - 19, cy - 19, cx + 19, cy + 19), fill=(235, 91, 31, 82))
    centre_glow = centre_glow.filter(ImageFilter.GaussianBlur(9))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), centre_glow)
    cd = ImageDraw.Draw(canvas)
    cd.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=CREAM, outline=ORANGE, width=2)
    base = canvas

    # Move from centre to each endpoint and back, in a continuous loop.
    route = [endpoints["code_review"], (cx, cy), endpoints["issues"], (cx, cy),
             endpoints["pull_requests"], (cx, cy), endpoints["commits"], (cx, cy)]
    frame_count = 64 if has_data else 1
    frames: list[Image.Image] = []
    for frame_index in range(frame_count):
        frame = base.copy()
        if frame_count > 1:
            phase = (frame_index / frame_count) * len(route)
            segment = int(phase) % len(route)
            progress = phase - int(phase)
            start_point = (cx, cy) if segment == 0 else route[segment - 1]
            end_point = route[segment]
            px = round(start_point[0] + (end_point[0] - start_point[0]) * progress)
            py = round(start_point[1] + (end_point[1] - start_point[1]) * progress)

            glow = Image.new("RGBA", frame.size, (0, 0, 0, 0))
            glow_draw = ImageDraw.Draw(glow)
            glow_draw.ellipse((px - 14, py - 14, px + 14, py + 14), fill=(235, 91, 31, 150))
            glow = glow.filter(ImageFilter.GaussianBlur(8))
            frame = Image.alpha_composite(frame, glow)
            marker = ImageDraw.Draw(frame)
            marker.ellipse((px - 4, py - 4, px + 4, py + 4),
                           fill=(255, 177, 119, 255), outline=(242, 221, 194, 255), width=1)
        frames.append(frame.convert("RGB"))

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        destination,
        save_all=True,
        append_images=frames[1:],
        duration=95 if has_data else 1000,
        loop=0,
        optimize=True,
        disposal=2,
    )

def _fit_text(draw: ImageDraw.ImageDraw, text: str, typeface: ImageFont.ImageFont, max_width: int) -> str:
    value = " ".join(str(text or "").split())
    if not value:
        return ""
    while value and draw.textlength(value, font=typeface) > max_width:
        value = value[:-2].rstrip() + "…"
    return value


def build_repository_cards(repositories: list[dict[str, Any]], output_dir: Path | None = None) -> list[Path]:
    """Create animated cards from the exact metadata returned by GitHub."""
    directory = output_dir or (PROFILE / "repositories")
    directory.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    for index, repo in enumerate(repositories[:6], start=1):
        width, height = 540, 166
        name = str(repo.get("name") or "Repository")
        language = str(repo.get("language") or "—")
        stars = repo.get("stars")
        forks = repo.get("forks")
        stats = f"★ {stars if stars is not None else '—'}     FORKS {forks if forks is not None else '—'}     {language.upper()}"
        nf, sf, small = font(22, True), font(10, True), font(8)
        base = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(base)
        d.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, fill=PANEL, outline=GRID, width=1)
        d.text((25, 19), f"{index:02d} / FEATURED", font=small, fill=ORANGE)
        d.text((25, 47), _fit_text(d, name, nf, width - 50), font=nf, fill=CREAM)
        d.line((25, 91, width - 25, 91), fill=GRID, width=1)
        d.text((25, 108), stats, font=sf, fill=PALE)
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
    for stale in directory.glob("repo-*.gif"):
        if stale not in outputs:
            try:
                stale.unlink()
            except OSError:
                pass
    return outputs


def build_all() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    PROFILE.mkdir(parents=True, exist_ok=True)
    build_intro_animation()
    quote_payload = json.loads((PROFILE / "quote.json").read_text(encoding="utf-8")) if (PROFILE / "quote.json").exists() else {"quote": "Make the failure reproducible before making the fix clever."}
    build_terminal_animation(str(quote_payload.get("quote") or "Make the failure reproducible before making the fix clever."))
    build_footer_animation()
    build_wave_divider()
    contributions = json.loads((PROFILE / "contributions.json").read_text(encoding="utf-8")) if (PROFILE / "contributions.json").exists() else {}
    build_contribution_animation(contributions)
    activity = json.loads((PROFILE / "activity-overview.json").read_text(encoding="utf-8")) if (PROFILE / "activity-overview.json").exists() else {}
    build_activity_overview(activity)
    legacy_activity_png = PROFILE / "activity-overview.png"
    if legacy_activity_png.exists():
        legacy_activity_png.unlink()
    repos = json.loads((PROFILE / "repositories.json").read_text(encoding="utf-8")) if (PROFILE / "repositories.json").exists() else {}
    build_repository_cards(repos.get("repositories") or [])


if __name__ == "__main__":
    build_all()
    print("Profile artwork refreshed.")

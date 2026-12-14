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
BANNER_SRC = ASSETS / "banner.png"
BANNER_OUT = ASSETS / "banner.gif"
INTRO_OUT = ASSETS / "intro-typewriter.gif"
TERMINAL_OUT = ASSETS / "terminal-note.gif"
FOOTER_OUT = ASSETS / "footer-endcap.gif"
WAVE_OUT = ASSETS / "wave-divider.png"
CONTRIBUTIONS_OUT = PROFILE / "contributions.gif"
ACTIVITY_OUT = PROFILE / "activity-overview-animated.gif"
STATS_OUT = PROFILE / "github-stats.gif"

BG = (10, 11, 13)
PANEL = (16, 17, 19)
CARD_ALT = (21, 22, 25)
CREAM = (242, 221, 194)
PALE = (196, 184, 169)
ORANGE = (235, 91, 31)
RUST = (143, 58, 31)
GRID = (72, 52, 40)
MUTED = (134, 123, 112)
ORANGE_LEVELS = [(29, 24, 20), (91, 43, 24), (153, 61, 25), (211, 83, 27), (255, 126, 55)]


FONTS_DIR = ASSETS / "fonts"


def mono_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        FONTS_DIR / ("DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"),
        Path("C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf"),
        Path("/System/Library/Fonts/Menlo.ttc"),
    ]
    for candidate in candidates:
        if candidate.exists():
            try:
                return ImageFont.truetype(str(candidate), size)
            except OSError:
                continue
    return ImageFont.load_default()


def sans_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        FONTS_DIR / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            try:
                return ImageFont.truetype(str(candidate), size)
            except OSError:
                continue
    return mono_font(size, bold=bold)


def _normalise_days(payload: dict[str, Any]) -> list[tuple[dt.date, int, int]]:
    result: list[tuple[dt.date, int, int]] = []
    for item in payload.get("contributions") or []:
        try:
            day = dt.date.fromisoformat(str(item.get("date")))
            count = max(0, int(item.get("count") or 0))
            raw_level = item.get("level", 0)
            if isinstance(raw_level, str):
                raw_level = {
                    "NONE": 0,
                    "FIRST_QUARTILE": 1,
                    "SECOND_QUARTILE": 2,
                    "THIRD_QUARTILE": 3,
                    "FOURTH_QUARTILE": 4,
                }.get(raw_level.upper(), 0)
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


def build_banner_animation(source_path: Path | None = None, output_path: Path | None = None) -> None:
    """Animate `identity --whoami` typing, then reveal `[ ADWAITH C WARRIER ]` and `[ K1LLBYT3 ]`."""
    source = source_path or BANNER_SRC
    destination = output_path or BANNER_OUT
    if not source.exists():
        return

    full_img = Image.open(source).convert("RGB")
    target_w, target_h = 1280, 426
    full_img = full_img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    sx, sy = target_w / 2048.0, target_h / 682.0

    clean_patch = full_img.crop((int(140 * sx), int(148 * sy), int(430 * sx), int(178 * sy)))

    def make_blank_stage() -> Image.Image:
        stage = full_img.copy()
        cmd_box = (int(465 * sx), int(94 * sy), int(805 * sx), int(145 * sy))
        stage.paste(clean_patch.resize((cmd_box[2] - cmd_box[0], cmd_box[3] - cmd_box[1])), cmd_box[:2])
        name_box = (int(142 * sx), int(190 * sy), int(1302 * sx), int(322 * sy))
        stage.paste(clean_patch.resize((name_box[2] - name_box[0], name_box[3] - name_box[1])), name_box[:2])
        alias_box = (int(265 * sx), int(338 * sy), int(1180 * sx), int(390 * sy))
        stage.paste(clean_patch.resize((alias_box[2] - alias_box[0], alias_box[3] - alias_box[1])), alias_box[:2])
        return stage

    blank_stage = make_blank_stage()
    shared_palette = full_img.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)

    cmd_x0 = int(470 * sx)
    cmd_x1 = int(762 * sx)
    cmd_y0 = int(95 * sy)
    cmd_y1 = int(144 * sy)
    cursor_w = max(8, int(14 * sx))

    frames: list[Image.Image] = []
    durations: list[int] = []

    steps = 18
    for step in range(steps + 1):
        frame = blank_stage.copy()
        reveal_x = cmd_x0 + int((cmd_x1 - cmd_x0) * (step / steps))
        if reveal_x > cmd_x0:
            frame.paste(full_img.crop((cmd_x0, cmd_y0, reveal_x, cmd_y1)), (cmd_x0, cmd_y0))
        d = ImageDraw.Draw(frame)
        d.rectangle((reveal_x + 2, int(111 * sy), reveal_x + 2 + cursor_w, int(140 * sy)), fill=ORANGE)
        frames.append(frame.quantize(palette=shared_palette, dither=Image.Dither.NONE))
        durations.append(55 if step < steps else 180)

    name_x0, name_y0, name_x1, name_y1 = int(142 * sx), int(190 * sy), int(1302 * sx), int(322 * sy)
    for step in range(1, 13):
        frame = blank_stage.copy()
        frame.paste(full_img.crop((cmd_x0, cmd_y0, int(798 * sx), cmd_y1)), (cmd_x0, cmd_y0))
        rx = name_x0 + int((name_x1 - name_x0) * (step / 12))
        frame.paste(full_img.crop((name_x0, name_y0, rx, name_y1)), (name_x0, name_y0))
        frames.append(frame.quantize(palette=shared_palette, dither=Image.Dither.NONE))
        durations.append(42)

    alias_x0, alias_y0, alias_x1, alias_y1 = int(265 * sx), int(338 * sy), int(1180 * sx), int(390 * sy)
    for step in range(1, 11):
        frame = blank_stage.copy()
        frame.paste(full_img.crop((cmd_x0, cmd_y0, int(798 * sx), cmd_y1)), (cmd_x0, cmd_y0))
        frame.paste(full_img.crop((name_x0, name_y0, name_x1, name_y1)), (name_x0, name_y0))
        rx = alias_x0 + int((alias_x1 - alias_x0) * (step / 10))
        frame.paste(full_img.crop((alias_x0, alias_y0, rx, alias_y1)), (alias_x0, alias_y0))
        frames.append(frame.quantize(palette=shared_palette, dither=Image.Dither.NONE))
        durations.append(45)

    cursor_box = (int(774 * sx), int(110 * sy), int(798 * sx), int(142 * sy))
    for blink in range(6):
        frame = full_img.copy()
        if blink % 2 == 1:
            frame.paste(clean_patch.resize((cursor_box[2] - cursor_box[0], cursor_box[3] - cursor_box[1])), cursor_box[:2])
        frames.append(frame.quantize(palette=shared_palette, dither=Image.Dither.NONE))
        durations.append(550 if blink < 5 else 1400)

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True, disposal=1)


def build_intro_animation() -> None:
    width, height = 1120, 76
    phrase = "Build systems. Understand behaviour. Make it useful."
    typeface = mono_font(26, True)
    frames: list[Image.Image] = []
    reveal = list(range(0, len(phrase) + 1, 2))
    if reveal[-1] != len(phrase):
        reveal.append(len(phrase))
    for visible in reveal:
        frame = Image.new("RGB", (width, height), BG)
        draw = ImageDraw.Draw(frame)
        draw.text((30, 17), phrase[:visible], font=typeface, fill=CREAM)
        draw.line((30, 62, width - 30, 62), fill=GRID, width=1)
        progress = int((width - 60) * visible / len(phrase))
        draw.line((30, 62, 30 + progress, 62), fill=ORANGE, width=2)
        if visible < len(phrase):
            cursor_x = 33 + int(draw.textlength(phrase[:visible], font=typeface))
            draw.rectangle((cursor_x, 20, cursor_x + 3, 47), fill=ORANGE)
        frames.append(frame)
    for blink in range(4):
        frame = Image.new("RGB", (width, height), BG)
        draw = ImageDraw.Draw(frame)
        draw.text((30, 17), phrase, font=typeface, fill=CREAM)
        draw.line((30, 62, width - 30, 62), fill=ORANGE, width=2)
        if blink % 2 == 0:
            cursor_x = 33 + int(draw.textlength(phrase, font=typeface))
            draw.rectangle((cursor_x, 20, cursor_x + 3, 47), fill=ORANGE)
        frames.append(frame)
    INTRO_OUT.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        INTRO_OUT,
        save_all=True,
        append_images=frames[1:],
        duration=[55] * (len(frames) - 4) + [500, 500, 500, 900],
        loop=0,
        optimize=True,
        disposal=2,
    )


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
    destination = output_path or TERMINAL_OUT
    width, height = 1120, 174
    outer = (17, 16, 15)
    panel = (13, 14, 16)
    border = (91, 54, 36)
    command_font, output_font, tiny_font = mono_font(16, True), sans_font(16), mono_font(11, True)
    command = "cat /dev/notes"
    output_lines = _wrap_for_pixel_width(ImageDraw.Draw(Image.new("RGB", (1, 1))), quote, output_font, 1040)
    output_lines = output_lines[:2] or [""]

    def base_frame() -> tuple[Image.Image, ImageDraw.ImageDraw]:
        frame = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(frame)
        d.rounded_rectangle((1, 1, width - 2, height - 2), radius=12, fill=outer, outline=border, width=1)
        d.rounded_rectangle((7, 7, width - 8, height - 8), radius=8, fill=panel, outline=(48, 37, 29), width=1)
        d.line((8, 44, width - 9, 44), fill=border, width=1)
        for index, color in enumerate((RUST, ORANGE, CREAM)):
            x = 25 + index * 18
            d.ellipse((x, 21, x + 9, 30), fill=color)
        d.text((width - 255, 18), "K1LLBYT3  /  DAILY NOTE", font=tiny_font, fill=PALE)
        d.text((26, 56), "k1llbyt3@dev:~$", font=command_font, fill=CREAM)
        d.text((192, 56), command, font=command_font, fill=ORANGE)
        return frame, d

    full_text = "  ".join(output_lines)
    steps = list(range(0, len(full_text) + 1, 2))
    if steps[-1] != len(full_text):
        steps.append(len(full_text))
    frames: list[Image.Image] = []
    for visible in steps:
        frame, d = base_frame()
        shown = full_text[:visible]
        first_line = output_lines[0]
        first_visible = shown[:len(first_line)]
        second_visible = shown[len(first_line) + 2:] if len(shown) > len(first_line) else ""
        d.text((26, 94), first_visible, font=output_font, fill=CREAM)
        if len(output_lines) > 1:
            d.text((26, 121), second_visible, font=output_font, fill=CREAM)
        cursor_y = 96 if visible <= len(first_line) else 123
        cursor_text = first_visible if visible <= len(first_line) else second_visible
        cursor_x = 28 + int(d.textlength(cursor_text, font=output_font))
        if visible < len(full_text):
            d.rounded_rectangle((cursor_x + 2, cursor_y, cursor_x + 9, cursor_y + 18), radius=1, fill=ORANGE)
        d.text((26, 150), "// keep the work inspectable", font=tiny_font, fill=MUTED)
        frames.append(frame)
    for blink in range(6):
        frame, d = base_frame()
        d.text((26, 94), output_lines[0], font=output_font, fill=CREAM)
        if len(output_lines) > 1:
            d.text((26, 121), output_lines[1], font=output_font, fill=CREAM)
        last_line = output_lines[-1]
        y = 123 if len(output_lines) > 1 else 96
        x = 28 + int(d.textlength(last_line, font=output_font))
        if blink % 2 == 0:
            d.rounded_rectangle((x + 2, y, x + 9, y + 18), radius=1, fill=ORANGE)
        d.text((26, 150), "// keep the work inspectable", font=tiny_font, fill=MUTED)
        frames.append(frame)
    destination.parent.mkdir(parents=True, exist_ok=True)
    durations = [60] * len(steps) + [460, 460, 460, 460, 460, 700]
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True, disposal=2)


def build_footer_animation(background_path: Path | None = None, output_path: Path | None = None) -> None:
    source = background_path or (ASSETS / "footer-endcap.png")
    destination = output_path or FOOTER_OUT
    base = Image.open(source).convert("RGB")
    base.thumbnail((1120, 270), Image.Resampling.LANCZOS)
    width, height = base.size

    line_start = int(width * 0.055)
    line_end = int(width * 0.16)
    line_y = int(height * 0.435)
    cursor_x = int(width * 0.181)
    cursor_y = int(height * 0.566)

    shared_palette = base.quantize(colors=96, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    frames: list[Image.Image] = []
    frame_count = 36
    for index in range(frame_count):
        phase = index / frame_count
        travel = 0.5 - 0.5 * math.cos(2 * math.pi * phase)
        head_x = int(line_start + (line_end - line_start) * travel)
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * phase - math.pi / 2)

        frame = base.convert("RGBA")
        light = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(light)
        tail_x = max(line_start, head_x - 25)
        lead_x = min(line_end, head_x + 5)
        draw.line((tail_x, line_y, lead_x, line_y), fill=(235, 91, 31, 150), width=9)
        draw.ellipse((head_x - 4, line_y - 5, head_x + 5, line_y + 5), fill=(255, 177, 119, 190))
        light = light.filter(ImageFilter.GaussianBlur(5.5))
        frame = Image.alpha_composite(frame, light)

        glint = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glint)
        gd.line((max(line_start, head_x - 7), line_y, min(line_end, head_x + 2), line_y), fill=(255, 218, 185, 215), width=2)
        frame = Image.alpha_composite(frame, glint)

        cursor_glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        cg = ImageDraw.Draw(cursor_glow)
        radius = 4 + int(2 * pulse)
        alpha = int(24 + 48 * pulse)
        cg.ellipse((cursor_x - radius, cursor_y - radius, cursor_x + radius, cursor_y + radius), fill=(235, 91, 31, alpha))
        cursor_glow = cursor_glow.filter(ImageFilter.GaussianBlur(4.5))
        frame = Image.alpha_composite(frame, cursor_glow)

        frames.append(frame.convert("RGB").quantize(palette=shared_palette, dither=Image.Dither.NONE))

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=78, loop=0, optimize=True, disposal=1)


def build_wave_divider(output_path: Path | None = None) -> None:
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
    """Render a rolling-year heatmap with crisp sans/mono typography and clear spacing."""
    destination = output_path or CONTRIBUTIONS_OUT
    width, height = 1120, 326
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
    x0, y0, step, cell = 132, 152, 18, 14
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
    f_title = sans_font(15, True)
    f_sub = mono_font(11, False)
    f_stat_num = sans_font(26, True)
    f_stat_val = sans_font(14, True)
    f_axis = mono_font(11, True)
    f_legend = sans_font(11, True)

    for frame_index in range(frame_count):
        canvas = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, fill=PANEL, outline=GRID, width=1)
        d.text((30, 18), "CONTRIBUTIONS  /  365 DAYS", font=f_title, fill=CREAM)
        date_range = f"{start_date:%d %b %Y}  —  {end_date:%d %b %Y}".upper()
        d.text((width - 30 - d.textlength(date_range, font=f_sub), 21), date_range, font=f_sub, fill=PALE)
        d.line((30, 50, width - 30, 50), fill=GRID, width=1)

        if has_source:
            d.text((30, 62), f"{total:,}", font=f_stat_num, fill=ORANGE)
            d.text((30, 94), "TOTAL CONTRIBUTIONS", font=f_sub, fill=PALE)
            d.text((320, 72), f"{active_days:,} ACTIVE DAYS", font=f_stat_val, fill=CREAM)
            d.text((320, 94), "CONSISTENCY WINDOW", font=f_sub, fill=MUTED)
            d.text((620, 72), f"BEST DAY: {best_count:,}", font=f_stat_val, fill=CREAM)
            d.text((620, 94), best_date.strftime("%d %b %Y").upper() if best_count else "—", font=f_sub, fill=PALE)
        else:
            d.text((30, 74), "Your GitHub days, one square at a time.", font=f_stat_val, fill=CREAM)

        prev_month = None
        cursor = grid_start
        while cursor <= grid_end:
            if cursor.month != prev_month and cursor >= start_date:
                week = (cursor - grid_start).days // 7
                d.text((x0 + week * step, 130), cursor.strftime("%b").upper(), font=f_axis, fill=PALE)
                prev_month = cursor.month
            cursor += dt.timedelta(days=1)

        for weekday, label in ((1, "MON"), (3, "WED"), (5, "FRI")):
            row = (weekday + 1) % 7
            d.text((86, y0 + row * step + 1), label, font=f_axis, fill=PALE)

        if has_activity:
            phase = (frame_index / frame_count) * weeks
            glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            gx = x0 + phase * step + cell / 2
            gd.rounded_rectangle((gx - 20, y0 - 7, gx + 20, y0 + 7 * step - 3), radius=12, fill=(255, 103, 38, 76))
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
                    d.rounded_rectangle(
                        (x - pad, y - pad, x + cell + pad, y + cell + pad),
                        radius=4,
                        fill=lit,
                        outline=CREAM if strength > 0.8 else None,
                        width=1,
                    )
        if has_activity:
            beam_x = int(x0 + phase * step)
            d.line((beam_x, y0 - 8, beam_x, y0 + 7 * step - 1), fill=(255, 127, 64), width=1)

        legend_y = 294
        d.text((x0, legend_y), "QUIET", font=f_legend, fill=PALE)
        for idx, color in enumerate(ORANGE_LEVELS):
            d.rounded_rectangle((x0 + 54 + idx * 20, legend_y - 3, x0 + 69 + idx * 20, legend_y + 11), radius=3, fill=color)
        d.text((x0 + 54 + 5 * 20 + 10, legend_y), "BUSY", font=f_legend, fill=PALE)
        footer_tag = "PUBLIC GITHUB GRAPHQL DATA"
        d.text((width - 30 - d.textlength(footer_tag, font=f_sub), legend_y), footer_tag, font=f_sub, fill=MUTED)
        frames.append(canvas)

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        destination,
        save_all=True,
        append_images=frames[1:],
        duration=95 if has_activity else 1000,
        loop=0,
        optimize=True,
        disposal=2,
    )


def build_activity_overview(data: dict[str, Any], output_path: Path | None = None) -> None:
    """Render an 80-frame animated four-way activity overview GIF."""
    destination = output_path or ACTIVITY_OUT
    width, height = 760, 384
    canvas = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, fill=PANEL, outline=GRID, width=1)

    f_title = sans_font(14, True)
    f_sub = mono_font(11, False)
    f_label = sans_font(11, True)
    f_pct = sans_font(18, True)
    d.text((28, 20), "ACTIVITY OVERVIEW", font=f_title, fill=CREAM)
    d.text((width - 135, 22), "PAST YEAR", font=f_sub, fill=PALE)
    d.line((28, 48, width - 28, 48), fill=GRID, width=1)

    raw_counts = data.get("counts") or data
    keys = ("code_review", "commits", "issues", "pull_requests")
    counts = {key: max(0, int(raw_counts.get(key, 0) or 0)) for key in keys}
    total = sum(counts.values())
    has_data = total > 0

    cx, cy, arm = width // 2, 212, 102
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

    for _, (ex, ey) in endpoints.items():
        d.line((cx, cy, ex, ey), fill=(117, 73, 46), width=2)
        d.ellipse((ex - 5, ey - 5, ex + 5, ey + 5), fill=ORANGE)

    def draw_label(key: str, box: tuple[int, int, int, int], align: str = "left") -> None:
        count = counts[key]
        label = labels[key]
        x, y, max_width, _ = box
        if has_data:
            percentage = f"{round(count / total * 100)}%"
            count_text = f"{count:,}"
            if align == "right":
                d.text((x + max_width - d.textlength(percentage, font=f_pct), y), percentage, font=f_pct, fill=CREAM)
                d.text((x + max_width - d.textlength(label, font=f_label), y + 23), label, font=f_label, fill=PALE)
                d.text((x + max_width - d.textlength(count_text, font=f_sub), y + 39), count_text, font=f_sub, fill=ORANGE)
            elif align == "center":
                d.text((x + (max_width - d.textlength(percentage, font=f_pct)) / 2, y), percentage, font=f_pct, fill=CREAM)
                d.text((x + (max_width - d.textlength(label, font=f_label)) / 2, y + 23), label, font=f_label, fill=PALE)
                d.text((x + (max_width - d.textlength(count_text, font=f_sub)) / 2, y + 39), count_text, font=f_sub, fill=ORANGE)
            else:
                d.text((x, y), percentage, font=f_pct, fill=CREAM)
                d.text((x, y + 23), label, font=f_label, fill=PALE)
                d.text((x, y + 39), count_text, font=f_sub, fill=ORANGE)
        else:
            if align == "right":
                d.text((x + max_width - d.textlength(label, font=f_label), y + 8), label, font=f_label, fill=PALE)
            elif align == "center":
                d.text((x + (max_width - d.textlength(label, font=f_label)) / 2, y + 8), label, font=f_label, fill=PALE)
            else:
                d.text((x, y + 8), label, font=f_label, fill=PALE)

    draw_label("code_review", (cx - 90, 56, 180, 54), "center")
    draw_label("commits", (80, cy - 28, 175, 58), "right")
    draw_label("issues", (505, cy - 28, 175, 58), "left")
    draw_label("pull_requests", (cx - 105, 322, 210, 54), "center")

    centre_glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(centre_glow)
    gd.ellipse((cx - 20, cy - 20, cx + 20, cy + 20), fill=(235, 91, 31, 86))
    centre_glow = centre_glow.filter(ImageFilter.GaussianBlur(9))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), centre_glow)
    cd = ImageDraw.Draw(canvas)
    cd.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=CREAM, outline=ORANGE, width=2)
    base = canvas

    route = [
        endpoints["code_review"],
        (cx, cy),
        endpoints["issues"],
        (cx, cy),
        endpoints["pull_requests"],
        (cx, cy),
        endpoints["commits"],
        (cx, cy),
    ]
    frame_count = 80 if has_data else 1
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
            glow_draw.ellipse((px - 15, py - 15, px + 15, py + 15), fill=(235, 91, 31, 160))
            glow = glow.filter(ImageFilter.GaussianBlur(8))
            frame = Image.alpha_composite(frame, glow)
            marker = ImageDraw.Draw(frame)
            marker.ellipse(
                (px - 5, py - 5, px + 5, py + 5),
                fill=(255, 177, 119, 255),
                outline=(242, 221, 194, 255),
                width=1,
            )
        frames.append(frame.convert("RGB"))

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        destination,
        save_all=True,
        append_images=frames[1:],
        duration=85 if has_data else 1000,
        loop=0,
        optimize=True,
        disposal=2,
    )


def build_github_stats_card(stats: dict[str, Any], output_path: Path | None = None) -> None:
    """Render an animated GitHub Stats summary card matching the charcoal/cream/orange theme."""
    destination = output_path or STATS_OUT
    width, height = 1120, 210
    f_title = sans_font(14, True)
    f_sub = mono_font(11, False)
    f_num = sans_font(28, True)
    f_lbl = sans_font(11, True)
    f_pill = mono_font(11, True)

    metrics = [
        ("TOTAL STARS", f"{int(stats.get('total_stars') or 0):,}"),
        ("PUBLIC REPOS", f"{int(stats.get('public_repos') or 0):,}"),
        ("365D CONTRIBUTIONS", f"{int(stats.get('rolling_contributions') or 0):,}"),
        ("ACTIVE DAYS", f"{int(stats.get('active_days') or 0):,}"),
        ("PULL REQUESTS", f"{int(stats.get('pull_requests') or 0):,}"),
    ]
    top_langs = stats.get("top_languages") or ["Python", "TypeScript", "Java"]

    base = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(base)
    d.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, fill=PANEL, outline=GRID, width=1)
    d.text((28, 18), "GITHUB STATS  /  LIVE TELEMETRY", font=f_title, fill=CREAM)
    handle = f"@{stats.get('username') or 'k1llbyt3'}"
    d.text((width - 28 - d.textlength(handle, font=f_sub), 20), handle, font=f_sub, fill=ORANGE)
    d.line((28, 46, width - 28, 46), fill=GRID, width=1)

    col_w = (width - 56) // len(metrics)
    for idx, (label, value) in enumerate(metrics):
        bx = 28 + idx * col_w
        d.rounded_rectangle((bx + 4, 58, bx + col_w - 8, 146), radius=8, fill=CARD_ALT, outline=(52, 39, 30), width=1)
        d.text((bx + 18, 70), value, font=f_num, fill=ORANGE if idx in (0, 2) else CREAM)
        d.text((bx + 18, 114), label, font=f_lbl, fill=PALE)

    d.text((28, 166), "PRIMARY STACK:", font=f_lbl, fill=PALE)
    px = 165
    for lang in top_langs[:5]:
        pill_text = str(lang).upper()
        tw = int(d.textlength(pill_text, font=f_pill))
        d.rounded_rectangle((px, 161, px + tw + 22, 184), radius=6, fill=(32, 24, 19), outline=RUST, width=1)
        d.text((px + 11, 166), pill_text, font=f_pill, fill=CREAM)
        px += tw + 32

    frames: list[Image.Image] = []
    for frame_idx in range(32):
        frame = base.copy()
        fd = ImageDraw.Draw(frame)
        sweep_x = 28 + int((width - 56) * (frame_idx / 31))
        fd.line((28, height - 4, sweep_x, height - 4), fill=ORANGE, width=2)
        fd.ellipse((sweep_x - 3, height - 7, sweep_x + 3, height - 1), fill=CREAM, outline=ORANGE, width=1)
        frames.append(frame)

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=75, loop=0, optimize=True, disposal=2)


def _fit_text(draw: ImageDraw.ImageDraw, text: str, typeface: ImageFont.ImageFont, max_width: int) -> str:
    value = " ".join(str(text or "").split())
    if not value:
        return ""
    while value and draw.textlength(value, font=typeface) > max_width:
        value = value[:-2].rstrip() + "…"
    return value


def build_repository_cards(repositories: list[dict[str, Any]], output_dir: Path | None = None) -> list[Path]:
    """Create readable, high-contrast repository cards with crisp sans-serif + mono typography."""
    directory = output_dir or (PROFILE / "repositories")
    directory.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    for index, repo in enumerate(repositories[:6], start=1):
        width, height = 560, 212
        name = str(repo.get("name") or "Repository")
        desc_raw = str(repo.get("description") or "No description provided.").strip()
        language = str(repo.get("language") or "CODE")
        stars = int(repo.get("stars") or 0)
        forks = int(repo.get("forks") or 0)
        is_fork = bool(repo.get("fork"))

        f_kicker = mono_font(12, True)
        f_title = sans_font(25, True)
        f_desc = sans_font(14, False)
        f_meta = mono_font(13, True)

        base = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(base)
        d.rounded_rectangle((1, 1, width - 2, height - 2), radius=12, fill=PANEL, outline=GRID, width=1)

        kicker = f"{index:02d} / PINNED BUILD" + ("  ·  FORK" if is_fork else "")
        d.text((28, 20), kicker, font=f_kicker, fill=ORANGE)
        d.text((28, 46), _fit_text(d, name, f_title, width - 56), font=f_title, fill=CREAM)

        desc_lines = _wrap_for_pixel_width(d, desc_raw, f_desc, width - 56)[:2]
        if len(desc_lines) == 2 and d.textlength(desc_lines[1], font=f_desc) > width - 56:
            desc_lines[1] = _fit_text(d, desc_lines[1], f_desc, width - 56)
        for line_idx, line in enumerate(desc_lines):
            d.text((28, 86 + line_idx * 22), line, font=f_desc, fill=PALE)

        d.line((28, 144, width - 28, 144), fill=GRID, width=1)
        stats_line = f"★ {stars}    FORKS {forks}    {language.upper()}"
        d.text((28, 162), stats_line, font=f_meta, fill=CREAM)

        rail_y = height - 6
        d.line((28, rail_y, width - 28, rail_y), fill=(50, 35, 27), width=2)
        frames: list[Image.Image] = []
        for frame_index in range(24):
            frame = base.copy()
            fd = ImageDraw.Draw(frame)
            pos = 28 + int((width - 56) * frame_index / 23)
            fd.line((28, rail_y, pos, rail_y), fill=ORANGE, width=2)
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
    build_banner_animation()
    build_intro_animation()
    quote_payload = (
        json.loads((PROFILE / "quote.json").read_text(encoding="utf-8"))
        if (PROFILE / "quote.json").exists()
        else {"quote": "Make the failure reproducible before making the fix clever."}
    )
    build_terminal_animation(str(quote_payload.get("quote") or "Make the failure reproducible before making the fix clever."))
    build_footer_animation()
    build_wave_divider()
    contributions = (
        json.loads((PROFILE / "contributions.json").read_text(encoding="utf-8"))
        if (PROFILE / "contributions.json").exists()
        else {}
    )
    build_contribution_animation(contributions)
    activity = (
        json.loads((PROFILE / "activity-overview.json").read_text(encoding="utf-8"))
        if (PROFILE / "activity-overview.json").exists()
        else {}
    )
    build_activity_overview(activity)
    stats = (
        json.loads((PROFILE / "github-stats.json").read_text(encoding="utf-8"))
        if (PROFILE / "github-stats.json").exists()
        else {}
    )
    build_github_stats_card(stats)
    for legacy in (PROFILE / "activity-overview.png", PROFILE / "activity-overview.gif"):
        if legacy.exists():
            legacy.unlink()
    repos = (
        json.loads((PROFILE / "repositories.json").read_text(encoding="utf-8"))
        if (PROFILE / "repositories.json").exists()
        else {}
    )
    build_repository_cards(repos.get("featured") or repos.get("repositories") or [])


if __name__ == "__main__":
    build_all()
    try:
        from sync_profile import refresh_checksums
        refresh_checksums()
    except Exception:
        pass
    print("Profile artwork refreshed.")

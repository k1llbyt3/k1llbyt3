#!/usr/bin/env python3
"""Build the profile's GitHub-data-driven visual assets."""
from __future__ import annotations

import datetime as dt
import json
import math
import urllib.request
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
PROFILE = ROOT / "profile"
FONTS_DIR = ASSETS / "fonts"
BANNER_SRC = ASSETS / "banner.png"
BANNER_OUT = ASSETS / "banner.gif"
INTRO_OUT = ASSETS / "intro-typewriter.gif"
TERMINAL_OUT = ASSETS / "terminal-note.gif"
TOOLBOX_OUT = ASSETS / "toolbox-terminal.gif"
FOOTER_OUT = ASSETS / "footer-endcap.gif"
WAVE_OUT = ASSETS / "wave-divider.png"
CONTRIBUTIONS_OUT = PROFILE / "contributions.gif"
ACTIVITY_OUT = PROFILE / "activity-overview-animated.gif"
STATS_OUT = PROFILE / "github-stats.gif"
ACHIEVEMENTS_DIR = PROFILE / "achievements"

BG = (10, 11, 13)
PANEL = (16, 17, 19)
CARD_ALT = (21, 22, 25)
CREAM = (242, 221, 194)
PALE = (204, 192, 177)
ORANGE = (235, 91, 31)
AMBER = (255, 168, 96)
RUST = (143, 58, 31)
GRID = (72, 52, 40)
MUTED = (142, 131, 120)
ORANGE_LEVELS = [(29, 24, 20), (91, 43, 24), (153, 61, 25), (211, 83, 27), (255, 126, 55)]


def mono_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        FONTS_DIR / ("DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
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


def sans_font(size: int, bold: bool = False, black: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    lato_name = "Lato-Black.ttf" if black else ("Lato-Bold.ttf" if bold else "Lato-Regular.ttf")
    candidates = [
        FONTS_DIR / lato_name,
        FONTS_DIR / ("Lato-Bold.ttf" if (bold or black) else "Lato-Regular.ttf"),
        Path("/usr/share/fonts/truetype/lato") / lato_name,
        Path("C:/Windows/Fonts/segoeuib.ttf" if (bold or black) else "C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if (bold or black) else "C:/Windows/Fonts/arial.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            try:
                return ImageFont.truetype(str(candidate), size)
            except OSError:
                continue
    return mono_font(size, bold=(bold or black))


def draw_spaced_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    typeface: ImageFont.ImageFont,
    fill: tuple[int, int, int],
    tracking: float = 1.4,
) -> float:
    x, y = float(xy[0]), float(xy[1])
    for idx, ch in enumerate(text):
        draw.text((x, y), ch, font=typeface, fill=fill)
        advance = draw.textlength(ch, font=typeface)
        x += advance + (tracking if idx < len(text) - 1 else 0.0)
    return x - float(xy[0])


def spaced_text_width(
    draw: ImageDraw.ImageDraw,
    text: str,
    typeface: ImageFont.ImageFont,
    tracking: float = 1.4,
) -> float:
    if not text:
        return 0.0
    total = sum(draw.textlength(ch, font=typeface) for ch in text)
    return total + tracking * max(0, len(text) - 1)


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
    width, height = 1120, 78
    phrase = "Build systems. Understand behaviour. Make it useful."
    typeface = sans_font(26, bold=True)
    frames: list[Image.Image] = []
    reveal = list(range(0, len(phrase) + 1, 2))
    if reveal[-1] != len(phrase):
        reveal.append(len(phrase))
    for visible in reveal:
        frame = Image.new("RGB", (width, height), BG)
        draw = ImageDraw.Draw(frame)
        w_drawn = draw_spaced_text(draw, (30, 18), phrase[:visible], typeface, CREAM, tracking=1.1)
        draw.line((30, 62, width - 30, 62), fill=GRID, width=1)
        progress = int((width - 60) * visible / len(phrase))
        draw.line((30, 62, 30 + progress, 62), fill=ORANGE, width=2)
        if visible < len(phrase):
            cursor_x = int(34 + w_drawn)
            draw.rectangle((cursor_x, 21, cursor_x + 3, 48), fill=ORANGE)
        frames.append(frame)
    for blink in range(4):
        frame = Image.new("RGB", (width, height), BG)
        draw = ImageDraw.Draw(frame)
        w_drawn = draw_spaced_text(draw, (30, 18), phrase, typeface, CREAM, tracking=1.1)
        draw.line((30, 62, width - 30, 62), fill=ORANGE, width=2)
        if blink % 2 == 0:
            cursor_x = int(34 + w_drawn)
            draw.rectangle((cursor_x, 21, cursor_x + 3, 48), fill=ORANGE)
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


def _wrap_for_pixel_width(
    draw: ImageDraw.ImageDraw,
    text: str,
    typeface: ImageFont.ImageFont,
    max_width: int,
    tracking: float = 0.8,
) -> list[str]:
    words = str(text or "").split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and spaced_text_width(draw, candidate, typeface, tracking=tracking) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def build_terminal_animation(quote: str, output_path: Path | None = None) -> None:
    destination = output_path or TERMINAL_OUT
    width, height = 1120, 178
    outer = (17, 16, 15)
    panel = (13, 14, 16)
    border = (91, 54, 36)
    command_font, output_font, tiny_font = mono_font(16, True), sans_font(17, bold=False), mono_font(11, True)
    command = "cat /dev/notes"
    output_lines = _wrap_for_pixel_width(ImageDraw.Draw(Image.new("RGB", (1, 1))), quote, output_font, 1040, tracking=0.8)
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
        draw_spaced_text(d, (width - 275, 18), "K1LLBYT3  /  DAILY NOTE", tiny_font, PALE, tracking=1.2)
        draw_spaced_text(d, (26, 56), "k1llbyt3@dev:~$", command_font, CREAM, tracking=0.8)
        draw_spaced_text(d, (204, 56), command, command_font, ORANGE, tracking=0.8)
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
        w1 = draw_spaced_text(d, (26, 94), first_visible, output_font, CREAM, tracking=0.8)
        w2 = 0.0
        if len(output_lines) > 1:
            w2 = draw_spaced_text(d, (26, 122), second_visible, output_font, CREAM, tracking=0.8)
        cursor_y = 96 if visible <= len(first_line) else 124
        cursor_w = w1 if visible <= len(first_line) else w2
        cursor_x = int(30 + cursor_w)
        if visible < len(full_text):
            d.rounded_rectangle((cursor_x + 2, cursor_y, cursor_x + 9, cursor_y + 18), radius=1, fill=ORANGE)
        draw_spaced_text(d, (26, 152), "// keep the work inspectable", tiny_font, MUTED, tracking=1.0)
        frames.append(frame)
    for blink in range(6):
        frame, d = base_frame()
        w1 = draw_spaced_text(d, (26, 94), output_lines[0], output_font, CREAM, tracking=0.8)
        w2 = 0.0
        if len(output_lines) > 1:
            w2 = draw_spaced_text(d, (26, 122), output_lines[1], output_font, CREAM, tracking=0.8)
        y = 124 if len(output_lines) > 1 else 96
        x = int(30 + (w2 if len(output_lines) > 1 else w1))
        if blink % 2 == 0:
            d.rounded_rectangle((x + 2, y, x + 9, y + 18), radius=1, fill=ORANGE)
        draw_spaced_text(d, (26, 152), "// keep the work inspectable", tiny_font, MUTED, tracking=1.0)
        frames.append(frame)
    destination.parent.mkdir(parents=True, exist_ok=True)
    durations = [60] * len(steps) + [460, 460, 460, 460, 460, 700]
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True, disposal=2)


def build_toolbox_animation(output_path: Path | None = None) -> None:
    destination = output_path or TOOLBOX_OUT
    width, height = 1120, 328
    outer = (17, 16, 15)
    panel = (13, 14, 16)
    border = (91, 54, 36)

    f_cmd = mono_font(15, True)
    f_cat = mono_font(13, True)
    f_pill = sans_font(13, bold=True)
    f_tiny = mono_font(11, True)

    sections = [
        ("languages", ["Python", "TypeScript", "JavaScript", "Java", "SQL"]),
        ("applications", ["Next.js", "React", "FastAPI", "Android", "REST APIs"]),
        ("data-ai", ["RAG & Retrieval", "Document OCR", "Computer Vision", "Model Eval"]),
        ("engineering", ["PostgreSQL", "SQLite", "Prisma", "App Security", "CI Automation"]),
    ]

    command = "stack --list"
    frames: list[Image.Image] = []
    durations: list[int] = []

    def draw_shell(cmd_visible: str, cursor_on: bool = True, status_text: str = "RUNNING") -> tuple[Image.Image, ImageDraw.ImageDraw]:
        frame = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(frame)
        d.rounded_rectangle((1, 1, width - 2, height - 2), radius=12, fill=outer, outline=border, width=1)
        d.rounded_rectangle((7, 7, width - 8, height - 8), radius=8, fill=panel, outline=(48, 37, 29), width=1)
        d.line((8, 42, width - 9, 42), fill=border, width=1)
        for index, color in enumerate((RUST, ORANGE, CREAM)):
            x = 24 + index * 18
            d.ellipse((x, 19, x + 9, 28), fill=color)
        draw_spaced_text(d, (width - 335, 17), f"K1LLBYT3  ·  {status_text}", f_tiny, ORANGE if status_text == "READY" else PALE, tracking=1.3)
        w_prompt = draw_spaced_text(d, (26, 54), "k1llbyt3@dev:~$", f_cmd, CREAM, tracking=0.9)
        w_cmd = draw_spaced_text(d, (36 + w_prompt, 54), cmd_visible, f_cmd, ORANGE, tracking=0.9)
        if cursor_on and len(cmd_visible) < len(command):
            cx = int(40 + w_prompt + w_cmd)
            d.rectangle((cx, 55, cx + 9, 73), fill=ORANGE)
        return frame, d

    # Phase 1: type `stack --list` one character at a time
    for step in range(0, len(command) + 1):
        frame, _ = draw_shell(command[:step], cursor_on=True, status_text="RUNNING")
        frames.append(frame)
        durations.append(55 if step < len(command) else 140)

    # Phase 2: reveal each stack category row sequentially
    for visible_rows in range(1, len(sections) + 1):
        frame, d = draw_shell(command, cursor_on=False, status_text="LOADING")
        for r_idx in range(visible_rows):
            cat_name, items = sections[r_idx]
            ry = 94 + r_idx * 52
            is_new = r_idx == visible_rows - 1
            d.rounded_rectangle(
                (24, ry - 4, width - 24, ry + 36),
                radius=8,
                fill=(26, 23, 21) if is_new else CARD_ALT,
                outline=ORANGE if is_new else (48, 37, 29),
                width=1,
            )
            draw_spaced_text(d, (38, ry + 8), f"$ {cat_name}", f_cat, AMBER if is_new else ORANGE, tracking=1.1)
            px = 230.0
            for item in items:
                tw = spaced_text_width(d, item, f_pill, tracking=0.9)
                pw = int(tw + 26)
                d.rounded_rectangle((int(px), ry + 2, int(px) + pw, ry + 30), radius=6, fill=(28, 22, 18), outline=RUST, width=1)
                draw_spaced_text(d, (px + 13, ry + 8), item, f_pill, CREAM, tracking=0.9)
                px += pw + 12
        frames.append(frame)
        durations.append(160)

    # Phase 3: smooth active row scan across all 4 rows with blinking cursor
    for pulse_idx in range(8):
        active_row = pulse_idx % len(sections)
        frame, d = draw_shell(command, cursor_on=False, status_text="READY")
        for r_idx, (cat_name, items) in enumerate(sections):
            ry = 94 + r_idx * 52
            is_hi = r_idx == active_row
            d.rounded_rectangle(
                (24, ry - 4, width - 24, ry + 36),
                radius=8,
                fill=(28, 24, 21) if is_hi else CARD_ALT,
                outline=ORANGE if is_hi else (48, 37, 29),
                width=1,
            )
            draw_spaced_text(d, (38, ry + 8), f"$ {cat_name}", f_cat, AMBER if is_hi else ORANGE, tracking=1.1)
            px = 230.0
            for item in items:
                tw = spaced_text_width(d, item, f_pill, tracking=0.9)
                pw = int(tw + 26)
                d.rounded_rectangle(
                    (int(px), ry + 2, int(px) + pw, ry + 30),
                    radius=6,
                    fill=(38, 27, 20) if is_hi else (28, 22, 18),
                    outline=ORANGE if is_hi else RUST,
                    width=1,
                )
                draw_spaced_text(d, (px + 13, ry + 8), item, f_pill, CREAM, tracking=0.9)
                px += pw + 12
        if pulse_idx % 2 == 0:
            d.rectangle((345, 55, 354, 73), fill=ORANGE)
        frames.append(frame)
        durations.append(480)

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True, disposal=2)


def build_footer_animation(background_path: Path | None = None, output_path: Path | None = None) -> None:
    """Visibly animate `exit` typing character-by-character, blinking cursor, and warm underline sweep on footer-endcap.png."""
    source = background_path or (ASSETS / "footer-endcap.png")
    destination = output_path or FOOTER_OUT
    base = Image.open(source).convert("RGB")
    target_w, target_h = 1120, 264
    base = base.resize((target_w, target_h), Image.Resampling.LANCZOS)
    width, height = base.size
    sx, sy = width / 2172.0, height / 512.0

    # Clean dark slate patch from right of `exit`
    clean_patch = base.crop((int(420 * sx), int(270 * sy), int(560 * sx), int(306 * sy)))

    # Exact pixel x-runs in 2172x512 for `e`, `x`, `i`, `t` and trailing orange cursor block:
    # e=(332..342), x=(345..355), i=(360..369), t=(372..381), cursor=(391..398)
    char_cutoffs = [
        int(330 * sx),  # 0 chars typed (just cursor at 332)
        int(344 * sx),  # "e"
        int(358 * sx),  # "ex"
        int(371 * sx),  # "exi"
        int(384 * sx),  # "exit"
    ]
    exit_x0 = int(330 * sx)
    exit_y0 = int(274 * sy)
    exit_y1 = int(305 * sy)
    full_exit_x1 = int(404 * sx)
    cursor_w = max(6, int(9 * sx))

    line_start = int(width * 0.055)
    line_end = int(width * 0.16)
    line_y = int(height * 0.435)

    shared_palette = base.quantize(colors=96, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    frames: list[Image.Image] = []
    durations: list[int] = []
    frame_count = 40

    for index in range(frame_count):
        phase = index / frame_count
        travel = 0.5 - 0.5 * math.cos(2 * math.pi * phase)
        head_x = int(line_start + (line_end - line_start) * travel)

        frame = base.convert("RGBA")

        # Frames 0..14: pause on empty prompt (0..4), then type e, x, i, t (5..14)
        if index < 15:
            mask_box = (exit_x0, exit_y0, full_exit_x1, exit_y1)
            frame.paste(clean_patch.resize((mask_box[2] - mask_box[0], mask_box[3] - mask_box[1])).convert("RGBA"), mask_box[:2])
            if index < 5:
                char_stage = 0
                show_cursor = (index % 2 == 0)
            else:
                char_stage = min(4, (index - 3) // 2)
                show_cursor = True
            rx = char_cutoffs[char_stage]
            if rx > exit_x0:
                frame.paste(base.crop((exit_x0, exit_y0, rx, exit_y1)).convert("RGBA"), (exit_x0, exit_y0))
            if show_cursor:
                cd = ImageDraw.Draw(frame)
                cx = int(391 * sx) if char_stage == 4 else (rx + 3)
                cd.rectangle((cx, int(278 * sy), cx + cursor_w, int(301 * sy)), fill=(235, 91, 31, 255))
            durations.append(120 if index < 5 else 110)
        else:
            # Frames 15..39: hold complete `exit` while blinking cursor and sweeping underline ember
            if index % 4 in (2, 3):
                c_box = (int(389 * sx), int(275 * sy), full_exit_x1, exit_y1)
                frame.paste(clean_patch.resize((c_box[2] - c_box[0], c_box[3] - c_box[1])).convert("RGBA"), c_box[:2])
            durations.append(95)

        # Warm light sweep along the orange rule under "Thanks for stopping by."
        light = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(light)
        tail_x = max(line_start, head_x - 28)
        lead_x = min(line_end, head_x + 6)
        draw.line((tail_x, line_y, lead_x, line_y), fill=(235, 91, 31, 175), width=10)
        draw.ellipse((head_x - 5, line_y - 5, head_x + 5, line_y + 5), fill=(255, 190, 130, 215))
        light = light.filter(ImageFilter.GaussianBlur(5.0))
        frame = Image.alpha_composite(frame, light)

        glint = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glint)
        gd.line((max(line_start, head_x - 8), line_y, min(line_end, head_x + 2), line_y), fill=(255, 226, 196, 230), width=2)
        frame = Image.alpha_composite(frame, glint)

        frames.append(frame.convert("RGB").quantize(palette=shared_palette, dither=Image.Dither.NONE))

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True, disposal=1)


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
    destination = output_path or CONTRIBUTIONS_OUT
    width, height = 1120, 356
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
    x0, y0, step, cell = 132, 162, 18, 14
    cells: list[tuple[int, int, int, int, tuple[int, int, int], bool]] = []
    week_totals: list[int] = [0] * weeks
    cursor = grid_start
    while cursor <= grid_end:
        week = (cursor - grid_start).days // 7
        row = (cursor.weekday() + 1) % 7
        count, level = values.get(cursor, (0, 0)) if start_date <= cursor <= end_date else (0, 0)
        if 0 <= week < weeks:
            week_totals[week] += count
        x, y = x0 + week * step, y0 + row * step
        cells.append((week, row, x, y, ORANGE_LEVELS[level if count else 0], count > 0))
        cursor += dt.timedelta(days=1)

    max_week_total = max(week_totals) if any(week_totals) else 1
    frame_count = 84 if has_activity else 1
    frames: list[Image.Image] = []
    f_title = sans_font(15, bold=True)
    f_sub = mono_font(11, False)
    f_stat_num = sans_font(28, black=True)
    f_stat_val = sans_font(15, bold=True)
    f_axis = mono_font(11, True)
    f_legend = sans_font(11, bold=True)

    for frame_index in range(frame_count):
        canvas = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, fill=PANEL, outline=GRID, width=1)
        draw_spaced_text(d, (30, 18), "CONTRIBUTIONS  ·  365 DAYS", f_title, CREAM, tracking=1.6)
        date_range = f"{start_date:%d %b %Y}  —  {end_date:%d %b %Y}".upper()
        dr_w = spaced_text_width(d, date_range, f_sub, tracking=1.1)
        draw_spaced_text(d, (width - 30 - dr_w, 21), date_range, f_sub, PALE, tracking=1.1)
        d.line((30, 50, width - 30, 50), fill=GRID, width=1)

        if has_source:
            draw_spaced_text(d, (30, 62), f"{total:,}", f_stat_num, ORANGE, tracking=1.5)
            draw_spaced_text(d, (30, 98), "TOTAL CONTRIBUTIONS", f_sub, PALE, tracking=1.2)
            draw_spaced_text(d, (330, 72), f"{active_days:,} ACTIVE DAYS", f_stat_val, CREAM, tracking=1.3)
            draw_spaced_text(d, (330, 98), "CONSISTENCY WINDOW", f_sub, MUTED, tracking=1.2)
            draw_spaced_text(d, (640, 72), f"BEST DAY: {best_count:,}", f_stat_val, CREAM, tracking=1.3)
            best_str = best_date.strftime("%d %b %Y").upper() if best_count else "—"
            draw_spaced_text(d, (640, 98), best_str, f_sub, PALE, tracking=1.2)
        else:
            draw_spaced_text(d, (30, 76), "Your GitHub days, one square at a time.", f_stat_val, CREAM, tracking=1.1)

        prev_month = None
        cursor = grid_start
        while cursor <= grid_end:
            if cursor.month != prev_month and cursor >= start_date:
                week = (cursor - grid_start).days // 7
                draw_spaced_text(d, (x0 + week * step, 138), cursor.strftime("%b").upper(), f_axis, PALE, tracking=1.1)
                prev_month = cursor.month
            cursor += dt.timedelta(days=1)

        for weekday, label in ((1, "MON"), (3, "WED"), (5, "FRI")):
            row = (weekday + 1) % 7
            draw_spaced_text(d, (78, y0 + row * step + 1), label, f_axis, PALE, tracking=1.2)

        phase = (frame_index / frame_count) * weeks if has_activity else 0.0
        if has_activity:
            glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            gx = x0 + phase * step + cell / 2
            gd.rounded_rectangle((gx - 24, y0 - 8, gx + 24, y0 + 7 * step - 2), radius=12, fill=(255, 103, 38, 92))
            glow = glow.filter(ImageFilter.GaussianBlur(12))
            canvas = Image.alpha_composite(canvas.convert("RGBA"), glow).convert("RGB")
            d = ImageDraw.Draw(canvas)

        for week, row, x, y, color, active in cells:
            d.rounded_rectangle((x, y, x + cell, y + cell), radius=3, fill=color)
            if active and has_activity:
                wave_offset = math.sin(row * 0.55) * 0.85
                distance = abs((week + 0.5 + wave_offset) - phase)
                distance = min(distance, weeks - distance)
                strength = max(0.0, 1.0 - distance / 3.5)
                if strength > 0:
                    hot = (255, 202, 148)
                    blend = 0.25 + strength * 0.75
                    lit = tuple(round(color[k] * (1 - blend) + hot[k] * blend) for k in range(3))
                    pad = 1 if strength < 0.5 else 2
                    d.rounded_rectangle(
                        (x - pad, y - pad, x + cell + pad, y + cell + pad),
                        radius=4,
                        fill=lit,
                        outline=CREAM if strength > 0.78 else None,
                        width=1,
                    )

        bar_base_y = y0 + 7 * step + 14
        for week_idx, wt in enumerate(week_totals):
            bx = x0 + week_idx * step + 2
            bar_h = max(2, int(12 * (wt / max_week_total))) if wt > 0 else 2
            dist = abs((week_idx + 0.5) - phase)
            dist = min(dist, weeks - dist)
            lit_bar = has_activity and dist < 2.5 and wt > 0
            bar_color = AMBER if lit_bar else (ORANGE if wt > 0 else (36, 30, 25))
            d.rounded_rectangle((bx, bar_base_y + (12 - bar_h), bx + cell - 4, bar_base_y + 12), radius=1, fill=bar_color)

        if has_activity:
            beam_x = int(x0 + phase * step)
            d.line((beam_x, y0 - 8, beam_x, bar_base_y + 12), fill=(255, 140, 74), width=1)

        legend_y = 324
        draw_spaced_text(d, (x0, legend_y), "QUIET", f_legend, PALE, tracking=1.2)
        for idx, color in enumerate(ORANGE_LEVELS):
            d.rounded_rectangle((x0 + 62 + idx * 21, legend_y - 3, x0 + 77 + idx * 21, legend_y + 11), radius=3, fill=color)
        draw_spaced_text(d, (x0 + 62 + 5 * 21 + 12, legend_y), "BUSY", f_legend, PALE, tracking=1.2)
        footer_tag = "PUBLIC GITHUB GRAPHQL DATA"
        ft_w = spaced_text_width(d, footer_tag, f_sub, tracking=1.1)
        draw_spaced_text(d, (width - 30 - ft_w, legend_y), footer_tag, f_sub, MUTED, tracking=1.1)
        frames.append(canvas)

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        destination,
        save_all=True,
        append_images=frames[1:],
        duration=88 if has_activity else 1000,
        loop=0,
        optimize=True,
        disposal=2,
    )


def build_activity_overview(data: dict[str, Any], output_path: Path | None = None) -> None:
    destination = output_path or ACTIVITY_OUT
    width, height = 760, 392
    canvas = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, fill=PANEL, outline=GRID, width=1)

    f_title = sans_font(15, bold=True)
    f_sub = mono_font(11, False)
    f_label = sans_font(12, bold=True)
    f_pct = sans_font(20, black=True)
    draw_spaced_text(d, (28, 20), "ACTIVITY OVERVIEW", f_title, CREAM, tracking=1.6)
    py_w = spaced_text_width(d, "PAST YEAR", f_sub, tracking=1.2)
    draw_spaced_text(d, (width - 28 - py_w, 22), "PAST YEAR", f_sub, PALE, tracking=1.2)
    d.line((28, 48, width - 28, 48), fill=GRID, width=1)

    raw_counts = data.get("counts") or data
    keys = ("code_review", "commits", "issues", "pull_requests")
    counts = {key: max(0, int(raw_counts.get(key, 0) or 0)) for key in keys}
    total = sum(counts.values())
    has_data = total > 0

    cx, cy, arm = width // 2, 218, 100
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
            pw = spaced_text_width(d, percentage, f_pct, tracking=1.2)
            lw = spaced_text_width(d, label, f_label, tracking=1.3)
            cw = spaced_text_width(d, count_text, f_sub, tracking=1.1)
            if align == "right":
                draw_spaced_text(d, (x + max_width - pw, y), percentage, f_pct, CREAM, tracking=1.2)
                draw_spaced_text(d, (x + max_width - lw, y + 25), label, f_label, PALE, tracking=1.3)
                draw_spaced_text(d, (x + max_width - cw, y + 42), count_text, f_sub, ORANGE, tracking=1.1)
            elif align == "center":
                draw_spaced_text(d, (x + (max_width - pw) / 2, y), percentage, f_pct, CREAM, tracking=1.2)
                draw_spaced_text(d, (x + (max_width - lw) / 2, y + 25), label, f_label, PALE, tracking=1.3)
                draw_spaced_text(d, (x + (max_width - cw) / 2, y + 42), count_text, f_sub, ORANGE, tracking=1.1)
            else:
                draw_spaced_text(d, (x, y), percentage, f_pct, CREAM, tracking=1.2)
                draw_spaced_text(d, (x, y + 25), label, f_label, PALE, tracking=1.3)
                draw_spaced_text(d, (x, y + 42), count_text, f_sub, ORANGE, tracking=1.1)
        else:
            lw = spaced_text_width(d, label, f_label, tracking=1.3)
            if align == "right":
                draw_spaced_text(d, (x + max_width - lw, y + 8), label, f_label, PALE, tracking=1.3)
            elif align == "center":
                draw_spaced_text(d, (x + (max_width - lw) / 2, y + 8), label, f_label, PALE, tracking=1.3)
            else:
                draw_spaced_text(d, (x, y + 8), label, f_label, PALE, tracking=1.3)

    draw_label("code_review", (cx - 100, 56, 200, 56), "center")
    draw_label("commits", (64, cy - 30, 190, 60), "right")
    draw_label("issues", (506, cy - 30, 190, 60), "left")
    draw_label("pull_requests", (cx - 110, 326, 220, 56), "center")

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
    destination = output_path or STATS_OUT
    width, height = 1120, 218
    f_title = sans_font(15, bold=True)
    f_sub = mono_font(12, False)
    f_num = sans_font(30, black=True)
    f_lbl = sans_font(11, bold=True)
    f_pill = mono_font(12, True)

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
    draw_spaced_text(d, (28, 18), "GITHUB STATS  ·  LIVE TELEMETRY", f_title, CREAM, tracking=1.6)
    handle = f"@{stats.get('username') or 'k1llbyt3'}"
    hw = spaced_text_width(d, handle, f_sub, tracking=1.2)
    draw_spaced_text(d, (width - 28 - hw, 20), handle, f_sub, ORANGE, tracking=1.2)
    d.line((28, 48, width - 28, 48), fill=GRID, width=1)

    col_w = (width - 56) // len(metrics)
    for idx, (label, value) in enumerate(metrics):
        bx = 28 + idx * col_w
        d.rounded_rectangle((bx + 4, 60, bx + col_w - 8, 150), radius=8, fill=CARD_ALT, outline=(52, 39, 30), width=1)
        draw_spaced_text(d, (bx + 18, 72), value, f_num, ORANGE if idx in (0, 2) else CREAM, tracking=1.5)
        draw_spaced_text(d, (bx + 18, 118), label, f_lbl, PALE, tracking=1.2)

    draw_spaced_text(d, (28, 172), "PRIMARY STACK:", f_lbl, PALE, tracking=1.3)
    px = 185.0
    for lang in top_langs[:5]:
        pill_text = str(lang).upper()
        tw = spaced_text_width(d, pill_text, f_pill, tracking=1.2)
        pw = int(tw + 24)
        d.rounded_rectangle((int(px), 166, int(px) + pw, 191), radius=6, fill=(32, 24, 19), outline=RUST, width=1)
        draw_spaced_text(d, (px + 12, 171), pill_text, f_pill, CREAM, tracking=1.2)
        px += pw + 14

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


def build_achievement_cards(badges: list[dict[str, str]], output_dir: Path | None = None) -> list[Path]:
    """Render themed charcoal/cream/burnt-orange achievement cards from confirmed GitHub badges."""
    directory = output_dir or ACHIEVEMENTS_DIR
    directory.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    f_name = sans_font(15, bold=True)
    f_tier = mono_font(11, True)

    for index, badge in enumerate(badges, start=1):
        width, height = 224, 178
        name = str(badge.get("name") or badge.get("slug") or "Achievement").strip()
        tier = str(badge.get("tier") or "EARNED").strip().upper()
        img_url = str(badge.get("url") or "").strip()

        card = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((1, 1, width - 2, height - 2), radius=10, fill=PANEL, outline=GRID, width=1)
        d.line((18, height - 4, width - 18, height - 4), fill=ORANGE, width=2)

        badge_img: Image.Image | None = None
        if img_url.startswith("https://"):
            try:
                req = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0 k1llbyt3-profile/4.0"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    raw = resp.read()
                badge_img = Image.open(BytesIO(raw)).convert("RGBA")
                badge_img.thumbnail((68, 68), Image.Resampling.LANCZOS)
            except Exception:
                badge_img = None

        cx, cy = width // 2, 54
        d.ellipse((cx - 38, cy - 38, cx + 38, cy + 38), fill=CARD_ALT, outline=RUST, width=2)
        if badge_img is not None:
            bx = cx - badge_img.width // 2
            by = cy - badge_img.height // 2
            card.paste(badge_img, (bx, by), badge_img)
        else:
            draw_spaced_text(d, (cx - 8, cy - 9), "★", f_name, ORANGE, tracking=1.0)

        label = _fit_text(d, name.upper(), f_name, width - 24, tracking=1.2)
        lw = spaced_text_width(d, label, f_name, tracking=1.2)
        draw_spaced_text(d, ((width - lw) / 2, 106), label, f_name, CREAM, tracking=1.2)

        tw = spaced_text_width(d, tier, f_tier, tracking=1.3)
        pill_w = int(tw + 20)
        px0 = (width - pill_w) // 2
        d.rounded_rectangle((px0, 136, px0 + pill_w, 158), radius=5, fill=(32, 24, 19), outline=RUST, width=1)
        draw_spaced_text(d, (px0 + 10, 141), tier, f_tier, AMBER, tracking=1.3)

        out_path = directory / f"badge-{index:02d}.png"
        card.save(out_path, optimize=True)
        outputs.append(out_path)

    for stale in directory.glob("badge-*.png"):
        if stale not in outputs:
            try:
                stale.unlink()
            except OSError:
                pass
    return outputs


def _fit_text(draw: ImageDraw.ImageDraw, text: str, typeface: ImageFont.ImageFont, max_width: int, tracking: float = 1.0) -> str:
    value = " ".join(str(text or "").split())
    if not value:
        return ""
    while value and spaced_text_width(draw, value, typeface, tracking=tracking) > max_width:
        value = value[:-2].rstrip() + "…"
    return value


def build_repository_cards(repositories: list[dict[str, Any]], output_dir: Path | None = None) -> list[Path]:
    directory = output_dir or (PROFILE / "repositories")
    directory.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    for index, repo in enumerate(repositories[:6], start=1):
        width, height = 560, 224
        name = str(repo.get("name") or "Repository")
        desc_raw = str(repo.get("description") or "No description provided.").strip()
        language = str(repo.get("language") or "CODE")
        stars = int(repo.get("stars") or 0)
        forks = int(repo.get("forks") or 0)
        is_fork = bool(repo.get("fork"))

        f_kicker = mono_font(12, True)
        f_title = sans_font(26, black=True)
        f_desc = sans_font(15, bold=False)
        f_meta = mono_font(13, True)

        base = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(base)
        d.rounded_rectangle((1, 1, width - 2, height - 2), radius=12, fill=PANEL, outline=GRID, width=1)

        kicker = f"{index:02d}  ·  PINNED BUILD" + ("  ·  FORK" if is_fork else "")
        draw_spaced_text(d, (28, 20), kicker, f_kicker, ORANGE, tracking=1.3)
        fitted_name = _fit_text(d, name, f_title, width - 56, tracking=1.3)
        draw_spaced_text(d, (28, 46), fitted_name, f_title, CREAM, tracking=1.3)

        desc_lines = _wrap_for_pixel_width(d, desc_raw, f_desc, width - 56, tracking=0.7)[:2]
        if len(desc_lines) == 2 and spaced_text_width(d, desc_lines[1], f_desc, tracking=0.7) > width - 56:
            desc_lines[1] = _fit_text(d, desc_lines[1], f_desc, width - 56, tracking=0.7)
        for line_idx, line in enumerate(desc_lines):
            draw_spaced_text(d, (28, 90 + line_idx * 24), line, f_desc, PALE, tracking=0.7)

        d.line((28, 152, width - 28, 152), fill=GRID, width=1)
        stats_line = f"★ {stars}     FORKS {forks}     {language.upper()}"
        draw_spaced_text(d, (28, 170), stats_line, f_meta, CREAM, tracking=1.2)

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
    build_toolbox_animation()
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
    achievements = (
        json.loads((PROFILE / "achievements.json").read_text(encoding="utf-8"))
        if (PROFILE / "achievements.json").exists()
        else {}
    )
    build_achievement_cards(achievements.get("badges") or [])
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

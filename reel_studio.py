"""Split-screen Recording Studio: live-typing Dark+ code editor + live 3D Moon Galaxy."""

from __future__ import annotations

import argparse
import ctypes
import math
import os
import re
import subprocess
import time
from pathlib import Path

import numpy as np
import pygame

import moon_galaxy as mg

# -------- SETTINGS --------
SOURCE_FILE = Path(__file__).resolve().parent / "moon_galaxy.py"
TYPE_SPEED = 220.0        # characters per second
SIDE_W, SIDE_H = 1880, 980
VERT_W, VERT_H = 580, 1000
TOP_H = 560
BOT_H = VERT_H - TOP_H
FONT_SIZE = 15
# --------------------------

# VS Code Dark+ palette
ED_BG = (30, 30, 30)
ED_BAR = (24, 24, 24)
ED_GUTTER = (37, 37, 38)
ED_ACTIVE = (42, 45, 50)
ED_DIVIDER = (45, 45, 48)
ED_STATUS = (0, 122, 204)
ED_LINENO = (133, 133, 133)
ED_LINENO_ACT = (204, 204, 204)
ED_CURSOR = (180, 225, 255)

COL_DEFAULT = (212, 212, 212)
COL_COMMENT = (106, 153, 85)
COL_STRING = (206, 145, 120)
COL_CTRL = (197, 134, 192)
COL_KW = (86, 156, 214)
COL_FUNC = (220, 220, 170)
COL_NUM = (181, 206, 168)

_TOKEN_RE = re.compile(
    r'(#.*$)'
    r'|(f?(?:"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'))'
    r'|(\b\d+(?:\.\d+)?\b)'
    r'|(\b[A-Za-z_][A-Za-z0-9_]*\b)'
)
_CTRL_WORDS = {
    "import", "from", "def", "return", "if", "elif", "else", "for", "in",
    "while", "try", "finally", "except", "as", "with", "raise", "break", "continue",
}
_KW_WORDS = {
    "True", "False", "None", "and", "or", "not", "is", "lambda", "class",
    "int", "float", "str", "bool", "list", "dict", "tuple", "set",
    "len", "range", "min", "max", "sum", "abs", "sorted", "any", "all",
}


def _screen_size() -> tuple[int, int]:
    sw, sh = 1920, 1080
    if os.name == "nt":
        try:
            ctypes.windll.user32.SetProcessDPIAware()
            sw = int(ctypes.windll.user32.GetSystemMetrics(0)) or 1920
            sh = int(ctypes.windll.user32.GetSystemMetrics(1)) or 1080
        except Exception:
            pass
    return sw, sh


def _place_centered(win_w: int, win_h: int) -> None:
    if os.environ.get("SDL_VIDEODRIVER") == "dummy":
        return
    sw, sh = _screen_size()
    wx = max(0, (sw - win_w) // 2)
    wy = max(12, (sh - 44 - win_h) // 2)
    os.environ["SDL_VIDEO_WINDOW_POS"] = f"{wx},{wy}"


def _load_code_font(size: int) -> pygame.font.Font:
    for name in ("cascadiamono", "consolas", "dejavusansmono", "monospace"):
        matched = pygame.font.match_font(name)
        if matched:
            return pygame.font.Font(matched, size)
    return pygame.font.SysFont("monospace", size)


def _tokenize_line(line: str) -> list[tuple[str, tuple[int, int, int]]]:
    tokens: list[tuple[str, tuple[int, int, int]]] = []
    pos = 0
    prev_word = ""
    for m in _TOKEN_RE.finditer(line):
        if m.start() > pos:
            tokens.append((line[pos:m.start()], COL_DEFAULT))
        text = m.group(0)
        if m.group(1):
            col = COL_COMMENT
        elif m.group(2):
            col = COL_STRING
        elif m.group(3):
            col = COL_NUM
        else:
            if text in _CTRL_WORDS:
                col = COL_CTRL
            elif text in _KW_WORDS:
                col = COL_KW
            elif prev_word == "def":
                col = COL_FUNC
            else:
                col = COL_DEFAULT
            prev_word = text
        tokens.append((text, col))
        pos = m.end()
    if pos < len(line):
        tokens.append((line[pos:], COL_DEFAULT))
    return tokens


def _visible_state(lines: list[str], char_budget: int) -> tuple[int, int]:
    """Return (active_line_idx, visible_chars_on_active_line)."""
    rem = max(0, char_budget)
    for idx, line in enumerate(lines):
        step = len(line) + 1
        if rem <= len(line):
            return idx, rem
        rem -= step
    last = max(0, len(lines) - 1)
    return last, len(lines[last]) if lines else 0


def _draw_editor(
    surf: pygame.Surface,
    lines: list[str],
    tokenized: list[list[tuple[str, tuple[int, int, int]]]],
    code_font: pygame.font.Font,
    ui_font: pygame.font.Font,
    char_budget: int,
    scroll_y: float,
    t: float,
    show_hud: bool,
    theme_name: str,
    speed: float,
    clean_ui: bool = False,
) -> float:
    ew, eh = surf.get_size()
    surf.fill(ED_BG)

    tab_h = 34
    status_h = 24
    gutter_w = 52
    line_h = code_font.get_linesize() + 2
    cw = code_font.size("M")[0]

    # Top title/tab bar with macOS-style dots + active filename tab
    pygame.draw.rect(surf, ED_BAR, (0, 0, ew, tab_h))
    for i, dot_col in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        pygame.draw.circle(surf, dot_col, (18 + i * 18, tab_h // 2), 5)

    tab_rect = pygame.Rect(74, 4, 175, tab_h - 4)
    pygame.draw.rect(surf, ED_BG, tab_rect, border_top_left_radius=6, border_top_right_radius=6)
    pygame.draw.rect(surf, (86, 156, 214), (tab_rect.x, tab_rect.y, tab_rect.w, 2))
    tab_lbl = ui_font.render(f"py  {SOURCE_FILE.name}", True, (230, 230, 235))
    surf.blit(tab_lbl, (tab_rect.x + 14, tab_rect.y + 7))

    # Code viewport & gutter
    view_top = tab_h + 6
    view_bottom = eh - status_h
    view_h = view_bottom - view_top
    pygame.draw.rect(surf, ED_GUTTER, (0, tab_h, gutter_w, eh - tab_h - status_h))

    active_idx, active_col = _visible_state(lines, char_budget)
    target_scroll = max(0.0, (active_idx + 1) * line_h - view_h * 0.66)
    new_scroll = scroll_y + (target_scroll - scroll_y) * 0.18

    clip_prev = surf.get_clip()
    surf.set_clip(pygame.Rect(0, tab_h, ew, eh - tab_h - status_h))

    first_row = max(0, int(new_scroll // line_h) - 1)
    max_rows = int(view_h // line_h) + 3
    end_row = min(active_idx + 1, first_row + max_rows)
    code_x = gutter_w + 14

    for idx in range(first_row, end_row):
        py = int(round(view_top + idx * line_h - new_scroll))
        if idx == active_idx:
            pygame.draw.rect(surf, ED_ACTIVE, (gutter_w, py, ew - gutter_w, line_h))

        lno_col = ED_LINENO_ACT if idx == active_idx else ED_LINENO
        lno_surf = code_font.render(f"{idx + 1:>3}", True, lno_col)
        surf.blit(lno_surf, (gutter_w - lno_surf.get_width() - 10, py + 1))

        # Render syntax-highlighted characters up to active_col on active_idx
        limit = active_col if idx == active_idx else len(lines[idx])
        cx = code_x
        drawn = 0
        for tok_text, tok_col in tokenized[idx]:
            if drawn >= limit:
                break
            chunk = tok_text[: max(0, limit - drawn)]
            drawn += len(chunk)
            if chunk:
                tok_surf = code_font.render(chunk, True, tok_col)
                surf.blit(tok_surf, (cx, py + 1))
                cx += tok_surf.get_width()

        if idx == active_idx and (int(t * 2.4) % 2 == 0):
            cur_x = code_x + active_col * cw
            pygame.draw.rect(surf, ED_CURSOR, (cur_x, py + 2, 2, line_h - 4))

    surf.set_clip(clip_prev)

    # VS Code bottom status bar
    pygame.draw.rect(surf, ED_STATUS, (0, eh - status_h, ew, status_h))
    left_status = (
        f"  Ln {active_idx + 1}, Col {active_col + 1}    Python"
        if ew < 700
        else f"  Ln {active_idx + 1}, Col {active_col + 1}    Python 3.15    Speed: {int(speed)} cps"
    )
    if clean_ui:
        right_status = f"{theme_name}  |  UTF-8  "
    elif show_hud:
        right_status = f"[R] Replay  [C] {theme_name}  [S] Layout  [Space] Pause  [Esc] Quit  "
    else:
        right_status = f"{theme_name}  |  [H] Controls  "
    ls = ui_font.render(left_status, True, (245, 250, 255))
    rs = ui_font.render(right_status, True, (235, 245, 255))
    surf.blit(ls, (6, eh - status_h + 4))
    surf.blit(rs, (ew - rs.get_width() - 8, eh - status_h + 4))
    return new_scroll


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Top-execution + bottom live-typing code Moon Galaxy.")
    parser.add_argument("--side", action="store_true", help="Start in side-by-side layout instead of top/bottom.")
    parser.add_argument("--theme", type=int, default=0, choices=(0, 1, 2), help="Color theme index (0..2).")
    parser.add_argument("--speed", type=float, default=TYPE_SPEED, help="Typing speed in chars/sec.")
    parser.add_argument("--frames", type=int, default=None, help="Stop after N frames.")
    parser.add_argument("--at", type=float, default=None, help="Render exact timestamp in seconds.")
    parser.add_argument("--snapshot", default=None, help="Save PNG snapshot and exit.")
    parser.add_argument("--export", default=None, help="Export clean H.264 MP4 video to PATH and exit.")
    parser.add_argument("--duration", type=float, default=18.0, help="Export video duration in seconds (default: 18.0).")
    args = parser.parse_args(argv)

    source_lines = SOURCE_FILE.read_text(encoding="utf-8").splitlines()
    tokenized = [_tokenize_line(line) for line in source_lines]
    total_chars = sum(len(l) + 1 for l in source_lines)

    vertical = not args.side
    win_w, win_h = (VERT_W, VERT_H) if vertical else (SIDE_W, SIDE_H)
    _place_centered(win_w, win_h)

    pygame.init()
    try:
        screen = pygame.display.set_mode((win_w, win_h))
        pygame.display.set_caption("Moon Galaxy — Live Code & Execution Studio")

        code_font = _load_code_font(13 if vertical else FONT_SIZE)
        ui_font = _load_code_font(12)
        quote_font = mg._load_italic_font(35)
        hud_font = pygame.font.SysFont("consolas,dejavusansmono", 13)

        moon_cloud, moon_rim, moon_phase = mg._build_moon_cloud(mg.MOON_PARTICLES)
        rng = np.random.default_rng(42)
        moon_delay = rng.uniform(0.0, 0.35, mg.MOON_PARTICLES).astype(np.float32)
        rings = mg._build_rings(mg.RING_PARTICLES)
        stars = (
            rng.integers(2, mg.W - 2, 180),
            rng.integers(2, mg.H - 2, 180),
            rng.uniform(0.35, 1.0, 180).astype(np.float32),
            rng.uniform(0.0, 2.0 * math.pi, 180).astype(np.float32),
        )
        sparks = (
            rng.uniform(30, mg.W - 30, 80).astype(np.float32),
            rng.uniform(0, mg.H, 80).astype(np.float32),
            rng.uniform(16.0, 40.0, 80).astype(np.float32),
            rng.uniform(0.5, 1.0, 80).astype(np.float32),
            rng.uniform(0.0, 2.0 * math.pi, 80).astype(np.float32),
        )
        heart_orbit = (
            rng.uniform(1.55, 2.52, 18).astype(np.float32),
            np.linspace(0.0, 2.0 * math.pi, 18, endpoint=False, dtype=np.float32),
            rng.uniform(6.0, 11.5, 18).astype(np.float32),
        )

        moon_surf = pygame.Surface((mg.W, mg.H))
        ed_surf = pygame.Surface((VERT_W if vertical else SIDE_W // 2, BOT_H if vertical else SIDE_H))

        theme_idx = args.theme
        speed = max(40.0, float(args.speed))
        show_hud = False
        paused = False
        elapsed = args.at if args.at is not None else 0.0
        scroll_y = 0.0
        clock = pygame.time.Clock()
        last_tick = time.monotonic()
        frames = 0
        running = True

        def render_once(cur_t: float) -> None:
            nonlocal scroll_y
            mg._draw_frame(
                moon_surf, moon_cloud, moon_rim, moon_phase, moon_delay,
                rings, stars, sparks, heart_orbit, quote_font, hud_font,
                mg.THEMES[theme_idx], cur_t, False,
            )
            budget = min(total_chars, int(cur_t * speed))
            if args.snapshot:
                # Jump scroll directly to active line for deterministic snapshots
                idx, _ = _visible_state(source_lines, budget)
                lh = code_font.get_linesize() + 2
                scroll_y = max(0.0, (idx + 1) * lh - (ed_surf.get_height() - 64) * 0.66)

            scroll_y = _draw_editor(
                ed_surf, source_lines, tokenized, code_font, ui_font,
                budget, scroll_y, cur_t, show_hud, mg.THEMES[theme_idx]["name"], speed,
                clean_ui=bool(args.export),
            )
            if vertical:
                # Preserve exact crescent aspect ratio inside the top panel
                pygame.draw.rect(screen, mg.BG, (0, 0, VERT_W, TOP_H))
                scale = min(VERT_W / mg.W, TOP_H / mg.H)
                sw_m, sh_m = int(round(mg.W * scale)), int(round(mg.H * scale))
                scaled_moon = pygame.transform.smoothscale(moon_surf, (sw_m, sh_m))
                screen.blit(scaled_moon, ((VERT_W - sw_m) // 2, (TOP_H - sh_m) // 2))
                screen.blit(ed_surf, (0, TOP_H))
                pygame.draw.line(screen, ED_DIVIDER, (0, TOP_H), (VERT_W, TOP_H), 2)
            else:
                half_w = SIDE_W // 2
                screen.blit(ed_surf, (0, 0))
                screen.blit(moon_surf, (half_w, 0))
                pygame.draw.line(screen, ED_DIVIDER, (half_w, 0), (half_w, SIDE_H), 2)

        if args.snapshot:
            render_once(args.at if args.at is not None else 9.5)
            out = Path(args.snapshot)
            out.parent.mkdir(parents=True, exist_ok=True)
            pygame.image.save(screen, str(out))
            return 0

        if args.export:
            import imageio_ffmpeg

            out_mp4 = Path(args.export)
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            total_frames = max(1, int(round(args.duration * mg.FPS)))
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
            cmd = [
                ffmpeg_exe,
                "-y",
                "-f", "rawvideo",
                "-pix_fmt", "rgb24",
                "-s", f"{win_w}x{win_h}",
                "-r", str(mg.FPS),
                "-i", "-",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-crf", "17",
                "-preset", "medium",
                "-movflags", "+faststart",
                str(out_mp4),
            ]
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                assert proc.stdin is not None
                for idx in range(total_frames):
                    render_once(idx / mg.FPS)
                    proc.stdin.write(pygame.image.tobytes(screen, "RGB"))
                proc.stdin.close()
                rc = proc.wait()
                if rc != 0:
                    raise RuntimeError(f"ffmpeg failed with exit code {rc}")
            finally:
                if proc.poll() is None:
                    proc.kill()
            print(f"Exported {total_frames} frames ({args.duration:.1f}s) to {out_mp4}")
            return 0

        while running:
            now = time.monotonic()
            dt = min(0.1, now - last_tick)
            last_tick = now

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False
                    elif event.key == pygame.K_r:
                        elapsed = 0.0
                        scroll_y = 0.0
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_h:
                        show_hud = not show_hud
                    elif event.key == pygame.K_c:
                        theme_idx = (theme_idx + 1) % len(mg.THEMES)
                    elif event.key == pygame.K_UP:
                        speed = min(900.0, speed + 40.0)
                    elif event.key == pygame.K_DOWN:
                        speed = max(40.0, speed - 40.0)
                    elif event.key == pygame.K_s:
                        vertical = not vertical
                        win_w, win_h = (VERT_W, VERT_H) if vertical else (SIDE_W, SIDE_H)
                        code_font = _load_code_font(13 if vertical else FONT_SIZE)
                        ed_surf = pygame.Surface((VERT_W if vertical else SIDE_W // 2, BOT_H if vertical else SIDE_H))
                        screen = pygame.display.set_mode((win_w, win_h))

            if not paused and args.at is None:
                elapsed += dt

            render_once(elapsed)
            pygame.display.flip()
            frames += 1
            if args.frames is not None and frames >= args.frames:
                break
            clock.tick(mg.FPS)
    finally:
        pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

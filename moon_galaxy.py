"""3D Glowing Crescent Moon & Orbiting Heart-Stardust Galaxy (pure math, no photos)."""

from __future__ import annotations

import argparse
import ctypes
import math
import os
import time
from pathlib import Path

import numpy as np
import pygame

# -------- SETTINGS --------
W, H = 940, 980
BG = (4, 3, 14)
FPS = 30
MOON_PARTICLES = 3600
RING_PARTICLES = 2400
BLOOM_SEC = 4.5
QUOTE_START = 5.2
QUOTE_LINES = [
    "You are my moon,",
    "even in the darkest sky.",
]
# --------------------------

THEMES = [
    {
        "name": "Lunar Rose-Gold",
        "moon_core": (255, 240, 218),
        "moon_rim": (255, 195, 215),
        "ring_stops": [(255, 110, 185), (190, 130, 255), (120, 215, 255)],
        "heart": (255, 135, 200),
        "quote_glow": (225, 125, 210),
    },
    {
        "name": "Aurora Nova",
        "moon_core": (228, 244, 255),
        "moon_rim": (140, 225, 255),
        "ring_stops": [(55, 235, 255), (145, 115, 255), (255, 110, 215)],
        "heart": (125, 235, 255),
        "quote_glow": (110, 195, 255),
    },
    {
        "name": "Crimson Eclipse",
        "moon_core": (255, 226, 178),
        "moon_rim": (255, 135, 115),
        "ring_stops": [(255, 70, 125), (255, 145, 115), (255, 215, 165)],
        "heart": (255, 105, 145),
        "quote_glow": (245, 105, 135),
    },
]


def _build_moon_cloud(n: int, seed: int = 11) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sample a sculpted 3D crescent moon shell with glowing rim & lunar craters."""
    rng = np.random.default_rng(seed)
    pts: list[np.ndarray] = []
    rim_list: list[np.ndarray] = []

    while sum(len(p) for p in pts) < n:
        batch = n * 4
        # Marsaglia spherical sampling weighted toward the glowing outer shell
        u = rng.uniform(-1.0, 1.0, batch)
        theta = rng.uniform(0.0, 2.0 * math.pi, batch)
        s = np.sqrt(np.maximum(0.0, 1.0 - u * u))
        r = rng.uniform(0.84, 1.0, batch) ** 0.45
        x = r * s * np.cos(theta)
        y = r * u
        z = r * s * np.sin(theta)

        # Carve inner shadow sphere cleanly to sculpt a sharp romantic crescent moon
        dx, dy, dz = x + 0.30, y - 0.10, z * 0.72
        carve_d = np.sqrt(dx * dx + dy * dy + dz * dz)
        keep = (carve_d >= 0.92) & (x > -0.35)
        if not np.any(keep):
            continue

        xk, yk, zk = x[keep], y[keep], z[keep]
        cd = carve_d[keep]
        rk = r[keep]

        # Highlight inner crescent edge and outer limb
        inner_rim = np.exp(-(((cd - 0.92) / 0.07) ** 2))
        outer_rim = np.clip((rk - 0.88) / 0.12, 0.0, 1.0)
        crater = 0.82 + 0.18 * np.sin(xk * 9.0 + yk * 7.0) * np.cos(zk * 8.0 - yk * 5.0)
        rim = np.clip((0.60 * inner_rim + 0.45 * outer_rim) * crater, 0.30, 1.0)

        pts.append(np.stack([xk, yk, zk], axis=1).astype(np.float32))
        rim_list.append(rim.astype(np.float32))

    cloud = np.concatenate(pts, axis=0)[:n]
    rim_val = np.concatenate(rim_list, axis=0)[:n]
    phase = rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
    return cloud, rim_val, phase


def _build_rings(n: int, seed: int = 23) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Generate two tilted 3D stardust ring bands around the moon."""
    rng = np.random.default_rng(seed)
    inner_count = int(n * 0.62)
    outer_count = n - inner_count

    r_in = rng.uniform(1.48, 2.04, inner_count)
    r_out = rng.uniform(2.22, 2.58, outer_count)
    rad = np.concatenate([r_in, r_out]).astype(np.float32)
    ang = rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
    y_jit = rng.normal(0.0, 0.032, n).astype(np.float32)
    speed = (0.42 / np.sqrt(rad)).astype(np.float32)
    phase = rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
    return rad, ang, y_jit, np.stack([speed, phase], axis=1)


def _heart_points(cx: float, cy: float, size: float, steps: int = 24) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in range(steps):
        a = (2.0 * math.pi * i) / steps
        hx = 16.0 * (math.sin(a) ** 3)
        hy = -(13.0 * math.cos(a) - 5.0 * math.cos(2 * a) - 2.0 * math.cos(3 * a) - math.cos(4 * a))
        pts.append((cx + hx * (size / 16.0), cy + hy * (size / 16.0)))
    return pts


def _load_italic_font(size: int) -> pygame.font.Font:
    for name in ("georgia", "timesnewroman", "palatinolinotype", "serif"):
        matched = pygame.font.match_font(name, italic=True)
        if matched:
            return pygame.font.Font(matched, size)
    return pygame.font.SysFont("serif", size, italic=True)


def _render_quote(screen: pygame.Surface, font: pygame.font.Font, glow_col: tuple[int, int, int], t: float) -> None:
    if t < QUOTE_START:
        return
    dt = t - QUOTE_START
    wps = 3.0
    shown = int(dt * wps) + 1
    y = 56
    cursor = 0
    for line in QUOTE_LINES:
        words = line.split()
        vis = words[: max(0, shown - cursor)]
        cursor += len(words)
        if not vis:
            y += 48
            continue
        text = " ".join(vis)
        alpha = min(255, int(255 * min(1.0, (dt - max(0.0, (cursor - len(words)) / wps)) * 1.4)))

        glow_surf = font.render(text, True, glow_col)
        glow_surf.set_alpha(int(alpha * 0.44))
        gx = (W - glow_surf.get_width()) // 2
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            screen.blit(glow_surf, (gx + dx, y + dy))

        main_surf = font.render(text, True, (255, 244, 248))
        main_surf.set_alpha(alpha)
        screen.blit(main_surf, ((W - main_surf.get_width()) // 2, y))
        y += 48


def _project(x: np.ndarray, y: np.ndarray, z: np.ndarray, scale_px: float, cy_screen: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    cam_z = 4.4
    focal = 4.1
    persp = focal / np.maximum(0.8, cam_z - z)
    sx = np.rint(W * 0.5 + x * scale_px * persp).astype(np.int32)
    sy = np.rint(cy_screen - y * scale_px * persp).astype(np.int32)
    return sx, sy, persp


def _draw_frame(
    screen: pygame.Surface,
    moon_cloud: np.ndarray,
    moon_rim: np.ndarray,
    moon_phase: np.ndarray,
    moon_delay: np.ndarray,
    rings: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    stars: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    sparks: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    heart_orbit: tuple[np.ndarray, np.ndarray, np.ndarray],
    quote_font: pygame.font.Font,
    hud_font: pygame.font.Font,
    theme: dict,
    t: float,
    show_hud: bool,
) -> None:
    screen.fill(BG)

    # 1. Deep cosmic starfield + periodic diagonal shooting star
    sx, sy, sb, sp = stars
    star_buf = np.zeros((W, H, 3), dtype=np.uint8)
    tw = 0.40 + 0.60 * np.sin(t * 2.2 + sp)
    star_buf[sx, sy] = np.clip((sb * tw)[:, None] * np.array([[215.0, 210.0, 250.0]]), 0, 255).astype(np.uint8)
    screen.blit(pygame.surfarray.make_surface(star_buf), (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    shoot_t = t % 5.0
    if 0.4 <= shoot_t <= 1.25:
        u = (shoot_t - 0.4) / 0.85
        x0, y0 = int(120 + u * (W - 240)), int(105 + u * 165)
        pygame.draw.line(screen, (255, 228, 240), (x0 - 65, y0 - 18), (x0, y0), 2)
        pygame.draw.circle(screen, (255, 252, 255), (x0, y0), 2)

    p_buf = np.zeros((W, H, 3), dtype=np.uint8)
    cy_screen = H * 0.56
    moon_scale = 165.0

    # 2. 3D Crescent Moon bloom + gentle yaw breathing
    m_prog = np.clip((t / (BLOOM_SEC * 0.78) - moon_delay) / np.maximum(1.0 - moon_delay, 1e-4), 0.0, 1.0)
    mu = m_prog * m_prog * m_prog * (m_prog * (m_prog * 6.0 - 15.0) + 10.0)

    yaw = 0.24 * math.sin(t * 0.55)
    roll = -0.22  # gentle romantic tilt
    cy_r, sy_r = math.cos(yaw), math.sin(yaw)
    cr, sr = math.cos(roll), math.sin(roll)

    mx0, my0, mz0 = moon_cloud[:, 0], moon_cloud[:, 1], moon_cloud[:, 2]
    # Rotate Y (yaw) then Z (roll)
    mx1 = mx0 * cy_r + mz0 * sy_r
    mz1 = -mx0 * sy_r + mz0 * cy_r
    mx = (mx1 * cr - my0 * sr) * mu
    my = (mx1 * sr + my0 * cr) * mu
    mz = mz1 * mu

    msx, msy, _ = _project(mx, my, mz, moon_scale, cy_screen)
    mvalid = (msx >= 1) & (msx < W - 1) & (msy >= 1) & (msy < H - 1) & (mu > 0.02)

    core = np.array(theme["moon_core"], dtype=np.float32)
    rim_col = np.array(theme["moon_rim"], dtype=np.float32)
    m_twinkle = (0.78 + 0.28 * np.sin(t * 3.0 + moon_phase)) * (0.45 + 0.55 * np.clip((mz + 1.0) * 0.5, 0.0, 1.0))
    m_cols = (core[None, :] * moon_rim[:, None] + rim_col[None, :] * (1.0 - moon_rim[:, None])) * m_twinkle[:, None]
    m_cols_u8 = np.clip(m_cols, 0, 255).astype(np.uint8)[mvalid]
    vx, vy = msx[mvalid], msy[mvalid]
    p_buf[vx, vy] = np.maximum(p_buf[vx, vy], m_cols_u8)

    # Extra cross sparkle on the brightest rim particles
    rim_bright = moon_rim[mvalid] > 0.78
    rx_b, ry_b = vx[rim_bright], vy[rim_bright]
    rcol = (m_cols_u8[rim_bright].astype(np.float32) * 0.55).astype(np.uint8)
    p_buf[rx_b + 1, ry_b] = np.maximum(p_buf[rx_b + 1, ry_b], rcol)
    p_buf[rx_b - 1, ry_b] = np.maximum(p_buf[rx_b - 1, ry_b], rcol)
    p_buf[rx_b, ry_b + 1] = np.maximum(p_buf[rx_b, ry_b + 1], rcol)
    p_buf[rx_b, ry_b - 1] = np.maximum(p_buf[rx_b, ry_b - 1], rcol)

    # 3. Orbiting 3D Stardust Rings (tilted Saturn plane around crescent)
    rad, ang0, y_jit, sp_ph = rings
    ring_prog = np.clip((t - 1.1) / (BLOOM_SEC - 1.1), 0.0, 1.0)
    ru = 1.0 - (1.0 - ring_prog) ** 2.2
    if ru > 0.01:
        cur_ang = ang0 + t * sp_ph[:, 0]
        cur_rad = rad * ru
        rx3 = cur_rad * np.cos(cur_ang)
        rz3 = cur_rad * np.sin(cur_ang)
        ry3 = y_jit

        # Tilt rings by pitch (0.42 rad) and slight roll (-0.28 rad)
        pitch = 0.44
        r_roll = -0.32
        cp, sp_t = math.cos(pitch), math.sin(pitch)
        cr_r, sr_r = math.cos(r_roll), math.sin(r_roll)

        ry_p = ry3 * cp - rz3 * sp_t
        rz_p = ry3 * sp_t + rz3 * cp
        rx_f = rx3 * cr_r - ry_p * sr_r
        ry_f = rx3 * sr_r + ry_p * cr_r

        rsx, rsy, _ = _project(rx_f, ry_f, rz_p, moon_scale, cy_screen)
        # Hide back-ring particles directly occluded behind the crescent body
        behind_moon = (rz_p < -0.15) & ((rx_f ** 2 + ry_f ** 2) < 0.85)
        rvalid = (rsx >= 1) & (rsx < W - 1) & (rsy >= 1) & (rsy < H - 1) & (~behind_moon)

        stops = theme["ring_stops"]
        t_rad = np.clip((rad - 1.48) / 1.10, 0.0, 1.0)
        c0 = np.array(stops[0], dtype=np.float32)
        c1 = np.array(stops[1], dtype=np.float32)
        c2 = np.array(stops[2], dtype=np.float32)
        rc = np.where(
            t_rad[:, None] < 0.5,
            c0 * (1.0 - 2.0 * t_rad[:, None]) + c1 * (2.0 * t_rad[:, None]),
            c1 * (2.0 - 2.0 * t_rad[:, None]) + c2 * (2.0 * t_rad[:, None] - 1.0),
        )
        depth_shade = np.clip(0.55 + 0.55 * ((rz_p + 2.5) / 5.0), 0.35, 1.15)
        r_tw = (0.85 + 0.40 * np.sin(t * 3.6 + sp_ph[:, 1])) * depth_shade * ru
        rc_u8 = np.clip(rc * r_tw[:, None], 0, 255).astype(np.uint8)[rvalid]
        p_buf[rsx[rvalid], rsy[rvalid]] = np.maximum(p_buf[rsx[rvalid], rsy[rvalid]], rc_u8)

    # 4. Floating ambient stardust sparks
    fx, fy, fv, fs, fp = sparks
    if t > 1.5:
        fade = min(1.0, (t - 1.5) / 2.0)
        cur_fy = np.rint((fy - t * fv) % (H - 4) + 2).astype(np.int32)
        cur_fx = np.rint((fx + 14.0 * np.sin(t * 0.9 + fp)) % (W - 4) + 2).astype(np.int32)
        f_tw = (0.45 + 0.55 * np.sin(t * 3.2 + fp)) * fade * fs
        f_col = np.clip(f_tw[:, None] * np.array(theme["moon_rim"], dtype=np.float32)[None, :], 0, 255).astype(np.uint8)
        p_buf[cur_fx, cur_fy] = np.maximum(p_buf[cur_fx, cur_fy], f_col)

    particle_surf = pygame.surfarray.make_surface(p_buf)

    # 5. Orbiting 3D glowing outline hearts along the tilted galaxy ring
    if t > 2.4:
        h_fade = min(1.0, (t - 2.4) / 1.8)
        h_rad, h_ang0, h_sz = heart_orbit
        pitch, r_roll = 0.44, -0.32
        cp, sp_t = math.cos(pitch), math.sin(pitch)
        cr_r, sr_r = math.cos(r_roll), math.sin(r_roll)

        # Sort back-to-front by Z for clean perspective layering
        h_items: list[tuple[float, float, float, float]] = []
        for i in range(len(h_rad)):
            ang = h_ang0[i] + t * (0.40 / math.sqrt(h_rad[i]))
            hx3 = h_rad[i] * math.cos(ang) * ru
            hz3 = h_rad[i] * math.sin(ang) * ru
            hy3 = 0.08 * math.sin(t * 1.4 + i)
            hy_p = hy3 * cp - hz3 * sp_t
            hz_p = hy3 * sp_t + hz3 * cp
            hx_f = hx3 * cr_r - hy_p * sr_r
            hy_f = hx3 * sr_r + hy_p * cr_r
            persp = 4.1 / max(0.8, 4.4 - hz_p)
            sx_h = W * 0.5 + hx_f * moon_scale * persp
            sy_h = cy_screen - hy_f * moon_scale * persp
            h_items.append((hz_p, sx_h, sy_h, h_sz[i] * persp))

        for hz_p, sx_h, sy_h, sz_h in sorted(h_items):
            pts = _heart_points(sx_h, sy_h, float(sz_h))
            shade = min(1.0, max(0.30, 0.55 + 0.45 * (hz_p / 2.4))) * h_fade
            hc = tuple(int(c * shade) for c in theme["heart"])
            pygame.draw.lines(particle_surf, hc, True, pts, 1)

    # Multi-pass additive neon bloom
    bloom_med = pygame.transform.smoothscale(
        pygame.transform.smoothscale(particle_surf, (W // 4, H // 4)), (W, H)
    )
    bloom_wide = pygame.transform.smoothscale(
        pygame.transform.smoothscale(particle_surf, (W // 10, H // 10)), (W, H)
    )
    screen.blit(bloom_wide, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    screen.blit(bloom_med, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    screen.blit(particle_surf, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    # 6. Glowing italic serif quote
    _render_quote(screen, quote_font, theme["quote_glow"], t)

    if show_hud:
        hud = hud_font.render(
            f"  [R] Replay  [C] Theme: {theme['name']}  [Space] Pause  [H] Hide  [Esc] Quit",
            True,
            (195, 175, 200),
        )
        screen.blit(hud, (14, H - hud.get_height() - 12))


def _place_right_half() -> None:
    """Position window on the right half of the desktop for side-by-side recording."""
    if os.environ.get("SDL_VIDEODRIVER") == "dummy":
        return
    sw, sh = 1920, 1080
    if os.name == "nt":
        try:
            ctypes.windll.user32.SetProcessDPIAware()
            sw = int(ctypes.windll.user32.GetSystemMetrics(0)) or 1920
            sh = int(ctypes.windll.user32.GetSystemMetrics(1)) or 1080
        except Exception:
            pass
    win_x = max(0, (sw // 2) + max(4, ((sw // 2) - W) // 2))
    win_y = max(32, (sh - 48 - H) // 2)
    os.environ["SDL_VIDEO_WINDOW_POS"] = f"{win_x},{win_y}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="3D Crescent Moon & Heart-Stardust Galaxy.")
    parser.add_argument("--theme", type=int, default=0, choices=(0, 1, 2), help="Color theme index (0..2).")
    parser.add_argument("--frames", type=int, default=None, help="Stop after N frames.")
    parser.add_argument("--at", type=float, default=None, help="Render exact timestamp in seconds.")
    parser.add_argument("--snapshot", default=None, help="Save PNG snapshot and exit.")
    args = parser.parse_args(argv)

    _place_right_half()
    pygame.init()
    try:
        screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("Moon & Stardust Galaxy")
        quote_font = _load_italic_font(35)
        hud_font = pygame.font.SysFont("consolas,dejavusansmono", 13)

        moon_cloud, moon_rim, moon_phase = _build_moon_cloud(MOON_PARTICLES)
        rng = np.random.default_rng(42)
        moon_delay = rng.uniform(0.0, 0.35, MOON_PARTICLES).astype(np.float32)
        rings = _build_rings(RING_PARTICLES)
        stars = (
            rng.integers(2, W - 2, 180),
            rng.integers(2, H - 2, 180),
            rng.uniform(0.35, 1.0, 180).astype(np.float32),
            rng.uniform(0.0, 2.0 * math.pi, 180).astype(np.float32),
        )
        sparks = (
            rng.uniform(30, W - 30, 80).astype(np.float32),
            rng.uniform(0, H, 80).astype(np.float32),
            rng.uniform(16.0, 40.0, 80).astype(np.float32),
            rng.uniform(0.5, 1.0, 80).astype(np.float32),
            rng.uniform(0.0, 2.0 * math.pi, 80).astype(np.float32),
        )
        heart_orbit = (
            rng.uniform(1.55, 2.52, 18).astype(np.float32),
            np.linspace(0.0, 2.0 * math.pi, 18, endpoint=False, dtype=np.float32),
            rng.uniform(6.0, 11.5, 18).astype(np.float32),
        )

        theme_idx = args.theme
        if args.snapshot:
            snap_t = args.at if args.at is not None else 9.5
            _draw_frame(
                screen, moon_cloud, moon_rim, moon_phase, moon_delay,
                rings, stars, sparks, heart_orbit, quote_font, hud_font,
                THEMES[theme_idx], snap_t, False,
            )
            out = Path(args.snapshot)
            out.parent.mkdir(parents=True, exist_ok=True)
            pygame.image.save(screen, str(out))
            return 0

        clock = pygame.time.Clock()
        show_hud = False
        paused = False
        elapsed = args.at if args.at is not None else 0.0
        last_tick = time.monotonic()
        frames = 0
        running = True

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
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_h:
                        show_hud = not show_hud
                    elif event.key == pygame.K_c:
                        theme_idx = (theme_idx + 1) % len(THEMES)

            if not paused and args.at is None:
                elapsed += dt

            _draw_frame(
                screen, moon_cloud, moon_rim, moon_phase, moon_delay,
                rings, stars, sparks, heart_orbit, quote_font, hud_font,
                THEMES[theme_idx], elapsed, show_hud,
            )
            pygame.display.flip()
            frames += 1
            if args.frames is not None and frames >= args.frames:
                break
            clock.tick(FPS)
    finally:
        pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

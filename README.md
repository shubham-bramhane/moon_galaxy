# 3D Moon & Galaxy

> Glowing 3D crescent moon & orbiting heart-stardust galaxy built purely with math in Python.

![Python](https://img.shields.io/badge/Python-3.15-3776AB?style=flat-square&logo=python&logoColor=white)
![Pygame-CE](https://img.shields.io/badge/Pygame--CE-2.5.8-00D4FF?style=flat-square)
[![Instagram](https://img.shields.io/badge/Instagram-%40shubham__bramhane16-E4405F?style=flat-square&logo=instagram&logoColor=white)](https://www.instagram.com/shubham_bramhane16/)

---

## Highlights

- **Pure Math 3D Particle Galaxy** — glowing crescent moon surrounded by orbiting heart stardust (no external photos)
- **3 Color Themes**: `Lunar Rose-Gold`, `Aurora Nova`, and `Crimson Eclipse`
- **Flexible Reel Studio (`reel_studio.py`)**: Top/bottom or side-by-side (`--side`) split-screen live code + 3D canvas
- **Clean H.264 Exporter**: Render smooth `60 FPS` vertical video snapshots or MP4 reels

---

## Tech Stack

- **Language:** Python 3.15
- **Graphics & Math:** `pygame-ce`, `numpy`
- **Video Export *(optional)*:** `imageio-ffmpeg` (FFmpeg H.264)

## Quick Start

```bash
git clone https://github.com/shubham-bramhane/moon_galaxy.git
cd moon_galaxy
pip install -r requirements.txt
```

### Run Live Preview

```bash
python moon_galaxy.py
# Or launch the split-screen studio preview (--side for horizontal split)
python reel_studio.py
```

### Export Video *(Optional)*

```bash
python reel_studio.py --export moon_galaxy_reel.mp4
```

---

## Keyboard Controls

| Key | Action |
| :--- | :--- |
| `C` | Cycle between the 3 color themes |
| `H` | Toggle HUD overlay |
| `Space` | Pause / Resume animation |
| `R` | Restart from the beginning |
| `Esc` / `Q` | Quit window |

## Project Files

| File | Description |
| :--- | :--- |
| [`moon_galaxy.py`](moon_galaxy.py) | Core 3D crescent moon & orbiting heart-stardust engine |
| [`reel_studio.py`](reel_studio.py) | Split-screen Dark+ code editor studio & MP4 exporter |
| [`requirements.txt`](requirements.txt) | Python dependencies (`pygame-ce`, `numpy`, `imageio-ffmpeg`) |

---

## Connect

Built by **Shubham Bramhane** — follow **[@shubham_bramhane16](https://www.instagram.com/shubham_bramhane16/)** on Instagram for more Python creative coding & 3D particle reels.

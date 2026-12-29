"""Project mark, title and loading art, and the title screen backdrop.

The mark is original: a containment ring held by four clamps with a pulse line through it, asking
the game's question, "Am I Alive?". It does not reuse the SCP Foundation emblem.
"""

from pathlib import Path

import numpy as np

from . import font
from .canvas import Canvas, decode_png, rgb
from .palette import ACTION, DEEP, DIVIDER, SECONDARY, TEXT

ART = Path(__file__).resolve().parent.parent / "art"
PULSE = ((-1.0, 0), (-0.46, 0), (-0.32, 0.16), (-0.2, 0), (-0.12, 0), (0.0, -0.52), (0.14, 0.4), (0.24, 0), (1.0, 0))


def mark(size, ring=TEXT, pulse=ACTION, samples=4):
    """Anti-aliased emblem on a transparent square."""
    n = size * samples
    axis = (np.arange(n) + 0.5) / n * 2.2 - 1.1
    y, x = np.meshgrid(axis, axis, indexing="ij")
    r = np.hypot(x, y)
    angle = np.degrees(np.arctan2(y, x)) % 90
    outer = (np.abs(r - 0.88) < 0.07) & (np.abs(angle - 45) < 37)
    clamps = (np.abs(r - 0.9) < 0.15) & (np.abs(angle - 45) > 41.5)
    inner = np.abs(r - 0.68) < 0.022
    distance = np.full_like(x, 9.0)
    points = np.array(PULSE) * (0.62, 1)
    for (ax, ay), (bx, by) in zip(points[:-1], points[1:]):
        dx, dy = bx - ax, by - ay
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
        distance = np.minimum(distance, np.hypot(x - ax - t * dx, y - ay - t * dy))
    line = distance < 0.05
    layer = np.zeros((n, n, 4))
    layer[outer | clamps | inner] = (*rgb(ring), 255)
    layer[line] = (*rgb(pulse), 255)
    layer = layer.reshape(size, samples, size, samples, 4)
    alpha = layer[..., 3].mean((1, 3))
    color = (layer[..., :3] * layer[..., 3:]).sum((1, 3)) / np.maximum(layer[..., 3:].sum((1, 3)), 1)
    return Canvas.of(np.dstack([color, alpha]))


def wordmark(mono=None):
    """1024 x 176 lockup: mark, SCP, rule, AM I ALIVE?"""
    c = Canvas(1024, 176)
    c.paste(mark(168, mono or TEXT, mono or ACTION), 0, 4)
    x = font.write(c, "SCP", 190, 32, mono or TEXT, 16)
    c.fill(x + 6, 32, 4, 112, mono or DIVIDER)
    font.write(c, "AM I ALIVE?", x + 34, 44, mono or TEXT, 8)
    y = 124
    c.fill(x + 34, y, 454, 4, mono or ACTION)
    # One heartbeat in the gap before ALIVE.
    for dx, top, h in ((160, 108, 20), (164, 96, 32), (168, 108, 36), (172, 124, 20)):
        c.fill(x + 34 + dx, top, 4, h, mono or ACTION)
    return c


def pack_icon():
    c = Canvas(128, 128, DEEP).frame(0, 0, 128, 128, DIVIDER)
    return c.paste(mark(104), 12, 12)


def textures():
    logo = Canvas(1024, 256).paste(wordmark(), 0, 0)
    edition = Canvas(512, 64)
    line = "FOUNDATION CONTROL"
    font.write(edition, line, (512 - font.width(line) * 4) // 2, 12, SECONDARY, 4)
    # The loading screen draws the left half from the top of this square and the right half below it.
    white = Canvas(1024, 256).paste(wordmark("FFFFFF"), 0, 40)
    loading = Canvas(512, 512).paste(Canvas.of(white.a[:, :512]), 0, 0).paste(Canvas.of(white.a[:, 512:]), 0, 256)
    out = {"title/minecraft": logo, "title/minceraft": logo, "title/edition": edition, "title/mojangstudios": loading}
    for face in range(6):
        pixels = decode_png((ART / f"panorama/panorama_{face}.png").read_bytes())
        out[f"title/background/panorama_{face}"] = Canvas.of(pixels)
    # Faint edge shading over the backdrop keeps menu text readable.
    out["title/background/panorama_overlay"] = Canvas(1, 1, DEEP, 70)
    return {f"gui/{name}": canvas for name, canvas in out.items()}


def metadata():
    return {"gui/title/mojangstudios": {"texture": {"clamp": True}}}

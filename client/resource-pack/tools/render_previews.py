"""Draw preview images of the pack: a corridor scene, the block set, and the interface.

    python3 client/resource-pack/tools/render_previews.py <folder>
"""

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from render_panorama import hall, shrink  # noqa: E402
from scp_pack import blocks, branding, containers, font, gui, hud  # noqa: E402
from scp_pack.canvas import Canvas, encode_png  # noqa: E402
from scp_pack.palette import DEEP, SECONDARY, TEXT  # noqa: E402
from voxels import finish  # noqa: E402

S = "gui/sprites/"


def camera(world, eye, yaw, pitch, w, h, fov=74):
    axis_x = ((np.arange(w * 2) + 0.5) / w - 1) * np.tan(np.radians(fov / 2)) * w / h
    axis_y = (1 - (np.arange(h * 2) + 0.5) / h) * np.tan(np.radians(fov / 2))
    y, x = np.meshgrid(axis_y, axis_x, indexing="ij")
    a, b = np.radians(yaw), np.radians(pitch)
    up, forward = y * np.cos(b) + np.sin(b), np.cos(b) - y * np.sin(b)
    rays = np.stack([x * np.cos(a) + forward * np.sin(a), up, forward * np.cos(a) - x * np.sin(a)], -1)
    color = world.cast(np.array(eye), rays.reshape(-1, 3))
    image = shrink(finish(color * 0.8).reshape(h * 2, w * 2, 3), 2)
    return Canvas.of(np.dstack([image * 255, np.full((h, w), 255.0)]))


def block_sheet():
    items = blocks.textures()
    columns = 24
    c = Canvas(columns * 18 + 2, -(-len(items) // columns) * 18 + 2, DEEP)
    for i, tile in enumerate(items.values()):
        c.paste(tile, 2 + i % columns * 18, 2 + i // columns * 18)
    return c.scaled(3)


def nine(sprite, border, w, h):
    """Stretch a flat control the way the game slices it."""
    out = Canvas(w, h)
    xs = [min(x, border) if x < w - border else sprite.width - w + x for x in range(w)]
    ys = [min(y, border) if y < h - border else sprite.height - h + y for y in range(h)]
    out.a = sprite.a[np.ix_(ys, xs)]
    return out


def interface(backdrop):
    t = {**gui.textures(), **containers.textures(), **hud.textures(), **branding.textures()}
    c = backdrop.copy()
    c.a[..., :3] *= 0.62
    logo = Canvas.of(t["gui/title/minecraft"].a[:176].reshape(44, 4, 256, 4, 4).mean((1, 3)))
    c.paste(Canvas.of(logo.a[:, :118]), 12, 10)  # only the mark and SCP fit beside the screens
    for i, (label, state) in enumerate((("Одиночная игра", ""), ("Сетевая игра", "_highlighted"), ("Настройки", ""), ("Недоступно", "_disabled"))):
        c.paste(nine(t[f"{S}widget/button{state}"], 3, 150, 20), 12, 64 + i * 24)
        font.write(c, label, 12 + (150 - font.width(label)) // 2, 70 + i * 24, "8D9FA9" if state == "_disabled" else TEXT)
    c.paste(nine(t[f"{S}widget/slider"], 1, 150, 20), 12, 164).paste(t[f"{S}widget/slider_handle"], 96, 164)
    font.write(c, "Громкость: 60%", 44, 170, TEXT)  # the game writes the label over the handle
    c.paste(t[f"{S}widget/checkbox_selected"], 12, 190)
    font.write(c, "Подключать ресурс-пак", 37, 196, SECONDARY)

    for name, x, y, titles in (("crafting_table", 182, 14, ((29, 6, "Верстак"), (8, 72, "Инвентарь"))),
                               ("furnace", 366, 14, ((66, 6, "Печь"), (8, 72, "Инвентарь")))):
        c.paste(Canvas.of(t[f"gui/container/{name}"].a[:166, :176]), x, y)
        for dx, dy, text in titles:
            font.write(c, text, x + dx, y + dy, "404040")
    c.paste(Canvas.of(t[f"{S}container/furnace/burn_progress"].a[:, :14]), 366 + 79, 14 + 34)
    c.paste(Canvas.of(t[f"{S}container/furnace/lit_progress"].a[5:]), 366 + 56, 14 + 41)
    c.paste(t[f"{S}toast/advancement"], 382, 186)
    font.write(c, "Допуск подтверждён", 412, 193, "D6AE66")
    font.write(c, "Сектор открыт", 412, 204, TEXT)

    x, y = 182, 238
    c.paste(t[f"{S}hud/hotbar"], x, y).paste(t[f"{S}hud/hotbar_selection"], x + 39, y - 1)
    c.paste(t[f"{S}hud/experience_bar_background"], x, y - 7)
    c.paste(Canvas.of(t[f"{S}hud/experience_bar_progress"].a[:, :120]), x, y - 7)
    for i in range(10):
        c.paste(t[f"{S}hud/heart/container"], x + i * 8, y - 17)
        if i < 8:
            c.paste(t[f"{S}hud/heart/{'full' if i < 7 else 'half'}"], x + i * 8, y - 17)
        c.paste(t[f"{S}hud/food_empty"], x + 173 - i * 8, y - 17)
        if i < 9:
            c.paste(t[f"{S}hud/food_full"], x + 173 - i * 8, y - 17)
        c.paste(t[f"{S}hud/armor_{'full' if i < 5 else 'empty'}"], x + i * 8, y - 27)
    return c.scaled(3)


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    world = hall().bake()
    images = {
        "hall": camera(world, (12.5, 5.2, 41.5), 26, -3, 1280, 720),
        "gate": camera(world, (22.5, 4.6, 47.5), -8, 9, 1280, 720),
        "blocks": block_sheet(),
        "interface": interface(camera(world, (20.5, 6.4, 38.5), 20, 0, 554, 270)),
        "icon": branding.pack_icon(),
    }
    for name, canvas in images.items():
        (out / f"{name}.png").write_bytes(encode_png(canvas.pixels()[..., :3]))


if __name__ == "__main__":
    main()

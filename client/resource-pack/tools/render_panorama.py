"""Render art/panorama/panorama_0..5.png: the title screen backdrop, an original containment hall.

    python3 client/resource-pack/tools/render_panorama.py [--size 512]

Slow step kept out of build.py; run it again after changing block textures.
"""

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from scp_pack.canvas import encode_png  # noqa: E402
from voxels import World, finish  # noqa: E402

EYE = np.array([20.5, 6.4, 38.5])


def hall():
    """41 x 20 x 72 blocks: two-storey hall, containment gate ahead, labs left, racks right."""
    w = World(41, 20, 72).fill("gray_concrete", 0, 0, 0, 40, 19, 71)
    w.fill(None, 8, 3, 6, 32, 15, 62)
    # Floor: service lanes either side of a marked central route.
    w.fill("polished_andesite", 8, 2, 6, 32, 2, 62)
    w.fill("polished_deepslate", 16, 2, 6, 24, 2, 62)
    for x in (15, 25):
        w.fill("yellow_glazed_terracotta", x, 2, 6, x, 2, 62)
    # Side walls: lab white over a graphite plinth with an amber service line.
    for x in (7, 33):
        w.fill("quartz_block", x, 3, 6, x, 15, 62)
        w.fill("polished_deepslate", x, 3, 6, x, 3, 62)
        w.fill("chiseled_quartz_block", x, 5, 6, x, 5, 62)
        w.fill("deepslate_tiles", x, 8, 6, x, 9, 62)
    # Ribs and ceiling beams.
    for z in range(8, 63, 9):
        for x in (8, 32):
            w.fill("polished_blackstone", x, 3, z, x, 15, z + 1)
            w.fill("copper_bulb", x, 7, z, x, 7, z)
        w.fill("polished_blackstone", 8, 15, z, 32, 15, z + 1)
    w.fill("deepslate_tiles", 8, 16, 6, 32, 16, 62)
    for x in (13, 20, 27):
        for z in range(11, 62, 9):
            w.fill("pearlescent_froglight", x, 16, z, x, 16, z + 4)
    w.fill("blue_glazed_terracotta", 10, 15, 6, 10, 15, 62).fill("blue_glazed_terracotta", 30, 15, 6, 30, 15, 62)
    # Upper walkways.
    for x0, x1, rail in ((8, 10, 11), (30, 32, 29)):
        w.fill("copper_grate", x0, 8, 6, x1, 8, 62).fill("iron_bars", rail, 9, 6, rail, 9, 62)
        w.fill("iron_block", rail, 8, 6, rail, 8, 62)
    # Laboratories behind glass, left; server aisle, right.
    for z in range(11, 60, 9):
        w.fill(None, 2, 3, z, 6, 6, z + 5).fill("white_glazed_terracotta", 2, 2, z, 6, 2, z + 5)
        w.fill("glass", 7, 4, z, 7, 6, z + 5).fill("sea_lantern", 4, 7, z + 1, 4, 7, z + 4)
        w.fill("furnace", 2, 3, z + 1, 2, 3, z + 1).fill("observer", 2, 3, z + 2, 2, 3, z + 3).fill("bookshelf", 2, 3, z + 4, 2, 5, z + 5)
        w.fill(None, 33, 3, z, 38, 6, z + 5).fill("light_blue_glazed_terracotta", 36, 3, z, 38, 5, z + 5)
        w.fill("cyan_stained_glass", 33, 4, z, 33, 6, z + 5).fill("sea_lantern", 34, 7, z + 2, 34, 7, z + 3)
        w.fill("gray_glazed_terracotta", 7, 12, z + 2, 7, 13, z + 3).fill("light_gray_glazed_terracotta", 33, 12, z + 2, 33, 13, z + 3)
    # Containment gate ahead (z = 62).
    w.fill("polished_blackstone_bricks", 8, 3, 62, 32, 15, 63)
    w.fill("reinforced_deepslate", 13, 3, 61, 13, 12, 61).fill("reinforced_deepslate", 27, 3, 61, 27, 12, 61)
    w.fill("yellow_glazed_terracotta", 13, 13, 61, 27, 13, 61)
    w.fill("netherite_block", 14, 3, 62, 26, 12, 62).fill("iron_block", 19, 3, 62, 21, 12, 62)
    w.fill("obsidian", 20, 3, 62, 20, 12, 62).fill("lodestone", 17, 6, 61, 17, 8, 61).fill("lodestone", 23, 6, 61, 23, 8, 61)
    w.fill("redstone_lamp_on", 14, 14, 61, 15, 14, 61).fill("redstone_lamp_on", 25, 14, 61, 26, 14, 61)
    w.fill("ochre_froglight", 17, 14, 61, 23, 14, 61)
    # Control balcony behind (z = 6).
    w.fill("polished_blackstone_bricks", 8, 3, 5, 32, 15, 6)
    w.fill(None, 12, 9, 2, 28, 13, 6).fill("light_blue_stained_glass", 12, 10, 6, 28, 13, 6)
    w.fill("light_blue_glazed_terracotta", 12, 9, 2, 28, 12, 2).fill("observer", 13, 9, 4, 27, 9, 4)
    w.fill("sea_lantern", 14, 14, 4, 26, 14, 4)
    w.fill("door_bottom", 19, 3, 7, 21, 3, 7).fill("door_top", 19, 4, 7, 21, 4, 7).fill("yellow_glazed_terracotta", 18, 5, 7, 22, 5, 7)
    w.fill("polished_blackstone", 18, 3, 7, 18, 4, 7).fill("polished_blackstone", 22, 3, 7, 22, 4, 7)
    # Stores on the hall floor.
    for x, y, z in ((12, 3, 36), (12, 3, 37), (12, 4, 36), (13, 3, 37), (28, 3, 40), (28, 3, 41), (28, 4, 41), (27, 3, 20), (28, 3, 20), (28, 4, 20)):
        w.fill("barrel", x, y, z, x, y, z)
    for x, z in ((13, 19), (28, 33), (12, 48), (28, 52)):
        w.fill("brown_glazed_terracotta", x, 3, z, x + 1, 3, z + 1)
    return w


def face_rays(face, size):
    """Directions as (right, up, forward) for the game's cube face order; faces 4 and 5 are up and down."""
    axis = (np.arange(size) + 0.5) / size * 2 - 1
    v, u = np.meshgrid(axis, axis, indexing="ij")
    one = np.ones_like(u)
    sides = ((u, -v, one), (one, -v, -u), (-u, -v, -one), (-one, -v, u), (u, one, v), (u, -one, -v))
    return np.stack(sides[face], -1).reshape(-1, 3)


def shrink(image, factor):
    h, w = image.shape[0] // factor, image.shape[1] // factor
    return image.reshape(h, factor, w, factor, 3).mean((1, 3))


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--size", type=int, default=512)
    size = args.parse_args().size
    world = hall().bake()
    for face in range(6):
        color = world.cast(EYE, face_rays(face, size * 2))
        image = shrink(finish(color * 0.55).reshape(size * 2, size * 2, 3), 2)
        # 6 bits per channel is enough for a dark, blurred backdrop and halves the download.
        pixels = (np.rint(image * 63) * 255 / 63).astype(np.uint8)
        (ROOT / f"art/panorama/panorama_{face}.png").write_bytes(encode_png(pixels))


if __name__ == "__main__":
    main()

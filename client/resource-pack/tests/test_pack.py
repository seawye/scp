"""python3 -m unittest discover -s client/resource-pack/tests"""

import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scp_pack import pack, validate  # noqa: E402
from scp_pack.canvas import decode_png, encode_png  # noqa: E402

CONTENTS = pack.files()
DATA = pack.archive(CONTENTS)
BUTTON = "assets/minecraft/textures/gui/sprites/widget/button.png"


def contrast(a, b):
    def luminance(color):
        linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in np.array(color[:3]) / 255]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class Pack(unittest.TestCase):
    def test_the_built_pack_is_valid(self):
        self.assertEqual(validate.check_pack(DATA), [])

    def test_a_second_build_in_a_new_process_is_identical(self):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run([sys.executable, str(ROOT / "build.py"), "--out", folder], check=True, capture_output=True)
            self.assertEqual((Path(folder) / pack.ZIP_NAME).read_bytes(), DATA)
            manifest = json.loads((Path(folder) / pack.MANIFEST_NAME).read_text())
            self.assertEqual(set(manifest), {"version", "file", "size", "sha256"})
            self.assertEqual(validate.check_folder(Path(folder)), [])

    def test_a_damaged_download_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            pack.write(Path(folder), DATA)
            for damaged in (DATA[:-100], DATA[:5000] + b"\0" * 20 + DATA[5020:], b""):
                (Path(folder) / pack.ZIP_NAME).write_bytes(damaged)
                self.assertTrue(validate.check_folder(Path(folder)))

    def test_a_texture_of_the_wrong_size_or_name_is_rejected(self):
        wrong = encode_png(np.zeros((8, 8, 4), np.uint8))
        self.assertTrue(any("button.png" in p for p in validate.check_pack(pack.archive({**CONTENTS, BUTTON: wrong}))))
        stray = {**CONTENTS, "assets/minecraft/textures/block/no_such_block.png": wrong}
        self.assertTrue(any("no such texture" in p for p in validate.check_pack(pack.archive(stray))))

    def test_a_still_image_over_an_animated_texture_needs_metadata(self):
        lamp = "assets/minecraft/textures/block/sea_lantern.png.mcmeta"
        without = {k: v for k, v in CONTENTS.items() if k != lamp}
        self.assertTrue(any("sea_lantern" in p for p in validate.check_pack(pack.archive(without))))

    def test_no_game_jar_or_code_file_travels(self):
        with zipfile.ZipFile(io.BytesIO(DATA)) as z:
            suffixes = {Path(name).suffix for name in z.namelist()}
        self.assertEqual(suffixes, {".png", ".mcmeta", ".json", ".ogg", ".txt"})

    def test_png_codec_round_trips(self):
        for channels in (3, 4):
            pixels = np.random.RandomState(1).randint(0, 256, (9, 13, channels), np.uint8)
            self.assertTrue((decode_png(encode_png(pixels))[..., :channels] == pixels).all())

    def test_screen_titles_stay_readable(self):
        """The game prints titles in 404040 at these spots; the plate behind must give contrast."""
        spots = {"inventory": (97, 8), "crafting_table": (29, 6), "furnace": (60, 6), "generic_54": (8, 6),
                 "anvil": (60, 6), "smithing": (44, 15), "villager": (110, 6), "hopper": (8, 6), "loom": (8, 6),
                 "creative_inventory/tab_items": (8, 6)}
        for name, (x, y) in spots.items():
            pixels = decode_png(CONTENTS[f"assets/minecraft/textures/gui/container/{name}.png"])
            area = pixels[y:y + 7, x:x + 30].reshape(-1, 4)
            worst = min(contrast(color, (64, 64, 64)) for color in np.unique(area, axis=0))
            self.assertGreaterEqual(worst, 4.5, name)

    def test_the_typeface_covers_english_and_russian(self):
        rows = json.loads(CONTENTS["assets/minecraft/font/default.json"])["providers"][0]["chars"]
        russian = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя"
        wanted = set(russian) | {chr(code) for code in range(33, 127)}
        self.assertEqual(wanted - set("".join(rows)), set())


if __name__ == "__main__":
    unittest.main()

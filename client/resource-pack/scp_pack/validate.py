"""Checks a built zip and manifest the way the game and launcher will read them.

`reference/` lists the names, sizes and slicing of the game textures the pack replaces (facts
only, no artwork), written by tools/update_reference.py from an official client jar.
"""

import hashlib
import io
import json
import re
import zipfile

from .canvas import decode_png
from .pack import MANIFEST_NAME, ROOT, ZIP_NAME, settings

PATH = re.compile(r"assets/[a-z0-9_.-]+/[a-z0-9/._-]+")
TEXTURES = "assets/minecraft/textures/"
REQUIRED = ("pack.mcmeta", "pack.png", "LICENSE.txt", "assets/minecraft/font/default.json",
            "assets/minecraft/sounds.json", f"{TEXTURES}gui/title/minecraft.png",
            f"{TEXTURES}gui/sprites/widget/button.png", f"{TEXTURES}block/iron_door_top.png")


def reference():
    return json.loads((ROOT / f"reference/textures-{settings()['game']}.json").read_text(encoding="utf-8"))


def locate(name, folder, suffix):
    space, _, path = name.rpartition(":")
    return f"assets/{space or 'minecraft'}/{folder}/{path}{suffix}"


def check_pack(data):
    """Return a list of problems in the zip; empty means valid."""
    problems = []
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        broken = z.testzip()
    except zipfile.BadZipFile as error:
        return [f"not a zip: {error}"]
    if broken:
        return [f"damaged entry: {broken}"]
    names = z.namelist()
    if len(names) != len(set(names)):
        problems.append("duplicate entries")
    problems += [f"missing {name}" for name in REQUIRED if name not in names]
    known = reference()
    sizes, parsed = {}, {}
    for name in names:
        body = z.read(name)
        if "/" in name and not PATH.fullmatch(name):
            problems.append(f"{name}: not a valid resource path")
        if name.endswith((".json", ".mcmeta")):
            try:
                parsed[name] = json.loads(body)
            except ValueError as error:
                problems.append(f"{name}: {error}")
        elif name.endswith(".png"):
            try:
                pixels = decode_png(body)
                sizes[name] = [pixels.shape[1], pixels.shape[0]]
            except ValueError as error:
                problems.append(f"{name}: {error}")
        elif name.endswith(".ogg") and not (body[:4] == b"OggS" and b"\x01vorbis" in body[:64]):
            problems.append(f"{name}: not Ogg Vorbis")

    for name, size in sizes.items():
        if not name.startswith(TEXTURES):
            continue
        entry = known.get(name[len(TEXTURES):-4])
        meta = parsed.get(f"{name}.mcmeta", {})
        if entry is None:
            problems.append(f"{name}: the game has no such texture")
        elif "/background/panorama_" in name:
            if size[0] != size[1]:
                problems.append(f"{name}: panorama faces are square")
        elif entry.get("animated"):
            if "animation" not in meta:
                problems.append(f"{name}: animated in the game, needs its own animation metadata")
            frame = meta.get("animation", {})
            width, height = frame.get("width", size[0]), frame.get("height", size[0])
            if size[0] != entry["size"][0] or size[0] % width or size[1] % height:
                problems.append(f"{name}: {size} does not divide into {width}x{height} frames")
        elif size != entry["size"]:
            problems.append(f"{name}: {size} instead of {entry['size']}")
        if entry and meta.get("gui") != entry.get("gui"):
            problems.append(f"{name}: slicing differs from the game's")
    for name in parsed:
        if name.endswith(".png.mcmeta") and name[:-7] not in sizes:
            problems.append(f"{name}: no such texture")

    pack = parsed.get("pack.mcmeta", {}).get("pack", {})
    config = settings()
    if [pack.get("min_format"), pack.get("max_format")] != [config["min_format"], config["max_format"]]:
        problems.append("pack.mcmeta: pack formats differ from pack.json")
    if sizes.get("pack.png", [0, 1])[0] != sizes.get("pack.png", [0, 1])[1]:
        problems.append("pack.png is not square")
    for provider in parsed.get("assets/minecraft/font/default.json", {}).get("providers", []):
        texture = locate(provider["file"], "textures", "")
        rows = provider["chars"]
        size = sizes.get(texture)
        if not size:
            problems.append(f"font texture {texture} is missing")
        elif len({len(r) for r in rows}) != 1 or size != [len(rows[0]) * 8, len(rows) * 8]:
            problems.append(f"{texture}: glyph grid does not match the texture")
    for event, entry in parsed.get("assets/minecraft/sounds.json", {}).items():
        for sound in entry["sounds"]:
            if locate(sound["name"], "sounds", ".ogg") not in names:
                problems.append(f"{event}: missing sound {sound['name']}")
    return problems


def check_folder(folder):
    """Validate the zip and manifest pair as delivered."""
    try:
        data = (folder / ZIP_NAME).read_bytes()
        manifest = json.loads((folder / MANIFEST_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [str(error)]
    want = {"version": settings()["version"], "file": ZIP_NAME, "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}
    problems = [f"manifest {key}: {manifest.get(key)!r}, expected {value!r}"
                for key, value in want.items() if manifest.get(key) != value]
    return problems + check_pack(data)

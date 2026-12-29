"""Assembles every file of the pack, then the zip and its manifest, byte for byte repeatable."""

import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

from . import blocks, branding, containers, font, gui, hud

ROOT = Path(__file__).resolve().parent.parent
ZIP_NAME = "SCP-Resource-Pack.zip"
MANIFEST_NAME = "SCP-Resource-Pack.json"
SOUNDS = {"ui.button.click": ("click", 1.0), "ui.toast.in": ("notice_in", 0.5), "ui.toast.out": ("notice_out", 0.5)}


def settings():
    return json.loads((ROOT / "pack.json").read_text(encoding="utf-8"))


def _json(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def _text(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n").encode()


def files():
    """Every file of the pack as {path: bytes}."""
    config = settings()
    if not re.fullmatch(r"\d+\.\d+\.\d+", config["version"]):
        raise ValueError(f"pack.json: version {config['version']!r} is not x.y.z")
    description = [{"text": "SCP: Am I Alive?", "color": "#D6AE66"},
                   {"text": f"\nFoundation Control {config['version']}", "color": "#A7B5BD"}]
    out = {
        "pack.mcmeta": _json({"pack": {"description": description, "min_format": config["min_format"],
                                       "max_format": config["max_format"]}}),
        "pack.png": branding.pack_icon().png(),
        "LICENSE.txt": _text(ROOT / "LICENSE.txt"),
        "assets/minecraft/font/default.json": _json(font.providers()),
        "assets/scp/textures/font/terminal.png": font.sheet().png(),
        "assets/minecraft/texts/splashes.txt": _text(ROOT / "art/splashes.txt"),
    }
    events = {}
    for event, (name, volume) in SOUNDS.items():
        out[f"assets/scp/sounds/ui/{name}.ogg"] = (ROOT / f"art/sounds/{name}.ogg").read_bytes()
        events[event] = {"replace": True, "sounds": [{"name": f"scp:ui/{name}", "volume": volume}]}
    out["assets/minecraft/sounds.json"] = _json(events)

    base = "assets/minecraft/textures/"
    for module in (blocks, gui, containers, hud, branding):
        for name, canvas in module.textures().items():
            path = f"{base}{name}.png"
            if path in out:
                raise ValueError(f"two sources draw {path}")
            out[path] = canvas.png()
        for name, value in module.metadata().items():
            out[f"{base}{name}.png.mcmeta"] = _json(value)
    return out


def archive(contents):
    """Zip with fixed order, dates and attributes. PNG and OGG are already compressed."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for path in sorted(contents):
            info = zipfile.ZipInfo(path, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_STORED if path.endswith((".png", ".ogg")) else zipfile.ZIP_DEFLATED
            z.writestr(info, contents[path])
    return buffer.getvalue()


def manifest(data):
    return {"version": settings()["version"], "file": ZIP_NAME, "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def write(folder, data):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ZIP_NAME).write_bytes(data)
    (folder / MANIFEST_NAME).write_bytes(_json(manifest(data)))

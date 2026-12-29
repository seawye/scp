"""Rewrite reference/textures-<game>.json from an official client jar, and prove the art is original.

    python3 client/resource-pack/tools/update_reference.py <client.jar>

Only names, sizes and slicing of the textures this pack replaces are stored. The jar is read, never
copied. Fails when any texture of the pack has the same pixels as the game's own (blank and
single-colour images excepted). Reading the jar's PNGs needs Pillow.
"""

import io
import json
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scp_pack import pack  # noqa: E402
from scp_pack.canvas import decode_png  # noqa: E402

BASE = "assets/minecraft/textures/"


def main():
    jar = zipfile.ZipFile(sys.argv[1])
    game = json.loads(jar.read("version.json"))
    config = pack.settings()
    if game["id"] != config["game"] or game["pack_version"]["resource_major"] != config["max_format"]:
        sys.exit(f"pack.json is for {config['game']}, the jar is {game['id']} {game['pack_version']}")
    names = set(jar.namelist())
    out, copies, compared = {}, [], 0
    for path, body in sorted(pack.files().items()):
        if not path.startswith(BASE) or not path.endswith(".png"):
            continue
        if path not in names:
            sys.exit(f"{path}: the game has no such texture")
        theirs = jar.read(path)
        entry = {"size": list(struct.unpack(">II", theirs[16:24]))}
        if f"{path}.mcmeta" in names:
            meta = json.loads(jar.read(f"{path}.mcmeta"))
            if "gui" in meta:
                entry["gui"] = meta["gui"]
            if "animation" in meta:
                entry["animated"] = True
        out[path[len(BASE):-4]] = entry
        mine = decode_png(body)
        original = np.array(Image.open(io.BytesIO(theirs)).convert("RGBA"))
        compared += 1
        if mine.shape == original.shape and len(np.unique(mine.reshape(-1, 4), axis=0)) > 1 and (mine == original).all():
            copies.append(path)
    if copies:
        sys.exit("same pixels as the game's: " + ", ".join(copies))
    lines = ",\n".join(f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in out.items())
    (ROOT / f"reference/textures-{game['id']}.json").write_text("{\n" + lines + "\n}\n", encoding="utf-8")
    print(f"{compared} textures compared with {game['id']}: none copied")


if __name__ == "__main__":
    main()

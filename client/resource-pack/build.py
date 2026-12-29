#!/usr/bin/env python3
"""Build and validate the SCP: Am I Alive? resource pack.

    python3 client/resource-pack/build.py                 # writes dist/
    python3 client/resource-pack/build.py --out <folder>
    python3 client/resource-pack/build.py --check         # is dist/ valid and current?
"""

import argparse
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from scp_pack import pack, validate  # noqa: E402
from scp_pack.canvas import decode_png  # noqa: E402


def stale(folder, contents):
    """Files whose content differs from the sources. PNGs compare by pixel: zlib builds differ."""
    with zipfile.ZipFile(io.BytesIO((folder / pack.ZIP_NAME).read_bytes())) as z:
        built = {name: z.read(name) for name in z.namelist()}

    def same(name):
        a, b = built.get(name), contents.get(name)
        if a is None or b is None or not name.endswith(".png"):
            return a == b
        a, b = decode_png(a), decode_png(b)
        return a.shape == b.shape and (a == b).all()

    return sorted(name for name in built.keys() | contents.keys() if not same(name))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--check", action="store_true", help="verify the folder instead of writing it")
    args = parser.parse_args()
    contents = pack.files()
    if not args.check:
        data = pack.archive(contents)
        problems = validate.check_pack(data)
        if not problems:
            pack.write(args.out, data)
    else:
        problems = validate.check_folder(args.out)
        if not problems:
            problems = [f"out of date: {name}" for name in stale(args.out, contents)]
    problems = problems or validate.check_folder(args.out)
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    if problems:
        return 1
    size = (args.out / pack.ZIP_NAME).stat().st_size
    print(f"{args.out / pack.ZIP_NAME}: version {pack.settings()['version']}, {len(contents)} files, {size} bytes, valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())

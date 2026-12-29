"""Pixel canvas and PNG codec. Needs numpy only, so the output never depends on an image library."""

import struct
import zlib

import numpy as np

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def rgb(color):
    """`RRGGBB` or an (r, g, b) tuple as a float array."""
    if isinstance(color, str):
        color = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
    return np.array(color[:3], dtype=np.float64)


def mix(a, b, amount):
    return tuple(rgb(a) * (1 - amount) + rgb(b) * amount)


def lift(color, amount):
    """Lighten (positive) or darken (negative) a colour."""
    return mix(color, "FFFFFF" if amount > 0 else "000000", abs(amount))


class Canvas:
    def __init__(self, width, height, color=None, alpha=255):
        self.a = np.zeros((height, width, 4), dtype=np.float64)
        if color is not None:
            self.fill(0, 0, width, height, color, alpha)

    @property
    def width(self):
        return self.a.shape[1]

    @property
    def height(self):
        return self.a.shape[0]

    def fill(self, x, y, w, h, color, alpha=255):
        """Replace a rectangle; anything outside the canvas is ignored."""
        area = self.a[max(y, 0):max(y + h, 0), max(x, 0):max(x + w, 0)]
        area[..., :3] = rgb(color)
        area[..., 3] = alpha
        return self

    def clear(self, x, y, w, h):
        self.a[y:y + h, x:x + w] = 0
        return self

    def dot(self, x, y, color, alpha=255):
        return self.fill(x, y, 1, 1, color, alpha)

    def frame(self, x, y, w, h, color, alpha=255):
        self.fill(x, y, w, 1, color, alpha).fill(x, y + h - 1, w, 1, color, alpha)
        return self.fill(x, y, 1, h, color, alpha).fill(x + w - 1, y, 1, h, color, alpha)

    def bevel(self, x, y, w, h, light, dark):
        """One-pixel light top/left and dark bottom/right edge."""
        self.fill(x, y + h - 1, w, 1, dark).fill(x + w - 1, y, 1, h, dark)
        return self.fill(x, y, w - 1, 1, light).fill(x, y, 1, h - 1, light)

    def tint(self, x, y, w, h, factor):
        """Multiply the brightness of a rectangle."""
        self.a[y:y + h, x:x + w, :3] *= factor
        return self

    def grain(self, seed, amount):
        """Per-pixel brightness noise, in 0-255 steps. RandomState output is frozen by numpy."""
        noise = np.random.RandomState(seed).uniform(-amount, amount, self.a.shape[:2])
        self.a[..., :3] += noise[..., None]
        return self

    def art(self, rows, colors, x=0, y=0):
        """Paint ASCII art: one character per pixel, looked up in `colors`; '.' is skipped."""
        for dy, row in enumerate(rows):
            for dx, char in enumerate(row):
                if char != ".":
                    self.dot(x + dx, y + dy, colors[char])
        return self

    def paste(self, other, x, y):
        """Alpha-composite another canvas."""
        h, w = other.a.shape[:2]
        under = self.a[y:y + h, x:x + w]
        over = other.a[:under.shape[0], :under.shape[1]]
        oa, ua = over[..., 3:] / 255, under[..., 3:] / 255
        out = oa + ua * (1 - oa)
        safe = np.where(out == 0, 1, out)
        under[..., :3] = (over[..., :3] * oa + under[..., :3] * ua * (1 - oa)) / safe
        under[..., 3:] = out * 255
        return self

    def copy(self):
        return Canvas.of(self.a)

    @staticmethod
    def of(array):
        c = Canvas(0, 0)
        c.a = np.array(array, dtype=np.float64)
        return c

    def turned(self, quarters):
        return Canvas.of(np.rot90(self.a, quarters))

    def flipped(self):
        return Canvas.of(self.a[:, ::-1])

    def scaled(self, factor):
        return Canvas.of(self.a.repeat(factor, 0).repeat(factor, 1))

    def pixels(self):
        return np.clip(np.rint(self.a), 0, 255).astype(np.uint8)

    def png(self):
        return encode_png(self.pixels())


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def encode_png(pixels):
    """RGB(A) uint8 array to PNG; drops an unused alpha channel."""
    if pixels.shape[2] == 4 and (pixels[..., 3] == 255).all():
        pixels = pixels[..., :3]
    height, width, channels = pixels.shape
    raw = pixels.reshape(height, -1)
    sub = raw.copy()
    sub[:, channels:] -= raw[:, :-channels]
    up = raw.copy()
    up[1:] -= raw[:-1]
    rows = []
    for y in range(height):
        options = [(0, raw[y]), (1, sub[y]), (2, up[y])]
        kind, best = min(options, key=lambda o: int(np.abs(o[1].astype(np.int8).astype(int)).sum()))
        rows.append(bytes([kind]) + best.tobytes())
    header = struct.pack(">IIBBBBB", width, height, 8, 6 if channels == 4 else 2, 0, 0, 0)
    return (PNG_SIGNATURE + _chunk(b"IHDR", header)
            + _chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + _chunk(b"IEND", b""))


def decode_png(data):
    """Strictly read a PNG this module wrote; raises ValueError on damage or another encoding."""
    if data[:8] != PNG_SIGNATURE:
        raise ValueError("not a PNG")
    at, header, body, ended = 8, None, b"", False
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        part = data[at + 8:at + 8 + size]
        if struct.pack(">I", zlib.crc32(kind + part)) != data[at + 8 + size:at + 12 + size]:
            raise ValueError("PNG checksum mismatch")
        header = part if kind == b"IHDR" else header
        body += part if kind == b"IDAT" else b""
        ended = kind == b"IEND"
        at += 12 + size
    if not header or not ended:
        raise ValueError("truncated PNG")
    width, height, depth, color, *rest = struct.unpack(">IIBBBBB", header)
    if depth != 8 or color not in (2, 6) or any(rest):
        raise ValueError("unsupported PNG encoding")
    channels = 4 if color == 6 else 3
    rows = np.frombuffer(zlib.decompress(body), np.uint8).reshape(height, width * channels + 1)
    out = np.zeros((height, width, channels), np.uint8)
    for y, row in enumerate(rows):
        line = row[1:].reshape(width, channels)
        if row[0] == 1:
            line = np.cumsum(line, axis=0, dtype=np.uint8)
        elif row[0] == 2:
            line = line + (out[y - 1] if y else 0)
        elif row[0] != 0:
            raise ValueError("unsupported PNG filter")
        out[y] = line
    if channels == 3:
        out = np.dstack([out, np.full((height, width), 255, np.uint8)])
    return out

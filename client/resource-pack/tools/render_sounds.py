"""Synthesize art/sounds/*.ogg, the interface sounds. Needs ffmpeg with libvorbis.

    python3 client/resource-pack/tools/render_sounds.py
"""

import subprocess
from pathlib import Path

import numpy as np

RATE = 44100
OUT = Path(__file__).resolve().parent.parent / "art/sounds"


def tone(length, start, end, decay, level=1.0):
    t = np.arange(int(RATE * length)) / RATE
    phase = 2 * np.pi * np.cumsum(np.linspace(start, end, len(t))) / RATE
    return np.sin(phase) * np.exp(-t * decay) * level


def click():
    """Heavy console key: a short contact tick over a low body."""
    body = tone(0.09, 210, 120, 55, 0.55)
    tick = np.random.RandomState(7).uniform(-1, 1, len(body)) * np.exp(-np.arange(len(body)) / RATE * 900) * 0.45
    return body + tick


def notice(*pitches):
    out = np.zeros(int(RATE * 0.42))
    for i, pitch in enumerate(pitches):
        note = tone(0.3, pitch, pitch, 13, 0.32) + tone(0.3, pitch * 2, pitch * 2, 20, 0.08)
        at = int(RATE * 0.09 * i)
        out[at:at + len(note)] += note
    return out


def save(name, signal):
    fade = np.minimum(1, np.minimum(np.arange(len(signal)), np.arange(len(signal))[::-1]) / 60)
    pcm = (np.clip(signal * fade, -1, 1) * 32000).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "-",
                    "-c:a", "libvorbis", "-q:a", "4", "-map_metadata", "-1", "-fflags", "+bitexact",
                    "-flags:a", "+bitexact", str(OUT / f"{name}.ogg")], input=pcm, check=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    save("click", click())
    save("notice_in", notice(523.25, 783.99))
    save("notice_out", notice(783.99, 523.25))

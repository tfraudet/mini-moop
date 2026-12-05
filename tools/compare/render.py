"""Calls MiniMoopRender (tools/render/Render.cpp) and matches a reference's pitch."""
from __future__ import annotations

import json
import math
import os
import pathlib
import subprocess
import tempfile

import numpy as np

import measure

ROOT = pathlib.Path(__file__).resolve().parents[2]
_CANDIDATES = [
    ROOT / "build/release/MiniMoopRender_artefacts/Release/MiniMoopRender",
    ROOT / "build/check/MiniMoopRender_artefacts/Release/MiniMoopRender",
    ROOT / "build/MiniMoopRender_artefacts/Release/MiniMoopRender",
]


def renderer() -> pathlib.Path:
    env = os.environ.get("MINIMOOP_RENDER")
    if env:
        return pathlib.Path(env)
    for c in _CANDIDATES:
        if c.exists():
            return c
    raise FileNotFoundError("MiniMoopRender not found: build it (cmake --build build/release "
                            "--target MiniMoopRender) or set MINIMOOP_RENDER")


class Renderer:
    """Renders a patch (`values` in preset units) to a numpy signal."""

    def __init__(self, sr: float, quality: int = 2):
        self.sr = sr
        self.quality = quality
        self.exe = str(renderer())
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="minimoop-compare-"))
        self.count = 0

    def render(self, values: dict, note: int, seconds: float, hold: float | None = None,
               quality: int | None = None, out: pathlib.Path | None = None) -> np.ndarray:
        self.count += 1
        patch = self.tmp / "patch.json"
        patch.write_text(json.dumps({"note": note, "values": values}))
        wav = out or self.tmp / "render.wav"
        cmd = [self.exe, str(patch), str(wav), "--rate", str(int(self.sr)), "--seconds", f"{seconds:.3f}",
               "--quality", str(self.quality if quality is None else quality)]
        if hold is not None:
            cmd += ["--hold", f"{hold:.3f}"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip() or r.stdout.strip())
        x, _ = measure.load(wav)
        return x


def match_pitch(rend: Renderer, values: dict, note: int, f_target: float,
                quality: int | None = None, tolerance_cents: float = 0.5) -> tuple[dict, int, float]:
    """Finds the note and TUNE (semitones, -2.5..2.5) that play `f_target`.

    Returns (values with tune, note, remaining error in cents)."""
    values = dict(values)
    tune = float(values.get("tune", 0.0))
    err = float("nan")
    for _ in range(5):
        x = rend.render(values | {"tune": tune}, note, 1.0, quality=quality)
        a, b = measure.steady_region(x, rend.sr, min_seconds=0.3)
        # the note was chosen for f_target, so the render is within a few
        # semitones of it: track from there (a self-oscillating filter would
        # mislead a blind estimate)
        f = measure.refine_f0(x[a:b], rend.sr, f_target)
        err = 1200 * math.log2(f / f_target)
        if abs(err) <= tolerance_cents:
            break
        tune -= err / 100.0
        while tune > 2.0:
            tune -= 1.0
            note += 1
        while tune < -2.0:
            tune += 1.0
            note -= 1
        if not 0 <= note <= 127:
            raise ValueError(f"no note plays {f_target:.2f} Hz with these settings")
    return values | {"tune": round(tune, 4)}, note, err

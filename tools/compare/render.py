"""Calls MiniMoopRender (tools/render/Render.cpp) and matches a reference's pitch
(by the note and TUNE, or by CUTOFF for a self-oscillating filter)."""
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


def match_cutoff(rend: Renderer, values: dict, note: int, f_target: float,
                 quality: int | None = None, tolerance_cents: float = 0.5) -> tuple[dict, int, float]:
    """Finds the CUTOFF (0..10) at which the self-oscillating filter plays `f_target`.

    For references whose pitch is the filter's own (EMPHASIS high, the
    oscillators off): the note and TUNE do not set it. Secant on the cents,
    starting from one octave per unit of the dial. Returns (values with
    cutoff, note, remaining error in cents)."""
    values = dict(values)
    cutoff = float(values.get("cutoff", 5.0))
    prev = None
    err = float("nan")
    for _ in range(8):
        x = rend.render(values | {"cutoff": cutoff}, note, 1.0, quality=quality)
        a, b = measure.steady_region(x, rend.sr, min_seconds=0.3)
        seg = x[a:b]
        if 20 * math.log10(max(float(np.sqrt(np.mean(seg ** 2))), 1e-12)) < -60.0:
            raise ValueError(f"the filter does not oscillate at cutoff {cutoff:.2f}: raise EMPHASIS")
        f = measure.refine_f0(seg, rend.sr, measure.fix_octave(seg, rend.sr, measure.coarse_f0(seg, rend.sr)))
        err = 1200 * math.log2(f / f_target)
        if abs(err) <= tolerance_cents:
            break
        slope = 1200.0  # cents per unit of the dial
        if prev is not None and abs(cutoff - prev[0]) > 1e-6:
            s = (err - prev[1]) / (cutoff - prev[0])
            if s > 100.0:  # trust a secant only when it is sane
                slope = s
        prev = (cutoff, err)
        nxt = float(np.clip(cutoff - err / slope, 0.0, 10.0))
        if nxt == cutoff:
            raise ValueError(f"the self-oscillating filter cannot reach {f_target:.1f} Hz "
                             f"(cutoff {cutoff:.2f} plays {f:.1f} Hz)")
        cutoff = nxt
    return values | {"cutoff": round(cutoff, 4)}, note, err

"""Constrained estimation of unknown panel settings (commercial samples).

Only the settings listed in the sidecar's `unknown` are fitted, and only on
the *calibration* harmonics: every other judged harmonic of the reference
(H2, H4, H7, ... in rank order among those above the noise). The remaining
ones are kept to judge the model. A fixed low band (H2..H6) would not do:
below the cutoff it holds no information about the filter.

Limit: with the cutoff unknown, a smooth tilt of the model's spectrum can be
absorbed by a slightly different cutoff. Fitted samples judge the spectrum's
*shape*; documented samples (nothing unknown) judge everything.

Continuous settings (0..10 dials, or the sidecar's `fit_range` for a
setting whose upper travel the hardware take never reached and the model
turns chaotic in, such as a feedback patch's EXTERNAL INPUT level): a coarse
grid, then Nelder-Mead from its best point. Waveforms, if unknown, are discrete: each is tried and the best
kept. RANGE and TUNE are never fitted: they trade with the played note for
the same pitch.
"""
from __future__ import annotations

import itertools
import math

import numpy as np
from scipy.optimize import minimize

import measure
from render import Renderer, match_pitch

DIAL = (0.0, 10.0)
DISCRETE = {"osc1Wave": range(6), "osc2Wave": range(6), "osc3Wave": range(6)}
NOT_FITTABLE = {"osc1Range", "osc2Range", "osc3Range", "tune"}
FIT_SECONDS = 1.0
FIT_QUALITY = 1          # 4x oversampling while fitting, 8x for the final render
MAX_K = 60               # calibration harmonics are taken below this


def judged(ref: measure.Measurement, min_level_db: float) -> list[int]:
    """Harmonic numbers (k >= 2) that stand out of the noise and of min_level_db."""
    n = min(len(ref.harmonics_db), MAX_K)
    return [i + 1 for i in range(1, n) if ref.significant[i] and ref.harmonics_db[i] >= min_level_db]


def calibration_set(ref: measure.Measurement, min_level_db: float) -> list[int]:
    return judged(ref, min_level_db)[0::2]


def distance(ref: measure.Measurement, vst: measure.Measurement, ks: list[int]) -> float:
    """RMS dB gap over the harmonics `ks`."""
    gaps = [vst.harmonics_db[k - 1] - ref.harmonics_db[k - 1] for k in ks if k - 1 < len(vst.harmonics_db)]
    return float(math.sqrt(np.mean(np.square(gaps)))) if gaps else 0.0


def fit(rend: Renderer, ref: measure.Measurement, values: dict, note: int, unknown: list[str],
        ks: list[int], log=print, ranges: dict | None = None) -> tuple[dict, int, float]:
    """`ranges`: {setting: [low, high]} to search instead of the whole dial.
    Returns (fitted values, note, distance in dB on the calibration harmonics)."""
    bad = sorted(set(unknown) & NOT_FITTABLE)
    if bad:
        raise ValueError(f"cannot be estimated from the spectrum: {', '.join(bad)} (give them in `values`)")
    if len(ks) < 2 * len(unknown):
        raise ValueError(f"{len(ks)} calibration harmonics for {len(unknown)} unknowns: not enough")
    discrete = [k for k in unknown if k in DISCRETE]
    continuous = [k for k in unknown if k not in DISCRETE]
    bounds = np.array([(ranges or {}).get(k, DIAL) for k in continuous], dtype=float).reshape(-1, 2)
    lo, hi = bounds[:, 0], bounds[:, 1]
    best = (math.inf, values, note)

    for combo in itertools.product(*[DISCRETE[k] for k in discrete]):
        trial = dict(values) | dict(zip(discrete, combo))
        trial, n, _ = match_pitch(rend, trial, note, ref.f0, quality=FIT_QUALITY)

        def cost(p):
            p = np.asarray(p, dtype=float)
            v = trial | {k: float(x) for k, x in zip(continuous, np.clip(p, lo, hi))}
            x = rend.render(v, n, FIT_SECONDS, quality=FIT_QUALITY)
            m = measure.measure(x, rend.sr, f0_hint=ref.f0)
            over = float(np.sum(np.maximum(0.0, lo - p) + np.maximum(0.0, p - hi)))  # outside the range
            return distance(ref, m, ks) + 10 * over

        if continuous:
            count = 5 if len(continuous) <= 2 else 3
            # the dial's 0.5..9.5 for the whole dial, the same 5 % margins in a narrower range
            axes = [np.linspace(a + 0.05 * (b - a), b - 0.05 * (b - a), count) for a, b in zip(lo, hi)]
            grid = sorted((cost(p), p) for p in itertools.product(*axes))
            x0 = np.array(grid[0][1])
            step = np.array([ax[1] - ax[0] for ax in axes])
            mid = (lo + hi) / 2
            simplex = [x0] + [x0 + step[i] / 2 * np.eye(len(x0))[i] * (1 if x0[i] < mid[i] else -1)
                              for i in range(len(x0))]
            r = minimize(cost, x0, method="Nelder-Mead",
                         options={"initial_simplex": simplex, "xatol": 0.05, "fatol": 0.02, "maxfev": 40})
            trial = trial | {k: round(float(x), 2) for k, x in zip(continuous, np.clip(r.x, lo, hi))}
            d = float(min(r.fun, grid[0][0]))
        else:
            d = cost([])
        log(f"    fit {dict(zip(discrete, combo))} {[trial[k] for k in continuous]} -> {d:.2f} dB")
        if d < best[0]:
            best = (d, trial, n)

    d, v, n = best
    return v, n, d

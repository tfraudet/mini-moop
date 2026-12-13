"""Gaps between a reference and a render, and their OK / watch / KO verdicts."""
from __future__ import annotations

import math

import numpy as np

from measure import Measurement

RANK = {"n/a": -1, "fitted": -1, "OK": 0, "watch": 1, "KO": 2}


def grade(value: float, limits: dict) -> str:
    if value is None or not math.isfinite(value):
        return "n/a"
    a = abs(value)
    return "OK" if a <= limits["ok"] else "watch" if a <= limits["watch"] else "KO"


def worst(states) -> str:
    states = [s for s in states if RANK.get(s, -1) >= 0]
    return max(states, key=RANK.get) if states else "n/a"


def compare(ref: Measurement, vst: Measurement, th: dict, fitted: set[int] | None) -> dict:
    """`fitted`: harmonic numbers used by the fit (shown, not judged)."""
    fitted = fitted or set()
    inharmonic = ref.inharmonic_db > th["inharmonic_limit_db"]
    n = min(len(ref.harmonics_db), len(vst.harmonics_db))
    harmonics = []
    for i in range(n):
        k = i + 1
        gap = vst.harmonics_db[i] - ref.harmonics_db[i]
        h = {"k": k, "ref": ref.harmonics_db[i], "vst": vst.harmonics_db[i], "gap": round(gap, 2),
             "significant": ref.significant[i], "state": "n/a"}
        if k > 1 and not inharmonic and ref.significant[i] and ref.harmonics_db[i] >= th["min_level_db"]:
            if k in fitted:
                h["state"] = "fitted"
            else:
                for band in th["harmonics"]:
                    if band["from"] <= k <= band["to"]:
                        h["state"] = grade(gap, band)
        harmonics.append(h)

    # energy gap per octave band (H1-2, H2-4, H4-8, ...), significant harmonics only: the
    # band's power in the render against the reference's, over the same harmonics. Not the
    # mean of the harmonics' gaps in dB: a pulse's duty cycle puts a comb on its spectrum,
    # and a few tenths of a percent move the comb's zeros, which sends single harmonics
    # tens of dB apart and the mean of their gaps several dB off with the band's power
    # unchanged. The band is meant to show a tilt ("brighter at the top"); the harmonics
    # are judged one by one above.
    def energy_gap(hs):
        num = sum(10.0 ** (h["vst"] / 10.0) for h in hs)
        den = sum(10.0 ** (h["ref"] / 10.0) for h in hs)
        return 10.0 * math.log10(num / den)

    bands = []
    lo = 1
    while lo <= n:
        hi = min(n, 2 * lo - 1) if lo > 1 else 1
        sig = [h for h in harmonics[lo - 1:hi] if h["significant"] and h["k"] > 1]
        judged = [h for h in sig if h["k"] not in fitted]
        gaps = [h["gap"] for h in judged]
        if sig:
            f_lo, f_hi = lo * ref.f0, (hi + 1) * ref.f0
            mean = energy_gap(judged) if judged else energy_gap(sig)
            bands.append({"from": lo, "to": hi, "f_lo": round(f_lo), "f_hi": round(min(f_hi, 20000)),
                          "gap": round(mean, 2), "count": len(gaps),
                          "state": "n/a" if inharmonic else grade(mean, th["octave_bands"]) if gaps else "fitted"})
        lo = 2 * lo if lo > 1 else 2

    centroid_pct = 100 * (vst.centroid_hz / ref.centroid_hz - 1) if ref.centroid_hz > 0 else float("nan")
    scalars = {
        "slope_db_per_oct": {"ref": ref.slope_db_per_oct, "vst": vst.slope_db_per_oct,
                             "gap": vst.slope_db_per_oct - ref.slope_db_per_oct},
        "centroid_hz": {"ref": ref.centroid_hz, "vst": vst.centroid_hz, "gap": centroid_pct, "unit": "%"},
        "even_odd_db": {"ref": ref.even_odd_db, "vst": vst.even_odd_db, "gap": vst.even_odd_db - ref.even_odd_db},
        "thd_percent": {"ref": ref.thd_percent, "vst": vst.thd_percent, "gap": vst.thd_percent - ref.thd_percent},
        "f0_drift_cents_per_s": {"ref": ref.f0_drift_cents_per_s, "vst": vst.f0_drift_cents_per_s,
                                 "gap": vst.f0_drift_cents_per_s - ref.f0_drift_cents_per_s},
        "f0_jitter_cents": {"ref": ref.f0_jitter_cents, "vst": vst.f0_jitter_cents,
                            "gap": vst.f0_jitter_cents - ref.f0_jitter_cents},
    }
    peak_cents = 1200 * math.log2(vst.inharmonic_peak_hz / ref.inharmonic_peak_hz) \
        if inharmonic and vst.inharmonic_peak_hz > 0 else float("nan")
    scalars["inharmonic_db"] = {"ref": ref.inharmonic_db, "vst": vst.inharmonic_db,
                                "gap": vst.inharmonic_db - ref.inharmonic_db, "state": "n/a"}
    scalars["inharmonic_peak_hz"] = {"ref": ref.inharmonic_peak_hz, "vst": vst.inharmonic_peak_hz,
                                     "gap": peak_cents, "unit": "cents",
                                     "state": grade(peak_cents, th["inharmonic_peak_cents"])}
    # a slope needs a spectrum: on a near-sine (a self-oscillating filter) only harmonics far
    # below min_level_db would set it, and those are not judged one by one either
    strong = sum(1 for i in range(len(ref.harmonics_db))
                 if ref.significant[i] and ref.harmonics_db[i] >= th["min_level_db"])
    scalars["slope_db_per_oct"]["state"] = (grade(scalars["slope_db_per_oct"]["gap"], th["slope_db_per_oct"])
                                            if strong >= 4 else "n/a")
    scalars["centroid_hz"]["state"] = grade(centroid_pct, th["centroid_percent"])
    scalars["even_odd_db"]["state"] = grade(scalars["even_odd_db"]["gap"], th["even_odd_db"])
    for k in ("thd_percent", "f0_drift_cents_per_s", "f0_jitter_cents"):
        scalars[k]["state"] = "n/a"   # shown, not judged (the reference's unit and chain decide them)

    judged = [h for h in harmonics if RANK[h["state"]] >= 0]
    summary = {
        "harmonics": worst(h["state"] for h in judged),
        "harmonics_counts": {s: sum(h["state"] == s for h in judged) for s in ("OK", "watch", "KO")},
        "octave_bands": worst(b["state"] for b in bands),
        "slope": scalars["slope_db_per_oct"]["state"],
        "centroid": scalars["centroid_hz"]["state"],
        "even_odd": scalars["even_odd_db"]["state"],
    }
    if inharmonic:  # the harmonic measures describe a sound that is not periodic
        for k in ("harmonics", "octave_bands", "slope", "centroid", "even_odd"):
            summary[k] = "n/a"
        for k in ("slope_db_per_oct", "centroid_hz", "even_odd_db"):
            scalars[k]["state"] = "n/a"
        summary["inharmonic_peak"] = scalars["inharmonic_peak_hz"]["state"]
        summary["overall"] = summary["inharmonic_peak"]
        summary["note"] = (f"inharmonic reference ({ref.inharmonic_db:.1f} dB between the harmonics, "
                           f"peak {ref.inharmonic_peak_hz:.0f} Hz): only that peak is judged")
    else:
        summary["overall"] = worst(summary[k] for k in ("harmonics", "octave_bands", "slope", "centroid", "even_odd"))
    return {"harmonics": harmonics, "octave_bands": bands, "scalars": scalars, "summary": summary}


def add_relative_level(cmp: dict, gap_db: float, anchor: str, th: dict) -> None:
    """Judges a note's level against another sample of the same recording chain.

    `gap_db` is the VST's level minus the reference's, both taken relative to
    the anchor sample (`level_ref`): the gain that matches the VST to the
    reference on the anchor, minus the one on this note. Positive: the VST is
    too loud here, compared with the anchor."""
    state = grade(gap_db, th["relative_level_db"])
    cmp["scalars"]["relative_level_db"] = {"ref": None, "vst": None, "gap": gap_db, "state": state,
                                           "anchor": anchor}
    s = cmp["summary"]
    s["level"] = state
    s["overall"] = worst([s["overall"], state])

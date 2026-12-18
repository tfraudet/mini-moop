"""Two-oscillator tests: oscillators 1 and 2 at two pitches through the filter.

A sidecar with `"kind": "two-osc"` compares one steady clip (its `notes` or
`window`) where oscillators 1 and 2 play at two pitches, `pitches` giving their
frequencies in Hz to within a few percent (oscillator 1 first). Each
oscillator's harmonics are measured on their own, so a filter's slope can be
judged on two series at once.

Measurement: the whole clip in one Blackman-Harris DFT. A 5 s clip resolves
0.2 Hz, so the two oscillators' intermodulation products, which sit a few Hz
from the harmonics when the interval is near a just one, stay apart. Each
harmonic's power is summed over +/-BAND_HZ around its peak, for the
hardware's pitch wanders by a fraction of a cent. A harmonic within
COLLIDE_HZ of one of the other oscillator's is skipped: the two cannot be told
apart. Levels are in dB re the oscillator's own H1.

Pitch: oscillator 1 by the note and TUNE (oscillator 2 off), then oscillator 2
by its FREQUENCY knob (`osc2Freq`, oscillator 1 off).

Fit: one `unknown` at most, fitted on the harmonics below `fit_below_hz` (both
oscillators; shown purple, not judged), on a grid then by Brent's method. A
cutoff fitted on the filter's knee leaves the slope above it to judge.

Judged (thresholds.json): the harmonics one by one as for a single note
(`harmonics`, `min_level_db` re the oscillator's H1); the energy gap per octave
of frequency, both oscillators pooled (`octave_bands`); the balance, oscillator
2's H1 against oscillator 1's (`relative_level_db`); the level with `level_ref`."""
from __future__ import annotations

import html
import math
import pathlib

import numpy as np
import soundfile as sf
from scipy.optimize import minimize_scalar
from scipy.signal import get_window

import measure
import report
import verdict
from render import Renderer, match_pitch
from verdict import grade, worst

BAND_HZ = 1.0        # a harmonic's power: summed over +/- this around its peak
SEARCH_HZ = 3.0      # its peak: searched within +/- this of k * f0
COLLIDE_HZ = 12.0    # skipped when within this of one of the other oscillator's harmonics
NOISE_HZ = 15.0      # its noise floor: the median bin within +/- this, the peak left out
MAX_K = 64
MAX_FREQ = 18000.0
SETTLE = 1.0         # s rendered before the clip (the filter and the VCA settle)
FIT_QUALITY = 1      # 4x oversampling while fitting
DIAL = (0.0, 10.0)


class Spectrum:
    """One DFT of the whole clip, scaled so that a sine of amplitude a sums to a**2."""

    def __init__(self, x: np.ndarray, sr: float):
        w = get_window("blackmanharris", len(x))
        self.p = np.abs(np.fft.rfft(x * w)) ** 2 / (w.sum() / 2) ** 2
        self.enbw = float((w ** 2).sum() * len(w) / w.sum() ** 2)  # in bins
        self.f = np.fft.rfftfreq(len(x), 1 / sr)
        self.df = sr / len(x)

    def peak(self, f0: float, tol: float) -> float:
        """The strongest component within +/-tol of f0, interpolated."""
        m = np.abs(self.f - f0) <= tol
        i = int(np.argmax(np.where(m, self.p, -1.0)))
        if 0 < i < len(self.p) - 1:
            a, b, c = np.log(self.p[i - 1:i + 2] + 1e-300)
            den = a - 2 * b + c
            return float(self.f[i] + (0.5 * (a - c) / den if den else 0.0) * self.df)
        return float(self.f[i])

    def level(self, fk: float) -> tuple[float, float]:
        """(level, noise floor) in dBFS of the component near fk."""
        f = self.peak(fk, SEARCH_HZ)
        band = np.abs(self.f - f) <= BAND_HZ
        lvl = 10 * math.log10(self.p[band].sum() / self.enbw + 1e-30)
        around = (np.abs(self.f - f) <= NOISE_HZ) & (np.abs(self.f - f) > 2 * BAND_HZ)
        noise = float(np.median(self.p[around])) * band.sum() / self.enbw
        return lvl, 10 * math.log10(noise + 1e-30)


def measure_pair(x: np.ndarray, sr: float, pitches: list[float]) -> list[dict]:
    """Each oscillator's f0 and harmonics: k, frequency, dB re its H1, dBFS, noise, significant."""
    s = Spectrum(x, sr)
    f0s = [s.peak(p, 0.03 * p) for p in pitches]
    series = []
    for i, f0 in enumerate(f0s):
        others = [g for j, g in enumerate(f0s) if j != i]
        hs = []
        for k in range(1, MAX_K + 1):
            fk = k * f0
            if fk > MAX_FREQ:
                break
            if any(round(fk / g) >= 1 and abs(fk - round(fk / g) * g) < COLLIDE_HZ for g in others):
                if k == 1:
                    raise ValueError(f"oscillator {i + 1}'s H1 ({fk:.1f} Hz) is on one of the other's harmonics")
                continue
            lvl, noise = s.level(fk)
            hs.append({"k": k, "f": fk, "abs": lvl, "noise": noise,
                       "significant": bool(lvl >= noise + measure.NOISE_MARGIN_DB)})
        for h in hs:
            h["db"] = h["abs"] - hs[0]["abs"]
        series.append({"f0": f0, "harmonics": hs})
    return series


def rms_db(x: np.ndarray) -> float:
    return 10 * math.log10(float(np.mean(x ** 2)) + 1e-30)


def judge(ref: list[dict], vst: list[dict], th: dict, fit_below: float) -> dict:
    """Harmonics, octave bands of frequency (both oscillators pooled) and the balance."""
    rows = []
    for osc, (rs, vs) in enumerate(zip(ref, vst), start=1):
        vk = {h["k"]: h for h in vs["harmonics"]}
        for h in rs["harmonics"]:
            v = vk.get(h["k"])
            if v is None:
                continue
            row = {"osc": osc, "k": h["k"], "f": h["f"], "ref": h["db"], "vst": v["db"],
                   "gap": v["db"] - h["db"], "significant": h["significant"], "state": "n/a"}
            if h["k"] > 1 and h["significant"]:
                if h["f"] < fit_below:
                    row["state"] = "fitted"
                elif h["db"] >= th["min_level_db"]:
                    for band in th["harmonics"]:
                        if band["from"] <= h["k"] <= band["to"]:
                            row["state"] = grade(row["gap"], band)
            rows.append(row)

    def energy_gap(hs):
        return 10 * math.log10(sum(10 ** (h["vst"] / 10) for h in hs) / sum(10 ** (h["ref"] / 10) for h in hs))

    bands = []
    lo = min(s["f0"] for s in ref) * 1.5   # the first band starts above both H1s
    while lo < MAX_FREQ:
        sig = [h for h in rows if lo <= h["f"] < 2 * lo and h["k"] > 1 and h["significant"]]
        judged = [h for h in sig if h["state"] != "fitted"]
        if sig:
            gap = energy_gap(judged or sig)
            bands.append({"f_lo": round(lo), "f_hi": round(min(2 * lo, MAX_FREQ)), "count": len(judged),
                          "ref": 10 * math.log10(sum(10 ** (h["ref"] / 10) for h in judged or sig)),
                          "gap": gap, "state": grade(gap, th["octave_bands"]) if judged else "fitted"})
        lo *= 2

    balance = ((vst[1]["harmonics"][0]["abs"] - vst[0]["harmonics"][0]["abs"])
               - (ref[1]["harmonics"][0]["abs"] - ref[0]["harmonics"][0]["abs"]))
    s_bal = grade(balance, th["relative_level_db"])
    judged = [h for h in rows if verdict.RANK[h["state"]] >= 0]
    summary = {"harmonics": worst(h["state"] for h in judged),
               "harmonics_counts": {s: sum(h["state"] == s for h in judged) for s in ("OK", "watch", "KO")},
               "octave_bands": worst(b["state"] for b in bands), "balance": s_bal}
    summary["overall"] = worst([summary["harmonics"], summary["octave_bands"], s_bal])
    return {"harmonics": rows, "octave_bands": bands, "summary": summary,
            "scalars": {"balance_db": {"gap": balance, "state": s_bal}}}


def match_osc2(rend: Renderer, values: dict, note: int, f_target: float, tolerance_cents: float = 0.5) -> tuple[float, float]:
    """The osc2Freq knob that plays f_target (oscillator 1 off): secant on the error in cents."""
    def err(knob):
        y = rend.render(values | {"osc1On": 0, "osc2On": 1, "osc2Freq": knob}, note, 1.5)
        a, b = measure.steady_region(y, rend.sr, min_seconds=0.3)
        return 1200 * math.log2(measure.refine_f0(y[a:b], rend.sr, f_target) / f_target)

    k0 = float(values.get("osc2Freq", 0.0))
    e0 = err(k0)
    k1 = k0 - e0 / 100.0
    e1 = err(k1)
    for _ in range(8):
        if abs(e1) <= tolerance_cents or e1 == e0:
            break
        k0, e0, k1 = k1, e1, float(np.clip(k1 - e1 * (k1 - k0) / (e1 - e0), -7.0, 7.0))
        e1 = err(k1)
    return k1, e1


def run_note(name: str, x: np.ndarray, sr: float, spec: dict, values: dict, unknown: list[str],
             rend: Renderer, out: pathlib.Path, th: dict, log, initial_note,
             anchor_gain: float | None = None) -> tuple[dict, dict, dict]:
    """The clip: match both pitches, fit `unknown` if given, render, judge, report."""
    pitches = spec.get("pitches")
    if not pitches or len(pitches) != 2:
        raise ValueError("a two-osc test needs `pitches`: oscillator 1's and oscillator 2's frequencies")
    fit_below = float(spec.get("fit_below_hz", 0.0))
    if unknown and not fit_below:
        raise ValueError("a two-osc test fits on the harmonics below `fit_below_hz`: give it")
    ref = measure_pair(x, sr, pitches)
    f1, f2 = ref[0]["f0"], ref[1]["f0"]
    log(f"  {name}: oscillators at {f1:.3f} and {f2:.3f} Hz (ratio {f2 / f1:.5f})")

    note = int(spec.get("note", initial_note(f1, values)))
    held, note, err = match_pitch(rend, values | {"osc2On": 0}, note, f1)
    values = values | {"tune": held["tune"]}
    knob, err2 = match_osc2(rend, values, note, f2)
    values = values | {"osc2Freq": round(knob, 4)}
    log(f"    pitch: note {note}, tune {values['tune']:+.3f} st ({err:+.2f} cents), "
        f"osc2Freq {knob:+.3f} ({err2:+.2f} cents)")

    seconds = SETTLE + len(x) / sr

    def render(vals, quality=None):
        return rend.render(vals, note, seconds, quality=quality)[int(SETTLE * sr):][:len(x)]

    fit_distance = None
    if unknown:
        if len(unknown) != 1:
            raise ValueError(f"a two-osc test fits one setting, not {unknown}")
        key = unknown[0]
        lo, hi = (spec.get("fit_range") or {}).get(key, DIAL)
        keys = {(o, h["k"]) for o, s in enumerate(ref) for h in s["harmonics"]
                if 1 < h["k"] and h["f"] < fit_below and h["significant"]}

        def cost(v):
            vs = measure_pair(render(values | {key: float(v)}, FIT_QUALITY), sr, [f1, f2])
            gaps = [hv["db"] - hr["db"] for o in range(2) for hr in ref[o]["harmonics"]
                    for hv in vs[o]["harmonics"] if hv["k"] == hr["k"] and (o, hr["k"]) in keys]
            return float(np.sqrt(np.mean(np.square(gaps))))

        grid = np.linspace(lo, hi, 9)
        costs = [cost(v) for v in grid]
        i = int(np.argmin(costs))
        r = minimize_scalar(cost, bounds=(grid[max(0, i - 1)], grid[min(len(grid) - 1, i + 1)]),
                            method="bounded", options={"xatol": 0.005})
        best, fit_distance = (float(r.x), float(r.fun)) if r.fun < costs[i] else (float(grid[i]), costs[i])
        values = values | {key: round(best, 3)}
        log(f"    fit {key} {best:.3f} on {len(keys)} harmonics below {fit_below:.0f} Hz -> {fit_distance:.2f} dB rms")

    y = render(values)
    vst = measure_pair(y, sr, [f1, f2])
    cmp = judge(ref, vst, th, fit_below if unknown else 0.0)
    gain_db = rms_db(x) - rms_db(y)
    if anchor_gain is not None:
        verdict.add_relative_level(cmp, anchor_gain - gain_db, spec["level_ref"], th)

    sf.write(out / f"{name}.ref.wav", x.astype(np.float32), int(sr), subtype="FLOAT")
    sf.write(out / f"{name}.vst.wav", (y * 10 ** (gain_db / 20)).astype(np.float32), int(sr), subtype="FLOAT")
    fitted = {k: values[k] for k in unknown}
    info = {"reference": spec.get("reference") or "Other", "description": spec.get("description", ""),
            "source": spec.get("source", "?"), "license": spec.get("license", "?"), "values": values,
            "note": note, "gain_db": gain_db, "fitted": fitted, "fit_distance": fit_distance,
            "fit_below": fit_below if unknown else None, "f0s": (f1, f2),
            "ref_audio": f"{name}.ref.wav", "vst_audio": f"{name}.vst.wav"}
    page(out, name, info, ref, vst, cmp, th)
    log(f"    → {cmp['summary']['overall']}  ({out / (name + '.html')})")
    result = {"name": name, "reference": info["reference"], "summary": cmp["summary"], "fitted": fitted,
              "note": note, "values": values, "f0": f1, "gain_db": gain_db}

    def light(series):
        return [{"f0": s["f0"], "harmonics": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in h.items()}
                                              for h in s["harmonics"]]} for s in series]

    measured = {"name": name, "note": note, "values": values, "fitted": fitted, "gain_db": round(gain_db, 3),
                "reference": light(ref), "vst": light(vst), "summary": cmp["summary"],
                "octave_bands": cmp["octave_bands"], "balance_db": round(cmp["scalars"]["balance_db"]["gap"], 3)}
    return result, measured, values


def fig_spectra(ref: list[dict], vst: list[dict]) -> str:
    fig, ax = report.plt.subplots(figsize=(11, 4))
    for series, colour, who in ((ref, report.REF_C, "reference"), (vst, report.VST_C, "VST")):
        for o, (s, style) in enumerate(zip(series, ("-", "--")), start=1):
            hs = s["harmonics"]
            ax.plot([h["f"] for h in hs], [h["db"] for h in hs], style, color=colour, lw=1.2, marker=".", ms=3,
                    label=f"{who}, oscillator {o} ({s['f0']:.1f} Hz)")
    noisy = [h for s in ref for h in s["harmonics"] if not h["significant"]]
    if noisy:
        ax.plot([h["f"] for h in noisy], [h["db"] for h in noisy], "o", mfc="none", color=report.REF_C, ms=4,
                label="reference in the noise (not judged)")
    ax.set_xscale("log")
    ax.set_xlabel("Hz")
    ax.set_ylabel("dB re the oscillator's H1")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=8, loc="lower left")
    return report.png(fig)


def fig_gaps(cmp: dict, fit_below: float | None) -> str:
    fig, ax = report.plt.subplots(figsize=(11, 3.2))
    for h in cmp["harmonics"]:
        if h["k"] == 1:
            continue
        c = report.COLORS[h["state"]]
        ax.plot([h["f"], h["f"]], [0, h["gap"]], color=c, lw=1.5)
        ax.plot(h["f"], h["gap"], "o" if h["osc"] == 1 else "s", color=c if h["significant"] else "none",
                mec=c, ms=4)
    for b in cmp["octave_bands"]:
        ax.plot([b["f_lo"], b["f_hi"]], [b["gap"], b["gap"]], color="#222", lw=2)
    if fit_below:
        ax.axvline(fit_below, color=report.COLORS["fitted"], lw=0.8, ls=":")
    ax.axhline(0, color="#444", lw=0.8)
    ax.set_xscale("log")
    ax.set_xlabel("Hz")
    ax.set_ylabel("VST − reference (dB)")
    g = [h["gap"] for h in cmp["harmonics"] if h["significant"] and h["k"] > 1]
    lim = min(30, max(4, max((abs(v) for v in g), default=4) * 1.1))
    ax.set_ylim(-lim, lim)
    ax.grid(True, which="both", alpha=0.3)
    ax.set_title("circles: oscillator 1, squares: oscillator 2; hollow = in the reference's noise; "
                 "black bars = octave bands; purple = below the fit's limit (not judged)", fontsize=8)
    return report.png(fig)


def page(out: pathlib.Path, name: str, info: dict, ref: list[dict], vst: list[dict], cmp: dict, th: dict) -> None:
    s = cmp["summary"]
    src = report.source_id(info.get("reference", ""))
    fmt, badge = report.fmt, report.badge
    bands = "".join(
        f'<tr><td class="num">{b["f_lo"]}–{b["f_hi"]} Hz</td><td class="num">{b["count"]}</td>'
        f'<td class="num">{fmt(b["ref"], 1)}</td><td class="num">{fmt(b["gap"])}</td><td>{badge(b["state"])}</td></tr>'
        for b in cmp["octave_bands"])
    bal = cmp["scalars"]["balance_db"]
    rows = [f'<tr><td>Balance: oscillator 2\'s H1 against oscillator 1\'s (dB, VST − reference)</td>'
            f'<td class="num">{fmt(bal["gap"])}</td><td>{badge(bal["state"])}</td></tr>']
    lvl = cmp["scalars"].get("relative_level_db")
    if lvl:
        rows.append(f'<tr><td>Level against <a href="index.html#{src}">{html.escape(lvl["anchor"])}</a> '
                    f'(dB, VST − reference)</td><td class="num">{fmt(lvl["gap"])}</td><td>{badge(lvl["state"])}</td></tr>')
    fitted = set(info.get("fitted", {}))
    settings = "".join(
        f'<tr><td>{html.escape(k)}</td><td class="num{" fitted" if k in fitted else ""}">{v}</td></tr>'
        for k, v in sorted(info["values"].items()))
    fit_note = (f" · {', '.join(fitted)} fitted below {info['fit_below']:.0f} Hz "
                f"({info['fit_distance']:.2f} dB rms)" if info.get("fit_distance") is not None else "")
    c = s["harmonics_counts"]
    f1, f2 = info["f0s"]
    doc = f"""<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(name)}</title>
<style>{report.CSS}</style></head><body>
<p class="muted"><a href="index.html#{src}">&larr; {html.escape(info.get("reference", "all samples"))}</a></p>
<h1>{html.escape(name)} {badge(s["overall"])}</h1>
<p class="muted">{html.escape(info.get("description", ""))}<br>
source: {html.escape(info.get("source", "?"))} · licence: {html.escape(info.get("license", "?"))}<br>
two-oscillator test · oscillators at {f1:.3f} and {f2:.3f} Hz · VST level {info["gain_db"]:+.2f} dB to match{fit_note}</p>
{report.AB_JS % (info["ref_audio"], info["vst_audio"])}
<h2>Each oscillator's harmonics</h2>
<p>Judged harmonics: {c["OK"]} OK, {c["watch"]} to watch, {c["KO"]} KO → {badge(s["harmonics"])}
<span class="muted">(one by one down to {th["min_level_db"]:.0f} dB re H1; below, through the octave bands)</span></p>
{fig_spectra(ref, vst)}
{fig_gaps(cmp, info.get("fit_below"))}
<h2>Octave bands of frequency (both oscillators, energy gap)</h2>
<table><tr><th>Frequencies</th><th>Judged</th><th>Reference (band power, dB re H1)</th><th>Gap (dB)</th><th></th></tr>{bands}</table>
<h2>Levels</h2>
<table><tr><th></th><th>Gap</th><th></th></tr>{"".join(rows)}</table>
<h2>VST settings</h2>
<p class="muted">note {info["note"]}; <span class="fitted">purple</span> = estimated by the fit</p>
<table>{settings}</table>
</body></html>"""
    (out / f"{name}.html").write_text(doc)

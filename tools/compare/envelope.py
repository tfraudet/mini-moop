"""Envelope tests: a note's loudness contour, judged on its level over time.

A sidecar with `"kind": "envelope"` compares how its notes rise and die away
instead of their spectrum: typically SUSTAIN at 0, so the whole note is the
loudness contour's decay seen through the VCA. Each note's level is followed
in 1 ms steps, smoothed over one period, aligned on its onset (the first
point within 20 dB of its peak) and taken relative to its plateau (the
highest level in its first 150 ms).

Judged (thresholds.json):
  - envelope_rms_db: the rms of the gap between the two curves, from the
    onset to where the reference has fallen 45 dB;
  - envelope_time_percent: the times at which each curve has fallen 1, 3, 10,
    20 and 40 dB below its plateau, the VST's against the reference's.
`unknown` settings (one at most, typically lDecay) are fitted on the first
note's curve, as compare.py fits the spectral ones."""
from __future__ import annotations

import html
import math
import pathlib

import numpy as np
from scipy.optimize import minimize_scalar

import measure
import report
from render import Renderer, match_pitch
from verdict import grade, worst

DROPS = (1, 3, 10, 20, 40)   # dB below the plateau whose times are judged
FIT_FLOOR_DB = -45.0         # the curves are compared down to this level of the reference
DIAL = (0.0, 10.0)


class Curve:
    """A note's level (dBFS) against time (s, 0 at the onset)."""

    def __init__(self, x: np.ndarray, sr: float, f0: float):
        step = max(1, int(round(0.001 * sr)))
        frames = len(x) // step
        p = np.mean(x[: frames * step].reshape(frames, step) ** 2, axis=1)
        k = max(2, int(round(1.0 / f0 / 0.001)))  # one period (2 ms at least)
        p = np.convolve(p, np.ones(k) / k, mode="same")
        db = 10 * np.log10(np.maximum(p, 1e-20))
        t = (np.arange(frames) + 0.5) * step / sr
        on = int(np.nonzero(db > db.max() - 20.0)[0][0])
        self.onset = float(t[on])                 # in the clip (s)
        self.t = t - t[on]
        self.db = db
        early = (self.t >= 0) & (self.t < 0.15)
        self.plateau = float(db[early].max())
        self.rel = db - self.plateau

    def time_at(self, drop_db: float) -> float | None:
        """Time after the onset at which the level, once at its plateau (within
        0.5 dB), first falls `drop_db` below it."""
        top = np.nonzero((self.t >= 0) & (self.rel >= -0.5))[0]
        i = np.nonzero((np.arange(len(self.t)) > top[0]) & (self.rel < -drop_db))[0]
        return float(self.t[i[0]]) if len(i) else None

    def times(self) -> dict[int, float | None]:
        return {d: self.time_at(d) for d in DROPS}


def distance(ref: Curve, vst: Curve) -> float:
    """rms of the gap (dB) between the plateau-relative curves, from the onset
    to where the reference has fallen FIT_FLOOR_DB."""
    end = ref.time_at(-FIT_FLOOR_DB) or float(ref.t[-1])
    m = (ref.t >= 0.002) & (ref.t <= end)
    gap = np.interp(ref.t[m], vst.t, vst.rel) - ref.rel[m]
    return float(np.sqrt(np.mean(gap ** 2)))


def judge(ref: Curve, vst: Curve, th: dict) -> dict:
    rms = distance(ref, vst)
    rows = []
    rt, vt = ref.times(), vst.times()
    for d in DROPS:
        if rt[d] is None:
            continue
        gap = None if vt[d] is None else 100.0 * (vt[d] - rt[d]) / rt[d]
        state = "KO" if gap is None else grade(gap, th["envelope_time_percent"])
        rows.append({"drop_db": d, "ref": rt[d], "vst": vt[d], "gap_percent": gap, "state": state})
    s_rms = grade(rms, th["envelope_rms_db"])
    s_times = worst(r["state"] for r in rows) if rows else "n/a"
    summary = {"envelope": worst([s_rms, s_times]), "envelope_rms": s_rms, "envelope_times": s_times,
               "harmonics_counts": {"OK": 0, "watch": 0, "KO": 0}}
    summary["overall"] = summary["envelope"]
    return {"scalars": {"envelope_rms_db": {"gap": rms, "state": s_rms}}, "times": rows, "summary": summary}


def fit(render_curve, ref: Curve, values: dict, unknown: list[str], ranges: dict | None, log) -> tuple[dict, float]:
    """Fits one setting on the curve: a coarse grid, then Brent's method around its best point."""
    if len(unknown) != 1:
        raise ValueError(f"an envelope test fits one setting, not {unknown}")
    key = unknown[0]
    lo, hi = (ranges or {}).get(key, DIAL)
    cost = lambda v: distance(ref, render_curve(values | {key: float(v)}))  # noqa: E731
    grid = np.linspace(lo, hi, 9)
    costs = [cost(v) for v in grid]
    i = int(np.argmin(costs))
    a, b = grid[max(0, i - 1)], grid[min(len(grid) - 1, i + 1)]
    r = minimize_scalar(cost, bounds=(a, b), method="bounded", options={"xatol": 0.005})
    best, d = (float(r.x), float(r.fun)) if r.fun < costs[i] else (float(grid[i]), float(costs[i]))
    log(f"    fit {key} {best:.3f} -> {d:.2f} dB rms")
    return values | {key: round(best, 3)}, d


def run_note(name: str, x: np.ndarray, sr: float, spec: dict, values: dict, unknown: list[str],
             rend: Renderer, out: pathlib.Path, th: dict, log, initial_note,
             anchor_gain: float | None = None) -> tuple[dict, dict, dict]:
    """One note of an envelope test: match the pitch (on a held note), fit
    `unknown` if given, render with the reference's onset, judge, report."""
    import verdict
    f0 = measure.refine_f0(x, sr, measure.fix_octave(x, sr, measure.coarse_f0(x, sr)))
    ref = Curve(x, sr, f0)
    log(f"  {name}: f0 {f0:.3f} Hz, plateau {ref.plateau:.2f} dBFS, -20 dB at "
        f"{1000 * (ref.time_at(20) or float('nan')):.0f} ms")
    note = int(spec.get("note", initial_note(f0, values)))
    held, note, err = match_pitch(rend, values | {"lSustain": 10}, note, f0)
    values = values | {"tune": held["tune"]}
    log(f"    pitch: note {note}, tune {values['tune']:+.3f} st ({err:+.2f} cents)")

    seconds = len(x) / sr - ref.onset + 0.05
    hold = seconds - 0.05

    def render(vals):
        return rend.render(vals, note, seconds, hold=hold)

    fit_distance = None
    if unknown:
        values, fit_distance = fit(lambda v: Curve(render(v), sr, f0), ref, values, unknown,
                                   spec.get("fit_range"), log)
    y = render(values)
    vst = Curve(y, sr, f0)
    cmp = judge(ref, vst, th)
    gain_db = ref.plateau - vst.plateau
    if anchor_gain is not None:
        verdict.add_relative_level(cmp, anchor_gain - gain_db, spec["level_ref"], th)

    # the render with the reference's onset, level-matched, for listening
    shift = int(round((ref.onset - vst.onset) * sr))
    y = np.concatenate([np.zeros(max(0, shift)), y[max(0, -shift):]])[: len(x)]
    y = np.pad(y, (0, len(x) - len(y))) * 10 ** (gain_db / 20)
    import soundfile as sf
    sf.write(out / f"{name}.ref.wav", x.astype(np.float32), int(sr), subtype="FLOAT")
    sf.write(out / f"{name}.vst.wav", y.astype(np.float32), int(sr), subtype="FLOAT")
    fitted = {k: values[k] for k in unknown}
    info = {"reference": spec.get("reference") or "Other", "description": spec.get("description", ""),
            "source": spec.get("source", "?"), "license": spec.get("license", "?"), "values": values,
            "note": note, "gain_db": gain_db, "fitted": fitted, "fit_distance": fit_distance, "f0": f0,
            "ref_audio": f"{name}.ref.wav", "vst_audio": f"{name}.vst.wav"}
    page(out, name, info, ref, vst, cmp)
    log(f"    → {cmp['summary']['overall']}  ({out / (name + '.html')})")
    result = {"name": name, "reference": info["reference"], "summary": cmp["summary"], "fitted": fitted,
              "note": note, "values": values, "f0": f0, "gain_db": gain_db}
    measured = {"name": name, "note": note, "values": values, "fitted": fitted, "gain_db": round(gain_db, 3),
                "summary": cmp["summary"], "times": cmp["times"],
                "envelope_rms_db": round(cmp["scalars"]["envelope_rms_db"]["gap"], 3)}
    return result, measured, values


def fig_curves(ref: Curve, vst: Curve) -> str:
    fig, ax = report.plt.subplots(1, 2, figsize=(11, 3.6))
    end = (ref.time_at(-FIT_FLOOR_DB) or float(ref.t[-1])) + 0.1
    for a, (xmax, ymin) in zip(ax, ((end, FIT_FLOOR_DB - 10), (min(0.5, end), -25))):
        a.plot(ref.t, ref.rel, color=report.REF_C, lw=1.6, label="reference")
        a.plot(vst.t, vst.rel, color=report.VST_C, lw=1.0, label="VST")
        a.set_xlim(-0.02, xmax)
        a.set_ylim(ymin, 2)
        a.set_xlabel("s after the onset")
        a.grid(alpha=0.3)
    ax[0].set_ylabel("dB re plateau")
    ax[0].legend()
    ax[1].set_title("first half second", fontsize=10)
    return report.png(fig)


def page(out: pathlib.Path, name: str, info: dict, ref: Curve, vst: Curve, cmp: dict) -> None:
    s = cmp["summary"]
    src = report.source_id(info.get("reference", ""))
    fmt = report.fmt
    times = "".join(
        f'<tr><td>−{r["drop_db"]} dB</td><td class="num">{fmt(1000 * r["ref"], 0)}</td>'
        f'<td class="num">{fmt(None if r["vst"] is None else 1000 * r["vst"], 0)}</td>'
        f'<td class="num">{fmt(r["gap_percent"], 1)} %</td><td>{report.badge(r["state"])}</td></tr>'
        for r in cmp["times"])
    rms = cmp["scalars"]["envelope_rms_db"]
    rows = [f'<tr><td>Curve gap, rms (dB)</td><td class="num">{fmt(rms["gap"])}</td>'
            f'<td>{report.badge(rms["state"])}</td></tr>']
    lvl = cmp["scalars"].get("relative_level_db")
    if lvl:
        rows.append(f'<tr><td>Plateau against <a href="index.html#{src}">{html.escape(lvl["anchor"])}</a> '
                    f'(dB, VST − reference)</td><td class="num">{fmt(lvl["gap"])}</td>'
                    f'<td>{report.badge(lvl["state"])}</td></tr>')
    fitted = set(info.get("fitted", {}))
    settings = "".join(
        f'<tr><td>{html.escape(k)}</td><td class="num{" fitted" if k in fitted else ""}">{v}</td></tr>'
        for k, v in sorted(info["values"].items()))
    fit_note = (f" · fit distance {info['fit_distance']:.2f} dB rms" if info.get("fit_distance") is not None else "")
    doc = f"""<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(name)}</title>
<style>{report.CSS}</style></head><body>
<p class="muted"><a href="index.html#{src}">&larr; {html.escape(info.get("reference", "all samples"))}</a></p>
<h1>{html.escape(name)} {report.badge(s["overall"])}</h1>
<p class="muted">{html.escape(info.get("description", ""))}<br>
source: {html.escape(info.get("source", "?"))} · licence: {html.escape(info.get("license", "?"))}<br>
envelope test · f0 {info["f0"]:.3f} Hz · reference plateau {ref.plateau:.2f} dBFS ·
VST level {info["gain_db"]:+.2f} dB to match{fit_note}</p>
{report.AB_JS % (info["ref_audio"], info["vst_audio"])}
<h2>Level against time</h2>
{fig_curves(ref, vst)}
<table><tr><th></th><th>Gap</th><th></th></tr>{"".join(rows)}</table>
<h2>Times below the plateau (ms after the onset)</h2>
<table><tr><th>Fallen by</th><th>Reference</th><th>VST</th><th>Gap</th><th></th></tr>{times}</table>
<h2>VST settings</h2>
<p class="muted">note {info["note"]}; <span class="fitted">purple</span> = estimated by the fit</p>
<table>{settings}</table>
</body></html>"""
    (out / f"{name}.html").write_text(doc)

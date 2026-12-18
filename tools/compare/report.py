"""HTML reports: one page per sample and an index with the verdicts."""
from __future__ import annotations

import base64
import html
import io
import json
import math
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from measure import Measurement  # noqa: E402

COLORS = {"OK": "#2e7d32", "watch": "#ef8f00", "KO": "#c62828", "fitted": "#7e57c2", "n/a": "#9e9e9e"}
REF_C, VST_C = "#1f5fa8", "#d9480f"

CSS = """
body{font-family:-apple-system,Helvetica,Arial,sans-serif;margin:24px auto;max-width:1100px;color:#222}
h1{font-size:22px;margin-bottom:4px} h2{font-size:17px;margin-top:28px;border-bottom:1px solid #ddd}
table{border-collapse:collapse;font-size:13px} td,th{padding:4px 8px;border-bottom:1px solid #eee;text-align:left}
th{background:#f6f6f6} .num{text-align:right;font-variant-numeric:tabular-nums}
.st{display:inline-block;padding:1px 7px;border-radius:9px;color:#fff;font-size:12px}
.muted{color:#777;font-size:12px} img{max-width:100%} .fitted{color:#7e57c2;font-weight:600}
button{font-size:14px;padding:6px 14px;margin-right:8px}
.tabs{margin:12px 0 16px} .tabs a{display:inline-block;padding:6px 14px;margin-right:6px;border:1px solid #ccc;
border-radius:16px;color:#222;text-decoration:none;font-size:14px} .tabs a.on{background:#222;color:#fff;border-color:#222}
"""

# The index's tabs, in this order; the first is shown by default. Who recorded each:
SOURCES = {
    "Starsky Carr": "a Minimoog Model D, Starsky Carr's shootout takes (shared on Gearspace)",
    "Behringer Model-D": "a Behringer Model-D clone, not a Moog, recorded by Idle Foundry",
    "Legowelt": "Legowelt's 1970s Minimoog #5529, a sample pack: settings fitted",
    "UAD Minimoog": "Universal Audio's Minimoog plug-in, an emulation and not hardware, bounced for this project",
}


def source_id(reference: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in reference.lower()).strip("-") or "other"

AB_JS = """
<div><audio id="a-ref" src="%s" preload="auto"></audio><audio id="a-vst" src="%s" preload="auto"></audio>
<button onclick="ab.play()">&#9654; Play</button><button onclick="ab.stop()">&#9632; Stop</button>
<button id="ab-btn" onclick="ab.toggle()">Listening: reference</button>
<span class="muted">levels matched; switch while playing (key A/B or space)</span></div>
<script>
const ab = {cur:'ref',
  el(w){return document.getElementById('a-'+w)},
  play(){const o=this.cur==='ref'?'vst':'ref';this.el(o).pause();this.el(this.cur).play()},
  stop(){for(const w of ['ref','vst']){this.el(w).pause();this.el(w).currentTime=0}},
  toggle(){const o=this.cur,n=o==='ref'?'vst':'ref',playing=!this.el(o).paused;
    this.el(n).currentTime=this.el(o).currentTime;this.el(o).pause();if(playing)this.el(n).play();
    this.cur=n;document.getElementById('ab-btn').textContent='Listening: '+(n==='ref'?'reference':'VST')}};
document.addEventListener('keydown',e=>{if(e.key==='a'||e.key==='b'||e.key===' '){e.preventDefault();
  if(e.key===' ')ab.toggle();else if((e.key==='a')!==(ab.cur==='ref'))ab.toggle()}});
</script>
"""


def badge(state: str) -> str:
    return f'<span class="st" style="background:{COLORS.get(state, "#999")}">{html.escape(state)}</span>'


def fmt(v, digits=2) -> str:
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "–"
    return f"{v:.{digits}f}"


def png(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return '<img src="data:image/png;base64,%s">' % base64.b64encode(buf.getvalue()).decode()


def fig_spectrum(ref: Measurement, vst: Measurement, cmp: dict) -> str:
    n = len(cmp["harmonics"])
    k = np.arange(1, n + 1)
    sig = np.array(ref.significant[:n])
    r = np.array(ref.harmonics_db[:n])
    v = np.array(vst.harmonics_db[:n])
    noise = np.array(ref.noise_db[:n]) - ref.harmonics_abs_db[0]
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(k, noise, color="#bbb", lw=1, label="reference noise floor")
    # one line through the odd harmonics (H1, H3...) and a dashed one through the
    # even: a single line would zigzag between them on most waveforms
    odd, even = k % 2 == 1, k % 2 == 0
    for series, colour, name in ((r, REF_C, "reference"), (v, VST_C, "VST")):
        ax.plot(k[odd], series[odd], "-", color=colour, lw=1.4, label=f"{name}, odd harmonics")
        ax.plot(k[even], series[even], "--", color=colour, lw=1.1, label=f"{name}, even harmonics")
    if (~sig).any():
        ax.plot(k[~sig], r[~sig], "o", mfc="none", color=REF_C, ms=4, label="reference in the noise (not judged)")
    ax.set_xscale("log")
    ax.set_xlabel(f"harmonic number (f0 = {ref.f0:.2f} Hz)")
    ax.set_ylabel("dB re H1")
    ax.set_ylim(max(-120, min(np.min(r), np.min(v)) - 5), 5)
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=8, loc="lower left")
    return png(fig)


def fig_gaps(cmp: dict, th: dict) -> str:
    hs = [h for h in cmp["harmonics"] if h["k"] > 1 and h["k"] <= 60]
    fig, ax = plt.subplots(figsize=(11, 3.2))
    for h in hs:
        c = COLORS[h["state"]]
        ax.bar(h["k"], h["gap"], color=c if h["significant"] else "none", edgecolor=c, width=0.7)
    for band in th["harmonics"]:
        lo, hi = band["from"] - 0.5, min(band["to"], 60) + 0.5
        for lim, a in ((band["ok"], 0.12), (band["watch"], 0.06)):
            ax.fill_between([lo, hi], -lim, lim, color="#2e7d32", alpha=a, lw=0)
    ax.axhline(0, color="#444", lw=0.8)
    ax.set_xlabel("harmonic number")
    ax.set_ylabel("VST − reference (dB)")
    g = [h["gap"] for h in hs if h["significant"]]
    lim = min(30, max(4, max((abs(x) for x in g), default=4) * 1.1))
    ax.set_ylim(-lim, lim)
    ax.grid(True, axis="y", alpha=0.3)
    ax.set_title("hollow = in the reference's noise; grey = below min_level_db; "
                 "purple = calibration harmonics used by the fit", fontsize=8)
    return png(fig)


def fig_samples(x: np.ndarray, y: np.ndarray, sr: float, ref: Measurement) -> str:
    """The two takes as recorded / rendered (VST level-matched): the whole take,
    then a few raw periods from the middle of the held part, the VST shifted
    (and inverted if that fits better) to line up with the reference."""
    fig = plt.figure(figsize=(11, 5.6))
    gs = fig.add_gridspec(3, 1, height_ratios=[1, 1, 1.4], hspace=0.45)
    t = np.arange(len(x)) / sr
    lim = 1.05 * max(np.max(np.abs(x)), np.max(np.abs(y)), 1e-9)
    for row, (sig, label, c) in enumerate(((x, "reference", REF_C), (y, "VST (level-matched)", VST_C))):
        ax = fig.add_subplot(gs[row])
        ax.plot(t[: len(sig)], sig, color=c, lw=0.4)
        ax.axvspan(*ref.steady, color="#ddd", alpha=0.5, lw=0)
        ax.set_ylim(-lim, lim)
        ax.set_xlim(0, len(x) / sr)
        ax.set_ylabel(label, fontsize=8)
        ax.grid(True, alpha=0.3)
    ax.set_xlabel("s (grey: held part used for the measurements)")

    # zoom: 4 periods in the middle of the held part
    period = sr / ref.f0
    n = int(round(4 * period))
    mid = int((ref.steady[0] + ref.steady[1]) / 2 * sr)
    a = max(0, mid - n // 2)
    r = x[a:a + n]
    best, shift, sign = -np.inf, 0, 1.0
    span = int(np.ceil(period))
    for d in range(-span, span + 1):
        b = a + d
        if b < 0 or b + n > len(y):
            continue
        v = y[b:b + n]
        for sg in (1.0, -1.0):
            c = float(np.dot(r, sg * v))
            if c > best:
                best, shift, sign = c, d, sg
    v = sign * y[a + shift:a + shift + n]
    ax = fig.add_subplot(gs[2])
    tz = np.arange(len(r)) / sr * 1000
    ax.plot(tz, r, color=REF_C, label="reference")
    ax.plot(tz[: len(v)], v, color=VST_C, label="VST" + (" (inverted)" if sign < 0 else ""))
    ax.set_xlabel(f"ms, from {a / sr:.3f} s (4 periods, raw)")
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(True, alpha=0.3)
    return png(fig)


def fig_period(ref: Measurement, vst: Measurement) -> str:
    r = np.array(ref.period)
    v = np.array(vst.period)
    r = r / (np.max(np.abs(r)) or 1)
    v = v / (np.max(np.abs(v)) or 1)
    flip = np.dot(r, -v) > np.dot(r, v)
    if flip:
        v = -v
    t = np.linspace(0, 1, len(r), endpoint=False)
    fig, ax = plt.subplots(figsize=(11, 3))
    ax.plot(np.r_[t, t + 1], np.r_[r, r], color=REF_C, label="reference")
    ax.plot(np.r_[t, t + 1], np.r_[v, v], color=VST_C, label="VST" + (" (inverted)" if flip else ""))
    ax.set_xlabel("periods (fundamental's phase aligned)")
    ax.set_title("display only: the recording chain shifts the harmonics' phases", fontsize=8)
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)
    return png(fig)


def fig_time(ref: Measurement, vst: Measurement, gain_db: float) -> str:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3))
    a1.plot(ref.env_t, ref.env_db, color=REF_C, label="reference")
    a1.plot(vst.env_t, np.array(vst.env_db) + gain_db, color=VST_C, label=f"VST {gain_db:+.1f} dB")
    a1.axvspan(*ref.steady, color="#ddd", alpha=0.5, lw=0)
    peak = max(max(ref.env_db), max(vst.env_db) + gain_db)
    a1.set_ylim(peak - 60, peak + 3)
    a1.set_xlabel("s")
    a1.set_ylabel("20 ms RMS (dBFS)")
    a1.legend(fontsize=8)
    a1.grid(True, alpha=0.3)
    a2.plot(ref.track_t, ref.track_cents, color=REF_C, label="reference")
    a2.plot(vst.track_t, np.array(vst.track_cents) + 1200 * math.log2(vst.f0 / ref.f0), color=VST_C, label="VST")
    a2.set_xlabel("s")
    a2.set_ylabel(f"cents re {ref.f0:.2f} Hz")
    a2.legend(fontsize=8)
    a2.grid(True, alpha=0.3)
    return png(fig)


def sample_page(out: pathlib.Path, name: str, info: dict, ref: Measurement, vst: Measurement,
                cmp: dict, th: dict, x: np.ndarray, y: np.ndarray, sr: float) -> None:
    """`x`: the reference take, `y`: the VST render, level-matched, same timing."""
    s = cmp["summary"]
    rows = []
    for key, label in (("slope_db_per_oct", "Spectral slope (dB/oct)"), ("centroid_hz", "Centroid (Hz)"),
                       ("even_odd_db", "Even / odd from H3 (dB)"), ("thd_percent", "THD (%)"),
                       ("f0_drift_cents_per_s", "f0 drift (cents/s)"), ("f0_jitter_cents", "f0 jitter (cents)"),
                       ("inharmonic_db", "Energy between harmonics (dB re total)"),
                       ("inharmonic_peak_hz", "Strongest inharmonic component (Hz)")):
        d = cmp["scalars"][key]
        unit = {"%": " %", "cents": " cents"}.get(d.get("unit"), "")
        rows.append(f'<tr><td>{label}</td><td class="num">{fmt(d["ref"])}</td><td class="num">{fmt(d["vst"])}</td>'
                    f'<td class="num">{fmt(d["gap"])}{unit}</td><td>{badge(d["state"])}</td></tr>')
    lvl = cmp["scalars"].get("relative_level_db")
    if lvl:  # judged against another sample of the same recording chain
        rows.insert(0, f'<tr><td>Level against <a href="index.html#{source_id(info.get("reference", ""))}">'
                       f'{html.escape(lvl["anchor"])}</a> (dB, VST − reference)</td><td class="num">–</td>'
                       f'<td class="num">–</td><td class="num">{fmt(lvl["gap"])}</td><td>{badge(lvl["state"])}</td></tr>')
    bands = "".join(
        f'<tr><td>H{b["from"]}–H{b["to"]}</td><td class="num">{b["f_lo"]}–{b["f_hi"]} Hz</td>'
        f'<td class="num">{b["count"]}</td><td class="num">{fmt(b["gap"])}</td><td>{badge(b["state"])}</td></tr>'
        for b in cmp["octave_bands"])
    fitted = set(info.get("fitted", {}))
    settings = "".join(
        f'<tr><td>{html.escape(k)}</td><td class="num{" fitted" if k in fitted else ""}">{v}</td></tr>'
        for k, v in sorted(info["values"].items()))
    c = s["harmonics_counts"]
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(name)}</title>
<style>{CSS}</style></head><body>
<p class="muted"><a href="index.html#{source_id(info.get("reference", ""))}">&larr; {html.escape(info.get("reference", "all samples"))}</a></p>
<h1>{html.escape(name)} {badge(s["overall"])}</h1>
<p class="muted">{html.escape(info.get("description", ""))}<br>
source: {html.escape(info.get("source", "?"))} · licence: {html.escape(info.get("license", "?"))}<br>
reference f0 {ref.f0:.3f} Hz · VST f0 {vst.f0:.3f} Hz ({1200 * math.log2(vst.f0 / ref.f0):+.2f} cents) ·
steady part {ref.steady[0]:.2f}–{ref.steady[1]:.2f} s · VST level {info["gain_db"]:+.2f} dB to match
{" · fit distance %.2f dB on %d calibration harmonics (purple, not judged)" % (info["fit_distance"], len(info["fit_harmonics"])) if info.get("fit_harmonics") else ""}</p>
{AB_JS % (info["ref_audio"], info["vst_audio"])}
<h2>Samples</h2>
<table><tr><td>Reference</td><td><audio controls preload="none" src="{info["ref_audio"]}"></audio></td>
<td>VST (level-matched)</td><td><audio controls preload="none" src="{info["vst_audio"]}"></audio></td></tr></table>
{fig_samples(x, y, sr, ref)}
<h2>Harmonics</h2>
{'<p><b>' + html.escape(s["note"]) + '</b></p>' if s.get("note") else ""}
<p>Judged harmonics: {c["OK"]} OK, {c["watch"]} to watch, {c["KO"]} KO → {badge(s["harmonics"])}</p>
{fig_spectrum(ref, vst, cmp)}
{fig_gaps(cmp, th)}
<h2>Octave bands (energy gap)</h2>
<table><tr><th>Harmonics</th><th>Frequencies</th><th>Count</th><th>Gap (dB)</th><th></th></tr>{bands}</table>
<h2>Summary measurements</h2>
<table><tr><th></th><th>Reference</th><th>VST</th><th>Gap</th><th></th></tr>{"".join(rows)}</table>
<h2>Averaged period</h2>
{fig_period(ref, vst)}
<h2>Level and pitch over time</h2>
{fig_time(ref, vst, info["gain_db"])}
<h2>VST settings</h2>
<p class="muted">note {info["note"]}; <span class="fitted">purple</span> = estimated by the fit</p>
<table>{settings}</table>
</body></html>"""
    (out / f"{name}.html").write_text(page)


def index_page(out: pathlib.Path, results: list[dict]) -> None:
    cols = ("overall", "harmonics", "octave_bands", "slope", "centroid", "even_odd", "level", "envelope")
    groups: dict[str, list[str]] = {}
    for r in results:
        rows = groups.setdefault(r.get("reference") or "Other", [])
        if "error" in r:
            rows.append(f'<tr><td>{html.escape(r["name"])}</td><td colspan="{len(cols) + 1}">'
                        f'{badge("KO")} {html.escape(r["error"])}</td></tr>')
            continue
        s = r["summary"]
        cells = "".join(f"<td>{badge(s.get(c, 'n/a'))}</td>" for c in cols)
        c = s.get("harmonics_counts", {"OK": 0, "watch": 0, "KO": 0})
        rows.append(f'<tr><td><a href="{html.escape(r["name"])}.html">{html.escape(r["name"])}</a></td>{cells}'
                    f'<td class="num">{c["OK"]}/{c["watch"]}/{c["KO"]}</td>'
                    f'<td class="muted">{"fit" if r.get("fitted") else "documented"}'
                    f'{" · inharmonic" if s.get("note") else ""}</td></tr>')
    order = [g for g in SOURCES if g in groups] + sorted(g for g in groups if g not in SOURCES)
    head = "".join(f"<th>{c.replace('_', ' ')}</th>" for c in cols)
    tabs, panes = [], []
    for g in order:
        gid = source_id(g)
        states = [r["summary"]["overall"] if "error" not in r else "KO"
                  for r in results if (r.get("reference") or "Other") == g]
        count = " / ".join(f"{states.count(k)} {k}" for k in ("OK", "watch", "KO"))
        tabs.append(f'<a href="#{gid}" data-src="{gid}">{html.escape(g)} <span class="muted">({len(states)})</span></a>')
        panes.append(f'<section id="{gid}" data-src="{gid}"><p class="muted">{html.escape(SOURCES.get(g, ""))}'
                     f'{" · " if g in SOURCES else ""}{count}</p>'
                     f'<table><tr><th>Sample</th>{head}<th>H OK/watch/KO</th><th></th></tr>{"".join(groups[g])}</table>'
                     f'</section>')
    default = source_id(order[0]) if order else ""
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>Mini Moop vs hardware</title>
<style>{CSS}</style></head><body><h1>Mini Moop vs hardware references</h1>
<nav class="tabs">{"".join(tabs)}</nav>{"".join(panes)}
<p class="muted">Thresholds: tools/compare/thresholds.json</p>
<script>
function show(){{const id=(location.hash||'#{default}').slice(1);
  const known=[...document.querySelectorAll('section[data-src]')].some(s=>s.id===id);
  const cur=known?id:'{default}';
  for(const s of document.querySelectorAll('section[data-src]'))s.style.display=s.id===cur?'':'none';
  for(const a of document.querySelectorAll('.tabs a'))a.classList.toggle('on',a.dataset.src===cur)}}
window.addEventListener('hashchange',show);show();
</script></body></html>"""
    (out / "index.html").write_text(page)
    (out / "summary.json").write_text(json.dumps(results, indent=1))

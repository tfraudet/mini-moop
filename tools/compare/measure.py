"""Phase-insensitive measurements of a held note (reference recording or render).

Everything is computed on the steady part of the note: after the attack,
before the release. The harmonic amplitudes are DFTs at exact multiples of the
measured f0 (as tools/spice/a440_harmonics.py does), with a Blackman-Harris
window, so a recording chain that shifts phases (AC coupling, converters)
does not change them. They are taken on frames of 32 periods, each at its own
f0, and their powers averaged: over the whole segment, a hardware unit's pitch
wander (a tenth of a cent is 1 Hz at 20 kHz) would smear the top harmonics off
their bins, and a render that does not wander would look several dB brighter.

    python measure.py <file.wav|flac>    prints the measurements
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import asdict, dataclass, field

import numpy as np
import soundfile as sf
from scipy.signal import get_window

MAX_FREQ = 20000.0        # harmonics above this are not measured
MAX_HARMONICS = 400
NOISE_MARGIN_DB = 6.0     # a harmonic must be this far above the noise floor to count
ENV_WINDOW = 0.020        # 20 ms RMS windows (level over time)
PERIOD_BINS = 256         # averaged period resolution
FRAME_PERIODS = 32        # harmonic levels: frame length (Blackman-Harris lobe of 4 bins = f0 / 8)


def load(path) -> tuple[np.ndarray, float]:
    """Mono float64 signal (channels averaged) and its sample rate."""
    x, sr = sf.read(str(path), dtype="float64", always_2d=True)
    return x.mean(axis=1), float(sr)


def rms_envelope(x: np.ndarray, sr: float, window: float = ENV_WINDOW) -> tuple[np.ndarray, np.ndarray]:
    """RMS level in dBFS over consecutive windows; returns (times, dB)."""
    n = max(1, int(round(window * sr)))
    frames = len(x) // n
    if frames == 0:
        return np.zeros(1), np.array([-200.0])
    r = np.sqrt(np.mean(x[: frames * n].reshape(frames, n) ** 2, axis=1))
    return (np.arange(frames) + 0.5) * n / sr, 20 * np.log10(np.maximum(r, 1e-10))


def active_region(x: np.ndarray, sr: float) -> tuple[int, int]:
    """First and last sample where the level is within 30 dB of its peak."""
    t, db = rms_envelope(x, sr)
    on = np.nonzero(db > db.max() - 30.0)[0]
    n = int(round(ENV_WINDOW * sr))
    return int(on[0] * n), int(min(len(x), (on[-1] + 1) * n))


def note_segments(x: np.ndarray, sr: float, min_gap: float = 0.1, min_len: float = 0.3) -> list[tuple[int, int]]:
    """The notes of a take: runs within 30 dB of the peak level, gaps shorter
    than `min_gap` merged, runs shorter than `min_len` dropped."""
    t, db = rms_envelope(x, sr)
    n = int(round(ENV_WINDOW * sr))
    on = db > db.max() - 30.0
    runs, start = [], None
    for i, v in enumerate(np.r_[on, False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append([start, i])
            start = None
    merged = []
    for r in runs:
        if merged and (r[0] - merged[-1][1]) * n < min_gap * sr:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    return [(a * n, min(len(x), b * n)) for a, b in merged if (b - a) * n >= min_len * sr]


def steady_region(x: np.ndarray, sr: float, min_seconds: float = 0.4) -> tuple[int, int]:
    """The held part: the active region without its attack and release.

    Starts once the level has settled (within 1 dB of the held level, and at
    least 150 ms in) and stops before the level falls 1 dB below it."""
    a, b = active_region(x, sr)
    t, db = rms_envelope(x, sr)
    n = int(round(ENV_WINDOW * sr))
    ia, ib = a // n, max(a // n + 1, b // n)
    body = db[ia:ib]
    held = np.median(body[len(body) // 3:]) if len(body) > 3 else body.max()
    near = np.nonzero(np.abs(body - held) < 1.0)[0]
    if len(near) == 0:
        start, end = a, b
    else:
        start = max(a + int(0.15 * sr), (ia + near[0]) * n)
        end = min(b, (ia + near[-1] + 1) * n)
    if end - start < min_seconds * sr:  # short notes: take what there is
        start, end = a + (b - a) // 5, b - (b - a) // 10
    return int(start), int(end)


def coarse_f0(x: np.ndarray, sr: float, fmin: float = 15.0, fmax: float = 5000.0, threshold: float = 0.1) -> float:
    """YIN (de Cheveigné & Kawahara 2002): the first dip of the cumulative-mean
    normalised difference below `threshold`. Unlike the plain autocorrelation,
    a strong resonance (emphasis) does not pass for the period."""
    tau_max = min(int(sr / fmin), len(x) // 3)
    w = min(len(x) - tau_max, int(0.25 * sr))
    if w < 64:
        raise ValueError("signal too short for a pitch estimate")
    seg = x[: w + tau_max] - np.mean(x[: w + tau_max])
    # d(tau) = sum_{j<w} (x_j - x_{j+tau})^2 = e0 + e(tau) - 2 r(tau)
    n = 1 << int(math.ceil(math.log2(len(seg) + w)))
    r = np.fft.irfft(np.conj(np.fft.rfft(seg[:w], n)) * np.fft.rfft(seg, n), n)[: tau_max + 1]
    sq = np.concatenate([[0.0], np.cumsum(seg ** 2)])
    e = sq[w:w + tau_max + 1] - sq[:tau_max + 1]
    d = sq[w] + e - 2 * r
    d[0] = 0.0
    cmnd = np.ones_like(d)
    cum = np.cumsum(d[1:])
    cmnd[1:] = d[1:] * np.arange(1, len(d)) / np.maximum(cum, 1e-30)
    lo = max(2, int(sr / fmax))
    tau = None
    below = np.nonzero(cmnd[lo:tau_max] < threshold)[0]
    if len(below):
        tau = lo + below[0]
        while tau + 1 < tau_max and cmnd[tau + 1] < cmnd[tau]:
            tau += 1
    else:
        tau = lo + int(np.argmin(cmnd[lo:tau_max]))
    if 1 <= tau < len(cmnd) - 1:  # parabolic interpolation
        y0, y1, y2 = cmnd[tau - 1], cmnd[tau], cmnd[tau + 1]
        den = y0 - 2 * y1 + y2
        frac = 0.5 * (y0 - y2) / den if den != 0 else 0.0
    else:
        frac = 0.0
    return sr / (tau + frac)


def fix_octave(x: np.ndarray, sr: float, f0: float) -> float:
    """YIN can lock on a multiple of the period when the fundamental is weak
    against a resonance: take the first multiple m of f0 whose component is
    within 25 dB of the strongest of the first four."""
    seg = x[: int(min(len(x), sr))]
    w = get_window("blackmanharris", len(seg))
    amp = np.abs(dft_at(seg, w, f0 * np.arange(1, 5), sr))
    db = 20 * np.log10(np.maximum(amp / amp.max(), 1e-12))
    m = 1 + int(np.nonzero(db > -25.0)[0][0])
    return f0 * m


def dft_at(x: np.ndarray, w: np.ndarray, freqs: np.ndarray, sr: float) -> np.ndarray:
    """Complex amplitudes of `x` (windowed by `w`) at the given frequencies,
    scaled so a sine of amplitude A gives |A|."""
    n = np.arange(len(x))
    xw = x * w
    scale = 2.0 / w.sum()
    out = np.empty(len(freqs), dtype=complex)
    for i, f in enumerate(freqs):
        out[i] = scale * np.dot(xw, np.exp(-2j * np.pi * f * n / sr))
    return out


def pitch_track(x: np.ndarray, sr: float, f0: float) -> tuple[np.ndarray, np.ndarray]:
    """f0 over time, from the phase advance of the fundamental between
    overlapping frames (8 periods long, hop of 2 periods)."""
    size = int(round(8 * sr / f0))
    hop = max(1, int(round(2 * sr / f0)))
    if len(x) < size + hop:
        return np.array([len(x) / 2 / sr]), np.array([f0])
    w = get_window("hann", size)
    n = np.arange(size)
    ker = w * np.exp(-2j * np.pi * f0 * n / sr)
    starts = np.arange(0, len(x) - size, hop)
    ph = np.array([np.angle(np.dot(x[s:s + size], ker)) for s in starts])
    # each frame's phase advances by 2 pi f hop / sr: the excess over f0's is
    # the deviation (unambiguous while |f - f0| < f0 / 4)
    expected = 2 * np.pi * f0 * hop / sr
    dphi = np.angle(np.exp(1j * (np.diff(ph) - expected)))
    freqs = f0 + dphi * sr / (2 * np.pi * hop)
    times = (starts[1:] + size / 2) / sr
    return times, freqs


def refine_f0(x: np.ndarray, sr: float, f0: float) -> float:
    for _ in range(3):
        _, track = pitch_track(x, sr, f0)
        f0 = float(np.median(track))
    return f0


def harmonic_levels(seg: np.ndarray, sr: float, f0: float, ks: np.ndarray,
                    tt: np.ndarray, tf: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Harmonic amplitudes (rms over frames of FRAME_PERIODS periods, half
    overlapping, each frame at its own f0 from the pitch track `tt`, `tf`),
    the frames' averaged amplitude spectrum and its bin width. A segment
    shorter than two frames is one frame."""
    size = int(round(FRAME_PERIODS * sr / f0))
    if len(seg) < 2 * size:
        size = len(seg)
    hop = max(1, size // 2)
    w = get_window("blackmanharris", size)
    starts = np.arange(0, len(seg) - size + 1, hop)
    power = np.zeros(len(ks))
    spec = np.zeros(size // 2 + 1)
    for a in starts:
        frame = seg[a:a + size]
        inside = (tt >= a / sr) & (tt <= (a + size) / sr)
        fl = float(np.mean(tf[inside])) if inside.any() else f0
        power += np.abs(dft_at(frame, w, ks * fl, sr)) ** 2
        spec += (np.abs(np.fft.rfft(frame * w)) * 2.0 / w.sum()) ** 2
    return np.sqrt(power / len(starts)), np.sqrt(spec / len(starts)), sr / size


@dataclass
class Measurement:
    sr: float
    duration: float
    steady: tuple[float, float]             # seconds
    f0: float
    f0_drift_cents_per_s: float
    f0_jitter_cents: float
    rms_db: float                           # steady part, dBFS
    harmonics_db: list[float]               # H1..Hn, dB re H1 (H1 = 0)
    harmonics_abs_db: list[float]           # dBFS
    noise_db: list[float]                   # noise floor around each harmonic, dBFS
    significant: list[bool]                 # harmonic above the noise floor + margin
    slope_db_per_oct: float
    centroid_hz: float
    even_odd_db: float                      # even harmonics vs odd ones from H3
    thd_percent: float
    inharmonic_db: float                    # energy away from the harmonics, dB re total
    inharmonic_peak_hz: float               # strongest component away from the harmonics
    period: list[float] = field(default_factory=list)       # averaged cycle, H1 phase at 0
    env_t: list[float] = field(default_factory=list)
    env_db: list[float] = field(default_factory=list)
    track_t: list[float] = field(default_factory=list)
    track_cents: list[float] = field(default_factory=list)   # re f0

    def to_json(self, light: bool = False) -> dict:
        d = asdict(self)
        if light:
            for k in ("period", "env_t", "env_db", "track_t", "track_cents"):
                d.pop(k)
        return d


def _round(a, digits=3):
    return [round(float(v), digits) for v in a]


def measure(x: np.ndarray, sr: float, f0_hint: float | None = None) -> Measurement:
    s, e = steady_region(x, sr)
    seg = x[s:e] - np.mean(x[s:e])
    f0 = refine_f0(seg, sr, f0_hint or fix_octave(seg, sr, coarse_f0(seg, sr)))

    # a whole number of periods
    periods = math.floor(len(seg) * f0 / sr)
    seg = seg[: int(round(periods * sr / f0))]

    kmax = int(min(MAX_HARMONICS, min(MAX_FREQ, 0.49 * sr) // f0))
    ks = np.arange(1, kmax + 1)
    w = get_window("blackmanharris", len(seg))
    tt, tf = pitch_track(seg, sr, f0)
    mag, spec, df = harmonic_levels(seg, sr, f0, ks, tt, tf)
    abs_db = 20 * np.log10(np.maximum(mag, 1e-12))
    rel_db = abs_db - abs_db[0]

    # noise floor: 90th percentile of the bins between harmonics, same frames,
    # window and scale (a noise bin is Rayleigh-distributed: the median would
    # let a tenth of pure-noise "harmonics" through a 6 dB margin)
    freqs = np.arange(len(spec)) * df
    lobe = 6 * df   # Blackman-Harris main lobe half-width is 4 bins
    noise = np.empty(kmax)
    for i, k in enumerate(ks):
        d = np.abs(freqs - k * f0)
        sel = (d > max(lobe, 0.2 * f0)) & (d < 0.5 * f0)
        noise[i] = np.percentile(spec[sel], 90) if sel.any() else 1e-12
    noise_db = 20 * np.log10(np.maximum(noise, 1e-12))
    sig = abs_db > noise_db + NOISE_MARGIN_DB
    sig[0] = True

    # summaries on the significant harmonics
    use = sig & (ks >= 1)
    if use.sum() >= 3:
        slope = float(np.polyfit(np.log2(ks[use]), rel_db[use], 1)[0])
    else:
        slope = float("nan")
    p = mag[use] ** 2
    centroid = float(np.sum(ks[use] * f0 * p) / np.sum(p))
    even = np.sum(mag[(ks % 2 == 0) & use] ** 2)
    odd = np.sum(mag[(ks % 2 == 1) & (ks >= 3) & use] ** 2)
    even_odd = float(10 * np.log10(max(even, 1e-24) / max(odd, 1e-24)))
    thd = float(100 * math.sqrt(np.sum(mag[1:][use[1:]] ** 2)) / mag[0])

    # energy between the harmonics (a self-oscillating filter, noise, beating),
    # on the whole segment
    spec = np.abs(np.fft.rfft(seg * w)) * 2.0 / w.sum()
    df = sr / len(seg)
    freqs = np.arange(len(spec)) * df
    lobe = 6 * df
    off = np.abs(((freqs / f0) + 0.5) % 1.0 - 0.5) * f0 > max(lobe, 0.1 * f0)
    off &= (freqs > 0.5 * f0) & (freqs < kmax * f0)
    p_all = np.sum(spec[(freqs > 0.5 * f0) & (freqs < kmax * f0)] ** 2)
    inharm = float(10 * np.log10(max(np.sum(spec[off] ** 2), 1e-30) / max(p_all, 1e-30)))
    inharm_peak = float(freqs[off][np.argmax(spec[off])]) if off.any() else float("nan")

    # averaged period, starting where the fundamental's phase is 0
    phase0 = np.angle(dft_at(seg, w, np.array([f0]), sr)[0])
    n = np.arange(len(seg))
    cyc = (n * f0 / sr + phase0 / (2 * np.pi)) % 1.0
    bins = np.minimum((cyc * PERIOD_BINS).astype(int), PERIOD_BINS - 1)
    period = np.bincount(bins, seg, PERIOD_BINS) / np.maximum(np.bincount(bins, None, PERIOD_BINS), 1)

    env_t, env_db = rms_envelope(x, sr)
    cents = 1200 * np.log2(tf / f0)
    if len(cents) >= 3:
        fit = np.polyfit(tt, cents, 1)
        drift = float(fit[0])
        jitter = float(np.std(cents - np.polyval(fit, tt)))
    else:
        drift = jitter = 0.0

    return Measurement(
        sr=sr, duration=len(x) / sr, steady=(s / sr, e / sr), f0=float(f0),
        f0_drift_cents_per_s=drift, f0_jitter_cents=jitter,
        rms_db=float(20 * np.log10(max(np.sqrt(np.mean(seg ** 2)), 1e-12))),
        harmonics_db=_round(rel_db, 2), harmonics_abs_db=_round(abs_db, 2), noise_db=_round(noise_db, 2),
        significant=[bool(v) for v in sig],
        slope_db_per_oct=slope, centroid_hz=centroid, even_odd_db=even_odd, thd_percent=thd,
        inharmonic_db=inharm, inharmonic_peak_hz=inharm_peak,
        period=_round(period, 5), env_t=_round(env_t, 4), env_db=_round(env_db, 2),
        track_t=_round(tt + s / sr, 4), track_cents=_round(cents, 3))


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    x, sr = load(argv[1])
    m = measure(x, sr)
    d = m.to_json(light=True)
    d["harmonics_db"] = d["harmonics_db"][:16]
    d["significant"] = sum(m.significant)
    d.pop("harmonics_abs_db"), d.pop("noise_db")
    print(json.dumps(d, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

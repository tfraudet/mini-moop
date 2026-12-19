// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// Cascaded half-band FIR decimators (factor 1, 2, 4 or 8). The circuit
// simulation runs at the oversampled rate; this brings it back to the host
// rate with > 90 dB rejection of the folded band. The interpolator is the same
// cascade the other way, for the external input.
//
// All storage is fixed-size (no heap): an engine must be one self-contained
// block of memory for the Reason Rack Extension runtime.

#include "../circuit/components/MathConstants.h"
#include <array>
#include <algorithm>
#include <cmath>

namespace mm
{

class HalfbandDecimator
{
public:
    static constexpr int maxTaps = 79;

    /** `numTaps` must be of the form 4k+3, at most maxTaps. Kaiser-windowed sinc. */
    void design (int numTaps, double kaiserBeta)
    {
        taps = std::min (numTaps, maxTaps);
        const int c = taps / 2;
        coeffs.fill (0.0);
        auto bessel0 = [] (double x) {
            double s = 1.0, t = 1.0;
            for (int k = 1; k < 30; ++k) { t *= (x / (2.0 * k)) * (x / (2.0 * k)); s += t; }
            return s;
        };
        double sum = 0.0;
        for (int n = 0; n < taps; ++n)
        {
            const int m = n - c;
            const double sinc = m == 0 ? 0.5 : std::sin (pi * m / 2.0) / (pi * m);
            const double r = double (m) / double (c);
            const double w = bessel0 (kaiserBeta * std::sqrt (std::fmax (0.0, 1.0 - r * r))) / bessel0 (kaiserBeta);
            coeffs[size_t (n)] = (m != 0 && m % 2 == 0) ? 0.0 : sinc * w;
            sum += coeffs[size_t (n)];
        }
        for (int n = 0; n < taps; ++n) coeffs[size_t (n)] /= sum;
        buffer.fill (0.0);
        pos = 0;
    }

    void reset() { buffer.fill (0.0); pos = 0; }
    /** The first taps() values are the design's coefficients. */
    const std::array<double, maxTaps>& coefficients() const noexcept { return coeffs; }
    int numTaps() const noexcept { return taps; }

    /** Push two input samples, get one output sample. */
    double process (double a, double b) noexcept
    {
        push (a);
        push (b);
        // Convolution over the circular buffer; zero taps are skipped.
        const double* base = buffer.data() + pos; // pos..pos+taps-1 is the latest window (mirrored)
        double acc = coeffs[size_t (taps / 2)] * base[taps / 2];
        for (int n = 0; n < taps / 2; n += 2)
            acc += coeffs[size_t (n)] * (base[n] + base[taps - 1 - n]);
        return acc;
    }

private:
    void push (double x) noexcept
    {
        // Mirrored circular buffer so that the window is always contiguous.
        pos = (pos == 0 ? taps : pos) - 1;
        buffer[size_t (pos)] = x;
        buffer[size_t (pos + taps)] = x;
    }

    std::array<double, maxTaps> coeffs {};
    std::array<double, 2 * maxTaps> buffer {};
    int taps = 0, pos = 0;
};

class Decimator
{
public:
    /** factor = 1, 2, 4 or 8 */
    void prepare (int factor)
    {
        stages = factor >= 8 ? 3 : factor >= 4 ? 2 : factor >= 2 ? 1 : 0;
        // Last stage (closest to the host rate) does the steep work.
        for (int s = 0; s < stages; ++s)
        {
            const bool last = (s == stages - 1);
            hb[size_t (s)].design (last ? 79 : 31, last ? 9.0 : 8.0);
        }
        work.fill (0.0);
    }

    int factor() const noexcept { return 1 << stages; }

    void reset() { for (auto& h : hb) h.reset(); }

    /** Consumes factor() input samples, returns one output sample. */
    double process (const double* in) noexcept
    {
        if (stages == 0) return in[0];
        int n = 1 << stages;
        for (int i = 0; i < n; ++i) work[size_t (i)] = in[i];
        for (int s = 0; s < stages; ++s)
        {
            n /= 2;
            for (int i = 0; i < n; ++i)
                work[size_t (i)] = hb[size_t (s)].process (work[size_t (2 * i)], work[size_t (2 * i + 1)]);
        }
        return work[0];
    }

private:
    std::array<HalfbandDecimator, 3> hb;
    std::array<double, 8> work {};
    int stages = 0;
};

/** Doubles the sample rate with a half-band FIR: one sample in, two out. Every
    other output is the delayed input itself; the others are interpolated. */
class HalfbandInterpolator
{
public:
    /** `numTaps` must be of the form 4k+3. Kaiser-windowed sinc. */
    void design (int numTaps, double kaiserBeta)
    {
        HalfbandDecimator prototype;
        prototype.design (numTaps, kaiserBeta);
        const auto& c = prototype.coefficients();
        // The taps at odd distances from the centre, doubled (zero-stuffing
        // halves the level): they interpolate the in-between samples.
        half = std::min ((numTaps + 1) / 4, maxHalf);
        odd.fill (0.0);
        const int centre = numTaps / 2;
        for (int i = 0; i < 2 * half; ++i)
            odd[size_t (i)] = 2.0 * c[size_t (centre - (2 * half - 1) + 2 * i)];
        history.fill (0.0);
        pos = 0;
    }
    void reset() { history.fill (0.0); pos = 0; }

    void process (double x, double& first, double& second) noexcept
    {
        const int n = 2 * half;
        pos = (pos == 0 ? n : pos) - 1;
        history[size_t (pos)] = x;
        history[size_t (pos + n)] = x;
        const double* h = history.data() + pos; // h[0] is the newest sample
        first = h[half];                        // the input, delayed
        double acc = 0.0;
        for (int i = 0; i < n; ++i)
            acc += odd[size_t (i)] * h[i];
        second = acc;                           // half a sample later
    }

private:
    static constexpr int maxHalf = (HalfbandDecimator::maxTaps + 1) / 4;
    std::array<double, 2 * maxHalf> odd {};
    std::array<double, 4 * maxHalf> history {};
    int half = 0, pos = 0;
};

class Interpolator
{
public:
    /** factor = 1, 2, 4 or 8 */
    void prepare (int factor)
    {
        stages = factor >= 8 ? 3 : factor >= 4 ? 2 : factor >= 2 ? 1 : 0;
        // The first stage (closest to the host rate) does the steep work.
        for (int s = 0; s < stages; ++s)
            hb[size_t (s)].design (s == 0 ? 47 : 15, s == 0 ? 9.0 : 8.0);
    }
    void reset() { for (auto& h : hb) h.reset(); }

    /** One input sample; writes factor() output samples. */
    void process (double x, double* out) noexcept
    {
        out[0] = x;
        int n = 1;
        for (int s = 0; s < stages; ++s)
        {
            for (int i = 0; i < n; ++i)
                hb[size_t (s)].process (out[i], work[size_t (2 * i)], work[size_t (2 * i + 1)]);
            n *= 2;
            for (int i = 0; i < n; ++i) out[i] = work[size_t (i)];
        }
    }

private:
    std::array<HalfbandInterpolator, 3> hb;
    std::array<double, 8> work {};
    int stages = 0;
};

} // namespace mm

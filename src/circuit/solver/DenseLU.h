// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// Fixed-size dense LU factorisation with partial pivoting. No allocation.

#include <array>
#include <cmath>
#include <utility>

namespace mm
{

template <int N>
struct Matrix
{
    std::array<double, N * N> a {};
    double& operator() (int r, int c) noexcept { return a[size_t (r * N + c)]; }
    double operator() (int r, int c) const noexcept { return a[size_t (r * N + c)]; }
    void clear() noexcept { a.fill (0.0); }
};

template <int N>
using Vector = std::array<double, size_t (N)>;

/** Solve A x = b in place (A is destroyed, b becomes x). Returns false if singular. */
template <int N>
inline bool luSolveInPlace (Matrix<N>& A, std::array<double, size_t (N)>& b) noexcept
{
    for (int k = 0; k < N; ++k)
    {
        int piv = k;
        double best = std::abs (A (k, k));
        for (int r = k + 1; r < N; ++r)
        {
            const double v = std::abs (A (r, k));
            if (v > best) { best = v; piv = r; }
        }
        if (best < 1.0e-300)
            return false;
        if (piv != k)
        {
            for (int c = 0; c < N; ++c)
                std::swap (A (k, c), A (piv, c));
            std::swap (b[size_t (k)], b[size_t (piv)]);
        }
        const double inv = 1.0 / A (k, k);
        for (int r = k + 1; r < N; ++r)
        {
            const double f = A (r, k) * inv;
            if (f == 0.0)
                continue;
            A (r, k) = 0.0;
            for (int c = k + 1; c < N; ++c)
                A (r, c) -= f * A (k, c);
            b[size_t (r)] -= f * b[size_t (k)];
        }
    }
    for (int k = N - 1; k >= 0; --k)
    {
        double s = b[size_t (k)];
        for (int c = k + 1; c < N; ++c)
            s -= A (k, c) * b[size_t (c)];
        b[size_t (k)] = s / A (k, k);
    }
    return true;
}

} // namespace mm

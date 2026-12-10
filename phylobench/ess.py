import numpy as np


def ess(x):
    """Effective sample size from the integrated autocorrelation time (Sokal's adaptive window, c = 5)."""
    x = np.asarray(x, float)
    n = len(x)
    if n < 4:
        return float("nan")
    x = x - x.mean()
    v = x.var()
    if v == 0:
        return float("nan")
    f = np.fft.rfft(x, 2 * n)
    ac = np.fft.irfft(f * np.conj(f))[:n] / np.arange(n, 0, -1) / v
    tau = 1.0
    for k in range(1, n):
        tau += 2 * ac[k]
        if k >= 5 * tau:
            break
    return n / max(tau, 1e-9)

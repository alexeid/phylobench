"""Build a reference posterior summary for a problem from several long independent runs."""
import json

import numpy as np

from .ess import ess
from .io import read_log, read_trees

# the uncertain clades: those whose reference frequency lies in this window are the ones scored
TARGET_LOW, TARGET_HIGH = 0.05, 0.95
GOLDEN_MIN_RUNS = 4
GOLDEN_MIN_SAMPLERS = 2
GOLDEN_MIN_ESS = 200.0      # smallest clade ESS, in every run
GOLDEN_FALSE_ALARM = 0.001  # chance that a sound reference fails the agreement test


def _chi2_quantile(df, upper_tail):
    """Wilson-Hilferty approximation to the chi-square quantile with the given upper tail probability."""
    from statistics import NormalDist
    z = NormalDist().inv_cdf(1 - upper_tail)
    return df * (1 - 2 / (9 * df) + z * (2 / (9 * df)) ** 0.5) ** 3

MIN_FREQUENCY = 0.01


def build(runs, burnin=0.1, taxa=None, description="", samplers=None):
    """runs: list of (log_path, trees_path); samplers: the name of the sampler that made each run, if known.
    Returns a dict that can be written as reference.json."""
    scalar_stats = {}
    freqs = []
    indicators = []
    scalars = {}
    pooled = {}
    samples = []
    for log_path, trees_path in runs:
        taxa, _, clade_sets = read_trees(trees_path, taxa)
        clade_sets = clade_sets[int(len(clade_sets) * burnin):]
        count = {}
        for cs in clade_sets:
            for c in cs:
                count[c] = count.get(c, 0) + 1
        freqs.append({c: k / len(clade_sets) for c, k in count.items()})
        indicators.append(clade_sets)
        samples.append(len(clade_sets))
        _, columns = read_log(log_path)
        for name, values in columns.items():
            values = values[int(len(values) * burnin):]
            scalars.setdefault(name, []).append(float(values.mean()))
            scalar_stats.setdefault(name, []).append((float(values.mean()), float(values.var()), float(ess(values))))
            pooled.setdefault(name, []).append(values)
    n = len(runs)
    clades = {}
    for c in set().union(*freqs):
        values = np.array([f.get(c, 0.0) for f in freqs])
        if values.mean() >= MIN_FREQUENCY:
            clades[format(c, "x")] = {"mean": float(values.mean()), "sd": float(values.std(ddof=1)) if n > 1 else None}
    mid = [v for v in clades.values() if TARGET_LOW <= v["mean"] <= TARGET_HIGH]

    # Is this a golden reference? Every target clade must be well sampled in every run, and the spread of its frequency
    # between runs must be no larger than its effective sample sizes within runs allow.
    targets = [int(k, 16) for k, v in clades.items() if TARGET_LOW <= v["mean"] <= TARGET_HIGH]
    worst_ess = float("inf")
    failing = []
    limit = _chi2_quantile(n - 1, GOLDEN_FALSE_ALARM / max(1, len(targets))) if n > 1 else float("inf")
    for c in targets:
        p = clades[format(c, "x")]["mean"]
        statistic = 0.0
        for f, sets in zip(freqs, indicators):
            e = ess(np.array([c in cs for cs in sets], float))
            if np.isnan(e):
                e = 1.0
            worst_ess = min(worst_ess, e)
            statistic += (f.get(c, 0.0) - p) ** 2 / (p * (1 - p) / e)
        clades[format(c, "x")]["heterogeneity"] = float(statistic)
        if statistic > limit:
            failing.append(format(c, "x"))
    reasons = []
    if n < GOLDEN_MIN_RUNS:
        reasons.append(f"{n} runs; at least {GOLDEN_MIN_RUNS} are required")
    if targets and worst_ess < GOLDEN_MIN_ESS:
        reasons.append(f"smallest clade ESS in a run is {worst_ess:.0f}; at least {GOLDEN_MIN_ESS:.0f} is required")
    if failing:
        reasons.append(f"{len(failing)} of {len(targets)} target clades differ between runs by more than their ESS allows")
    out_scalars = {}
    for name, means in scalars.items():
        if len(means) < n:
            continue
        everything = np.concatenate(pooled[name])
        out_scalars[name] = {
            "mean": float(np.mean(means)),
            "sd": float(np.std(means, ddof=1)) if n > 1 else None,
            "q005": float(np.quantile(everything, 0.005)),
            "q995": float(np.quantile(everything, 0.995)),
        }
    # the same agreement test for the scalar parameters
    scalars_failing = []
    complete = {name: v for name, v in scalar_stats.items() if len(v) == n}
    scalar_limit = _chi2_quantile(n - 1, GOLDEN_FALSE_ALARM / max(1, len(complete))) if n > 1 else float("inf")
    for name, stats in complete.items():
        centre = float(np.mean([m for m, _, _ in stats]))
        terms = [(m - centre) ** 2 / (v / e) for m, v, e in stats if v > 0 and e == e and e > 0]
        if len(terms) == n and sum(terms) > scalar_limit:
            scalars_failing.append(name)
    if scalars_failing:
        reasons.append("scalars differ between runs by more than their ESS allows: " + ", ".join(sorted(scalars_failing)))
    counts = {}
    for name in samplers or []:
        counts[name] = counts.get(name, 0) + 1
    if len([k for k, v in counts.items() if v >= 2]) < GOLDEN_MIN_SAMPLERS:
        reasons.append(f"runs must come from at least {GOLDEN_MIN_SAMPLERS} different samplers, with at least 2 runs each")
    return {
        "samplers": counts,
        "scalars_failing_agreement": sorted(scalars_failing),
        "description": description,
        "runs": n,
        "samples_per_run": samples,
        "burnin_fraction": burnin,
        "taxa": taxa,
        "golden": not reasons,
        "not_golden_because": reasons,
        "smallest_clade_ess_in_a_run": None if not targets else float(worst_ess),
        "clades_failing_agreement": failing,
        "agreement": {
            "target_clades": len(mid),
            "target_window": [TARGET_LOW, TARGET_HIGH],
            "mean_sd_of_clade_frequencies": float(np.mean([v["sd"] for v in mid])) if n > 1 and mid else None,
            "max_sd_of_clade_frequencies": float(np.max([v["sd"] for v in mid])) if n > 1 and mid else None,
        },
        "scalars": out_scalars,
        "clades": clades,
    }


def write(reference, path):
    with open(path, "w") as f:
        json.dump(reference, f, indent=1, sort_keys=True)
        f.write("\n")


def load(path):
    with open(path) as f:
        return json.load(f)

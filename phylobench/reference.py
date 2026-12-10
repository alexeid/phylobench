"""Build a reference posterior summary for a problem from several long independent runs."""
import json

import numpy as np

from .io import read_log, read_trees

MIN_FREQUENCY = 0.01


def build(runs, burnin=0.1, taxa=None, description=""):
    """runs: list of (log_path, trees_path). Returns a dict that can be written as reference.json."""
    freqs = []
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
        samples.append(len(clade_sets))
        _, columns = read_log(log_path)
        for name, values in columns.items():
            values = values[int(len(values) * burnin):]
            scalars.setdefault(name, []).append(float(values.mean()))
            pooled.setdefault(name, []).append(values)
    n = len(runs)
    clades = {}
    for c in set().union(*freqs):
        values = np.array([f.get(c, 0.0) for f in freqs])
        if values.mean() >= MIN_FREQUENCY:
            clades[format(c, "x")] = {"mean": float(values.mean()), "sd": float(values.std(ddof=1)) if n > 1 else None}
    mid = [v for v in clades.values() if 0.1 <= v["mean"] <= 0.9]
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
    return {
        "description": description,
        "runs": n,
        "samples_per_run": samples,
        "burnin_fraction": burnin,
        "taxa": taxa,
        "agreement": {
            "clades_between_0.1_and_0.9": len(mid),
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

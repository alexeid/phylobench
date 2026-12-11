"""Score one run against a problem's reference posterior."""
import numpy as np

from . import reference as _reference

from .ess import ess
from .io import read_log, read_trees

WINDOW = 10          # consecutive samples that must lie in the reference range to end burn-in
MAX_Z = 4.5          # largest clade-frequency z score that still counts as consistent with the reference
MIN_WORST_ESS = 200.0          # a run is long enough when its worst clade ESS reaches this
MAX_ESS_FRACTION = 0.5         # and logged densely enough when its worst clade ESS is at most this share of the trees kept


def measurement_problems(result):
    """Why a run's worst clade ESS is not a sound measurement of speed: [] if it is. The run's length and logging
    interval are the sampler's choice; these two conditions are what they must achieve. Works on stored records too."""
    clades, kept = result.get("clades"), result.get("trees_after_burnin")
    if not clades or not kept:
        return []
    worst, problems = clades["ess_worst"], []
    if worst < MIN_WORST_ESS:
        problems.append(f"too short: worst clade ESS {worst:.0f} is below {MIN_WORST_ESS:.0f}")
    if worst > MAX_ESS_FRACTION * kept:
        problems.append(f"saturated: worst clade ESS {worst:.0f} is more than half of the {kept} trees kept, so the run "
                        "understates the sampler; log more often")
    return problems


def with_measurement(result, reasons):
    """The reasons a score is not official, with the measurement conditions added (once)."""
    result["measurement"] = measurement_problems(result)
    return list(reasons) + [p for p in result["measurement"] if p not in reasons]


def burnin_state(states, values, low, high, window=WINDOW):
    """State of the first of `window` consecutive samples inside [low, high]; None if there is no such window."""
    inside = (values >= low) & (values <= high)
    run = 0
    for k, ok in enumerate(inside):
        run = run + 1 if ok else 0
        if run == window:
            return float(states[k - window + 1])
    return None


def score(reference, log_path, trees_path, seconds=None, variable="likelihood"):
    states, columns = read_log(log_path)
    if variable not in columns or variable not in reference["scalars"]:
        where = "the log" if variable not in columns else "the reference"
        raise ValueError(f"the burn-in variable '{variable}' is not a column of {where}; the reference has: "
                         + ", ".join(sorted(reference["scalars"])))
    ref = reference["scalars"][variable]
    total_steps = float(states[-1])
    result = {"steps": total_steps, "seconds": seconds, "burnin_variable": variable}
    start = burnin_state(states, columns[variable], ref["q005"], ref["q995"])
    result["burnin_steps"] = start
    if start is None:
        result["status"] = "did not reach the reference range"
        return result

    keep = states >= start
    scalars = {}
    for name, values in columns.items():
        values = values[keep]
        entry = {"mean": float(values.mean()), "ess": float(ess(values))}
        if name in reference["scalars"] and reference["scalars"][name]["sd"] is not None:
            r = reference["scalars"][name]
            se = np.sqrt(r["sd"] ** 2 / reference["runs"] + values.var() / max(entry["ess"], 1.0))
            entry["reference"] = r["mean"]
            entry["z"] = float((entry["mean"] - r["mean"]) / se) if se > 0 else 0.0
        scalars[name] = entry
    result["scalars"] = scalars

    _, tree_states, clade_sets = read_trees(trees_path, reference["taxa"])
    clade_sets = [cs for s, cs in zip(tree_states, clade_sets) if s >= start]
    result["trees_after_burnin"] = len(clade_sets)
    if len(clade_sets) < 50:
        result["status"] = "fewer than 50 trees after burn-in"
        return result
    target = {int(k, 16): v for k, v in reference["clades"].items() if _reference.TARGET_LOW <= v["mean"] <= _reference.TARGET_HIGH}
    esses, zs, diffs = [], [], []
    for clade, r in target.items():
        indicator = np.array([clade in cs for cs in clade_sets], float)
        p = indicator.mean()
        e = ess(indicator)
        if np.isnan(e):
            e = 1.0          # the clade never changed state in this run
        esses.append(e)
        diffs.append(p - r["mean"])
        ref_var = (r["sd"] ** 2 / reference["runs"]) if r["sd"] is not None else 0.0
        own_var = max(r["mean"] * (1 - r["mean"]), p * (1 - p)) / e
        zs.append((p - r["mean"]) / np.sqrt(ref_var + own_var))
    esses, zs, diffs = np.array(esses), np.array(zs), np.array(diffs)
    result["clades"] = {
        "count": len(target),
        "ess_worst": float(esses.min()),
        "ess_p10": float(np.quantile(esses, 0.1)),
        "ess_median": float(np.median(esses)),
        "max_abs_frequency_difference": float(np.abs(diffs).max()),
        "rms_frequency_difference": float(np.sqrt((diffs ** 2).mean())),
        "max_abs_z": float(np.abs(zs).max()),
    }
    result["status"] = "consistent with the reference" if np.abs(zs).max() <= MAX_Z else "differs from the reference"
    if seconds:
        hours = seconds / 3600.0
        result["per_hour"] = {
            "clade_ess_worst": float(esses.min() / hours),
            "clade_ess_p10": float(np.quantile(esses, 0.1) / hours),
            "clade_ess_median": float(np.median(esses) / hours),
        }
        result["burnin_seconds"] = seconds * start / total_steps
    result["measurement"] = measurement_problems(result)
    return result

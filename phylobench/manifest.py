"""The run manifest: what produced a run. A score is official only if its manifest meets the protocol."""
import json

REQUIRED = ("program", "program_version", "likelihood", "likelihood_version", "threads", "hardware", "starting_tree", "seed",
            "java_version", "calibration_seconds")


def load(path):
    with open(path) as f:
        return json.load(f)


def check(manifest):
    """Returns the list of reasons the run is not official; empty if it is."""
    problems = [f"missing '{key}'" for key in REQUIRED if manifest.get(key) in (None, "")]
    likelihood = str(manifest.get("likelihood", "")).lower()
    if likelihood and not likelihood.startswith("beagle"):
        problems.append("the likelihood must be computed with BEAGLE")
    if manifest.get("threads") not in (None, "", 1):
        problems.append("threads must be 1")
    return problems

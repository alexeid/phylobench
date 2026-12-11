"""The run manifest: what produced a run. A score is official only if its manifest meets the protocol."""
import json

REQUIRED = ("program", "program_version", "likelihood", "likelihood_version", "threads", "hardware", "starting_tree", "seed",
            "java_version", "calibration_seconds")


def load(path):
    with open(path) as f:
        return json.load(f)


def burnin_variable(manifest):
    """The log column burn-in is judged by: the log likelihood unless the manifest names another column."""
    return (manifest or {}).get("burnin_variable") or "likelihood"


def check(manifest):
    """Returns the list of reasons the run is not official; empty if it is."""
    problems = [f"missing '{key}'" for key in REQUIRED if manifest.get(key) in (None, "")]
    likelihood = str(manifest.get("likelihood", "")).lower()
    if likelihood and not likelihood.startswith("beagle"):
        problems.append("the likelihood must be computed with BEAGLE")
    if manifest.get("threads") not in (None, "", 1):
        problems.append("threads must be 1")
    sources = manifest.get("source_code") or {}
    if not sources:
        problems.append("missing 'source_code'")
    for name, state in sources.items():
        if state.get("error"):
            problems.append(f"source '{name}': {state['error']}")
        elif state.get("uncommitted_changes"):
            problems.append(f"source '{name}' had uncommitted changes, so no commit describes the code that ran")
        elif not state.get("pushed") or not state.get("link"):
            problems.append(f"source '{name}': commit {state['commit'][:10]} is not on its remote, so the link would not resolve")
    return problems

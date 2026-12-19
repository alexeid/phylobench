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
    likelihood = str(manifest.get("likelihood", "")).lower()
    # A sampler with an augmented state (explicit mutation histories, say) computes the likelihood of the tree
    # together with that state, in its own code: BEAGLE and its version do not apply. Its log likelihood is on
    # another scale than the reference's, so it names the column its burn-in is judged by.
    augmented = likelihood.startswith("augmented")
    required = [key for key in REQUIRED if not (augmented and key == "likelihood_version")]
    problems = [f"missing '{key}'" for key in required if manifest.get(key) in (None, "")]
    if augmented:
        if burnin_variable(manifest) == "likelihood":
            problems.append("an augmented likelihood is not on the reference's scale: name a 'burnin_variable', e.g. Tree.treeLength")
    elif likelihood and not likelihood.startswith("beagle"):
        problems.append("the tree likelihood must be computed with BEAGLE (or the manifest must declare an augmented likelihood)")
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
    # anything that disturbed the measured time (the machine slept, other work ran beside the chain) is stated in the
    # manifest, and a run with such a statement is kept but not official
    if manifest.get("timing_note"):
        problems.append("the run time was disturbed: " + str(manifest["timing_note"]).strip().rstrip("."))
    return problems

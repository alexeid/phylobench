"""Submissions from third parties: a summary a submitter makes locally from their own files, and its verification from the files."""
import json
import os

from . import pages
from . import reference as ref
from .runner import sha256

FILES = ("xml", "log", "trees", "screen_output")
# figures that must agree between the submitted summary and a rescoring of the raw files
TOLERANCE = 1e-6


def summarise(problem_dir, name, xml, log, trees, screen_output, manifest_path, files_url=None):
    """Score a run from its files and return the summary to submit: the record of the run, the checksum of each file
    it was made from, and where those files can be fetched."""
    reference = ref.load(os.path.join(problem_dir, "reference.json"))
    record = pages.record(reference, name, log, trees, screen_output, manifest_path, xml)
    paths = dict(zip(FILES, (xml, log, trees, screen_output)))
    record["submission"] = {
        "problem": os.path.basename(os.path.normpath(problem_dir)),
        "files": {kind: {"name": os.path.basename(path), "sha256": sha256(path), "bytes": os.path.getsize(path)} for kind, path in paths.items()},
        "files_url": files_url,
        "verification": "self-reported: scored by the submitter",
    }
    return record


def _figures(record):
    """The figures a rescoring must reproduce."""
    out = {"status": record["status"], "steps": record["steps"], "burnin_steps": record["burnin_steps"], "seconds": record["seconds"]}
    for key, value in record["clades"].items():
        if isinstance(value, (int, float)):
            out["clades." + key] = value
    for key, value in (record.get("scalars") or {}).items():
        if isinstance(value, dict) and "ess" in value:
            out["ess." + key] = value["ess"]
    return out


def verify(problem_dir, submitted, xml, log, trees, screen_output):
    """Check a submitted summary against the raw files: the files must be the ones it names, and rescoring them must
    give the same figures. Returns (problems, rescored record); no problems means the summary is verified."""
    problems = []
    paths = dict(zip(FILES, (xml, log, trees, screen_output)))
    named = (submitted.get("submission") or {}).get("files") or {}
    for kind, path in paths.items():
        expected = (named.get(kind) or {}).get("sha256")
        if expected is None:
            problems.append(f"the summary names no {kind} file")
        elif sha256(path) != expected:
            problems.append(f"{kind}: {os.path.basename(path)} is not the file the summary was made from")
    manifest_path = path_for_manifest(submitted)
    try:
        rescored = pages.record(ref.load(os.path.join(problem_dir, "reference.json")), submitted["name"], log, trees, screen_output, manifest_path, xml)
    finally:
        os.remove(manifest_path)
    mine, theirs = _figures(rescored), _figures(submitted)
    for key in sorted(set(mine) | set(theirs)):
        a, b = mine.get(key), theirs.get(key)
        same = a == b or (isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= TOLERANCE * max(1.0, abs(a), abs(b)))
        if not same:
            problems.append(f"{key}: the summary says {b}, the files give {a}")
    rescored["submission"] = dict(submitted.get("submission") or {})
    rescored["submission"]["verification"] = ("verified: rescored from the raw files; run time and machine are as reported by the submitter"
                                              if not problems else "not verified: " + "; ".join(problems))
    return problems, rescored


def path_for_manifest(submitted):
    """The submitted manifest written to a temporary file, as the scorer reads manifests from disk."""
    import tempfile
    handle, path = tempfile.mkstemp(suffix=".manifest.json")
    with os.fdopen(handle, "w") as f:
        json.dump(submitted["manifest"], f)
    return path

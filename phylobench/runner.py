"""Run a BEAST XML on a problem under the benchmark protocol: one thread, BEAGLE, a given seed. Everything about the
machine and the software is captured at run time into the manifest; nothing is typed by hand."""
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET

from .score import with_measurement


def load_config(path):
    """How to start BEAST on this machine: java, java_options, module_path, main, package_path (optional)."""
    with open(path) as f:
        config = json.load(f)
    for key in ("java", "module_path", "main"):
        if key not in config:
            raise ValueError(f"{path}: '{key}' is required")
    return config


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _output(command):
    try:
        r = subprocess.run(command, capture_output=True, text=True, timeout=30)
        return (r.stdout + r.stderr).strip()
    except Exception:
        return ""


def hardware():
    system = platform.system()
    if system == "Darwin":
        cpu = _output(["sysctl", "-n", "machdep.cpu.brand_string"])
    else:
        cpu = ""
        for line in _output(["lscpu"]).splitlines():
            if line.startswith("Model name"):
                cpu = line.split(":", 1)[1].strip()
    return {"cpu": cpu or platform.processor(), "architecture": platform.machine(), "os": f"{system} {platform.release()}",
            "logical_cores": os.cpu_count()}


def java_details(config):
    text = _output([config["java"], "-XshowSettings:properties", "-version"])
    get = lambda key: next((l.split("=", 1)[1].strip() for l in text.splitlines() if l.strip().startswith(key + " =")), None)
    return {"java_version": get("java.version"), "java_vendor": get("java.vendor"), "java_vm": get("java.vm.name"),
            "java_options": config.get("java_options", [])}


def packages(config):
    """Name and version of every BEAST package on the package path."""
    found = {}
    root = config.get("package_path")
    for directory in ([root] + [os.path.join(root, d) for d in sorted(os.listdir(root))] if root and os.path.isdir(root) else []):
        version_file = os.path.join(directory, "version.xml")
        if os.path.isfile(version_file):
            try:
                e = ET.parse(version_file).getroot()
                found[e.get("name")] = e.get("version")
            except ET.ParseError:
                pass
    return found


def _git(directory, *args):
    try:
        return subprocess.run(["git", "-C", directory] + list(args), capture_output=True, text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, OSError):
        return None


def _web_url(remote):
    """https address of a git remote, or None: git@host:owner/repo.git and https://host/owner/repo.git both give https://host/owner/repo."""
    if not remote:
        return None
    m = re.match(r"(?:git@|ssh://git@)([^:/]+)[:/](.+?)(?:\.git)?$", remote) or re.match(r"https?://(?:[^@/]+@)?([^/]+)/(.+?)(?:\.git)?$", remote)
    return f"https://{m.group(1)}/{m.group(2)}" if m else None


def source_state(directory):
    """The exact state of a git checkout: commit, release tag if the commit is one, link, and whether that link shows the code that ran."""
    commit = _git(directory, "rev-parse", "HEAD")
    if commit is None:
        return {"error": "not a git checkout"}
    state = {"commit": commit}
    tag = _git(directory, "describe", "--tags", "--exact-match", "HEAD")
    if tag:
        state["release"] = tag
    # changes to tracked files only: run output and other untracked files do not change the code that ran
    state["uncommitted_changes"] = bool(_git(directory, "status", "--porcelain", "--untracked-files=no"))
    state["pushed"] = bool(_git(directory, "branch", "-r", "--contains", commit))
    url = _web_url(_git(directory, "remote", "get-url", "origin"))
    if url:
        state["repository"] = url
        state["link"] = f"{url}/releases/tag/{tag}" if tag else f"{url}/commit/{commit}"
    return state


def source_code(config):
    """State of the benchmark's own code and of every checkout named under "sources" in the configuration."""
    found = {"phylobench": source_state(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))}
    for name, directory in (config.get("sources") or {}).items():
        found[name] = source_state(directory)
    return found


def other_load():
    """A rough statement of what else the machine was doing when the run started."""
    try:
        return {"load_average_1min": round(os.getloadavg()[0], 2)}
    except OSError:
        return {}


def execute(config, xml_path, run_dir, name, seed, operator_schedule=None):
    """Runs BEAST in run_dir. Returns (seconds as reported by BEAST or measured, screen output path, log, trees)."""
    os.makedirs(run_dir, exist_ok=True)
    local_xml = os.path.join(run_dir, name + ".xml")
    if os.path.abspath(xml_path) != os.path.abspath(local_xml):
        shutil.copyfile(xml_path, local_xml)
    if operator_schedule:
        set_operator_schedule(local_xml, operator_schedule)
    for old in os.listdir(run_dir):
        if old.endswith((".log", ".trees", ".state", ".out")):
            os.remove(os.path.join(run_dir, old))
    command = [config["java"], *config.get("java_options", []), "--module-path", config["module_path"]]
    if platform.system() == "Darwin" and shutil.which("caffeinate"):
        # keep the machine awake for the length of the run: a sleep in the middle of a run is counted in its time
        command = ["caffeinate", "-i", "-s"] + command
    if config.get("package_path"):
        command.append("-DBEAST_PACKAGE_PATH=" + config["package_path"])
    command += ["-m", config["main"], "-threads", "1", "-seed", str(seed), "-overwrite", "-statefile", name + ".state",
                "-D", "filebase=" + name, name + ".xml"]
    out_path = os.path.join(run_dir, name + ".out")
    started = time.time()
    with open(out_path, "w") as out:
        code = subprocess.run(command, cwd=run_dir, stdout=out, stderr=subprocess.STDOUT).returncode
    wall = time.time() - started
    text = open(out_path, errors="replace").read()
    if code != 0:
        raise RuntimeError(f"BEAST exited with code {code}; see {out_path}")
    m = re.search(r"Total calculation time: ([0-9.]+) seconds", text)
    logs = sorted(f for f in os.listdir(run_dir) if f.endswith(".log"))
    trees = sorted(f for f in os.listdir(run_dir) if f.endswith(".trees"))
    if len(logs) != 1 or len(trees) != 1:
        raise RuntimeError(f"expected one trace log and one tree file in {run_dir}, found {logs} and {trees}")
    return (float(m.group(1)) if m else wall), out_path, os.path.join(run_dir, logs[0]), os.path.join(run_dir, trees[0])


def set_operator_schedule(xml_path, schedule_class):
    """Replaces the class of the operator schedule in a BEAST XML, the documented way to switch a BEAUti analysis
    to another set of operators (for example targetedbeast.operatorschedule.TargetedOperatorSchedule)."""
    text = open(xml_path).read()
    new, count = re.subn(r"""(<operatorschedule\b[^>]*\bspec=)(["'])[^"']*\2""", lambda m: m.group(1) + m.group(2) + schedule_class + m.group(2), text)
    if count != 1:
        raise ValueError(f"{xml_path}: expected one <operatorschedule> element with a spec, found {count}")
    with open(xml_path, "w") as f:
        f.write(new)


def stack(config, screen_output):
    """The software and machine a run used, read from the machine and from BEAST's own output."""
    text = open(screen_output, errors="replace").read()
    version = re.search(r"BEAST v([^,\n]+)", text)
    beagle = re.search(r"Using BEAGLE version: (.*?) resource \d+: (.*)", text)
    flags = re.search(r"with instance flags:\s*(.*)", text)
    threads = re.search(r"threads: (\d+)", text)
    info = {"program": "BEAST", "program_version": version.group(1).strip() if version else None,
            "likelihood": "beagle" if beagle else "java", "likelihood_version": beagle.group(1).strip() if beagle else None,
            "likelihood_resource": beagle.group(2).strip() if beagle else None,
            "likelihood_flags": flags.group(1).strip() if flags else None,
            "threads": int(threads.group(1)) if threads else None, "packages": packages(config)}
    info.update(java_details(config))
    hw = hardware()
    info["hardware"] = f"{hw['cpu']} ({hw['architecture']}), {hw['os']}"
    info["hardware_details"] = hw
    return info


def stack_key(info):
    """Runs are comparable with a calibration only if these agree."""
    return {k: info.get(k) for k in ("program_version", "likelihood_version", "likelihood_resource", "java_version", "java_options", "hardware")}


def calibrate(config, problem_dir, runs_dir):
    """Runs the problem's fixed calibration.xml with seed 1 and records the time and the stack it was measured on."""
    xml_path = os.path.join(problem_dir, "calibration.xml")
    if not os.path.isfile(xml_path):
        raise FileNotFoundError(f"{xml_path}: this problem has no calibration configuration")
    load = other_load()
    seconds, out, log, _ = execute(config, xml_path, os.path.join(runs_dir, "calibration"), "calibration", 1)
    info = stack(config, out)
    last = open(log).read().strip().splitlines()[-1].split("\t")
    result = {"seconds": seconds, "xml_sha256": sha256(xml_path), "final_state": last[0], "final_posterior": last[1],
              "stack": stack_key(info), "load_at_start": load, "date": time.strftime("%Y-%m-%d")}
    with open(os.path.join(runs_dir, "calibration.json"), "w") as f:
        json.dump(result, f, indent=1, sort_keys=True)
        f.write("\n")
    return result


def run(config, problem_dir, xml_path, name, sampler, seed, runs_dir, starting_tree="as in the XML", operator_schedule=None):
    """Runs one entry and returns (manifest, screen output, log, trees, xml copy). The manifest is also written to disk."""
    run_dir = os.path.join(runs_dir, name)
    load = other_load()
    sources = source_code(config)     # before the run: this is the code that is about to run
    seconds, out, log, trees = execute(config, xml_path, run_dir, name, seed, operator_schedule)
    manifest = stack(config, out)
    manifest.update({"sampler": sampler, "seed": seed, "starting_tree": starting_tree, "xml_sha256": sha256(xml_path),
                     "load_at_start": load, "date": time.strftime("%Y-%m-%d"), "seconds": seconds, "source_code": sources})
    if operator_schedule:
        manifest["operator_schedule"] = operator_schedule
    # the calibration is kept with the problem's runs, wherever this run's own output goes
    calibration_file = os.path.join(runs_dir, "calibration.json")
    if not os.path.isfile(calibration_file):
        calibration_file = os.path.join("runs", os.path.basename(os.path.normpath(problem_dir)), "calibration.json")
    if os.path.isfile(calibration_file):
        calibration = json.load(open(calibration_file))
        if calibration["stack"] == stack_key(manifest):
            manifest["calibration_seconds"] = calibration["seconds"]
        else:
            manifest["calibration_note"] = "a calibration exists but was measured on a different machine or software stack"
    manifest_path = os.path.join(run_dir, name + ".manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
        f.write("\n")
    return manifest_path, out, log, trees, os.path.join(run_dir, name + ".xml")


def refresh(record, calibration_file=None, checkouts=None):
    """Bring the bookkeeping of a kept record up to date without touching its results. A run is a run: what can change
    after it are facts about the world, not about the run. Two such facts are checked again: whether each recorded
    commit is now on its remote (a commit pushed after the run started links to exactly the code that ran), and the
    calibration time of the same machine and software stack, if the run did not find it. Returns the notes of what changed."""
    from . import manifest as man
    manifest, notes = record["manifest"], []
    checkouts = dict(checkouts or {})
    checkouts.setdefault("phylobench", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for name, state in (manifest.get("source_code") or {}).items():
        directory = checkouts.get(name)
        if directory and state.get("commit") and not state.get("pushed") and _git(directory, "branch", "-r", "--contains", state["commit"]):
            state["pushed"] = True
            notes.append(f"source '{name}': commit {state['commit'][:10]} was pushed after the run started")
    if manifest.get("calibration_seconds") in (None, "") and calibration_file and os.path.isfile(calibration_file):
        calibration = json.load(open(calibration_file))
        if calibration["stack"] == stack_key(manifest):
            manifest["calibration_seconds"] = calibration["seconds"]
            manifest.pop("calibration_note", None)
            notes.append("calibration time of the same machine and software stack attached after the run")
    if notes:
        record["bookkeeping_notes"] = sorted(set(record.get("bookkeeping_notes", []) + notes))
        reasons = with_measurement(record, man.check(manifest))
        record["official"], record["not_official_because"] = not reasons, reasons
    return notes

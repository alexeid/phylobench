"""One page for every scored run, with everything needed to judge and repeat it, and an index of runs for each problem."""
import html
import json
import os
import re
import xml.etree.ElementTree as ET

from . import manifest as man
from .score import score, with_measurement


def parse_operators(screen_output):
    """The operator table BEAST prints at the end of a run: name, tuning, accepted, rejected, share of steps, acceptance."""
    rows, inside = [], False
    for line in screen_output.splitlines():
        if line.startswith("Operator") and "Tuning" in line and "#accept" in line:
            inside = True
            continue
        if inside:
            m = re.match(r"^(.*?)\s+(-|[0-9.eE+-]+)\s+(\d+)\s+(\d+)\s+([0-9.]+)\s+([0-9.]+)\s*(.*)$", line)
            if not m:
                if rows:
                    break
                continue
            rows.append({"operator": m.group(1).strip(), "tuning": None if m.group(2) == "-" else float(m.group(2)),
                         "accepted": int(m.group(3)), "rejected": int(m.group(4)), "share": float(m.group(5)),
                         "acceptance": float(m.group(6)), "note": m.group(7).strip()})
    return rows


def seconds_from(screen_output):
    m = re.search(r"Total calculation time: ([0-9.]+) seconds", screen_output)
    return float(m.group(1)) if m else None


def operator_xml(xml_text):
    """The operator elements of a BEAST XML, as text."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    return [ET.tostring(e, encoding="unicode").strip() for e in root.iter("operator") if e.get("idref") is None]


def record(reference, name, log, trees, screen_output_path, manifest_path, xml_path=None):
    text = open(screen_output_path, errors="replace").read()
    manifest = man.load(manifest_path)
    # BEAST prints its run time; for other software the manifest states it
    seconds = seconds_from(text) or manifest.get("seconds")
    # time the machine spent asleep with the chain running is stated in the manifest and is not run time
    if seconds and manifest.get("seconds_asleep"):
        seconds -= float(manifest["seconds_asleep"])
    result = score(reference, log, trees, seconds, man.burnin_variable(manifest))
    reasons = with_measurement(result, man.check(manifest))
    result.update({"name": name, "manifest": manifest, "official": not reasons, "not_official_because": reasons,
                   "operators": parse_operators(text),
                   "operator_xml": operator_xml(open(xml_path).read()) if xml_path else []})
    return result


def _rates(value, steps, seconds):
    per_million = value / (steps / 1e6)
    per_minute = None if not seconds else value / (seconds / 60.0)
    return per_million, per_minute


def _n(x, digits=0):
    return "n/a" if x is None else f"{x:,.{digits}f}"


SORT_SCRIPT = '''<script>
// click a column heading of a sortable table to sort by it; click again to reverse
document.querySelectorAll("table.sortable").forEach(function (table) {
  var heads = table.querySelectorAll("thead th");
  var key = function (cell) { var t = cell.textContent.trim(), n = parseFloat(t.replace(/,/g, "")); return /^-?[\\d,.]+$/.test(t) && !isNaN(n) ? n : t.toLowerCase(); };
  heads.forEach(function (th, k) {
    th.tabIndex = 0; th.setAttribute("role", "button"); th.title = "Sort by this column";
    var sort = function () {
      var rows = Array.prototype.slice.call(table.tBodies[0].rows);
      var numeric = rows.every(function (r) { return typeof key(r.cells[k]) === "number"; });
      var dir = th.dataset.dir ? -th.dataset.dir : (numeric || /date|latest/i.test(th.textContent) ? -1 : 1);
      heads.forEach(function (h) { delete h.dataset.dir; h.removeAttribute("aria-sort"); });
      th.dataset.dir = dir; th.setAttribute("aria-sort", dir > 0 ? "ascending" : "descending");
      rows.sort(function (a, b) { var x = key(a.cells[k]), y = key(b.cells[k]); return (x < y ? -1 : x > y ? 1 : 0) * dir; });
      rows.forEach(function (r) { table.tBodies[0].appendChild(r); });
    };
    th.addEventListener("click", sort);
    th.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); sort(); } });
  });
});
</script>'''


def _table(header, rows, numeric, sortable=False):
    cls = lambda k: ' class="num"' if k in numeric else ""
    out = '<div class="frame"><table' + (' class="sortable"' if sortable else "") + '><thead><tr>' + "".join(f"<th{cls(k)}>{h}</th>" for k, h in enumerate(header)) + "</tr></thead>\n"
    for row in rows:
        out += "<tr>" + "".join(f"<td{cls(k)}>{v}</td>" for k, v in enumerate(row)) + "</tr>\n"
    return out + "</table></div>"


def _pill(status, short=False):
    """A badge for a run's agreement with the reference; short, for a table cell, drops "with the reference"."""
    kind = "ok" if status == "consistent with the reference" else "bad"
    text = {"consistent with the reference": "consistent", "differs from the reference": "differs",
            "did not reach the reference range": "not reached"}.get(status, status) if short else status
    return f'<span class="pill {kind}">{html.escape(text[0].upper() + text[1:])}</span>'


def _page(title, body, style, up):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>{style}
pre {{ margin: 0; padding: 14px; font: 400 0.82rem/1.5 var(--mono); white-space: pre; }}
.crumbs {{ font-size: 0.9rem; color: var(--muted); }} a {{ color: var(--accent); }}
.low td {{ font-weight: 600; }}
</style>
</head>
<body>
<main>
<div class="crumbs">{up}</div>
{body}
</main>
{SORT_SCRIPT}
</body>
</html>
"""


def lowest(rec):
    """(name, ESS) of the worst-mixing quantity of a run: any logged scalar, or the worst clade."""
    items = [(k, v["ess"]) for k, v in rec.get("scalars", {}).items() if v["ess"] == v["ess"]]
    if "clades" in rec:
        items.append(("worst clade", rec["clades"]["ess_worst"]))
    return min(items, key=lambda kv: kv[1]) if items else (None, None)


def render_run(rec, problem, style):
    m, steps, seconds = rec["manifest"], rec["steps"], rec["seconds"]
    esc = lambda x: html.escape(str(x))
    body = f'<header><h1>{esc(rec["name"])}</h1><p>Run of <code>{esc(m.get("sampler", "unnamed sampler"))}</code> on <code>{esc(problem)}</code>. {_pill(rec["status"])}</p></header>\n'

    low_name, low = lowest(rec)
    summary = [("Steps", _n(steps)), ("Wall-clock time", f"{_n(seconds)} s" if seconds else "n/a"),
               ("Time per step", f"{_n(seconds / steps * 1e6, 1)} microseconds" if seconds else "n/a"),
               ("Burn-in", ("never reached the reference range" if rec["burnin_steps"] is None else f"{_n(rec['burnin_steps'])} steps")
                + ("" if rec.get("burnin_variable", "likelihood") == "likelihood" else f", judged by {esc(rec['burnin_variable'])}")),
               ("Official score", "yes" if rec["official"] else "no: " + esc("; ".join(rec["not_official_because"])))]
    sub = rec.get("submission")
    if sub:
        where = f' Files: <a href="{esc(sub["files_url"])}">{esc(sub["files_url"])}</a>.' if sub.get("files_url") else ""
        who = sub.get("submitter") or {}
        if who.get("name"):
            summary.append(("Submitted by", _person(who) + (f', {esc(who["affiliation"])}' if who.get("affiliation") else "")))
        summary.append(("Submitted run", esc(sub.get("verification", "")) + where))
    if not sub and MAINTAINER.get("name"):
        summary.append(("Run by", _person(MAINTAINER) + " (benchmark maintainer)"))
    if rec.get("bookkeeping_notes"):
        summary.append(("Checked after the run", esc("; ".join(rec["bookkeeping_notes"]))))
    if low is not None:
        pm, pmin = _rates(low, steps, seconds)
        summary.insert(0, ("Lowest ESS of anything logged", f"{_n(low)} ({esc(low_name)}): {_n(pm, 1)} per million steps, {_n(pmin, 1)} per minute"))
    cal = m.get("calibration_seconds")
    if cal and seconds and low is not None:
        summary.insert(1, ("Machine-independent rate", f"{_n(low / (seconds / cal), 1)} lowest ESS per calibration run "
                           f"(the problem's fixed calibration configuration took {_n(cal, 1)} s on this machine and software)"))
    if "clades" in rec:
        c = rec["clades"]
        summary.append(("Agreement with the reference", f"largest clade z score {c['max_abs_z']:.1f}; largest frequency difference {c['max_abs_frequency_difference']:.3f} over {c['count']} clades"))
    body += "<section><h2>Summary</h2>" + _table(("", ""), summary, ()) + "</section>\n"

    sources = m.get("source_code") or {}
    if sources:
        rows = []
        for name, state in sources.items():
            if state.get("error"):
                rows.append((esc(name), esc(state["error"]), ""))
                continue
            label = esc(state.get("release") or state["commit"][:12])
            version = f'<a href="{esc(state["link"])}">{label}</a>' if state.get("link") and state.get("pushed") else label
            note = ("uncommitted changes on top of this commit" if state.get("uncommitted_changes")
                    else "" if state.get("pushed") else "commit not on the remote")
            rows.append((esc(name), version + ("" if state.get("release") is None else f' (commit <code>{esc(state["commit"][:12])}</code>)'), esc(note)))
        body += ("<section><h2>Source code</h2><p class=\"sub\">The release or commit of each checkout when the run started.</p>"
                 + _table(("Code", "Release or commit", "Note"), rows, ()) + "</section>\n")

    machine = [(k.replace("_", " ").capitalize(), esc(json.dumps(v) if isinstance(v, (dict, list)) else v)) for k, v in m.items()
               if k not in ("operators", "source_code")]
    body += "<section><h2>Machine and software</h2>" + _table(("Item", "Value"), machine, ()) + "</section>\n"

    if "scalars" in rec:
        rows = []
        if "clades" in rec:
            c = rec["clades"]
            for label, key in (("Clades: worst", "ess_worst"), ("Clades: 10th percentile", "ess_p10"), ("Clades: median", "ess_median")):
                rows.append((label, c[key], None, None))
        for k, v in rec["scalars"].items():
            if v["ess"] == v["ess"]:
                rows.append((k, v["ess"], v["mean"], v.get("z")))
        rows.sort(key=lambda r: r[1])
        cells = []
        for label, e, mean, z in rows:
            pm, pmin = _rates(e, steps, seconds)
            cells.append((esc(label), _n(e), _n(pm, 1), _n(pmin, 1), "" if mean is None else f"{mean:.6g}", "" if z is None else f"{z:.1f}"))
        body += ("<section><h2>Effective sample size</h2><p class=\"sub\">After burn-in, lowest first. Rates use the whole run, burn-in included. "
                 "z compares the mean with the reference.</p>"
                 + _table(("Quantity", "ESS", "ESS per million steps", "ESS per minute", "Mean", "z"), cells, (1, 2, 3, 4, 5)) + "</section>\n")

    if rec["operators"]:
        cells = [(esc(o["operator"]), f"{100 * o['share']:.3f}%", "" if o["tuning"] is None else f"{o['tuning']:.5g}",
                  _n(o["accepted"]), _n(o["rejected"]), f"{100 * o['acceptance']:.1f}%") for o in sorted(rec["operators"], key=lambda o: -o["share"])]
        body += ("<section><h2>Operator mix</h2><p class=\"sub\">As reported by the program at the end of the run.</p>"
                 + _table(("Operator", "Share of steps", "Final tuning", "Accepted", "Rejected", "Acceptance"), cells, (1, 2, 3, 4, 5)) + "</section>\n")
    if rec["operator_xml"]:
        body += ("<section><h2>Operator configuration</h2><p class=\"sub\">The operator elements of the submitted XML, unchanged.</p>"
                 '<div class="frame"><pre>' + esc("\n".join(rec["operator_xml"])) + "</pre></div></section>\n")
    up = f'<a href="../index.html">phylobench</a> / <a href="index.html">{esc(problem)}</a>'
    return _page(f"{rec['name']} on {problem}", body, style, up)


# who runs the benchmark's own entries: {"name", "link"}, set from site.json when the site is built
MAINTAINER = {}


def _person(who):
    name = html.escape(who.get("name") or "unnamed")
    return f'<a href="{html.escape(who["link"])}">{name}</a>' if str(who.get("link", "")).startswith(("https://", "http://")) else name


def _run_by(rec):
    """Who ran it, for the runs table: the submitter and whether the run was verified, or the maintainer."""
    sub = rec.get("submission")
    if not sub:
        return _person(MAINTAINER) if MAINTAINER.get("name") else "maintainers"
    return f'{_person(sub.get("submitter") or {})} <span class="sub">({html.escape(sub.get("verification", "self-reported").split(":")[0])})</span>'


def render_index(problem, records, style):
    esc = lambda x: html.escape(str(x))
    rows = []
    for rec in sorted(records, key=lambda r: -((lowest(r)[1] or 0) / (r["seconds"] or 1e30))):
        low_name, low = lowest(rec)
        pm, pmin = (None, None) if low is None else _rates(low, rec["steps"], rec["seconds"])
        rows.append((f'<a class="nw" href="{esc(rec["name"])}.html">{esc(rec["name"])}</a>', esc(rec["manifest"].get("sampler", "")), _pill(rec["status"], True),
                     _n(rec["steps"]), _n(low), f'<span class="nw">{esc(low_name or "")}</span>', _n(pm, 1), _n(pmin, 1), "yes" if rec["official"] else "no",
                     _run_by(rec),
                     f'<span class="nw">{esc(rec["manifest"].get("date", ""))}</span>'))
    return _table(("Run", "Sampler", "Agreement", "Steps", "Lowest ESS", "Of", "ESS / million steps", "ESS / minute", "Official", "Run by", "Date"), rows, (3, 4, 6, 7), sortable=True)


def _markdown(text):
    """The small part of Markdown the problem descriptions use: paragraphs, one-level tables and `code`."""
    code = lambda t: re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(t))
    out, lines, k = [], text.strip().split("\n"), 0
    while k < len(lines):
        line = lines[k]
        if line.startswith("|"):
            block = []
            while k < len(lines) and lines[k].startswith("|"):
                block.append([c.strip() for c in lines[k].strip().strip("|").split("|")])
                k += 1
            out.append(_table([code(c) for c in block[0]], [[code(c) for c in row] for row in block[2:]], ()))
        elif line.startswith("#") or not line.strip():
            k += 1
        else:
            para = []
            while k < len(lines) and lines[k].strip() and not lines[k].startswith(("|", "#")):
                para.append(lines[k])
                k += 1
            out.append("<p>" + code(" ".join(para)) + "</p>")
    return "\n".join(out)


def render_problem(problem_dir, records, notes, style, repository=None):
    """The page of one benchmark problem: its data, the model to sample, its reference, its files and every run on it."""
    esc = lambda x: html.escape(str(x))
    info = json.load(open(os.path.join(problem_dir, "problem.json")))
    problem = info["id"]
    reference_path = os.path.join(problem_dir, "reference.json")
    reference = json.load(open(reference_path)) if os.path.isfile(reference_path) else None
    golden = bool(reference and reference.get("golden"))
    pill = ('<span class="pill ok">Golden reference</span>' if golden else
            '<span class="pill warn">Reference in progress</span>' if reference else '<span class="pill bad">No reference yet</span>')
    body = f'<header><h1>{esc(info["title"])}</h1><p>Problem <code>{esc(problem)}</code>. {pill}</p></header>\n'

    if records:
        summary = render_summary(problem, records, notes)
        summary = summary[summary.index("</h3>") + 5:].replace(f'<a href="{esc(problem)}/index.html">The problem, its reference and every run</a>.', "")
        body += "<section><h2>Results</h2>" + summary + "</section>\n"
        body += ('<section><h2>Runs</h2><p class="sub">Each run links to its full details. Fastest first; click a heading to sort.</p>' + render_index(problem, records, style) + "</section>\n")
    elif golden:
        body += "<section><h2>Results</h2><p>No runs yet.</p></section>\n"
    facts = [("Taxa", _n(info.get("taxa"))), ("Sites", _n(info.get("sites"))), ("Time unit", esc(info.get("time_unit", ""))),
             ("Dates", esc(info.get("dates", ""))), ("Source", esc(info.get("source", "")))]
    body += "<section><h2>Data</h2>" + _table(("", ""), facts, ()) + "</section>\n"

    model = os.path.join(problem_dir, info.get("model") or "model.md")
    if os.path.isfile(model):
        body += "<section><h2>Model</h2>" + _markdown(open(model).read()) + "</section>\n"

    body += "<section><h2>Reference</h2>"
    if golden:
        a = reference["agreement"]
        low, high = a.get("target_window", (0.1, 0.9))
        rows = [("Runs", f'{reference["runs"]}, from ' + ", ".join(f"{count} of {esc(name)}" for name, count in (reference.get("samplers") or {}).items())),
                ("Samples per run after burn-in", _n(min(reference["samples_per_run"]))),
                (f"Scored clades (frequency {low} to {high})", _n(a["target_clades"])),
                ("Smallest clade ESS in any run", _n(reference["smallest_clade_ess_in_a_run"])),
                ("Spread of clade frequencies between runs", f'mean sd {a["mean_sd_of_clade_frequencies"]:.4f}, largest {a["max_sd_of_clade_frequencies"]:.4f}')]
        body += f'<p>{esc(reference.get("description", ""))}</p>' + _table(("", ""), rows, ())
        body += ('<p class="sub">Reference chains are long and sparsely logged, so their effective sample sizes sit close to the '
                 "number of trees kept whichever sampler made them. They say what the posterior is, not which sampler is faster; "
                 "speed is measured only by the entries.</p>")
    elif reference:
        body += ("<p>A provisional reference exists but does not meet the rules for a golden one, so runs on this problem are not ranked yet.</p>"
                 + _table(("Not golden because",), [(esc(reason),) for reason in reference.get("not_golden_because", [])], ()))
    else:
        body += "<p>No reference has been built for this problem yet, so runs on it cannot be scored.</p>"
    body += "</section>\n"

    if repository:
        present = [(name, what) for name, what in (
            ("alignment.fasta", "The sequences"), ("dates.tsv", "Sampling date of each sequence"), ("model.md", "The model, as on this page"),
            ("calibration.xml", "The fixed calibration configuration; for a problem defined by a BEAUti file, also the definition of the model"),
            ("reference.json", "The reference posterior: clade frequencies and the range of every logged quantity"),
            ("reference_runs", "Manifest, screen output and configuration of each reference run"))
                   if os.path.exists(os.path.join(problem_dir, name))]
        base = f"{repository}/tree/main/problems/{problem}"
        body += ("<section><h2>Files</h2>" + _table(("File", "What it is"), [(f'<a href="{esc(base)}/{esc(name)}"><code>{esc(name)}</code></a>', esc(what)) for name, what in present], ())
                 + "</section>\n")

    body += '<section><h2>Submitting a run</h2><p>See <a href="../submit.html">how to submit</a>.</p></section>\n'
    return _page(f"{problem}: {info['title']}", body, style, '<a href="../index.html">phylobench</a>')


def write_pages(problem, records, out_dir, style, problem_dir=None, notes=None, repository=None):
    for rec in records:          # records kept from before the measurement conditions existed are judged by them too
        rec["not_official_because"] = with_measurement(rec, rec.get("not_official_because", []))
        rec["official"] = not rec["not_official_because"]
    """One page per run, and the problem's page as the index (a bare table of runs when the problem directory is not given)."""
    os.makedirs(out_dir, exist_ok=True)
    for rec in records:
        with open(os.path.join(out_dir, rec["name"] + ".html"), "w") as f:
            f.write(render_run(rec, problem, style))
    with open(os.path.join(out_dir, "index.html"), "w") as f:
        if problem_dir:
            f.write(render_problem(problem_dir, records, notes or {}, style, repository))
        else:
            f.write(_page(f"Runs on {problem}", f"<header><h1>Runs on <code>{html.escape(problem)}</code></h1></header>\n<section>"
                          + render_index(problem, records, style) + "</section>", style, "phylobench"))


def summarise(records):
    """One row per sampler: medians over its runs. Returns a list of dicts, best ranking figure first."""
    by = {}
    for rec in records:
        by.setdefault(rec["manifest"].get("sampler", "unnamed"), []).append(rec)
    med = lambda xs: float(sorted(xs)[len(xs) // 2] if len(xs) % 2 else sum(sorted(xs)[len(xs) // 2 - 1:len(xs) // 2 + 1]) / 2)
    rows = []
    for sampler, recs in by.items():
        scored = [r for r in recs if "clades" in r and r.get("seconds")]
        row = {"sampler": sampler, "runs": len(recs), "scored": len(scored),
               "consistent": sum(1 for r in recs if r["status"].startswith("consistent")),
               "official": sum(1 for r in recs if r["official"]),
               "latest": max((r["manifest"].get("date") or "" for r in recs), default="")}
        if scored:
            row["worst_clade_per_hour"] = med([r["clades"]["ess_worst"] / (r["seconds"] / 3600) for r in scored])
            row["median_clade_per_hour"] = med([r["clades"]["ess_median"] / (r["seconds"] / 3600) for r in scored])
            lows = [lowest(r)[1] for r in scored]
            row["lowest_per_hour"] = med([l / (r["seconds"] / 3600) for l, r in zip(lows, scored)])
            cal = [l / (r["seconds"] / r["manifest"]["calibration_seconds"]) for l, r in zip(lows, scored) if r["manifest"].get("calibration_seconds")]
            row["lowest_per_calibration"] = med(cal) if len(cal) == len(scored) else None
            row["seconds"] = med([r["seconds"] for r in scored])
            row["steps"] = med([r["steps"] for r in scored])
        rows.append(row)
    rows.sort(key=lambda r: -r.get("worst_clade_per_hour", -1))
    return rows


def render_summary(problem, records, notes):
    """The results block for the front page: a table with one row per sampler, and the notes that go with the samplers."""
    esc = lambda x: html.escape(str(x))
    rows, used = [], []
    for row in summarise(records):
        note = notes.get(row["sampler"], {})
        label = esc(note.get("title", row["sampler"]))
        if note.get("note"):
            used.append((label, note))
        status = (_pill("consistent with the reference", True) if row["consistent"] == row["runs"] else f'<span class="pill bad">{row["consistent"]} of {row["runs"]} consistent</span>')
        rows.append((label + ("&nbsp;*" if note.get("note") else ""), str(row["runs"]), status,
                     _n(row.get("steps")), _n(row.get("seconds")), _n(row.get("worst_clade_per_hour")), _n(row.get("median_clade_per_hour")),
                     _n(row.get("lowest_per_hour")),
                     "yes" if row["official"] == row["runs"] else f'{row["official"]} of {row["runs"]}',
                     f'<span class="nw">{esc(row.get("latest", ""))}</span>'))
    out = (f'<h3><code>{esc(problem)}</code></h3>\n'
           + _table(("Sampler", "Runs", "Agreement", "Steps", "Seconds", "Worst clade ESS / hour", "Median clade ESS / hour",
                     "Lowest ESS / hour", "Official", "Latest run"), rows, (1, 3, 4, 5, 6, 7), sortable=True)
           + f'\n<p class="sub">Medians over each sampler\'s runs, fastest first. Click a heading to sort. <a href="{esc(problem)}/index.html">The problem, its reference and every run</a>.</p>\n')
    for label, note in used:
        link = f' <a href="{esc(note["link"])}">{esc(note.get("link_text", "source"))}</a>.' if note.get("link") else ""
        out += f'<p class="sub">* <strong>{label}</strong>: {esc(note["note"])}{link}</p>\n'
    return out


START, END = "<!-- results:start -->", "<!-- results:end -->"


def write_site(docs_dir, blocks):
    """Replace the results block of the front page (between the two markers) with the given per-problem blocks."""
    path = os.path.join(docs_dir, "index.html")
    page = open(path).read()
    if START not in page or END not in page:
        raise ValueError(f"{path} has no results markers")
    body = '<section>\n<h2>Results</h2>\n' + "".join(blocks) + '</section>\n' if blocks else ""
    page = page[:page.index(START) + len(START)] + "\n" + body + page[page.index(END):]
    with open(path, "w") as f:
        f.write(page)

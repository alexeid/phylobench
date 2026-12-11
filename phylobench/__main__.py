import argparse
import glob
import json
import os
import re

from . import reference as ref
from .score import score, with_measurement
from . import manifest as man
from . import pages
from . import runner
from . import submission


def main():
    parser = argparse.ArgumentParser(prog="phylobench")
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("reference", help="build a reference posterior from long independent runs")
    r.add_argument("--problem", required=True, help="problem directory; reference.json is written there")
    r.add_argument("--run", action="append", nargs=3, metavar=("SAMPLER", "LOG", "TREES"), required=True,
                   help="one run: the name of the sampler that made it, its trace log and its tree file")
    r.add_argument("--burnin", type=float, default=0.1)
    r.add_argument("--description", default="")
    s = sub.add_parser("score", help="score runs against a problem's reference")
    s.add_argument("--problem", required=True)
    s.add_argument("--run", action="append", nargs=4, metavar=("NAME", "LOG", "TREES", "SECONDS"), required=True)
    s.add_argument("--manifest", action="append", nargs=2, metavar=("NAME", "FILE"), default=[], help="run manifest for an entry")
    s.add_argument("--json", help="write the full results to this file")
    s.add_argument("--burnin-variable", help="log column that burn-in is judged by (default: the manifest's burnin_variable, else likelihood)")
    g = sub.add_parser("pages", help="score runs, keep a record of each, and write one page per run plus an index")
    g.add_argument("--problem", required=True)
    g.add_argument("--run", action="append", nargs=6, default=[], metavar=("NAME", "LOG", "TREES", "SCREEN_OUTPUT", "MANIFEST", "XML"),
                   help="a run to score and record; without any, pages are rebuilt from the records already kept")
    g.add_argument("--records", required=True, help="directory of run records (one JSON file per run)")
    g.add_argument("--out", required=True, help="directory to write the pages to")
    g.add_argument("--style", default=os.path.join("docs", "index.html"), help="page to take the stylesheet from")
    for cmd, text in (("submit", "score your own run and write the summary to submit (one JSON file)"),
                      ("verify", "check a submitted summary against the raw files it was made from")):
        v = sub.add_parser(cmd, help=text)
        v.add_argument("--problem", required=True)
        v.add_argument("--xml", required=True, help="the configuration that was run (for software without one, the file that defines the run)")
        v.add_argument("--log", required=True, help="trace log: tab-separated, one row per sample, a likelihood column")
        v.add_argument("--trees", required=True, help="tree file: NEXUS, one tree per sample")
        v.add_argument("--screen-output", required=True, help="what the program printed")
        if cmd == "submit":
            v.add_argument("--name", required=True, help="a short name for this run")
            v.add_argument("--manifest", required=True, help="what produced the run (see manifest.example.json)")
            v.add_argument("--submitter", help="your name, shown with the run (or \"submitter\" in the manifest)")
            v.add_argument("--affiliation", help="your group or institution (optional)")
            v.add_argument("--link", help="a public page for you: GitHub profile, ORCID or home page (optional; it is shown publicly)")
            v.add_argument("--files-url", help="where the four files can be downloaded, e.g. a Zenodo record; needed for a verified entry")
            v.add_argument("--to", help="file to write (default submissions/<problem>/<name>.json)")
        else:
            v.add_argument("--submission", required=True, help="the submitted summary")
            v.add_argument("--records", help="if verified, add the run to this directory of records (e.g. results/records/<problem>)")
    w = sub.add_parser("site", help="write the public pages: run pages for each problem and the results block of the front page")
    w.add_argument("--problem", action="append", required=True, help="problem directory with kept records; may be repeated")
    w.add_argument("--records", default=os.path.join("results", "records"), help="directory holding one folder of records per problem")
    w.add_argument("--docs", default="docs")
    w.add_argument("--source", action="append", nargs=2, default=[], metavar=("NAME", "CHECKOUT"),
                   help="checkout of a source named in the manifests, to check whether its recorded commit is on its remote now")
    w.add_argument("--repository", default="https://github.com/alexeid/phylobench", help="where the problem files can be browsed")
    w.add_argument("--samplers", default="samplers.json", help="titles and notes for samplers, shown on the front page")
    for cmd, text in (("calibrate", "time the problem's fixed calibration configuration on this machine"),
                      ("run", "run an XML on a problem under the protocol, score it, and write its record and page")):
        c = sub.add_parser(cmd, help=text)
        c.add_argument("--problem", required=True)
        c.add_argument("--config", default="local.json", help="how to start BEAST on this machine (see local.example.json)")
        c.add_argument("--runs", help="directory for run output (default runs/<problem>)")
        if cmd == "run":
            c.add_argument("--xml", required=True)
            c.add_argument("--name", required=True, help="a short name for this run; also its page name")
            c.add_argument("--sampler", required=True, help="the name of the sampler, shared by all its runs")
            c.add_argument("--seed", type=int, required=True)
            c.add_argument("--operator-schedule", help="class to use as the operator schedule in place of the one in the XML, e.g. targetedbeast.operatorschedule.TargetedOperatorSchedule")
            c.add_argument("--records", help="default results/records/<problem>")
            c.add_argument("--out", help="directory for pages (default preview/<problem>)")
            c.add_argument("--style", default=os.path.join("docs", "index.html"))
    args = parser.parse_args()

    path = None if args.command in ("site", "submit", "verify") else os.path.join(args.problem, "reference.json")
    if args.command in ("calibrate", "run"):
        problem = os.path.basename(os.path.normpath(args.problem))
        config = runner.load_config(args.config)
        runs_dir = args.runs or os.path.join("runs", problem)
        if args.command == "calibrate":
            c = runner.calibrate(config, args.problem, runs_dir)
            print(f"calibration for {problem}: {c['seconds']:.1f} s, final posterior {c['final_posterior']}")
            return
        manifest, out, log, trees, xml = runner.run(config, args.problem, args.xml, args.name, args.sampler, args.seed, runs_dir, operator_schedule=args.operator_schedule)
        records_dir = args.records or os.path.join("results", "records", problem)
        os.makedirs(records_dir, exist_ok=True)
        rec = pages.record(ref.load(path), args.name, log, trees, out, manifest, xml)
        with open(os.path.join(records_dir, args.name + ".json"), "w") as f:
            json.dump(rec, f, indent=1, sort_keys=True)
            f.write("\n")
        records = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(records_dir, "*.json")))]
        style = re.search(r"<style>(.*?)</style>", open(args.style).read(), re.S).group(1)
        pages_dir = args.out or os.path.join("preview", problem)
        pages.write_pages(problem, records, pages_dir, style)
        low_name, low = pages.lowest(rec)
        print(f"{args.name}: {rec['status']}; lowest ESS {low:.0f} ({low_name}); {rec['seconds']:.0f} s; page {os.path.join(pages_dir, args.name + '.html')}")
        return
    if args.command == "submit":
        problem = os.path.basename(os.path.normpath(args.problem))
        summary = submission.summarise(args.problem, args.name, args.xml, args.log, args.trees, args.screen_output, args.manifest, args.files_url,
                                       {"name": args.submitter, "affiliation": args.affiliation, "link": args.link})
        target = args.to or os.path.join("submissions", problem, args.name + ".json")
        os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
        with open(target, "w") as f:
            json.dump(summary, f, indent=1, sort_keys=True)
            f.write("\n")
        low_name, low = pages.lowest(summary)
        print(f"{args.name}: {summary['status']}; lowest ESS {low:.0f} ({low_name})" + (f"; {summary['seconds']:.0f} s" if summary["seconds"] else "; no run time found"))
        for reason in summary["not_official_because"]:
            print(f"  not an official score: {reason}")
        print(f"summary written to {target}" + ("" if args.files_url else "; without --files-url it can only be listed as self-reported"))
        return
    if args.command == "verify":
        submitted = json.load(open(args.submission))
        problems, rescored = submission.verify(args.problem, submitted, args.xml, args.log, args.trees, args.screen_output)
        for problem in problems:
            print("  " + problem)
        print(f"{submitted['name']}: " + ("verified" if not problems else f"NOT verified ({len(problems)} differences)"))
        if not problems and args.records:
            os.makedirs(args.records, exist_ok=True)
            with open(os.path.join(args.records, submitted["name"] + ".json"), "w") as f:
                json.dump(rescored, f, indent=1, sort_keys=True)
                f.write("\n")
        raise SystemExit(1 if problems else 0)
    if args.command == "site":
        notes = json.load(open(args.samplers)) if os.path.isfile(args.samplers) else {}
        if os.path.isfile("site.json"):
            pages.MAINTAINER = json.load(open("site.json")).get("maintainer") or {}
        style = re.search(r"<style>(.*?)</style>", open(os.path.join(args.docs, "index.html")).read(), re.S).group(1)
        blocks, counts = [], {}
        for problem_dir in args.problem:
            problem = os.path.basename(os.path.normpath(problem_dir))
            records = []
            for f in sorted(glob.glob(os.path.join(args.records, problem, "*.json"))):
                rec = json.load(open(f))
                if runner.refresh(rec, os.path.join("runs", problem, "calibration.json"), dict(args.source)):
                    with open(f, "w") as out:
                        json.dump(rec, out, indent=1, sort_keys=True)
                        out.write("\n")
                records.append(rec)
            pages.write_pages(problem, records, os.path.join(args.docs, problem), style, problem_dir, notes, args.repository)
            counts[problem] = len(records)
            print(f"{problem}: problem page and {len(records)} run pages written to {os.path.join(args.docs, problem)}")
        # results live on each problem's page; the front page lists the problems and how many runs each has
        pages.write_site(args.docs, blocks)
        front = os.path.join(args.docs, "index.html")
        page = open(front).read()
        for problem, count in counts.items():
            page = re.sub(rf'(<td class="num runs" data-problem="{re.escape(problem)}">)[^<]*(</td>)', rf"\g<1>{count}\g<2>", page)
        open(front, "w").write(page)
        return
    if args.command == "reference":
        reference = ref.build([(x[1], x[2]) for x in args.run], burnin=args.burnin, description=args.description,
                              samplers=[x[0] for x in args.run])
        ref.write(reference, path)
        a = reference["agreement"]
        print(f"{path}: {reference['runs']} runs, {len(reference['clades'])} clades, "
              f"{a['target_clades']} between {a['target_window'][0]} and {a['target_window'][1]}, "
              f"sd of their frequencies between runs: mean {a['mean_sd_of_clade_frequencies']:.4f}, "
              f"max {a['max_sd_of_clade_frequencies']:.4f}")
        print("golden reference" if reference["golden"] else "NOT a golden reference: " + "; ".join(reference["not_golden_because"]))
        return
    if args.command == "pages":
        os.makedirs(args.records, exist_ok=True)
        if args.run:
            reference = ref.load(path)
        for name, log, trees, out, manifest, xml in args.run:
            rec = pages.record(reference, name, log, trees, out, manifest, xml)
            with open(os.path.join(args.records, name + ".json"), "w") as f:
                json.dump(rec, f, indent=1, sort_keys=True)
                f.write("\n")
        records = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(args.records, "*.json")))]
        style = re.search(r"<style>(.*?)</style>", open(args.style).read(), re.S).group(1)
        pages.write_pages(os.path.basename(os.path.normpath(args.problem)), records, args.out, style)
        print(f"{len(records)} run pages and an index written to {args.out}")
        return
    reference = ref.load(path)
    results = {}
    manifests = dict(args.manifest)
    header = ("entry", "official", "status", "burn-in steps", "clade ESS worst", "p10", "median", "max |z|", "worst per hour", "seconds")
    rows = []
    for name, log, trees, seconds in args.run:
        manifest = man.load(manifests[name]) if name in manifests else None
        res = score(reference, log, trees, float(seconds), args.burnin_variable or man.burnin_variable(manifest))
        reasons = with_measurement(res, man.check(manifest) if manifest is not None else ["no manifest"])
        res["official"] = not reasons
        res["not_official_because"] = reasons
        results[name] = res
        c = res.get("clades")
        rows.append((name, "yes" if res["official"] else "no", res["status"], "-" if res["burnin_steps"] is None else f"{res['burnin_steps']:.0f}",
                     *(("-",) * 4 if c is None else (f"{c['ess_worst']:.0f}", f"{c['ess_p10']:.0f}", f"{c['ess_median']:.0f}", f"{c['max_abs_z']:.1f}")),
                     "-" if "per_hour" not in res else f"{res['per_hour']['clade_ess_worst']:.0f}", f"{float(seconds):.0f}"))
    widths = [max(len(str(x[k])) for x in [header] + rows) for k in range(len(header))]
    for row in [header] + rows:
        print("| " + " | ".join(str(v).ljust(w) for v, w in zip(row, widths)) + " |")
        if row is header:
            print("|" + "|".join("-" * (w + 2) for w in widths) + "|")
    if args.json:
        with open(args.json, "w") as f:
            json.dump(results, f, indent=1, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    main()

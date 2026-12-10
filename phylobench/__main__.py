import argparse
import json
import os

from . import reference as ref
from .score import score
from . import manifest as man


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
    args = parser.parse_args()

    path = os.path.join(args.problem, "reference.json")
    if args.command == "reference":
        reference = ref.build([(x[1], x[2]) for x in args.run], burnin=args.burnin, description=args.description,
                              samplers=[x[0] for x in args.run])
        ref.write(reference, path)
        a = reference["agreement"]
        print(f"{path}: {reference['runs']} runs, {len(reference['clades'])} clades, "
              f"{a['clades_between_0.1_and_0.9']} between 0.1 and 0.9, "
              f"sd of their frequencies between runs: mean {a['mean_sd_of_clade_frequencies']:.4f}, "
              f"max {a['max_sd_of_clade_frequencies']:.4f}")
        print("golden reference" if reference["golden"] else "NOT a golden reference: " + "; ".join(reference["not_golden_because"]))
        return
    reference = ref.load(path)
    results = {}
    manifests = dict(args.manifest)
    header = ("entry", "official", "status", "burn-in steps", "clade ESS worst", "p10", "median", "max |z|", "worst per hour", "seconds")
    rows = []
    for name, log, trees, seconds in args.run:
        res = score(reference, log, trees, float(seconds))
        reasons = man.check(man.load(manifests[name])) if name in manifests else ["no manifest"]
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

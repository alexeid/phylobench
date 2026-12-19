import os
import os
import tempfile
import unittest

import numpy as np

from phylobench import reference
from phylobench.ess import ess
from phylobench.io import read_trees
from phylobench.score import burnin_state, score


def write_run(directory, name, rng, n=600, p=0.5, start_low=0, likelihood_offset=0.0):
    """A fake run on four taxa: the clade (a,b) is present with probability p, independently at each sample."""
    log = os.path.join(directory, name + ".log")
    trees = os.path.join(directory, name + ".trees")
    with open(log, "w") as f, open(trees, "w") as t:
        f.write("Sample\tlikelihood\tTree.treeLength\n")
        t.write("#NEXUS\nBegin trees;\n\tTranslate\n\t\t1 a,\n\t\t2 b,\n\t\t3 c,\n\t\t4 d\n;\n")
        for k in range(n):
            value = -100 + rng.normal() - (50 if k < start_low else 0)
            length = 4 + 0.1 * rng.normal() + (5 if k < start_low else 0)
            f.write(f"{k * 1000}\t{value + likelihood_offset}\t{length}\n")
            newick = "((1:1,2:1):1,(3:1,4:1):1):0.0;" if rng.random() < p else "((1:1,3:1):1,(2:1,4:1):1):0.0;"
            t.write(f"tree STATE_{k * 1000} = {newick}\n")
        t.write("End;\n")
    return log, trees


class Basic(unittest.TestCase):
    def test_ess_of_independent_samples(self):
        x = np.random.default_rng(1).normal(size=4000)
        self.assertTrue(3000 < ess(x) < 5000)

    def test_clades_use_names_not_labels(self):
        with tempfile.TemporaryDirectory() as d:
            _, trees = write_run(d, "x", np.random.default_rng(2), n=5, p=1.0)
            taxa, states, sets = read_trees(trees)
            self.assertEqual(taxa, ["a", "b", "c", "d"])
            self.assertEqual(sets[0], frozenset({0b0011, 0b1100}))
            self.assertEqual(states[1], 1000)

    def test_burnin(self):
        states = np.arange(30) * 10.0
        values = np.array([0.0] * 7 + [5.0] * 23)
        self.assertEqual(burnin_state(states, values, 4, 6), 70.0)
        self.assertIsNone(burnin_state(states, values, 8, 9))

    def test_score_against_reference(self):
        rng = np.random.default_rng(3)
        with tempfile.TemporaryDirectory() as d:
            ref = reference.build([write_run(d, f"r{k}", rng, n=3000) for k in range(4)], burnin=0.0)
            good = score(ref, *write_run(d, "good", rng, start_low=40), seconds=3600)
            self.assertEqual(good["burnin_steps"], 40000.0)
            self.assertEqual(good["status"], "consistent with the reference")
            self.assertTrue(good["clades"]["ess_worst"] > 300)
            bad = score(ref, *write_run(d, "bad", rng, p=0.2), seconds=3600)
            self.assertEqual(bad["status"], "differs from the reference")
            stuck = score(ref, *write_run(d, "stuck", rng, n=100, start_low=100), seconds=10)
            self.assertEqual(stuck["status"], "did not reach the reference range")

    def test_burnin_by_another_column(self):
        """A sampler whose log likelihood is on another scale judges burn-in by a column it shares with the reference."""
        from phylobench import manifest as man
        rng = np.random.default_rng(5)
        with tempfile.TemporaryDirectory() as d:
            ref = reference.build([write_run(d, f"r{k}", rng, n=3000) for k in range(4)], burnin=0.0)
            log, trees = write_run(d, "other", rng, start_low=40, likelihood_offset=-500.0)
            self.assertEqual(score(ref, log, trees, seconds=3600)["status"], "did not reach the reference range")
            by_length = score(ref, log, trees, seconds=3600, variable=man.burnin_variable({"burnin_variable": "Tree.treeLength"}))
            self.assertEqual(by_length["burnin_steps"], 40000.0)
            self.assertEqual(by_length["burnin_variable"], "Tree.treeLength")
            self.assertEqual(by_length["status"], "consistent with the reference")
            self.assertEqual(man.burnin_variable({}), "likelihood")
            with self.assertRaises(ValueError):
                score(ref, log, trees, variable="no such column")

    def test_measurement_conditions(self):
        from phylobench.score import measurement_problems, with_measurement
        sound = {"clades": {"ess_worst": 400.0}, "trees_after_burnin": 2000}
        self.assertEqual(measurement_problems(sound), [])
        short = {"clades": {"ess_worst": 150.0}, "trees_after_burnin": 2000}
        self.assertTrue(measurement_problems(short)[0].startswith("too short"))
        saturated = {"clades": {"ess_worst": 1500.0}, "trees_after_burnin": 2000}
        self.assertTrue(measurement_problems(saturated)[0].startswith("saturated"))
        reasons = with_measurement(saturated, ["no manifest"])
        self.assertEqual(len(reasons), 2)
        self.assertEqual(with_measurement(saturated, reasons), reasons)          # added once
        self.assertEqual(measurement_problems({"status": "did not reach the reference range"}), [])

    def test_golden_reference(self):
        rng = np.random.default_rng(5)
        with tempfile.TemporaryDirectory() as d:
            four = [write_run(d, f"g{k}", rng, n=3000) for k in range(4)]
            good = reference.build(four, burnin=0.0, samplers=["a", "a", "b", "b"])
            self.assertTrue(good["golden"], good["not_golden_because"])
            one_sampler = reference.build(four, burnin=0.0, samplers=["a"] * 4)
            self.assertFalse(one_sampler["golden"])
            few = reference.build([write_run(d, f"f{k}", rng, n=3000) for k in range(2)], burnin=0.0)
            self.assertFalse(few["golden"])
            runs = [write_run(d, f"m{k}", rng, n=3000) for k in range(3)] + [write_run(d, "m3", rng, n=3000, p=0.35)]
            mixed = reference.build(runs, burnin=0.0, samplers=["a", "a", "b", "b"])
            self.assertFalse(mixed["golden"])
            self.assertTrue(any("differ between runs" in r for r in mixed["not_golden_because"]))

    def test_augmented_likelihood(self):
        from phylobench import manifest as man
        base = {"program": "BEAST", "program_version": "2.8.0", "threads": 1, "hardware": "x", "starting_tree": "random", "seed": 1,
                "java_version": "25", "calibration_seconds": 60.0,
                "source_code": {"s": {"commit": "abc", "link": "https://example.org/abc", "pushed": True, "uncommitted_changes": False}}}
        self.assertEqual(man.check({**base, "likelihood": "beagle", "likelihood_version": "4.0.0"}), [])
        self.assertTrue(any("BEAGLE" in r for r in man.check({**base, "likelihood": "own code", "likelihood_version": "1"})))
        augmented = {**base, "likelihood": "augmented: explicit mutation histories"}
        self.assertTrue(any("burnin_variable" in r for r in man.check(augmented)))
        self.assertEqual(man.check({**augmented, "burnin_variable": "Tree.treeLength"}), [])

    def test_operator_table(self):
        from phylobench import pages
        text = ("Operator                              Tuning    #accept    #reject      Pr(m)  Pr(acc|m)\n"
                "ScaleOperator(KappaScaler.s:x)       0.62545       3732       9194    0.00128    0.28872 \n"
                "pkg.GibbsPopSize(PopSizeGibbs.t:x)         -     383700          0    0.03831    1.00000 \n"
                "\n     Tuning: ...\nTotal calculation time: 914.236 seconds\n")
        ops = pages.parse_operators(text)
        self.assertEqual(2, len(ops))
        self.assertEqual(3732, ops[0]["accepted"])
        self.assertIsNone(ops[1]["tuning"])
        self.assertAlmostEqual(914.236, pages.seconds_from(text))

    def test_manifest_protocol(self):
        from phylobench.manifest import check
        good = {"program": "BEAST", "program_version": "2.8.0", "likelihood": "beagle-cpu-sse", "likelihood_version": "4.0",
                "threads": 1, "hardware": "x", "starting_tree": "random", "seed": 1, "java_version": "25", "calibration_seconds": 60.0,
                "source_code": {"sampler": {"commit": "a" * 40, "uncommitted_changes": False, "pushed": True,
                                            "link": "https://example.org/o/r/commit/" + "a" * 40}}}
        self.assertEqual(check(good), [])
        self.assertTrue(any("must be computed with BEAGLE" in r for r in check({**good, "likelihood": "java"})))
        self.assertIn("threads must be 1", check({**good, "threads": 4}))
        self.assertIn("missing 'seed'", check({k: v for k, v in good.items() if k != "seed"}))
        # a stated disturbance of the run time keeps the run from being official
        self.assertEqual(check({**good, "timing_note": "The machine slept for an hour."}), ["the run time was disturbed: The machine slept for an hour"])
        source = good["source_code"]["sampler"]
        self.assertIn("missing 'source_code'", check({k: v for k, v in good.items() if k != "source_code"}))
        self.assertTrue(any("uncommitted changes" in r for r in check({**good, "source_code": {"sampler": {**source, "uncommitted_changes": True}}})))
        self.assertTrue(any("not on its remote" in r for r in check({**good, "source_code": {"sampler": {**source, "pushed": False}}})))

    def test_source_state(self):
        import subprocess, tempfile
        from phylobench import runner
        self.assertEqual(runner._web_url("git@github.com:o/r.git"), "https://github.com/o/r")
        self.assertEqual(runner._web_url("https://github.com/o/r.git"), "https://github.com/o/r")
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(runner.source_state(d), {"error": "not a git checkout"})
            git = lambda *a: subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@example.org"] + list(a), check=True, capture_output=True)
            git("init", "-q")
            open(os.path.join(d, "f"), "w").write("1\n")
            git("add", "f")
            git("commit", "-q", "-m", "one")
            git("remote", "add", "origin", "git@example.org:o/r.git")
            state = runner.source_state(d)
            self.assertEqual(len(state["commit"]), 40)
            self.assertFalse(state["uncommitted_changes"])
            self.assertFalse(state["pushed"])
            self.assertEqual(state["link"], "https://example.org/o/r/commit/" + state["commit"])
            git("tag", "v1.0")
            self.assertEqual(runner.source_state(d)["link"], "https://example.org/o/r/releases/tag/v1.0")
            open(os.path.join(d, "untracked"), "w").write("x")
            self.assertFalse(runner.source_state(d)["uncommitted_changes"])
            open(os.path.join(d, "f"), "w").write("2\n")
            self.assertTrue(runner.source_state(d)["uncommitted_changes"])


class Submission(unittest.TestCase):
    def test_summary_verifies_only_against_its_own_files(self):
        import json
        from phylobench import submission
        rng = np.random.default_rng(5)
        with tempfile.TemporaryDirectory() as d:
            problem = os.path.join(d, "toy")
            os.makedirs(problem)
            reference.write(reference.build([write_run(d, f"r{k}", rng, n=3000) for k in range(4)], burnin=0.0), os.path.join(problem, "reference.json"))
            log, trees = write_run(d, "mine", rng)
            other_log, _ = write_run(d, "other", rng)
            xml, out, manifest = (os.path.join(d, name) for name in ("mine.xml", "mine.out", "mine.manifest.json"))
            open(xml, "w").write("<beast><run/></beast>")
            open(out, "w").write("a sampler that is not BEAST prints no run time\n")
            json.dump({"sampler": "toy", "seconds": 12.0}, open(manifest, "w"))
            with self.assertRaises(ValueError):
                submission.summarise(problem, "mine", xml, log, trees, out, manifest)
            summary = submission.summarise(problem, "mine", xml, log, trees, out, manifest, files_url="https://example.org/files",
                                           submitter={"name": "A Submitter", "link": "https://example.org/a"})
            self.assertEqual(summary["submission"]["submitter"], {"name": "A Submitter", "link": "https://example.org/a"})
            from phylobench import pages
            self.assertIn("A Submitter", pages._run_by(summary))
            self.assertIn('<a href="https://example.org/a">A Submitter</a>', pages.render_run({**summary, "operators": [], "operator_xml": []}, "toy", ""))
            self.assertEqual(summary["seconds"], 12.0, "run time from the manifest when the output has none")
            self.assertTrue(summary["submission"]["verification"].startswith("self-reported"))
            problems, rescored = submission.verify(problem, summary, xml, log, trees, out)
            self.assertEqual(problems, [])
            self.assertTrue(rescored["submission"]["verification"].startswith("verified"))
            problems, _ = submission.verify(problem, summary, xml, other_log, trees, out)
            self.assertTrue(any("is not the file the summary was made from" in p for p in problems))
            edited = json.loads(json.dumps(summary))
            edited["clades"]["ess_worst"] *= 2
            problems, _ = submission.verify(problem, edited, xml, log, trees, out)
            self.assertTrue(any(p.startswith("clades.ess_worst") for p in problems))


class OperatorSchedule(unittest.TestCase):
    def test_switch(self):
        import tempfile, os
        from phylobench.runner import set_operator_schedule
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.xml")
            open(p, "w").write('<beast><run><operatorschedule id="OperatorSchedule" spec="OperatorSchedule"/></run></beast>')
            set_operator_schedule(p, "x.y.Z")
            self.assertIn('<operatorschedule id="OperatorSchedule" spec="x.y.Z"/>', open(p).read())
            open(p, "w").write("<beast/>")
            self.assertRaises(ValueError, set_operator_schedule, p, "x.y.Z")


if __name__ == "__main__":
    unittest.main()

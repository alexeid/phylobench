# phylobench

Reference posteriors and performance measures for phylogenetic MCMC. A problem fixes the data, the model and the
priors; an entry is anything that samples that posterior (an operator schedule, a different program, a different
algorithm). Entries are first checked against the problem's reference posterior and only then credited for speed.

Status: first harness, three problems with a model, ten more with data only, one provisional reference. Nothing here is a website yet.

## Layout

| Path | Contents |
| --- | --- |
| `problems/<id>/problem.json` | Title, size, provenance, time unit |
| `problems/<id>/alignment.fasta`, `dates.tsv` | The data |
| `problems/<id>/model.md` | The posterior to be sampled, stated independently of any program |
| `problems/<id>/reference.json` | Reference posterior: clade frequencies and scalar summaries with between-run spread |
| `phylobench/` | Readers for trace logs and tree files, the reference builder, the scorer |
| `results/` | Scores of runs made so far |
| `tests/` | Unit tests (`python3 -m unittest discover -s tests`) |

## Problems

| Id | Taxa | Sites | Reference |
| --- | --- | --- | --- |
| `rsv2` | 129 | 629 | Provisional (v0), eight runs of 2,000,000 steps |
| `shankarappa-p9` | 117 | 663 | Provisional (v0), four runs of 10,000,000 steps |
| `h3n2-ha-200` | 200 | 1,734 | None yet. Data and model from the TargetedBeast package's example |
| `flu-south-america` | 191 | 1,698 | None. Data only, not yet run |
| `flu-india` | 233 | 1,698 | None. Data only, not yet run |
| `flu-europe` | 361 | 1,698 | None. Data only, not yet run |
| `flu-north-china` | 384 | 1,698 | None. Data only, not yet run |
| `flu-japan-korea` | 444 | 1,698 | None. Data only, not yet run |
| `flu-oceania` | 461 | 1,698 | None. Data only, not yet run |
| `flu-southeast-asia` | 494 | 1,698 | None. Data only, not yet run |
| `flu-usa-canada` | 520 | 1,698 | None. Data only, not yet run |
| `flu-south-china` | 528 | 1,698 | None. Data only, not yet run |
| `flu-new-york` | 709 | 1,701 | None. Data only, not yet run |

## Use

Requires Python 3 with numpy.

Build a reference from long independent runs (a trace log and a tree file each):

    python3 -m phylobench reference --problem problems/rsv2 --run a.log a.trees --run b.log b.trees

Score runs against it (name, trace log, tree file, wall-clock seconds):

    python3 -m phylobench score --problem problems/rsv2 --run myentry my.log my.trees 351

## What is measured

| Measure | Definition |
| --- | --- |
| Burn-in | The first sample that starts ten consecutive samples with log likelihood inside the reference's central 99% range. Everything before it is discarded |
| Target clades | Clades with reference frequency between 0.1 and 0.9 |
| Correctness | For each target clade, the difference between the run's frequency and the reference's, divided by its standard error (from the reference's between-run spread and the run's own effective sample size). A run is consistent if the largest absolute value is at most 4.5 |
| Clade ESS | Effective sample size of each target clade's presence indicator after burn-in: worst, 10th percentile, median. A clade that never changes state in a run gets 1 |
| Rate | Worst clade ESS per hour of the whole run, burn-in included |

## Protocol for official scores

A score is official only if the run comes with a manifest (JSON, passed with `--manifest NAME FILE`) that meets these
rules. Anything else is scored and shown, but marked as not official.

| Rule | Requirement |
| --- | --- |
| Likelihood | Computed with the BEAGLE library; the manifest names the resource (for example `beagle-cpu-sse`) and its version |
| Threads | One thread per chain |
| Manifest fields | `program`, `program_version`, `likelihood`, `likelihood_version`, `threads`, `hardware`, `starting_tree`, `seed` |
| Starting tree | Stated: `random`, or the method used to build it |

Every score in `results/` so far was made with BEAST's Java likelihood and has no manifest, so none is official.

## Known weaknesses

| Issue | Consequence |
| --- | --- |
| The burn-in rule uses only the log likelihood range | A chain stuck in a region with a slightly lower likelihood passes burn-in; it is caught by the clade check instead |
| The reference is built from runs of the programs being compared | It needs runs from a second program, and longer ones, before it is trusted |
| Runs are scored from files the submitter produced | Nothing yet verifies that a log came from the stated model |
| Times are from one laptop under varying load | Rates are comparable only within a batch run together |
| No runner yet | Entries are complete BEAST XML files kept elsewhere; a problem template with an operator slot is the next step |

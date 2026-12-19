# phylobench

Reference posteriors and performance measures for phylogenetic MCMC. A problem fixes the data, the model and the
priors; an entry is anything that samples that posterior (an operator schedule, a different program, a different
algorithm). Entries are first checked against the problem's reference posterior and only then credited for speed.

Status: first harness; a core suite of three problems and two extensions (a relaxed clock; 757 SARS-CoV-2 genomes), each with a golden reference; ten candidate data sets. The page in `docs/` is the first cut of the website.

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

The benchmark is a small fixed core suite. A sampler is compared with others only on the core problems, and an entry
is expected to run all of them, so that everyone runs the same data. Other data sets are kept as candidates: they have
data but are not scored, and one moves into the core suite only by replacing or extending it deliberately, with a
golden reference in place first.

### Core suite

| Id | Taxa | Sites | Role | Reference |
| --- | --- | --- | --- | --- |
| `shankarappa-p9` | 117 | 663 | Hard posterior at the same size | Golden (v2: 4 runs, 2 samplers, BEAGLE) |
| `rsv2` | 129 | 629 | Easy posterior | Golden (8 runs, 2 samplers, BEAGLE) |
| `h3n2-ha-200` | 200 | 1,734 | Mid-sized; the example analysis of the TargetedBeast package | Golden (4 runs, 2 samplers, BEAGLE; smallest clade ESS 3,109) |

### Extensions (scored, golden reference, not required of an entry)

A problem here tests something the core suite does not: a model that needs more than a standard BEAST installation,
or data much larger than the core problems. An entry may run it; a sampler is not marked down for leaving it out.

| Id | Taxa | Sites | Role | Needs | Reference |
| --- | --- | --- | --- | --- | --- |
| `rsv2-orc` | 129 | 629 | The `rsv2` data under an uncorrelated relaxed clock | ORC package 1.3.2 | Golden (8 runs of 30 million steps, 2 samplers, BEAGLE; smallest clade ESS 632) |
| `sars2-boston-757` | 757 | 29,903 | Large and nearly invariant (612 variable sites): the data and model of the Delphy paper, exponential growth and one sampled tip date | Hours of run time | Golden (4 runs of 20 million steps, 2 samplers, BEAGLE; smallest clade ESS 318) |

### Candidates (not scored)

| Id | Taxa | Sites |
| --- | --- | --- |
| `flu-south-america` | 191 | 1,698 |
| `flu-india` | 233 | 1,698 |
| `flu-europe` | 361 | 1,698 |
| `flu-north-china` | 384 | 1,698 |
| `flu-japan-korea` | 444 | 1,698 |
| `flu-oceania` | 461 | 1,698 |
| `flu-southeast-asia` | 494 | 1,698 |
| `flu-usa-canada` | 520 | 1,698 |
| `flu-south-china` | 528 | 1,698 |
| `flu-new-york` | 709 | 1,701 |

The data sets of Gao et al. 2026 are assessed in `results/gao2025_reference_agreement.md`; none is a candidate yet.

## Running an entry

Describe how to start BEAST on the machine once, in `local.json` (see `local.example.json`). Then:

    python3 -m phylobench calibrate --problem problems/rsv2
    python3 -m phylobench run --problem problems/rsv2 --xml my.xml --name mysampler.1 --sampler mysampler --seed 1

`calibrate` times the problem's fixed `calibration.xml` (saved from BEAUti, stock operators, seed 1) on this machine and
software. `run` starts the XML with one thread and the given seed, and reads everything else from the machine and from
the program's own output into the manifest: program and package versions, BEAGLE version and resource, Java version and
options, processor, operating system and load. It then scores the run against the reference, keeps a record in
`results/records/<problem>/` and writes the run's page.

| Rate on a run page | Meaning |
| --- | --- |
| ESS per million steps | How good the proposals are, whatever they cost |
| ESS per minute | What was achieved on that machine |
| ESS per calibration run | ESS divided by (run time / calibration time). Comparable across machines, provided the calibration was measured on the same machine and software as the run |

Each run records the exact code that produced it. `sources` in `local.json` names the git checkouts the sampler was
built from; the runner adds its own. For each it stores the commit, the release tag if the commit is one, and a link to
that release or commit, and the run page shows them.

| State of a checkout | Effect |
| --- | --- |
| Clean, commit on the remote | Linked from the run page |
| Uncommitted changes to tracked files | Run is not official: no commit describes the code that ran |
| Commit not pushed | Run is not official: the link would not resolve |

The runner cannot check that the package on the module path was built from that checkout at that commit; build before
running.

Not yet checked by the runner: that the XML specifies the problem's model. An entry with a different model is scored
all the same.

## Golden references

Entries are compared against a reference posterior that phylobench provides for each core problem. A reference is
golden only if all of the following hold; `python3 -m phylobench reference` checks them and records the outcome in
`reference.json`.

| Requirement | Rule |
| --- | --- |
| Independent runs | At least 4 |
| Every target clade well sampled | Effective sample size at least 200 in every run |
| Different samplers | Runs from at least 2 different samplers, with at least 2 runs each |
| Runs agree | For every target clade, the spread of its frequency between runs is no larger than its effective sample sizes within runs allow (chi-square test, false alarm rate 0.001 over all clades). The same test is applied to every scalar in the trace logs |

Reference chains are not a speed comparison. They are long and logged sparsely, so that every clade has many nearly
independent samples. In such a chain the effective sample size of most clades is close to the number of trees kept,
whichever sampler made it, so differences between samplers are compressed or hidden. Speed is measured only by
entries: shorter runs, logged often enough that the slowest clade's effective sample size is well below the number of
trees kept, and repeated over several seeds because that minimum is noisy.

## Use

Requires Python 3 with numpy.

Build a reference from long independent runs (the sampler's name, a trace log and a tree file each):

    python3 -m phylobench reference --problem problems/rsv2 --run samplerA a.log a.trees --run samplerB b.log b.trees

Score runs against it (name, trace log, tree file, wall-clock seconds):

    python3 -m phylobench score --problem problems/rsv2 --run myentry my.log my.trees 351

Submit a run of your own (see `docs/submit.html`): score it and write the one-file summary, then open a pull request adding
it under `submissions/<problem>/`.

    python3 -m phylobench submit --problem problems/rsv2 --name mysampler.1 --submitter "Your Name" --xml run.xml --log run.log --trees run.trees \
        --screen-output run.out --manifest manifest.json --files-url https://doi.org/...

Check a submitted summary against the raw files (maintainers); a summary that verifies can be added to the records:

    python3 -m phylobench verify --problem problems/rsv2 --submission submissions/rsv2/mysampler.1.json --xml run.xml \
        --log run.log --trees run.trees --screen-output run.out --records results/records/rsv2

## What is measured

| Measure | Definition |
| --- | --- |
| Burn-in | The first sample that starts ten consecutive samples with log likelihood inside the reference's central 99% range. Everything before it is discarded. A sampler that computes the likelihood differently, so that its log likelihood is not on the reference's scale, names another column of the reference instead, such as `Tree.treeLength`: `"burnin_variable": "Tree.treeLength"` in the manifest (or `--burnin-variable` with `score`). The entry page says which column was used |
| Target clades | Clades with reference frequency between 0.05 and 0.95 |
| Correctness | For each target clade, the difference between the run's frequency and the reference's, divided by its standard error (from the reference's between-run spread and the run's own effective sample size). A run is consistent if the largest absolute value is at most 4.5 |
| Clade ESS | Effective sample size of each target clade's presence indicator after burn-in: worst, 10th percentile, median. A clade that never changes state in a run gets 1 |
| Rate | Worst clade ESS per hour of the whole run, burn-in included |

## Protocol for official scores

A score is official only if the run comes with a manifest (JSON, passed with `--manifest NAME FILE`) that meets these
rules. Anything else is scored and shown, but marked as not official.

| Rule | Requirement |
| --- | --- |
| Likelihood | The tree likelihood is computed with the BEAGLE library; the manifest names the resource (for example `beagle-cpu-sse`) and its version. A sampler that augments the state, for example with explicit mutation histories, and so computes the likelihood of the tree together with that state in its own code, declares `"likelihood": "augmented: <what the state holds>"` instead and names its burn-in column |
| Threads | One thread per chain |
| Manifest fields | `program`, `program_version`, `likelihood`, `likelihood_version`, `threads`, `hardware`, `starting_tree`, `seed` |
| Starting tree | Stated: `random`, or the method used to build it |

The entries in `results/records/` were made under this protocol with `phylobench run`, each with its manifest. An entry that is not official says why on its page: on `h3n2-ha-200` and `shankarappa-p9` the runs of BEAUti's standard operators are too short (worst clade ESS below 200 after 12 million and 300 million steps). `results/shankarappa-p9_v0.*` are scores from before the protocol and are not official.

The length of a run and its logging interval are the entrant's choice: a fast sampler needs a far shorter run than a
slow one, and a fixed length suits neither. A run must instead meet two conditions, checked by the scorer, which make
its worst clade ESS a sound measurement. A run that fails either is scored and shown with the reason, but is not
official.

| Condition | Rule | Why |
| --- | --- | --- |
| Long enough | Worst clade ESS at least 200 | Below that the smallest ESS is too noisy to rank on |
| Logged densely enough | Worst clade ESS at most half the trees kept after burn-in | When successive logged trees are nearly independent the ESS runs into the number of trees and understates the sampler |

The minimum is noisy even so; samplers are compared on the median over several seeds.

## Known weaknesses

| Issue | Consequence |
| --- | --- |
| The burn-in rule uses only the log likelihood range | A chain stuck in a region with a slightly lower likelihood passes burn-in; it is caught by the clade check instead |
| Another burn-in column is a weaker test than the log likelihood | Tree length can enter its range before the topology has settled, so burn-in may be judged earlier; the clade check still applies, and rates count the whole run, burn-in included |
| The reference is built from runs of the programs being compared | It needs runs from a second program, and longer ones, before it is trusted |
| Runs are scored from files the submitter produced | Nothing yet verifies that a log came from the stated model |
| Times are from one laptop under varying load | Rates are comparable only within a batch run together |
| The runner starts BEAST 2.8 only | A sampler in another program is scored from the files it produces, with a manifest written by hand |

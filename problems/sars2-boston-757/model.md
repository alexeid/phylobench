# Model

The posterior every entry must sample. The model is that of the Delphy paper, as in its BEAST 2 file for this data
(`sars-cov-2-lemieux/beast2_run/ma_sars_cov_2.xml` in github.com/broadinstitute/delphy-2026-paper-data, written by
Delphy 1.1.4 for BEAST 2.7.7), as BEAUti 2.8.0 writes it from the script `calibration.beauti`. `calibration.xml` is
that file, unedited, and is the definition: where this table and the file disagree, the file is right. Times are in
years.

| Component | Specification |
| --- | --- |
| Tree | Rooted time tree; tips fixed at their sampling dates, except the reference NC_045512.2 |
| Date of NC_045512.2 | Sampled; uniform prior over December 2019 (2019.91507 to 2020.0), starting at 2019-12-16 |
| Tree prior | Kingman coalescent with exponential growth: population size N at the youngest tip, growth rate g |
| Population size | Log-uniform on 1e-10 to 1e10 |
| Growth rate | Laplace prior, mu = 0.001, scale = 30.701135 |
| Clock | Strict; rate r substitutions per site per year; uniform prior on 0 to 1 |
| Substitution model | HKY with estimated base frequencies |
| Kappa | Log-normal prior, M = 1, S = 1.25 |
| Base frequencies | Dirichlet(4, 4, 4, 4) |
| Site rates | None: one rate for all sites, no invariant sites |
| Data | `alignment.fasta` with dates in `dates.tsv` |

Two priors of the paper's file cannot be written with the typed classes of BEAST 2.8 and are restated with bounds, as
for `h3n2-ha-200`:

| Parameter | Paper's BEAST 2.7 file | This problem |
| --- | --- | --- |
| Population size | 1/N, N > 0 | Log-uniform on 1e-10 to 1e10 (the same density, with bounds) |
| Clock rate | Uniform on r > 0, no upper bound | Uniform on 0 to 1 |

Neither bound is near the posterior (population size 4.2 to 10.7, clock rate 0.00085 to 0.00116, central 99%).

Differences from the core problems: the exponential-growth coalescent, no gamma rates, and one tip whose date is
part of the state. The last means an entry needs a sampler that can move a tip date, and that the youngest-tip
convention for times is unaffected (the sampled tip is the oldest).

Of the 29,903 sites, 612 are variable and 226 are parsimony-informative (counting A, C, G and T only), so most of
the tree is poorly resolved: 910 clades have a posterior frequency between 0.05 and 0.95.

## Reference

`reference.json` is built from four chains of 20 million steps on `reference_runs/reference_chain_20m.beauti` (the
calibration script with the chain length and logging intervals changed; BEAUti writes the same file from it each
time, sha256 e09dceec...ed62e in the manifests). The two samplers are two versions of the heat-bath SPR operator
schedule (github.com/alexeid/heat-bath-spr), which share their tree moves and differ in the operators on population
size and growth rate.

| Runs | Sampler | Population size and growth rate | ESS of those two | Smallest clade ESS |
| --- | --- | --- | --- | --- |
| `heatbath.91`, `heatbath.92` | heat-bath-spr 0.1.0 | BEAUti's scale and random walk operators | 170 to 213 | 425, 458 |
| `gibbs.101`, `gibbs.102` | heat-bath-spr 0.2.0 | Drawn together given the tree | 1,071 to 1,395 | 318, 399 |

Two chains of 100 million steps with the TargetedBeast operator schedule (`targeted.95`, `targeted.96`) corroborate
it: no target clade differs from any of the four reference chains by more than z = 4.5, and the scalar means agree.
They are not reference runs, since four clades in each are below ESS 200 (smallest 21 and 54). Their records are kept
in `reference_runs` beside the others.

The two 0.1.0 chains give a slightly lower tree height (0.4219) than the 0.2.0 and TargetedBeast chains (0.4250 to
0.4263), within the reference's agreement test; the paper reports 0.4250.

Run times in the manifests need care: see the `timing_note` in each. A power loss put the machine to sleep for
29,584 s during the 0.2.0 and TargetedBeast chains.

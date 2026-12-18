# Model

Not yet fixed by a run: no run has been made on this problem. The model is to be that of the Delphy paper, as in its
BEAST 2 file for this data (`sars-cov-2-lemieux/beast2_run/ma_sars_cov_2.xml` in
github.com/broadinstitute/delphy-2026-paper-data, written by Delphy 1.1.4 for BEAST 2.7.7). Where this table and
that file disagree, the file is right. Times are in years.

| Component | Specification |
| --- | --- |
| Tree | Rooted time tree; tips fixed at their sampling dates, except the reference NC_045512.2 |
| Date of NC_045512.2 | Sampled; uniform prior over December 2019 (2019.91507 to 2020.0), starting at 2019-12-16 |
| Tree prior | Kingman coalescent with exponential growth: population size N at the youngest tip, growth rate g |
| Population size | Prior density proportional to 1/N, N > 0 |
| Growth rate | Laplace prior, mu = 0.001, scale = 30.701135 |
| Clock | Strict; rate r substitutions per site per year; uniform prior on r > 0, no upper bound |
| Substitution model | HKY with estimated base frequencies |
| Kappa | Log-normal prior, M = 1, S = 1.25 |
| Base frequencies | Dirichlet(4, 4, 4, 4) |
| Site rates | None: one rate for all sites, no invariant sites |
| Data | `alignment.fasta` with dates in `dates.tsv` |

Differences from the core problems: the exponential-growth coalescent, no gamma rates, and one tip whose date is
part of the state. The last means an entry needs a sampler that can move a tip date, and that the youngest-tip
convention for times is unaffected (the sampled tip is the oldest).

Not yet done: a BEAST 2.8 version of the paper's file (the three improper or unbounded priors may need restating
with bounds, as for `h3n2-ha-200`), a calibration file, and reference runs.

Of the 29,903 sites, 612 are variable and 226 are parsimony-informative (counting A, C, G and T only), so most of
the tree is poorly resolved. Whether a golden reference can be built at this size has not been tried.

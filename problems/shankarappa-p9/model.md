# Model

The posterior every entry must sample. Times are in the problem's time unit, measured backwards from the youngest tip.

| Component | Specification |
| --- | --- |
| Tree | Rooted time tree, tips fixed at their sampling dates |
| Tree prior | Kingman coalescent, constant population size N (a pair of lineages coalesces at rate 1/N) |
| Population size | Prior density proportional to 1/N on N > 0 |
| Clock | Strict; rate r substitutions per site per time unit; uniform prior on r > 0 |
| Substitution model | HKY with estimated base frequencies |
| Kappa | Log-normal prior, M = 1, S = 1.25 |
| Base frequencies | Uniform on the simplex |
| Site rates | Discrete gamma, 4 categories, shape with an exponential prior of mean 1; no invariant sites |
| Data | `alignment.fasta` with dates in `dates.tsv`; gaps and ambiguity codes as missing data in the usual way |

The priors are those of the BEAST 2 template the problem was taken from; `reference.json` records which runs the
reference posterior was built from.

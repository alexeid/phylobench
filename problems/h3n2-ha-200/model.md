# Model

The posterior every entry must sample, as in the source analysis. Times are in years, measured backwards from the
youngest tip.

| Component | Specification |
| --- | --- |
| Tree | Rooted time tree, tips fixed at their sampling dates |
| Tree prior | Kingman coalescent, constant population size N (a pair of lineages coalesces at rate 1/N) |
| Population size | Prior density proportional to 1/N on N > 0 |
| Clock | Strict; rate r substitutions per site per year; uniform prior on 0 < r <= 0.01 |
| Substitution model | HKY with estimated base frequencies |
| Kappa | Log-normal prior, M = 1, S = 1.25 |
| Base frequencies | Dirichlet(4, 4, 4, 4) |
| Site rates | Discrete gamma, 4 categories, shape >= 0.1 with an exponential prior of mean 1 (truncated at 0.1); no invariant sites |
| Data | `alignment.fasta` with dates in `dates.tsv`; gaps and the ambiguity codes K, R, Y as in the usual likelihood |

Differences from the `rsv2` and `shankarappa-p9` problems: the Dirichlet prior on base frequencies, the upper bound on
the clock rate and the lower bound on the gamma shape.

The decimal years in `dates.tsv` use the same rule as BEAST's `TraitSet` with a `dateFormat`: year + (day of year - 1)
divided by 365, or by 366 in a leap year. The source XML reads its dates through `feast.fileio.TraitSetFromTaxonSet`;
this was checked by running the source XML with feast 11.0.1 on BEAST 2.8: the dates it gives the 200 tips are the
values in `dates.tsv`.

# Model

The posterior every entry must sample, as in the source analysis. Times are in years, measured backwards from the
youngest tip.

| Component | Specification |
| --- | --- |
| Tree | Rooted time tree, tips fixed at their sampling dates |
| Tree prior | Kingman coalescent, constant population size N (a pair of lineages coalesces at rate 1/N) |
| Population size | Prior density proportional to 1/N on 1e-10 < N < 1e10 |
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

## Definition files and reference

The definition is the pair of example files the TargetedBeast authors publish for this data set, as converted to
BEAST 2.8 in the port of that package: `reference_runs/reference_chain_default.xml` (standard operators) and
`reference_runs/reference_chain_targeted.xml` (the authors' targeted operators). Both hold the same model. Where this
table and the files disagree, the files are right. The only edit made here is the logging interval of the trace and
tree logs (500 to 5000 steps).

The conversion to BEAST 2.8 replaced three priors that its typed classes cannot express as written:

| Parameter | BEAST 2.7 file | BEAST 2.8 file |
| --- | --- | --- |
| Population size | 1/N | Log-uniform on 1e-10 to 1e10 (the same density, with bounds) |
| Clock rate | Uniform, upper bound 0.01 | Uniform on 0 to 0.01 |
| Gamma shape | Exponential with a lower bound of 0.1 on the parameter | Exponential truncated below at 0.1 |

`reference.json` records the four runs the reference posterior was built from: two with the heat-bath operator
schedule on the default file and two with TargetedBeast as the authors' file sets it up, 40 million steps each. That
was about ten times longer than a golden reference needed (smallest clade ESS in a run 3,109).

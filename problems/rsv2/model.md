# Model

The posterior every entry must sample. Times are in the problem's time unit, measured backwards from the youngest tip.

| Component | Specification |
| --- | --- |
| Tree | Rooted time tree, tips fixed at their sampling dates |
| Tree prior | Kingman coalescent, constant population size N (a pair of lineages coalesces at rate 1/N) |
| Population size | Log-normal prior, M = 0, S = 8 (parameters of the logarithm) |
| Clock | Strict; rate r substitutions per site per time unit; log-normal prior, M = 0, S = 8 |
| Substitution model | HKY with estimated base frequencies |
| Kappa | Log-normal prior, M = 1, S = 1.25 |
| Base frequencies | Dirichlet(4, 4, 4, 4) |
| Site rates | Discrete gamma, 4 categories; shape with an exponential prior of mean 1 truncated below at 0.1; no invariant sites |
| Data | `alignment.fasta` with dates in `dates.tsv`; gaps and ambiguity codes as missing data in the usual way |

The model is exactly what BEAUti 2.8.0 writes for this alignment with tip dates, HKY with four gamma categories and
estimated frequencies, a strict clock with estimated rate, and a constant-population coalescent, all priors left at
their defaults. `calibration.xml` is that file, unedited, and is the definition: where this table and the file
disagree, the file is right. BEAUti writes the M of the two log-normal priors with no value, which BEAST reads as 0.

Version 1 of this problem used the priors of the BEAST 2.7 template (1/N on population size, uniform on the clock rate,
flat base frequencies). Those cannot be written with the typed classes of BEAST 2.8, so a file saved from BEAUti 2.8
sampled a different posterior from the reference. Version 2 (December 2026) makes the BEAUti 2.8 file the definition
and rebuilds the reference on it.

`reference.json` records which runs the reference posterior was built from.

# Model

The posterior every entry must sample. Times are in the problem's time unit, measured backwards from the youngest tip.
This is the model of problem `rsv2` with the strict clock replaced by an uncorrelated relaxed clock, as the ORC package
sets it up in BEAUti 2.8. Everything else is unchanged.

| Component | Specification |
| --- | --- |
| Tree | Rooted time tree, tips fixed at their sampling dates |
| Tree prior | Kingman coalescent, constant population size N (a pair of lineages coalesces at rate 1/N) |
| Population size | Log-normal prior, M = 0, S = 8 (parameters of the logarithm) |
| Clock | Uncorrelated relaxed clock: the rate of a branch is the mean rate times that branch's own rate |
| Mean clock rate | Substitutions per site per time unit; Gamma prior, shape 0.01, scale 100 |
| Branch rates | One per branch (256), independent, log-normal with mean 1 in real space and standard deviation of the logarithm sigma |
| Sigma | Gamma prior, shape 5, scale 0.05 |
| Substitution model | HKY with estimated base frequencies |
| Kappa | Log-normal prior, M = 1, S = 1.25 |
| Base frequencies | Dirichlet(4, 4, 4, 4) |
| Site rates | Discrete gamma, 4 categories; shape with an exponential prior of mean 1 truncated below at 0.1; no invariant sites |
| Data | `alignment.fasta` with dates in `dates.tsv`; gaps and ambiguity codes as missing data in the usual way |

`calibration.xml` is the definition: where this table and the file disagree, the file is right. It is what BEAUti 2.8
writes when the clock model of the `rsv2` definition is changed to `OptimisedRelaxedClock` and nothing else is
touched; `calibration.beauti` is the script that does it. Changing the clock model also changes the prior on the mean
rate, from the log-normal of `rsv2` to the gamma above, because the ORC template brings its own.

The ORC package (version 1.3.2) is needed to run the file: the prior on the branch rates and the file's own rate
operators are classes of that package.

## Reference

`reference.json` was built from eight chains of 30 million steps sampled every 3,000, with 10% burn-in: four with the
operators of the file (ORC's own setup, seeds 31 to 34) and four with the TargetedBeast operator schedule (BEAST 2.8
port, seeds 41 to 44). It is a golden reference: the smallest effective sample size of a clade in any run is 632, and
no clade and no logged quantity fails the agreement test between runs. Manifests and screen output are in
`reference_runs` (screen output gzipped).

The TargetedBeast schedule is used here as a second, independent sampler and nothing more. At the time of these runs
it had not been adapted to relaxed clocks by its authors: it replaces the tree operators and leaves ORC's rate
operators as they are. The reference runs show that it samples this posterior correctly. They are not a statement of
how fast TargetedBeast is under a relaxed clock, and their run times should not be read as one.

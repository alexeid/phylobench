# Agreement between the replicate chains of Gao et al. 2026

Source: github.com/jsigao/ssstree_supparchive (also Zenodo, doi 10.5281/zenodo.15574519), the supplementary archive of
Gao, Brusselmans, Carvalho, Suchard, Baele and Matsen 2026, PNAS 123(2):e2510938123, doi 10.1073/pnas.2510938123. For each data set the
archive gives ten BEAST chains (five of a billion iterations, 200 million discarded) and, for every clade with
probability at least 0.1 in any chain, its frequency in each chain. The table is computed from those per-chain tables.
Range = largest minus smallest frequency of a clade across chains.

| Data set | Taxa | Sites | Clades | Range > 0.5, ten chains | Range > 0.2, ten chains | Largest range, five long chains | Model features |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `fluPb2_wor14` | 354 | 2,280 | 411 | 0 | 0 | 0.01 | Skygrid, host-specific local clocks |
| `ebov_mba21` | 297 | 16,757 | 386 | 0 | 0 | 0.02 | Skygrid, relaxed clock |
| `zikv_gru19` | 283 | 10,269 | 455 | 0 | 0 | 0.13 | Skygrid, relaxed clock |
| `sars2_pek22` | 717 | not shareable | 591 | 0 | 16 | 0.21 | Skygrid |
| `mumps_mon21` | 467 | 15,393 | 615 | 0 | 8 | 0.31 | Skygrid |
| `sars2_can20` | 1,046 | not shareable | 831 | 6 | 29 | 0.30 | Skygrid |
| `wnv_del20` | 801 | 10,302 | 1,261 | 16 | 36 | 0.22 | Skygrid, relaxed clock |
| `ebov_dud17` | 1,610 | 18,992 | 2,368 | 17 | 97 | 0.49 | Skygrid, relaxed clock |
| `lassaL_kli22` | 551 | 7,038 | 707 | 16 | 37 | 1.00 | Skygrid, relaxed clock |
| `rabies_via23` | 290 | 11,883 | 611 | 87 | 150 | 1.00 | Skygrid, relaxed clock, three partitions |
| `fluH1L_bed15` | 2,144 | 1,695 | 3,944 | 114 | 491 | 1.00 | Constant size |
| `fluVicL_bed15` | 1,999 | 1,755 | 3,430 | 128 | 486 | 1.00 | Constant size |
| `sars2_lem21` | 3,241 | not shareable | 3,974 | 126 | 371 | 1.00 | Skygrid |
| `hiv_far14` | 927 | 438 | 4,636 | 526 | 1,996 | 1.00 | Skygrid, relaxed clock |
| `fluH3L_bed15` | 4,006 | 1,698 | 7,305 | 535 | 1,560 | 1.00 | Constant size |

Only `fluPb2_wor14` and `ebov_mba21` have replicate chains that agree closely enough to serve as a reference (no
clade differs by more than 0.03 across ten chains). `zikv_gru19` and `mumps_mon21` each have a small region that most
chains never leave: in Zika a clade of 9 taxa has frequency 0.00 in six chains and 0.06 to 0.18 in the other four, so
25 clades differ by more than 0.05 and 11 by more than 0.1. For the remaining eleven no reference posterior exists: a
billion iterations in five chains did not produce one.

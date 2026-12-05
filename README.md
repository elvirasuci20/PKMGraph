# PKMGraph

PKMGraph studies whether information available when Indonesia’s *Program Kreativitas Mahasiswa* (PKM) announces its funding decisions can predict which projects will qualify for *Pekan Ilmiah Mahasiswa Nasional* (PIMNAS) in the same year.

## Study population

The [dataset](PKMGraph_Master_2022_2026.csv) contains 12,178 funded projects across eight PKM schemes at 539 institutions listed as *Universitas* or *Institut*. Official participant lists identify 1,969 of these projects as PIMNAS finalists. Qualification is defined as selection to participate in PIMNAS. Medal outcomes and initial funding decisions fall outside the study.

| Role in the study | Funding year | Funded projects | PIMNAS finalists |
|---|---|---:|---:|
| Training | 2022–2024 | 9,707 | 1,238 |
| Validation | 2025 | 1,470 | 366 |
| Final evaluation | 2026 | 1,001 | 365 |

## Research approach

The proposed graph connects each project to its institution, funding scheme and research topic. Similarities between titles also link projects across institutions. The analysis will compare a Heterogeneous Graph Transformer (HGT) with other graph models and with models that use the same project information in tabular form.

Where annual guidelines are comparable, a separate analysis will examine how closely project titles align with the official themes for their funding year and scheme.

## Post-funding review

The 2026 evaluation addresses two questions for PKM organizers.

- **Review capacity.** If organizers could review only the highest-ranked 20% of funded projects, what share of the eventual finalists would they cover? The 20% figure represents a simulated review capacity.
- **Cohort planning.** How closely does the predicted number of finalists among the funded projects in scope match the number on the official PIMNAS roster?

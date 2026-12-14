# PKMGraph

**Predicting PIMNAS qualification and planning post-funding reviews for Indonesia’s student research program**

[Dashboard][dashboard] · [Research notebook](PKMGraph_NOTEBOOK.ipynb) · [Dataset](data/raw/PKMGraph_Master_2022_2026.csv) · [Model results](PKMGraph_output/final_results.csv) · [Organizer portfolio](PKMGraph_output/organizer_portfolio.csv)

PKMGraph studies projects funded through *Program Kreativitas Mahasiswa* (PKM). Using information available at the funding announcement, it ranks projects by their likelihood of reaching *Pekan Ilmiah Mahasiswa Nasional* (PIMNAS) in the same year.

## What organizers can explore

| Decision | What PKMGraph provides | 2026 finding |
|---|---|---|
| [Plan the review workload](PKMGraph_output/scheme_planning.csv) | Compare projected finalist counts across eight schemes and inspect alignment with annual priority themes. | The projection totaled 359.5 finalists against 365 observed. Individual scheme estimates differed by up to 8.3 projects. |
| [Identify reviewer expertise](PKMGraph_output/reviewer_routing.csv) | Suggest up to two subject domains and two methods per title from keywords and similar titles. | Of 1,001 titles, 859 had a domain, 510 had a method and 439 had both. These counts measure coverage only. |
| [Balance ranking and institutional reach](PKMGraph_output/outreach_leader.csv) | Reserve a place for the top project from each of a minimum number of institutions, then fill remaining places by score. | At 40 institutions, the list included 145 of 365 finalists. At 60 institutions, it included 138. |

The 200-review budget is a simulation. The data do not establish a shortage of mentoring, the effect of additional support or whether an unfunded proposal deserved funding.

## Data and evaluation

[Funding announcements and PIMNAS rosters](data/manifest.json) cover **12,178 funded projects** at **539 universities and institutes** from 2022 through 2026. Of these, 1,969 appeared on a finalist roster. The outcome is qualification, regardless of medals.

| Evaluation | Training years | Prediction year | Funded projects | Finalists |
|---|---|---:|---:|---:|
| Rolling validation | 2022–2023 | 2024 | 3,421 | 456 |
| Rolling validation | 2022–2024 | 2025 | 1,470 | 366 |
| Final evaluation | 2022–2025 | 2026 | 1,001 | 365 |

Each row reports the prediction cohort. Tuning used earlier years, three random seeds and early stopping for neural models. The notebook compares 17 rankings using average precision (AP) as the primary metric.

## 2026 results

| Selected comparisons | AP | ROC-AUC | Finalists in top 200 | Precision@200 |
|---|---:|---:|---:|---:|
| **R-GCN + XGBoost** | **0.6907** | **0.7943** | 145 | 72.5% |
| HGT + XGBoost | 0.6895 | 0.7939 | 145 | 72.5% |
| GraphSAGE + XGBoost | 0.6895 | 0.7919 | 143 | 71.5% |
| GCN–GraphSAGE + XGBoost | 0.6867 | 0.7885 | 142 | 71.0% |
| Context MLP + XGBoost | 0.6866 | 0.7927 | **146** | **73.0%** |
| R-GCN | 0.6729 | 0.7906 | 141 | 70.5% |
| XGBoost | 0.6591 | 0.7773 | 136 | 68.0% |
| Campus history | 0.5945 | 0.7354 | 131 | 65.5% |

R-GCN + XGBoost achieved the highest AP. The strongest non-graph model found one more finalist in the first 200 places. The [paired bootstrap across institutions](PKMGraph_output/family_comparison.csv) gave a 95% interval of −0.0023 to 0.0090 for the AP difference, so the advantage remains uncertain.

The notebook uses the 2026 AP leader for the simulations and [component analysis](PKMGraph_output/component_ablation.csv). These describe the same cohort used to select the leader.

![Precision–recall curves for the 2026 cohort, with the 36.5% finalist rate as a reference.](PKMGraph_output/precision_recall.png)

## How the model works

1. **Represent titles.** Spherical k-means combines semantic embeddings with lexical features. [Validation](PKMGraph_output/topic_resolution_validation.csv) selected four broad topics using separation, coherence and stability across seeds. Domain and method tags capture overlapping areas within each topic.
2. **Build annual graphs.** Each project links to its institution, scheme and primary topic. Reverse links and ten incoming links from similar titles in the same year give [four node types and seven directed relations](PKMGraph_output/graph_inventory.csv).
3. **Rank projects.** A relational graph convolutional network (R-GCN) learns from the different links. XGBoost scores title and contextual features. The combined model averages the two standardized scores with equal weights.

<details>
<summary>View the R-GCN + XGBoost architecture</summary>

![Two relational graph convolution layers and two XGBoost feature sets feed an equal-weight ranking score.](PKMGraph_output/rgcn_xgboost_architecture.png)

</details>

[Source documents](data/documents/) · [Data audits](data/audit/) · [Processing scripts](code_exp/) · [Exploratory analysis](eda/) · [All outputs](PKMGraph_output/)

[dashboard]: https://pkmgraph.streamlit.app

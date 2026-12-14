<div align="center">

# PKMGraph

**Which funded student projects will reach PIMNAS?**

[Open dashboard][dashboard] · [Research notebook](PKMGraph_NOTEBOOK.ipynb) · [Model results](#model-results)

</div>

PKMGraph follows teams funded through Indonesia’s *Program Kreativitas Mahasiswa* (PKM) from the funding announcement to the same year’s *Pekan Ilmiah Mahasiswa Nasional* (PIMNAS) finalist roster. It combines title information, institutional history and graph relationships to estimate qualification and plan post-funding reviews.

| Funded projects | Finalists | Institutions | Annual graphs | Methods |
|---:|---:|---:|---:|---:|
| **12,178** | **1,969** | **539** | **2022–2026** | **17** |

## One project, two labels

[![MARICYCLE at Universitas Negeri Surabaya with its institution, scheme, primary topic, ten incoming title neighbors, predicted classes and observed outcomes.](PKMGraph_output/classification_subgraph.png)](PKMGraph_output/classification_subgraph.png)

**MARICYCLE** is a PKM-VGK project from Universitas Negeri Surabaya. R-GCN + XGBoost gave it a **46.63%** qualification probability, above the model’s **37%** decision threshold. It ranked **27th of 1,001** funded projects in 2026. The official roster confirms that it reached PIMNAS.

The blue fill marks a predicted finalist. An orange dot marks an observed finalist. Each bar on the right shows the predicted probability for the project in the same row. The dashed line marks the decision threshold. Compare projects **0106** and **1098**. The first exceeded the threshold but did not qualify. The second qualified despite scoring below it. The ten arrows represent semantic neighbors sending information to the target. Each double arrow represents two directed membership edges. Only project nodes receive class labels.

[Inspect the predictions](PKMGraph_output/predictions.csv) · [Read the graph inventory](PKMGraph_output/graph_inventory.csv)

## Graph and features

Each funding year forms its own graph. **2026 contains 1,235 nodes and 16,016 directed edges.** Each project belongs to its primary topic. Cosine similarity between title embeddings determines its ten semantic neighbors.

| Node type | 2026 count | Representation | Relation from project |
|---|---:|---|---|
| Project | 1,001 | Title features, scheme context, campus history, tags and historical topic evidence | `semantically_similar` connects a similar project to its target |
| Institution | 222 | Mean campus feature vector for the annual source code | `submitted_by` |
| Scheme | 8 | Categorical index for a learned embedding | `belongs_to` |
| Topic | 4 | Center of reference title embeddings | `addresses` |

Each membership has a reverse relation. Ten incoming title neighbors per project add 10,010 directed similarity edges to the 6,006 membership edges. Only the 2026 test cohort has archived predictions. Earlier cohorts provide observed outcomes.

<details>
<summary><strong>Features and model architecture</strong></summary>

[Topic validation](PKMGraph_output/topic_resolution_validation.csv) selected four broad topics using lexical and semantic information. The graph uses the primary topic. Additional tags describe overlapping domains and methods. Scheme guidelines and the previously available PIMNAS theme supply similarity features to the semantic tree component.

R-GCN aggregates messages separately for each relation. The hybrid averages its standardized score with a standardized XGBoost component. Ranking uses the combined score. Classification applies a model-specific threshold to calibrated probabilities.

![R-GCN layers and XGBoost feature sets feeding the combined score.](PKMGraph_output/rgcn_xgboost_architecture.png)

</details>

## Temporal evaluation

The training window expands by one year at each step. Tuning uses both validation years, with three seeds and early stopping for neural models. Each row counts the projects and finalists in the prediction year.

| Stage | Training | Prediction year | Projects | Finalists |
|---|---|---:|---:|---:|
| Validation 1 | 2022–2023 | 2024 | 3,421 | 456 |
| Validation 2 | 2022–2024 | 2025 | 1,470 | 366 |
| Final evaluation | 2022–2025 | 2026 | 1,001 | 365 |

## Model results

**R-GCN + XGBoost** achieved the highest average precision (AP). **Context MLP + XGBoost** retrieved one additional finalist under a 200-review budget.

| Selected methods | AP | ROC-AUC | Hits@200 | Precision@200 |
|---|---:|---:|---:|---:|
| R-GCN + XGBoost | **0.6907** | **0.7943** | 145 | 72.5% |
| HGT + XGBoost | 0.6895 | 0.7939 | 145 | 72.5% |
| GraphSAGE + XGBoost | 0.6895 | 0.7919 | 143 | 71.5% |
| GCN–GraphSAGE + XGBoost | 0.6867 | 0.7885 | 142 | 71.0% |
| Context MLP + XGBoost | 0.6866 | 0.7927 | **146** | **73.0%** |
| R-GCN | 0.6729 | 0.7906 | 141 | 70.5% |
| XGBoost | 0.6591 | 0.7773 | 136 | 68.0% |
| Campus history | 0.5945 | 0.7354 | 131 | 65.5% |

The [paired institutional bootstrap](PKMGraph_output/family_comparison.csv) gave a 95% interval of −0.0023 to 0.0090 for the AP difference between the leading graph and non-graph models. The interval includes zero. The [ablation analysis](PKMGraph_output/component_ablation.csv) and organizer simulations describe the same 2026 cohort used to identify the AP leader.

[All 17 methods](PKMGraph_output/final_results.csv) · [Model selection](PKMGraph_output/model_selection.json) · [Run metadata](PKMGraph_output/run_metadata.json)

<details>
<summary><strong>Precision–recall curves</strong></summary>

![Precision–recall curves for 2026 with the 36.5% finalist rate as reference.](PKMGraph_output/precision_recall.png)

</details>

## Organizer simulations

| Decision | 2026 finding |
|---|---|
| [Review workload](PKMGraph_output/scheme_planning.csv) | Projected 359.5 finalists across eight schemes against 365 observed. The largest scheme-level difference was 8.3 projects. |
| [Reviewer expertise](PKMGraph_output/reviewer_routing.csv) | Among 1,001 titles, 859 received a domain tag, 510 received a method tag and 439 received both. These figures measure coverage. |
| [Institutional reach](PKMGraph_output/outreach_leader.csv) | With 200 reviews, requiring at least 40 institutions retained 145 finalists. Requiring 60 retained 138. |

The 200-review limit is a simulated budget. These results do not establish a mentoring shortage or the effect of additional support.

## Data and resources

[Source manifest](data/manifest.json) · [Official documents](data/documents/) · [Data audits](data/audit/) · [Master dataset](data/raw/PKMGraph_Master_2022_2026.csv) · [Processing scripts](code_exp/) · [Exploratory analysis](eda/) · [Organizer portfolio](PKMGraph_output/organizer_portfolio.csv) · [All outputs](PKMGraph_output/)

[dashboard]: https://pkmgraph.streamlit.app

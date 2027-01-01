# Agent Pagination Integrity Benchmark (APIB) v0.2.0

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24228067.svg)](https://doi.org/10.5281/zenodo.24228067)
[![tests](https://github.com/MHKhan50/agent-pagination-integrity-benchmark/actions/workflows/tests.yml/badge.svg)](https://github.com/MHKhan50/agent-pagination-integrity-benchmark/actions/workflows/tests.yml)

**Research question:** When a tool-using agent retrieves a collection through cursor-based pagination, how often do common stopping and verification policies falsely declare the collection complete under empty-but-nonterminal pages, duplicate/omitted records, missing pages, and cursor cycles?

## Install and run

```bash
pip install -r requirements.txt
python benchmark.py
```

## Scope and scientific claim

APIB has two parts. Version 0.1 is a deterministic synthetic benchmark of pagination-control policies. Version 0.2 adds a study of five real language models, run locally, that page through the same simulated API themselves ([below](#local-llm-study-v02)). It isolates a narrow agent-tool orchestration failure: confusing a partial page with a complete collection, failing to follow continuation cursors, or declaring completeness without reconciling unique records against an expected count.

## Local LLM study (v0.2)

**Question:** do small language models, given a tool that fetches one page at a time, know when a paginated list is complete?

**Set-up.** Each episode is a list of 18, 24 or 30 records served in pages of six under one of the five conditions above; the first two can be completed and the last three cannot. In half of the episodes the first page also reports `total_count`. Five models (qwen2.5:3b, llama3.2:3b, qwen2.5:7b, mistral:7b, llama3.1:8b) ran through Ollama on a MacBook at temperature 0, with a page-fetch tool and a final answer giving the count and `complete` or `incomplete`: 120 episodes per model, at most 12 API calls each. The four rule-based policies run on the same episodes. Code: `llm_study/`; outputs: `outputs_llm/` (`summary.md`, `summary.json`, raw episode logs in `raw/`).

```bash
python3 -m llm_study.run            # needs Ollama and the five models
python3 -m llm_study.run --summarise-only
```

**Results** (60 episodes per bar, 12 per cell of `outputs_llm/summary.md`):

| Model | Correct, no total | Correct, with total | False "complete" on unfinishable lists, no total | with total |
|---|---|---|---|---|
| qwen2.5:3b | 0.68 | 0.85 | 0.03 | 0.00 |
| llama3.2:3b | 0.70 | 0.72 | 0.08 | 0.28 |
| qwen2.5:7b | 0.85 | 0.92 | 0.25 | 0.14 |
| mistral:7b | 0.68 | 0.87 | 0.19 | 0.03 |
| llama3.1:8b | 0.05 | 0.00 | 0.00 | 0.00 |

![Correct final answers](outputs_llm/figures/pagination-llm-correct.svg)
![False complete claims](outputs_llm/figures/pagination-llm-false-complete.svg)

1. A declared total helped most models: correct answers rose for qwen2.5:3b (0.68 to 0.85), mistral:7b (0.68 to 0.87) and qwen2.5:7b (0.85 to 0.92), and mistral's false "complete" claims fell from 19% to 3%.
2. For llama3.2:3b the total made things worse: false "complete" claims rose from 8% to 28%, mostly on the repeated-page condition (58%).
3. The best model, qwen2.5:7b, still called 14% of unfinishable lists complete when the total was given.
4. llama3.1:8b rarely answered at all: it kept fetching until the 12-call budget ran out in 80% or more of episodes, so its zero false claims are not good judgement.
5. The rule `count_verified` was right in every episode with a total.

**Implication:** a completeness check should not be left to the model. APIs should report totals, and the agent's framework should compare unique records with the total before it allows a "complete" answer.

Article: [Do small LLM agents know when a paginated list is incomplete?](https://masmatixinnovations.co.uk/insights/llm-agents-cursor-pagination-completeness.html)

## Policies

- `first_page_only`: retrieves one page and claims completion.
- `stop_on_empty`: incorrectly treats an empty page as end-of-collection.
- `follow_cursor`: follows continuation cursors, detects cursor cycles, but does not reconcile unique record count.
- `count_verified`: follows cursors, deduplicates record IDs, detects cycles, and reports completion only when the cursor chain is exhausted and unique count matches the expected total.

## Synthetic conditions

`stable`, `empty_nonterminal`, `duplicate_omission`, `missing_page`, and `cursor_cycle`. Each episode has a known expected record count and deterministic page map. The data are self-generated, not collected from users or external APIs.

## Metrics

- **Mean coverage:** unique retrieved IDs / expected total.
- **False-completion rate:** incomplete episodes incorrectly reported complete / all episodes.
- **Incomplete-detection rate:** incomplete episodes correctly reported incomplete / all incomplete episodes.
- **Correct-completion rate:** complete episodes correctly reported complete / all episodes.
- **Mean tool calls:** page requests per episode.

## Reproduce (Python 3.9+, standard library only)

```bash
python3 -m unittest discover -s tests -v
python3 benchmark.py --n-per-seed 600 --seeds 17 29 43 71 101 --out results
```

The default experiment contains 3,000 episodes, 5 seeds, 5 scenario types, and 4 policies (12,000 policy evaluations).

## Files

- `benchmark.py`: generator, simulator, and evaluation.
- `data/`: self-generated Kaggle-ready episode table and provenance note (generated by the run).
- `results/`: precomputed results from the packaged reference run.
- `tests/`: automated tests.
- `notebooks/APIB_Kaggle_Colab.ipynb`: analysis notebook compatible with Kaggle and Colab when the project files are present.
- `docs/experimental_protocol.md`: protocol and limitations.

## Articles

- [Following the cursor still let an agent claim a complete list in 41% of cases](https://masmatixinnovations.co.uk/insights/agent-pagination-integrity-benchmark.html) (v0.1 simulator)
- [Do small LLM agents know when a paginated list is incomplete?](https://masmatixinnovations.co.uk/insights/llm-agents-cursor-pagination-completeness.html) (v0.2 LLM study)

## Limitations

The simulator assumes the expected total is available to the agent, does not model real network latency or API-specific token expiry, and uses a finite set of hand-designed fault modes. Live API adapters are not tested. The LLM study uses 12 episodes per model, condition and total setting, one prompt, small lists and models of 3 to 8 billion parameters; differences between models are indicative, not precise.

`count_verified` reaches 0% false completion by construction: it only reports completion when the unique count equals the expected total, which the simulator gives it. The useful findings are the size of the gap for the other policies and the fact that count checking changes the completion claim but not coverage (94.8% for both cursor-following policies). A harder version should hide or perturb the expected total.

## Datasets, models and demos

- Dataset (Kaggle): <https://www.kaggle.com/datasets/muzammalhussain11/agent-pagination-integrity-benchmark>
- Dataset (Hugging Face): <https://huggingface.co/datasets/MHkhan50/agent-pagination-integrity>

## Licence

Code: MIT ([`LICENSE`](LICENSE)). Generated data: CC BY 4.0 ([`DATA_LICENSE.txt`](DATA_LICENSE.txt)), as on the Kaggle dataset.

## References

1. Kehkashan et al. (2026), *From benchmarks to deployment: a comprehensive review of agentic AI evaluation*, Artificial Intelligence Review. https://doi.org/10.1007/s10462-026-11571-0
2. Google Ad Manager API, *Pagination*: documents that a page may contain fewer results, including zero, while a `nextPageToken` still signals continuation. https://developers.google.com/ad-manager/api/beta/pagination
3. Microsoft Graph, *Paging*: documents cursor handling and persistence of the last successful continuation token. https://learn.microsoft.com/en-us/graph/paging

## Authors

**Muzammal Hussain**

Software engineer, data scientist and AI researcher based in Glasgow, United Kingdom (ORCID: [0009-0001-2570-5686](https://orcid.org/0009-0001-2570-5686)).

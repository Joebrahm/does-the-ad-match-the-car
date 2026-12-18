# Does the ad match the car?

Checks what a used car ad says about the engine, drivetrain, fuel and mileage against the vehicle's official record (decoded from its VIN), and measures how far each reader can be trusted.

Three readers are compared: keyword rules, two local open language models (run through Ollama), and a gated combination that only auto-decides when a verbatim quote exists and a second model agrees.

Course project report: `paper/main.pdf` (IEEE format).

## Results
| | Keyword rules | Qwen 3.8 | Gemma 4 | Gate |
|---|---|---|---|---|
| Planted false claims caught (135) | 82% | 93% | 93% | 91% |
| Alerts that were real, hand judged | 4 of 62 | 4 of 11 | 5 of 12 | 4 of 8 |

On 50 hand-labeled listings the rules reach 0.92 precision and 0.80 recall, and each model 0.97 and 0.99. Only 6 real conflicts turned up, so the data does not show that either model or the gate beats the others. Much of the rules' gap on mileage comes from brittle patterns.

## What is here
| Path | What |
|---|---|
| `scripts/` | pipeline, scoring, demo |
| `prompts/extract.txt` | the frozen prompt (first version in `outputs/v1/`) |
| `outputs/` | saved model outputs (ad text already scrubbed) |
| `results/` | numbers, tables, figures used in the paper |
| `tests/` | unit tests: `python3 -m unittest discover -s tests` |
| `paper/` | LaTeX source |

Raw listings are not included. Get the CC0 dataset from Kaggle (`austinreese/craigslist-carstrucks-data`), put `cars.zip` in `data/`, and copy the two files in `labels/` into `data/`. Then run, from the project folder: `prepare.py`, `extract.py dev <model>` and `extract.py test <model>` (both models), `make_labeling.py`, `make_planted.py`, `extract.py planted <model>` (both), `form_fields_check.py`, `time_models.py`, `evaluate_all.py`, `analyze_planted.py`, `build_assets.py`, then `tectonic main.tex` in `paper/`.

## Demo
`python3 scripts/demo.py`, then open http://127.0.0.1:8365. Needs Ollama with `qwen3.8:27b` and `gemma4:26b-a4b-it-qat`. The VIN is sent to the U.S. NHTSA decoder; ad text stays on your computer.

## Limits
One hand labeler, one dataset, the VIN decoder can be wrong or empty, and planted errors are cleaner than real ones. See the paper's limitations section.

## Data and license
Listings are CC0. VIN decoding uses the NHTSA vPIC service. Code: MIT (see `LICENSE`).

# AI tools used

| Tool | Used for |
|---|---|
| Claude Code (Claude Sonnet 5.5) | Scoping the topic, checking the dataset, designing the study, writing and testing the scripts, building the labeling and review sheets and the demo, drafting the report text and LaTeX, finding and checking related work |
| Ollama with Qwen 3.8 (`qwen3.8:27b`, 27.3B parameters, Q4_K_M) | Reading ad text and returning claims with quotes (primary reader in the study) |
| Ollama with Gemma 4 (`gemma4:26b-a4b-it-qat`, mixture of experts, 25.2B total and about 3.8B active, Q4_0) | Same task, second reader and checker |
| AI Scientist-v2 (idea generation stage only, run with `qwen3.8:27b`) | Asked for research ideas on this topic; output graded in the report |
| NHTSA vPIC service | VIN decoding (a government data service, not an AI tool) |

Claude Code is a commercial service. While debugging it read excerpts of the public listings after phones, emails, links and addresses had been removed. The studied models ran locally.

What the author did personally: chose the topic and the direction, labeled the 50 test listings and judged the 69 alerts by hand, and reviewed the results. Every number in the report comes from code that was run; every reference was opened and checked.

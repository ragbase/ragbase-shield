# Benchmark: RAGbase Shield 0.4.6

How we measure Shield, and the results. En français : https://shield.ragbase.ai/resultats/ | In English: https://shield.ragbase.ai/en/results/

## What we measure

Masking everything is easy, but then the AI cannot do the work. A good pseudonymisation engine masks the personal
data and leaves the rest of the document intact. So we measure both at the same time.

| Measure | What it says | Better |
|---|---|---|
| Overall score (F1) | Computed word by word. It drops when a tool leaves personal data readable (recall, R) and when it masks text that it must keep (precision, P). | higher |
| Legal terms changed | The share of court names, articles, codes and laws that the tool changed by mistake. | lower |
| Speed and memory | Time and peak memory to process one 10-page document. | lower |

## French benchmarks

### Tools

| Tool | Version | Modes |
|---|---|---|
| RAGbase Shield | 0.4.6 | Fast (rules only, the default) and Precise (rules and a GLiNER model on the CPU) |
| Hexagone AI Desktop | 0.3.9 | Fast and Precis, default settings |
| Microsoft Presidio | 2.2.364 | default recognizers, spaCy `fr_core_news_md` |

### Benchmarks

Four benchmarks in French, all public. Two come from other teams. Two are written by RAGbase with invented people
and companies.

| Benchmark | Content | Size |
|---|---|---|
| [FR-PII-Bench](https://huggingface.co/datasets/JaqueBill/fr-pii-bench) | French texts with personal data | 300 texts, 2,105 personal data items |
| MAPA | Decisions of the Cour de cassation | 19 decisions, 1,615 personal data items, 1,344 legal terms |
| [REF](../datasets/ref) (RAGbase) | An employment-law brief in five versions | 5 documents, 1,015 personal data items, 365 legal terms |
| [Max](../datasets/max) (RAGbase) | Law-firm matters in Word, PDF, Excel and text | 33 documents, 1,003 personal data items, 144 legal terms |

Every tool gets the same files, on the same machine: 6 cores, 16 GB of memory, no graphics card. The same program
scores every output.

REF and Max are in [`evaluation/datasets`](../datasets) with their answer keys. Run them on your own computer.

### French results

**Update of 7 December 2026: Shield 0.4.6.** French output is byte-for-byte identical to Shield 0.4.4 across all 357
French benchmark files (0 of 357 files differ in Fast mode and 0 of 357 files differ in Precise mode). Speed probe on
Fast mode is within +6.2 % of 0.4.4 across all nine probes (French probe: -2.1 %). All Shield French rows below keep
the 0.4.4 measured numbers unchanged.

**Update of 17 November 2026: Shield 0.4.4.** The Shield columns were computed again for Shield 0.4.4, on the same
files, with the same scorer and the same method as for Shield 0.4.1. Two changes of Shield move some scores. First,
Shield now masks a place of birth where the text says that it is a place of birth. The place of birth is in the answer
key of REF, so the recall on REF goes up. It is not in the answer key of Max, so there it counts as a word masked by
mistake, and the precision on Max goes down. Second, a value of one or two characters is no longer masked again in the
rest of the document. This removes false masks in MAPA, so the precision on MAPA goes up. The peak memory of Shield
0.4.4 was measured again on the same machine. That machine was slower on the day of the new measure, so Shield 0.4.1
and Shield 0.4.4 ran in alternation on it, and the time of Shield 0.4.4 is the published time of Shield 0.4.1
multiplied by the ratio of their two times (1.037 in mode Fast and 1.000 in mode Precise).

The best value of each row is in bold.

#### Overall score (F1), higher is better

Precision (P) and recall (R) are next to each score.

| Benchmark | Shield Fast | Shield Precise | Hexagone Fast | Hexagone Precis | Presidio |
|---|---|---|---|---|---|
| FR-PII-Bench | **96.9** (P 95.0, R 98.9) | 96.2 (P 93.6, R 99.1) | 80.7 (P 68.4, R 98.4) | 80.7 (P 67.7, R 99.9) | 66.5 (P 69.2, R 64.1) |
| MAPA | 81.1 (P 83.1, R 79.1) | **82.8** (P 78.7, R 87.3) | 43.8 (P 28.5, R 95.3) | 37.9 (P 23.8, R 93.9) | 63.5 (P 51.0, R 84.1) |
| REF | **97.3** (P 97.9, R 96.7) | **97.3** (P 97.9, R 96.7) | 66.7 (P 50.6, R 97.6) | 61.1 (P 44.0, R 99.9) | 79.2 (P 82.5, R 76.1) |
| Max | **94.9** (P 95.2, R 94.7) | 91.5 (P 87.9, R 95.3) | 54.0 (P 38.1, R 92.4) | 48.9 (P 32.7, R 96.2) | 47.4 (P 38.0, R 63.0) |

#### Legal terms changed, lower is better

| Benchmark | Shield Fast | Shield Precise | Hexagone Fast | Hexagone Precis | Presidio |
|---|---|---|---|---|---|
| MAPA | **0.0 %** | **0.0 %** | 43.1 % | 47.6 % | 18.0 % |
| REF | **4.1 %** | **4.1 %** | 17.8 % | 47.1 % | 15.3 % |
| Max | **2.1 %** | 4.2 % | 47.2 % | 58.3 % | 55.6 % |

#### Speed and memory, lower is better

| | Shield Fast | Shield Precise | Hexagone Fast | Hexagone Precis | Presidio |
|---|---|---|---|---|---|
| Time for one document | **0.63 s** | 17.7 s | 26.93 s | 9 min | 1.59 s |
| Peak memory | **79 to 80 MB** | 3.7 to 3.8 GB | 1.6 to 1.7 GB | 3.8 to 5.4 GB | 0.57 GB |

## English benchmarks (Shield 0.4.6)

Measured on 7 December 2026 using the frozen release wheel (`ragbase_shield-0.4.6-py3-none-any.whl`, SHA-256
`a4b62ce22826986f81f8dd52ef53771f22f83b0e111296f991e2c777556cf738`) on CPU only (Hetzner `cpx52`, 12 vCPU, 8 threads,
22 GB RAM, offline during inference). Fresh model download from the wheel into an empty cache verified exact SHA-256
hashes for all three Precise model weights. Zero failed documents across all 2,633 English test files.

Headline measure: word-level scope-adjusted F1 (neutral terms such as dates, amounts and bare places are not counted as
false masks). Shield 0.4.6 is compared against nine external local tools measured with the same frozen sets and scorer.

### English benchmarks measured

| Benchmark | Content | Size | Evaluation status |
|---|---|---|---|
| Law-firm files (`max_en`) | Invented UK disputes, US matters and corporate/private-client files | 42 documents, 1,692 scored items, 384 legal terms | Informed, look count 3 |
| TAB (`tab_test`) | English European Court of Human Rights judgments | 127 judgments (555 annotations), 7,075 scored items, 5,481 legal terms | Informed, look count 3 |
| MAPA English (`mapa_en`) | European Union legal texts | 12 documents, 678 scored items, 639 legal terms | Informed, look count 3 |
| OpenPII English (`openpii_en`) | Short general texts with personal data | 2,000 texts, 7,687 scored items | Informed, look count 3; in-distribution for Shield Precise fine-tuned member |
| EUR-Lex holdout (`eurlex_real_hold`) | Real EU legal acts and judgments (EUR-Lex) | 24 documents, 575 scored items, 415 legal terms | Unseen blind holdout, look count 1 |

### English overall score (F1, word scope-adjusted), higher is better

Precision (P) and recall (R) are next to each F1. The best value of each row is in bold.

| Benchmark | Shield 0.4.6 Precise | Shield 0.4.6 Fast | GLiNER2 Fastino | veil-detect | OpenAI Privacy Filter | GLiNER multi | GLiNER large | Presidio 2.2.366 | scrubadub | Philter |
|---|---|---|---|---|---|---|---|---|---|---|
| Law-firm files (`max_en`) | **98.0** (P 97.2, R 98.7) | 97.8 (P 97.6, R 98.0) | 87.6 (P 89.6, R 85.7) | 82.7 (P 81.9, R 83.5) | 79.8 (P 93.7, R 69.4) | 72.4 (P 89.4, R 60.8) | 70.4 (P 89.9, R 57.8) | 66.4 (P 64.2, R 68.6) | 61.3 (P 61.0, R 61.5) | 52.6 (P 99.9, R 35.7) |
| TAB (`tab_test`) | **91.9** (P 97.8, R 86.7) | 91.4 (P 98.8, R 85.1) | 63.5 (P 62.9, R 64.1) | 75.9 (P 62.3, R 97.2) | 66.6 (P 94.8, R 51.3) | 46.4 (P 39.0, R 57.2) | 52.2 (P 59.5, R 46.4) | 39.6 (P 27.9, R 67.9) | 35.5 (P 25.5, R 58.5) | 48.9 (P 98.7, R 32.5) |
| MAPA English (`mapa_en`) | **66.7** (P 61.0, R 73.6) | 55.3 (P 61.4, R 50.3) | 50.5 (P 41.7, R 64.0) | 48.9 (P 39.4, R 64.7) | 33.9 (P 74.2, R 21.9) | 58.6 (P 47.6, R 76.4) | 14.6 (P 26.5, R 10.0) | 25.1 (P 15.0, R 75.0) | 32.0 (P 20.3, R 75.2) | 52.4 (P 98.3, R 35.7) |
| OpenPII (`openpii_en`) | **96.9** (P 94.9, R 98.9) | 95.6 (P 95.8, R 95.3) | 96.0 (P 97.2, R 94.9) | 95.4 (P 94.7, R 96.1) | 93.4 (P 97.0, R 90.1) | 80.8 (P 85.4, R 76.7) | 89.9 (P 93.4, R 86.7) | 69.1 (P 71.7, R 66.6) | 61.6 (P 63.5, R 59.7) | 55.4 (P 99.5, R 38.4) |
| EUR-Lex holdout (`eurlex_real_hold`) | **80.4** (P 73.4, R 88.9) | 75.7 (P 78.4, R 73.2) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

### English items left readable and legal terms changed, lower is better

| Benchmark | Measure | Shield 0.4.6 Precise | Shield 0.4.6 Fast | GLiNER2 Fastino | Presidio 2.2.366 |
|---|---|---|---|---|---|
| Law-firm files (`max_en`) | Items left readable | **2.4 %** | 3.6 % | 20.4 % | 34.5 % |
| Law-firm files (`max_en`) | Legal terms changed | 7.3 % | **6.8 %** | 22.9 % | 47.7 % |
| TAB (`tab_test`) | Items left readable | **14.5 %** | 16.1 % | 35.6 % | 32.6 % |
| TAB (`tab_test`) | Legal terms changed | **0.2 %** | **0.2 %** | 6.0 % | 49.8 % |
| MAPA English (`mapa_en`) | Items left readable | 32.5 % | 53.5 % | 35.1 % | **30.5 %** |
| MAPA English (`mapa_en`) | Legal terms changed | 0.2 % | 0.2 % | **0.0 %** | 16.3 % |
| OpenPII (`openpii_en`) | Items left readable | **1.9 %** | 6.2 % | 7.7 % | 34.6 % |
| EUR-Lex holdout (`eurlex_real_hold`) | Items left readable | **16.7 %** | 37.0 % | n/a | n/a |
| EUR-Lex holdout (`eurlex_real_hold`) | Legal terms changed | **0.0 %** | **0.0 %** | n/a | n/a |

### Statistical notes and attributions

- **Paired 95 % cluster-bootstrap intervals (10,000 resamples):** Shield 0.4.6 Precise is wholly above zero against every
  external tool on `max_en` (vs GLiNER2 Fastino: `[+9.05, +12.26]` pts), `tab_test` (vs veil-detect: `[+12.01, +20.49]`
  pts), and `openpii_en` (vs GLiNER2 Fastino: `[+0.42, +1.26]` pts). On `mapa_en` (12 documents), Shield 0.4.6 Precise
  has the highest F1 (`66.70` vs `58.60` for GLiNER multi) and is wholly above zero vs GLiNER2 Fastino (`[+4.67, +29.38]`),
  veil-detect (`[+3.36, +32.62]`), and OpenAI Privacy Filter (`[+9.86, +57.13]`); intervals against GLiNER multi
  (`[-5.98, +23.70]`) and Philter (`[-0.43, +33.01]`) cross zero due to small document count (12 files).
- **Shield Fast mode (rules only, zero AI models):** Wholly above every external tool on `max_en` (`[+8.90, +12.05]` vs
  GLiNER2 Fastino) and `tab_test` (`[+11.44, +20.07]` vs veil-detect).
- **Attributions:** Shield Precise's English fine-tuned member (`knowledgator_base_ft2`, Apache-2.0) was fine-tuned on
  20,000 training rows from OpenPII 1M by Ai4Privacy / Ai Suisse SA (CC BY 4.0); `openpii_en` is therefore
  in-distribution for that member. EUR-Lex holdout documents: European Union, https://eur-lex.europa.eu/, 1998-2026.

## Run it yourself

The scripts are in this folder and in [`evaluation/public`](../public). For REF and Max, one command installs the
tool, runs it and prints the scores: `bash evaluation/datasets/reproduce.sh ref`.

| Script | What it does |
|---|---|
| `../public/*/download.py` | Downloads a public benchmark |
| `run_shield_files.py` | Runs Shield on a folder of files, in Fast or Precise mode |
| `run_presidio.py` | Runs Presidio on the same files |
| `extract_text.py` | Reads the text of an input file and of a tool's output file |
| `score_text.py` | Scores an output against the benchmark answers |
| `score_f1.py` | Computes the overall score (F1) with precision and recall |
| `../datasets/reproduce.sh` | Runs Shield or Presidio on REF or Max and prints the scores, in one command |

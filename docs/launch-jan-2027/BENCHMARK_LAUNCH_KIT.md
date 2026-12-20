# Open, reproducible FR/EN pseudonymisation benchmark

January 26, 2027 | RAGbase Shield

What did the tool miss, and what did it change by mistake? The French and English
tests use different answer keys and scoring rules. Run them separately and keep the
results separate.

## Run the benchmark

Start at the root of a clean [repository clone](https://github.com/ragbase/ragbase-shield)
with Bash, Git, Python 3.10 or newer, `venv` and internet access for installation.
The commands below use the Linux or macOS paths. On Windows, use WSL.
Record the revision so another reader can check out the same code and data.

```bash
git rev-parse HEAD
git status --porcelain
python3 --version
```

### French | REF and Max

The [reproduction script](../../evaluation/datasets/reproduce.sh) checks the
[dataset checksums](../../evaluation/datasets/README.md), downloads and verifies
the Shield **0.4.4** wheel, and installs it in its own environment. The default
is Fast mode. The runner blocks outbound connections during processing.

```bash
bash evaluation/datasets/reproduce.sh ref
bash evaluation/datasets/reproduce.sh max
```

Read `score_f1.json` and `score_text.json` in
`.bench_data/datasets/out/ref-fast/` and `.bench_data/datasets/out/max-fast/`.
Save those directories before repeating a run. The script replaces them.

| Published Shield 0.4.4 Fast results | Strict word F1 | Precision | Recall | Legal terms changed |
|---|---:|---:|---:|---:|
| REF | 97.3 | 97.9 | 96.7 | 4.1 % |
| Max | 94.9 | 95.2 | 94.7 | 2.1 % |

The [word scorer](../../evaluation/laptop/score_f1.py) pools counts across
documents before calculating `summary.word.strict`. The [text scorer](../../evaluation/laptop/score_text.py)
counts altered legal terms in `summary.must_stay_clear`. Divide `altered` by `n`
for their share. The [published report](../../evaluation/laptop/RESULTS_PUBLIC.md)
retains these measurements for Shield 0.4.6 after checking that the French
outputs matched byte for byte. Timing and memory depend on the machine.

### English | Workspace exports

Use the [committed English corpus](../../evaluation/holdout-en/README.md) as supplied.
The [runner](../../evaluation/holdout-en/run_holdout.py) imports the checkout's
`src/`. Install the project and the document readers in a fresh environment.
These reader versions come from the French reproduction script.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install . pdfplumber==0.11.10 pdfminer.six==20260107 openpyxl==3.1.2
```

Run the rules with automatic language selection. The `--synthetic` flag adds a
separate run with invented replacements alongside the codes run.
Use a fresh output name in all commands if `launch` already exists.

```bash
.venv/bin/python evaluation/holdout-en/run_holdout.py --out launch --ner off --language auto --workers 4 --synthetic
.venv/bin/python evaluation/holdout-en/score_holdout.py --out launch
.venv/bin/python evaluation/holdout-en/score_holdout.py --out launch --predictions-name predictions_synthetic --syncover
```

Look in `.bench_data/holdout-en/launch/` for `run_meta.json`, `scores.json` (codes)
and `scores_predictions_synthetic.json` (invented replacements). The
[scorer](../../evaluation/holdout-en/score_holdout.py) reports `macro.ner_recall`,
the mean of the per-export recalls. It checks the label or accepted alias and
the span's location in the file. Precision is a proxy. The `syncover` section
flags spans covered by codes but left uncovered by invented replacements.
Both modes can miss the same span.

Despite the directory name `holdout-en`, these exports have been used for
regression testing since v0.4. The English scope-adjusted F1 tables in the
published report cover other datasets. This run measures recall on the
workspace exports only.

## GitHub Release

### EN

**Open benchmark for local, reversible pseudonymisation in French and English**

Run RAGbase Shield on French documents and English workspace exports with the
inputs, answer keys and scorers in the repository. REF and Max report word F1
and changes to legal terms. The English regression test reports recall by
export, label and file type. Detection can miss names, and facts can still
identify someone. Review masked text before sharing it.

[Run both evaluations](https://github.com/ragbase/ragbase-shield/blob/main/docs/launch-jan-2027/BENCHMARK_LAUNCH_KIT.md#run-the-benchmark)

### FR

**Banc d'essai ouvert de pseudonymisation locale et réversible en français et en anglais**

Le dépôt contient les fichiers, les corrigés et les scripts pour évaluer RAGbase
Shield. Sur les documents français de REF et Max, on mesure le score F1 par mot
et la part des termes juridiques modifiés. Le test de régression en anglais
donne le rappel par export, par catégorie et par format de fichier. Un nom peut
échapper à la détection et les faits peuvent suffire à identifier une personne.
Relisez le texte masqué avant tout envoi.

[Reproduire les mesures](https://github.com/ragbase/ragbase-shield/blob/main/docs/launch-jan-2027/BENCHMARK_LAUNCH_KIT.md#run-the-benchmark)

## Technical blog

### EN

**What does a pseudonymisation score leave out?**

If a tool masks a name and a court citation together, it has found the name but
removed useful context. To measure this trade-off, the French REF and Max answer
keys mark both the words to mask and the legal terms to preserve.

In the [published Fast run](https://github.com/ragbase/ragbase-shield/blob/main/evaluation/laptop/RESULTS_PUBLIC.md),
Shield 0.4.4 recorded word F1 of 97.3 on REF and 94.9 on Max. It changed 4.1 %
of the marked legal terms on REF and 2.1 % on Max. REF had the higher F1,
yet it also had the larger share of altered legal terms. Check both measures
when a citation needs to survive the edit.

For English, we planted 4,865 spans across 10 fictional workspace exports.
The scorer checks where each detection lands, down to a spreadsheet cell or
an email body. It calculates recall within each export, then gives each export
equal weight. We used these files during development, so this is a regression
check. Comparing codes with invented replacements can reveal differences
between modes while missing errors common to both.

[Try the runs](https://github.com/ragbase/ragbase-shield/blob/main/docs/launch-jan-2027/BENCHMARK_LAUNCH_KIT.md#run-the-benchmark)
and inspect a missed span alongside a changed citation. Local, reversible
pseudonymisation leaves context readable. Even a correctly masked passage can
contain identifying facts.

### FR

**Que laisse de côté un score de pseudonymisation ?**

Un outil peut masquer un nom et, au passage, effacer la référence à un article
de loi. Pour mesurer cette perte, les corrigés français de REF et Max indiquent
les mots à masquer et les termes juridiques à conserver.

Dans les [résultats publiés](https://github.com/ragbase/ragbase-shield/blob/main/evaluation/laptop/RESULTS_PUBLIC.md),
Shield 0.4.4 en mode Rapide obtient un score F1 par mot de 97,3 sur REF et de
94,9 sur Max. Il modifie 4,1 % des termes juridiques repérés sur REF et 2,1 %
sur Max. C'est donc sur REF, où le score F1 est le plus élevé, que la part
des termes juridiques modifiés est aussi la plus élevée.

En anglais, le corrigé situe chaque élément à masquer dans son fichier, par
exemple dans une cellule ou le corps d'un courriel. Le script calcule le rappel
sur chaque export fictif, puis fait la moyenne en donnant le même poids à
chaque export. Ces fichiers ont servi au développement. Ce test de régression
permet de comparer les codes aux valeurs fictives, mais les deux modes peuvent
laisser passer le même nom.

[Relancez les tests](https://github.com/ragbase/ragbase-shield/blob/main/docs/launch-jan-2027/BENCHMARK_LAUNCH_KIT.md#run-the-benchmark)
et examinez un oubli et une référence modifiée. La pseudonymisation locale et réversible
laisse le contexte lisible. Certains faits peuvent encore identifier une personne.

## Show HN

### EN

**Show HN: A reproducible French and English pseudonymisation benchmark**

https://github.com/ragbase/ragbase-shield/blob/main/docs/launch-jan-2027/BENCHMARK_LAUNCH_KIT.md#run-the-benchmark

We built these tests for RAGbase Shield. Try `bash evaluation/datasets/reproduce.sh ref`
from the repo root. Alongside word F1 you'll see how often Shield changed a
legal term by mistake. The English exports
exercise email, chat and document readers. We used them during development
and report macro recall separately. How would you score a name that was only
partly masked? Please use invented examples.

### FR

**Show HN: Un test reproductible de pseudonymisation en français et en anglais**

https://github.com/ragbase/ragbase-shield/blob/main/docs/launch-jan-2027/BENCHMARK_LAUNCH_KIT.md#run-the-benchmark

Nous avons conçu ces tests pour RAGbase Shield. Lancez
`bash evaluation/datasets/reproduce.sh ref` à la racine du dépôt. Vous verrez
la part des termes juridiques modifiés en plus du score F1 par mot.
Nos exports en anglais ont servi au développement. On y mesure séparément
le rappel moyen par export sur des courriels, des messages et des documents.
Comment compteriez-vous un nom masqué en partie ? Merci de proposer uniquement
des exemples fictifs.

## Pre-launch checklist for January 26, 2027

- [ ] Check out the publication commit in a fresh clone. Record its hash and
      Python version. Confirm that `git status --porcelain` prints nothing.
- [ ] Run both French commands. Check the wheel verification message and
      `output/runlog.jsonl` for each set. Investigate failed files or any
      difference from the published table before quoting a result.
- [ ] Run the English commands. Check `git_head`, `git_dirty`, flags and warnings
      in `run_meta.json`. Check both score files for 10 exports, 4,865 gold
      spans and no per-export `error`. Missing predictions can drop out of the mean.
- [ ] Archive the run metadata, scores and installed dependency versions with
      the commit. Keep the regression caveat, scorer and mode next to each result.
- [ ] Credit RAGbase for REF and Max under
      [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The scripts
      and English corpus use Apache-2.0. Use invented examples only.
- [ ] Open the public links after merge. Pin the guide and report links to
      the verified commit for publication. Proofread both languages against the
      same results and choose a single Show HN version.

# Public repository leak audit

Audit of the public repository before the AWS Marketplace material goes out: client names, firm sizes, practice-area
or city stories, private host context (paths of a person's computer, AI agent transcripts, private names from
internal planning). Run on 20 December 2026 on the branch of the AWS Marketplace work (base commit `e364421`, 844
tracked files, plus the new files of `packaging/aws-marketplace/`, the Dockerfile and
`tests/test_fail_closed_and_aws_batch.py`).

## Method

`git grep` over every tracked text file (`-I` skips binary files such as the PDF and Word files of the benchmark
sets, which are invented documents), case-insensitive where it matters, then a review of every hit. The commands
use character classes such as `[.]` so that this report does not match its own search. A scan finds patterns, not
names it does not know: the protection against real client names is the rule of the repository, "synthetic data
only" (ARCHITECTURE.md, section 7), and the review of every mention of a firm below.

## Scans and results

### 1. Headcounts (a number before a word for lawyers, staff or people)

```sh
git grep -n -I -i -E "\b[0-9]{1,4} ?-? ?(lawyer|avocat|attorney|associ[eé]|partner|employee|salari[eé]|collaborat|juriste|solicitor|person|people|personne)s?\b"
```

Result: 5 hits, all in tests, all invented inputs of the detection engine: a meeting report that counts the people
present, an address test with a staff count before a city, a sentence about employees consulted, and a sentence about
people arriving in two places. None describes a firm or a customer. No change needed.

### 2. Firm sizes

```sh
git grep -n -I -i -E "(firm|cabinet|boutique|team|équipe)s? (of|de|d.environ|with|avec) [0-9]+ |[0-9]+-(lawyer|person|avocats?)"
```

Result: 1 hit, a section title of a test about court names (a review item number, a hyphen, then the word
person). No firm size anywhere.

### 3. City stories

```sh
git grep -n -I -i -E "\b(paris|lyon|marseille|bordeaux|lille|nantes|toulouse|strasbourg|nice|rennes|montpellier|grenoble)[- ]based\b|cabinet (parisien|lyonnais|bordelais|lillois|nantais|marseillais|toulousain|strasbourgeois|rennais)|(firm|cabinet|boutique) (in|based in|à) (paris|lyon|marseille|bordeaux|lille|nantes|toulouse|strasbourg|nice|rennes)\b"
```

Result: 0 hits. City names do appear in the invented addresses of test fixtures and benchmark documents, never with
a firm.

### 4. Practice-area stories

```sh
git grep -n -I -i -E "(employment|labou?r|corporate|tax|family|litigation|criminal)[- ]law (firm|boutique|practice)|(cabinet|boutique) (de|en) droit (social|du travail|des affaires|fiscal|de la famille|pénal)"
```

Result: 0 hits.

### 5. Every mention of a firm in the Markdown files (manual review)

```sh
git grep -n -I -i -E "\b(cabinet|law firm|firm)s?\b" -- "*.md"
```

Result: 50 lines at the time of the audit (this folder included). Generic product wording only ("l'informatique du
cabinet", "Hardening tips for firms", "If your firm wants a private AI", installer notes about a firm's IT policy,
"law firms and their procurement teams" in the SKU specification), the descriptions of the invented benchmark sets
("Seven law-firm matters", "Invented UK disputes") and the words of this report. No customer, no prospect, no
pilot.

### 6. Private host context

```sh
git grep -n -I -E "/Users/[A-Za-z]|/home/[a-z][a-z0-9_-]+/|[A-Z]:..Users..|[.]claude/projects|agent_trans[c]ript|claude-[0]/"
```

Result: 28 hits, all placeholders or code: the macOS user folder written with the words NAME, you, vous or Compte,
the Windows user folder written with "your name" or "x" (install guide, Desk hint, launchd example, Windows tests,
hook tests), the home folder of the container user in the Dockerfile, and the `.gitignore` rule that keeps AI agent
transcripts out of the repository. No real account name, no path of a developer's computer.

### 7. Names from internal planning

The brief of this work named a contact at AWS France. Scan for that surname:

```sh
git grep -n -I -i -E "\bbri[e]n\b"
```

Result: 8 hits, none about that person: a common Irish surname with the O' prefix in the engine lexicons, a
benchmark word list, the clean-room allow list and four name tests, and an English first name of the lexicon. The
name of the contact is written in no committed file, including the blog abstract of this folder (addressed to the
AWS France editorial team).

### 8. History: transcripts ever committed

```sh
git log --all --name-only --format= | grep -i -E "trans[c]ript"
```

Result: 1 file name, an invented benchmark document ("Testament olographe ... (transcription).txt"). No AI agent
transcript was ever committed.

## Conclusion

No confidential client name, no headcount, no practice-area or city story, and no private host context in the
tracked files or in the new AWS Marketplace material. Nothing had to be removed.

## Guardrails that keep it so

- `tests/test_fail_closed_and_aws_batch.py::test_new_files_have_no_dash_over_claim_headcount_or_story` checks every
  file of `packaging/aws-marketplace/`, the Dockerfile and the test file itself: no em or en dash, no 100 percent
  claim, no claim that GDPR stops applying, no claim of anonymisation, no headcount, no city or practice-area story, no private host
  path.
- `tests/test_docs.py` and `tests/test_packaging_safety.py` keep the user docs and the packaging free of dashes and
  over-claims.
- The `.gitignore` rule for AI agent transcripts.
- Before each release, run the eight commands above and keep their output with the release notes.

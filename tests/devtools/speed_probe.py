"""Test-only speed probe (B4): time two installed engines on fixed long texts, best of N alternated runs.

Usage: python speed_probe.py <out.json> <name=python> [<name=python> ...] [--runs N] [--cases a,b]

Each run is a fresh process that masks one text once (rules mode, new store) and reports its CPU time
(``time.process_time`` around ``Masker.mask`` only). The engines take turns (A B A B ...), so a slow minute of a
shared machine hits both. It also writes the SHA-256 of each engine's masked output, so a speed change can be
proven not to change the output. All texts are invented here (fixed seed); none comes from a test set.
"""
import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path

# Repair of round 2 (B1): three more ordinary English texts with other sentence forms (legal prose with cases and
# statutes, a chat export, a contract with defined terms). Every case is gated on its own. Texts in the folder
# "extra_texts" next to this file (not in the repository) are added as cases too: a reviewer can time his own.
CASES = ("ordinary", "legal", "chat", "contract", "oneline", "table", "cites", "junk", "french")
EXTRA = Path(__file__).parent / "extra_texts"

GIVEN = ["Aldous", "Briony", "Caspian", "Orsolya", "Eamon", "Fenella", "Ulfric", "Hester", "Ignatius", "Juniper",
         "Kester", "Lowenna", "Mordecai", "Nerys", "Oriel", "Peregrine", "Quilla", "Rufus", "Saffron", "Benedek"]
SURN = ["Ashcombe", "Brackley", "Corrigan", "Dunstable", "Ellery", "Fairweather", "Gorringe", "Hartnoll", "Ingleby",
        "Jessop", "Kilbride", "Lanyon", "Merriweather", "Northcott", "Ormerod", "Pendleton", "Quarrell", "Rowntree",
        "Satterthwaite", "Trelawney", "Underhill", "Vosper", "Wetherall", "Yeardley"]
STREETS = ["Lamplighter Row", "Quayside Walk", "Mill Lane", "Orchard Close", "Tanner Street", "Harbour Road"]
TOWNS = [("Leeds", "LS2 7QA"), ("Bristol", "BS1 4TR"), ("Norwich", "NR2 1BB"), ("Exeter", "EX4 3PL"),
         ("Derby", "DE1 2FS"), ("Bath", "BA1 5LP")]


def _para(r: random.Random, i: int) -> str:
    g, s, g2, s2 = r.choice(GIVEN), r.choice(SURN), r.choice(GIVEN), r.choice(SURN)
    town, pc = r.choice(TOWNS)
    return (
        f"Dear Ms {s},\n\nWe act for {g} {s} of {r.randint(1, 240)} {r.choice(STREETS)}, {town} {pc}, in the claim "
        f"against {s2} Holdings Ltd (company number {r.randint(10**7, 10**8 - 1)}). Our reference is "
        f"{s[:2].upper()}/{r.randint(1000, 9999)}/{i}. On {r.randint(1, 28)} March 20{r.randint(10, 26)} our client "
        f"paid £{r.randint(1000, 90000):,} to the account of Mr {g2} {s2}, sort code {r.randint(10, 99)}-"
        f"{r.randint(10, 99)}-{r.randint(10, 99)}. Under section {r.randint(1, 200)} of the Limitation Act 1980 and "
        f"CPR Part {r.randint(1, 80)}, the claim is in time. Please call {g} on 0161 {r.randint(100, 999)} "
        f"{r.randint(1000, 9999)} or write to {g.lower()}.{s.lower()}@example.org before the hearing at the "
        f"County Court at {town}. The tenant, the landlord and the guarantor agree the Schedule.\n\n"
        f"Yours sincerely,\n{g2} {s2}\nPartner\n")


FIRMS = ["Marlpit", "Thornbury", "Oxgang", "Winterbourne", "Calloway", "Stanegate", "Rushmere", "Eastlake"]
COURTS = ["High Court", "County Court at Leeds", "Employment Tribunal", "Court of Appeal", "Crown Court at Exeter"]
ACTS = ["Limitation Act 1980", "Companies Act 2006", "Housing Act 1988", "Equality Act 2010",
        "Landlord and Tenant Act 1954", "Insolvency Act 1986"]


def _legal_para(r: random.Random, i: int) -> str:
    g, s, g2, s2, s3 = r.choice(GIVEN), r.choice(SURN), r.choice(GIVEN), r.choice(SURN), r.choice(SURN)
    town, pc = r.choice(TOWNS)
    forms = [
        f"The Defendant, {r.choice(FIRMS)} Partners LLP, denies that it owed a duty of care under the "
        f"{r.choice(ACTS)}. The witness statement of {g} {s} is at tab {r.randint(1, 40)} of the bundle. ",
        f"In {s} v {s2} [{r.randint(1990, 2025)}] EWCA Civ {r.randint(1, 1500)} the Court of Appeal held that time "
        f"runs from the date of knowledge. Section {r.randint(1, 300)} of the {r.choice(ACTS)} applies. ",
        f"Dr {s3} examined the Claimant on {r.randint(1, 28)}/{r.randint(1, 12):02d}/20{r.randint(10, 25)} and "
        f"reported a full recovery. The parties agreed to mediate before {g2} {s2} KC, and the costs were shared. ",
        f"By a lease dated {r.randint(1, 28)} May 20{r.randint(10, 25)} the Landlord let the premises at "
        f"{r.randint(1, 300)} {r.choice(STREETS)}, {town} {pc} to the Tenant for a term of ten years. ",
        f"The hearing is listed in the {r.choice(COURTS)} on {r.randint(1, 28)} June 2027. Our reference is "
        f"{s[:2].upper()}/{r.randint(10000, 99999)}; please telephone 020 7946 {r.randint(0, 999):04d}. ",
        f"Damages for breach of contract are assessed at the date of breach, subject to the rules on remoteness "
        f"and mitigation. The email from {g.lower()}.{s.lower()}@example.com confirms the order. ",
    ]
    r.shuffle(forms)
    return "".join(forms[:4]) + "\n\n"


def _chat_line(r: random.Random, i: int) -> str:
    g, g2, s = r.choice(GIVEN), r.choice(GIVEN), r.choice(SURN)
    forms = [
        f"[{r.randint(8, 18):02d}:{r.randint(0, 59):02d}] {g}: can you send the draft to {g2} before noon?",
        f"{g.lower()}: ok will do, {g2.lower()} is out until 3",
        f"[{r.randint(8, 18):02d}:{r.randint(0, 59):02d}] {g2}: thanks. the {s} file is on my desk",
        f"{g}: call me on 07700 900{r.randint(100, 999)} if the client rings",
        "ok", "thx", f"{g2.lower()}: lol yes. see you at the hearing",
        f"{g}: invoice {r.randint(1000, 9999)} went out to {s} Holdings Ltd today",
    ]
    return r.choice(forms)


def _contract_clause(r: random.Random, i: int) -> str:
    s, s2 = r.choice(SURN), r.choice(SURN)
    town, pc = r.choice(TOWNS)
    forms = [
        f'{i}.1 "Completion Date" means {r.randint(1, 28)} June 2027 or such other date as the Seller and the '
        f"Buyer agree in writing.\n",
        f"{i}.2 The Seller shall sell and the Buyer shall buy the Property at {r.randint(1, 99)} "
        f"{r.choice(STREETS)}, {town} {pc} for the Purchase Price.\n",
        f'{i}.3 {s} Estates Limited (company number {r.randint(10**7, 10**8 - 1)}) (the "Seller") and {s2} '
        f'Developments Ltd (the "Buyer") agree as follows.\n',
        f"{i}.4 The Buyer shall pay the Deposit to the Seller's Solicitors as stakeholder on the date of this "
        f"Agreement. Time is of the essence.\n",
        f"{i}.5 Notices to the Guarantor, Mr {r.choice(GIVEN)} {s}, shall be sent to the address in Schedule "
        f"{r.randint(1, 6)} and are deemed received two Business Days after posting.\n",
        f"{i}.6 This Agreement is governed by the law of England and Wales and the parties submit to the "
        f"exclusive jurisdiction of the courts of England and Wales.\n",
    ]
    return "".join(forms)


def text_for(case: str) -> tuple[str, str]:
    r = random.Random(20261119)
    if (EXTRA / f"{case}.txt").is_file():
        return (EXTRA / f"{case}.txt").read_text(encoding="utf-8"), "fr" if case.startswith("fr_") else "en"
    if case in ("legal", "chat", "contract"):
        r = random.Random(20261123)
        make, sep = {"legal": (_legal_para, ""), "chat": (_chat_line, "\n"), "contract": (_contract_clause, "\n")}[case]
        out, size, i = [], 0, 0
        while size < 300_000:
            out.append(make(r, i + 1))
            size += len(out[-1]) + len(sep)
            i += 1
        return sep.join(out), "en"
    if case == "ordinary":
        out, i = [], 0
        while sum(len(x) for x in out) < 300_000:
            out.append(_para(r, i))
            i += 1
        return "\n".join(out), "en"
    if case == "oneline":
        return " ".join(_para(r, i).replace("\n", " ") for i in range(400))[:200_000], "en"
    if case == "table":
        rows = ["Payee | Account | Ref | Date | Amount"]
        for i in range(5000):
            rows.append(f"{r.choice(GIVEN)} {r.choice(SURN)} | {r.randint(10**7, 10**8 - 1)} | AB-{r.randint(1000, 9999)} "
                        f"| {r.randint(1, 28):02d}/{r.randint(1, 12):02d}/20{r.randint(10, 29)} | £{r.randint(1, 99999):,}")
        return "\n".join(rows), "en"
    if case == "cites":
        parts = []
        for i in range(3000):
            k = i % 3
            if k == 0:
                parts.append(f"See {r.choice(SURN)} v {r.choice(SURN)} [{1990 + i % 35}] EWCA Civ {i + 1};")
            elif k == 1:
                parts.append(f"{r.choice(SURN)} v. {r.choice(SURN)}, {100 + i % 500} U.S. {i + 1} ({1950 + i % 70});")
            else:
                parts.append(f"R v {r.choice(SURN)} [{1990 + i % 35}] UKHL {i % 60 + 1}, s {i % 90 + 1}(2) of the "
                             "Companies Act 2006;")
        return " ".join(parts), "en"
    if case == "junk":
        al = "0123456789/ABCDEFGHIJKLMNOPQRSTUVWXYZ   "
        return "".join(r.choice(al) for _ in range(200_000)), "en"
    if case == "french":
        p = ("Madame Clémence Morvandiau, née le 14 mars 1979 à Lille, demeurant 14 rue des Glycines, 59300 "
             "Valenciennes, a saisi le conseil de prud'hommes. La société Lambretti Conseil SAS, SIREN 552 100 554, "
             "conteste. ")
        return (p * 1500)[:300_000], "fr"
    raise SystemExit(f"unknown case {case}")


CHILD = r"""
import hashlib, json, sys, time
from ragbase_shield.engine import Masker, MemoryStore
text = open(sys.argv[1], encoding="utf-8").read()
loc = sys.argv[2]
Masker(MemoryStore(locale=loc), locale=loc, use_ner=False).mask("Warm up text with Mr John Smith of 1 High Street, Leeds LS1 1AA.")
m = Masker(MemoryStore(locale=loc), locale=loc, use_ner=False)
t0 = time.process_time()
res = m.mask(text)
dt = time.process_time() - t0
print(json.dumps({"cpu": dt, "sha": hashlib.sha256(res.text.encode()).hexdigest()}))
"""


def main() -> int:
    args = sys.argv[1:]
    out = Path(args.pop(0))
    runs, cases, engines = 8, list(CASES), []
    if EXTRA.is_dir():
        cases += sorted(f.stem for f in EXTRA.glob("*.txt") if f.stem not in cases)
    while args:
        a = args.pop(0)
        if a == "--runs":
            runs = int(args.pop(0))
        elif a == "--cases":
            cases = args.pop(0).split(",")
        else:
            name, py = a.split("=", 1)
            engines.append((name, py))
    tmp = out.parent / "speed_texts"
    tmp.mkdir(parents=True, exist_ok=True)
    res: dict = {"runs": runs, "cases": {}}
    for case in cases:
        text, loc = text_for(case)
        f = tmp / f"{case}.txt"
        f.write_text(text, encoding="utf-8")
        times: dict = {n: [] for n, _ in engines}
        shas: dict = {n: set() for n, _ in engines}
        for _ in range(runs):
            for name, py in engines:
                p = subprocess.run([py, "-I", "-B", "-c", CHILD, str(f), loc], capture_output=True, text=True,
                                   timeout=600)
                if p.returncode != 0:
                    raise SystemExit(f"{name} {case}: {p.stderr[-800:]}")
                r = json.loads(p.stdout.strip().splitlines()[-1])
                times[name].append(r["cpu"])
                shas[name].add(r["sha"])
        best = {n: round(min(v), 3) for n, v in times.items()}
        res["cases"][case] = {"chars": len(text), "text_sha": hashlib.sha256(text.encode()).hexdigest()[:16],
                              "best_cpu_s": best, "all": {n: [round(x, 3) for x in v] for n, v in times.items()},
                              "output_sha": {n: sorted(s) for n, s in shas.items()}}
        print(case, best, flush=True)
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

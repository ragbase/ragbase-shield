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

CASES = ("ordinary", "oneline", "table", "cites", "junk", "french")

GIVEN = ["Aldous", "Briony", "Caspian", "Delphine", "Eamon", "Fenella", "Gideon", "Hester", "Ignatius", "Juniper",
         "Kester", "Lowenna", "Mordecai", "Nerys", "Oriel", "Peregrine", "Quilla", "Rufus", "Saffron", "Tobias"]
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


def text_for(case: str) -> tuple[str, str]:
    r = random.Random(20261119)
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

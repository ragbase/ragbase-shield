"""Test-only tool (B3): run an English development set through the product path and dump the false words.

Usage: python b3_vault_dump.py <set dir with tasks.json and input/> <out.json> [word,word,...]

It runs the set like the benchmark runner does (one ``Service``, one dossier per task, tasks in the order of
tasks.json, rules mode, locale en) and records, for the chosen words:

- every masked span of the masker that holds one of the words (dossier, kind, surface, rule, source, context);
- every value the cross-dossier canary of ``Service`` replaced or minted (``_foreign_hit`` True, ``_mint``);
- after each task, the vault entries of the new dossier whose value holds one of the words (value, code, kind).

Only for development sets (never a sealed set). Nothing here is part of the product.
"""
import json
import os
import re
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

WORDS_DEFAULT = "base,premium,practice,seasonal,partnerships,through,flow,loop,sign-off"
CAP = 40  # examples kept per word and per record kind


def main() -> int:
    set_dir, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    words = set((sys.argv[3] if len(sys.argv) > 3 else WORDS_DEFAULT).lower().split(","))
    work = Path(tempfile.mkdtemp(prefix="b3dump_"))
    os.environ["RAGBASE_SHIELD_HOME"] = str(work / "home")
    os.environ["RAGBASE_SHIELD_KEYRING"] = "0"
    os.environ["RAGBASE_SHIELD_NER"] = "off"
    os.environ["RAGBASE_SHIELD_LOCALE"] = "en"

    from ragbase_shield import service as sv
    from ragbase_shield.engine import Masker, MemoryStore
    from ragbase_shield.engine import masker as mk

    tok_re = re.compile(r"[a-z][a-z'\-]*")

    def hit_words(s: str) -> list[str]:
        return [w for w in tok_re.findall(s.lower()) if w in words]

    state = {"task": "", "dossier": ""}
    masker_rec: dict = defaultdict(list)
    masker_cnt: Counter = Counter()
    foreign_rec: dict = defaultdict(list)
    foreign_cnt: Counter = Counter()
    mint_rec: dict = defaultdict(list)
    mint_cnt: Counter = Counter()
    first_task: dict = {}

    orig_apply = mk.Masker._apply

    def apply(self, text, final, known, idx, keep):
        for c in final:
            if getattr(c, "dropped", False):
                continue
            surface = c.surface if c.surface is not None else text[c.start:c.end]
            for w in hit_words(surface):
                masker_cnt[(w, state["task"])] += 1
                first_task.setdefault(("masker", w), state["task"])
                if len(masker_rec[w]) < CAP:
                    ent = c.entity or (c.pending and getattr(c.pending, "entity", None))
                    masker_rec[w].append({
                        "task": state["task"], "kind": c.kind, "surface": surface, "source": c.source,
                        "rule": c.rule, "known_entity": getattr(ent, "value", None),
                        "context": text[max(0, c.start - 70):c.end + 70].replace("\n", " ")})
        return orig_apply(self, text, final, known, idx, keep)

    mk.Masker._apply = apply

    orig_foreign = sv.Service._foreign_hit

    def foreign_hit(self, d, text, sp, *rest):
        res = orig_foreign(self, d, text, sp, *rest)
        if res:
            for w in hit_words(sp.value):
                foreign_cnt[(w, state["task"])] += 1
                first_task.setdefault(("foreign", w), state["task"])
                if len(foreign_rec[w]) < CAP:
                    foreign_rec[w].append({"task": state["task"], "from_dossier": d.code, "kind": sp.kind,
                                           "value": sp.value, "written": text[sp.start:sp.end],
                                           "context": text[max(0, sp.start - 60):sp.end + 60].replace("\n", " ")})
        return res

    sv.Service._foreign_hit = foreign_hit

    orig_mint = sv.Service._mint

    def mint(self, d, kind, surface):
        ent = orig_mint(self, d, kind, surface)
        for w in hit_words(surface):
            mint_cnt[(w, state["task"])] += 1
            if len(mint_rec[w]) < CAP:
                mint_rec[w].append({"task": state["task"], "into": d.code, "kind": kind, "surface": surface,
                                    "code": getattr(ent, "code", None)})
        return ent

    sv.Service._mint = mint

    Masker(MemoryStore(locale="fr"), locale="fr").mask("Warm up: M. Jean Dupont, 4 rue Neuve, Lille.")
    tasks = json.loads((set_dir / "tasks.json").read_text(encoding="utf-8"))
    svc = sv.Service(work / "home")
    vault: list = []
    order: list = []
    for t in tasks:
        state["task"] = t["task"]
        stage = work / "stage" / t["task"]
        stage.mkdir(parents=True, exist_ok=True)
        for rel in t["files"]:
            shutil.copyfile(set_dir / "input" / rel, stage / Path(rel).name)
        added = svc.add_dossier(stage)
        code = added["code"]
        state["dossier"] = code
        d = svc._dossier(code)
        order.append({"task": t["task"], "dossier": code, "listing": [p.name for p in os.scandir(stage)][:5]})
        for ref in d.documents(include_unsupported=True):
            start = 0
            while True:
                r = svc.read_document(code, ref.id, start)
                if r["next"] is None:
                    break
                start = r["next"]
        for e in d.all():
            if hit_words(e.value):
                vault.append({"task": t["task"], "dossier": code, "kind": e.kind, "value": e.value,
                              "code": e.code, "source": e.source})
        print(f"task {t['task']} done", flush=True)
    svc.close()

    def by_task(cnt: Counter) -> dict:
        out: dict = defaultdict(dict)
        for (w, task), n in cnt.items():
            out[w][task] = n
        return out

    out = {"order": order, "vault": vault,
           "masker_counts": by_task(masker_cnt), "masker_examples": masker_rec,
           "foreign_counts": by_task(foreign_cnt), "foreign_examples": foreign_rec,
           "mint_counts": by_task(mint_cnt), "mint_examples": mint_rec,
           "first_task": {f"{a}:{w}": t for (a, w), t in first_task.items()}}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""v0.4.6 (robust lane, round 3): one process with many dossiers.

0.4.4 failed after about 338 dossiers in one process (3 open files per vault, 1,024 open files); 0.4.5 parked the
vault connections, but the last check still scanned every dossier for every text, so the time per document grew
with the number of dossiers. Now the index of the last check (``canary_index``) names the dossiers whose scan can
find something, the registry keeps its open list, and the open-file limit of the process is raised when needed.

The fix must not change a single masked character: the main test runs the same invented work through a service
with the index and one without it, and compares every answer and the state of every rules masker.

Every name, firm, street, number and address below is invented (safe test ranges: Ofcom drama phone numbers,
.example and .test domains, ZZ postcodes).
"""
from __future__ import annotations

import os
import random
import resource
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from ragbase_shield import canary_index as ci
from ragbase_shield import vault as V
from ragbase_shield.engine.masker import prepare_scan
from ragbase_shield.service import Service, ShieldError

REPO = Path(__file__).resolve().parents[1]

GIVEN = ("Quillon Morwenna Tobias Ysolde Peregrine Hollis Carys Fenwick Odile Bertrand Anselme Maelys Priya "
         "Lisette Grant Hope May Will").split()
SURNAMES = ("Ardway Thistlecombe Kettlewick Brackenholt Quellmere Harrowdene Fallowsby Gorsewick Tarnley Cobblethorpe "
            "Quillardet Morvanec Kervadec Brennholt").split()
FIRMS = ("Hazelenholt Logistics Ltd", "Quellwick Analytics LLP", "Brambleford Textiles plc", "Sorrelby SAS",
         "Ormeau Conseil SARL", "Larchmont Holdings Ltd")
STREETS = ("Sorreldale Road", "Yarrowwick Lane", "rue des Ormeaux", "Teaselham Close", "avenue des Tilleuls")


def _phone(rng: random.Random) -> str:
    n = rng.randrange(1000)
    return rng.choice((f"020 7946 0{n:03d}", f"07700 900{n:03d}", f"0113 496 0{n:03d}", f"01632 960{n:03d}"))


def _en_text(rng: random.Random, who: str, other: str, firm: str, phone: str, mail: str) -> str:
    first = who.split()[0]
    forms = [
        f"Dear {who},\nThank you for the call of 3 May. {first} confirmed that {firm} will pay. "
        f"Call {phone} or write to {mail}.",
        f"Meeting note: {who} ({''.join(w[0] for w in who.split())}) asked {other} to sign. Hi {first}, the copy "
        f"stays with {firm}. Postcode ZZ{rng.randrange(1, 9)} {rng.randrange(1, 9)}ZZ.",
        f"From: {mail}\nTo: support@quellwick.example\n\nhi {first.lower()}, ping @{who.split()[-1].lower()} about "
        f"the invoice. {firm} said ok.",
        f"The claimant, {who}, lives at {rng.randrange(1, 99)} {rng.choice(STREETS)}. Phone {phone}. "
        f"See https://www.linkedin.com/in/{who.replace(' ', '-').lower()} for the profile.",
        f"Note on the file of {who.split()[-1]}: the witness {other} saw it. The report was sent by "
        f"{firm.split()[0]} to {mail}. Ref {phone.replace(' ', '')}.",
    ]
    return rng.choice(forms)


def _fr_text(rng: random.Random, who: str, other: str, firm: str, phone: str, mail: str) -> str:
    forms = [
        f"Monsieur {who}, demeurant {rng.randrange(1, 99)} rue des Ormeaux à Lille, a rencontré Maître {other}. "
        f"La société {firm} règle la facture. Tél. {phone}, courriel {mail}.",
        f"Madame {who} a écrit le 3 mai au conseil de {firm}. Elle a remis le dossier à {other} "
        f"pour signature. Contact : {mail}.",
        f"Compte rendu : {other} et {who} se sont vus. Le contrat avec {firm} est signé. Appeler le {phone}.",
    ]
    return rng.choice(forms)


def _scenario(rng: random.Random, n: int) -> list[dict]:
    people = [f"{rng.choice(GIVEN)} {rng.choice(SURNAMES)}" for _ in range(n + 4)]
    out = []
    for i in range(n):
        who, other = people[i], people[rng.randrange(len(people))]
        firm = rng.choice(FIRMS)
        phone = _phone(rng)
        mail = f"{who.split()[0].lower()}.{who.split()[-1].lower()}@{who.split()[-1].lower()}mail.example"
        french = rng.random() < 0.3
        text = (_fr_text if french else _en_text)(rng, who, other, firm, phone, mail)
        if rng.random() < 0.15:  # a word broken over two lines
            sn = who.split()[-1]
            text += f"\nThe file of {sn[:3]}-\n{sn[3:]} is closed."
        out.append({"name": f"matter-{i:03d}", "text": text, "who": who, "other": other, "phone": phone,
                    "firm": firm, "mail": mail, "fr": french})
    return out


def _leak(rng: random.Random, sc: list[dict], i: int) -> str:
    """A model-facing string of dossier i that names values of earlier dossiers (and OCR forms of their phones)."""
    j = rng.randrange(i + 1)
    k = rng.randrange(i + 1)
    ph = sc[j]["phone"].replace("0", "O", 1)
    parts = [f"Summary for {sc[i]['who'].split()[0]}: {sc[j]['who']} met {sc[k]['other']}.",
             f"Call {ph} and write to {sc[k]['mail']}.",
             f"Le dossier de {sc[j]['who'].split()[-1]} et de la société {sc[k]['firm']} est ouvert."]
    rng.shuffle(parts)
    return " ".join(parts[: rng.randrange(1, 4)])


def _state(svc: Service) -> dict:
    out = {}
    for code, (_uuid, m) in sorted(svc._rule_maskers.items()):
        lex = m._lex
        phrases = None
        if lex is not None:
            phrases = sorted({ref.variant.tokens for ref in lex.refs})
        key = m._lex_key[1] if isinstance(m._lex_key, tuple) else m._lex_key  # the revision (the uuid differs)
        out[code] = (m._lang, key, phrases)
    return out


def _run(home: Path, root: Path, sc: list[dict], mode: str, seed: int) -> tuple[list, dict]:
    rng = random.Random(seed)
    svc = Service(home)
    svc._ci_mode = mode
    answers: list = []
    try:
        codes = []
        for i, item in enumerate(sc):
            folder = root / item["name"]
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "note.txt").write_text(item["text"] + "\n", encoding="utf-8")
            added = svc.add_dossier(folder)
            code = added["code"]
            codes.append(code)
            answers.append(("add", added["entities"], added["counts"]))
            d = svc._dossier(code)
            for ref in d.documents(include_unsupported=True):
                start = 0
                while True:
                    r = svc.read_document(code, ref.id, start)
                    answers.append(("read", r["text"]))
                    if r["next"] is None:
                        break
                    start = r["next"]
            answers.append(("labels", [x["masked_name"] for x in svc.list_documents(code)]))
            leak = _leak(rng, sc, i)
            answers.append(("guard_own", svc.guard_output(leak, code)))
            answers.append(("guard_none", svc.guard_output(leak)))
            answers.append(("has_own", svc._has_registered(leak, svc._dossier(code))))
            answers.append(("has_none", svc.has_registered(leak)))
            answers.append(("scan", sorted(map(str, svc.scan_text(leak)))))
            answers.append(("protect", svc.protect(leak)))
            if i % 4 == 3:  # the user adds a name to an older dossier: its lexicon is made again
                old = codes[rng.randrange(len(codes))]
                svc.register(old, "PERSON", f"{rng.choice(GIVEN)} {rng.choice(SURNAMES)}wick")
                answers.append(("guard_after_register", svc.guard_output(leak, code)))
            if i % 5 == 4:
                old = codes[rng.randrange(len(codes))]
                ents = svc.entities(old)
                if ents:
                    svc.keep_clear(old, ents[0]["code"], True)
            answers.append(("mask", svc.mask_text(leak, code)["masked"]))
        return answers, _state(svc)
    finally:
        svc.close()


@pytest.mark.parametrize("seed", [11, 29, 47])
def test_the_index_changes_no_answer_and_no_masker_state(tmp_path, monkeypatch, seed):
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    sc = _scenario(random.Random(seed), 24)
    a, state_a = _run(tmp_path / "home_on", tmp_path / "on", sc, "on", seed)
    b, state_b = _run(tmp_path / "home_off", tmp_path / "off", sc, "off", seed)
    assert len(a) == len(b)
    for x, y in zip(a, b):
        assert x == y
    assert state_a == state_b


def test_a_language_change_reaches_the_maskers_that_did_not_scan(tmp_path, monkeypatch):
    """Rules maskers keep the language of the last text they scanned, and a lexicon made after a change reads it
    (the English short form of a company): a skipped scan must leave them as the scan would."""
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    results = []
    for mode in ("on", "off"):
        svc = Service(tmp_path / f"home_{mode}")
        svc._ci_mode = mode
        try:
            codes = []
            for i in range(6):
                f = tmp_path / mode / f"m{i}"
                f.mkdir(parents=True)
                (f / "a.txt").write_text(f"Contract between Brackenholt Freight{i} Ltd and Quillon Ardway{i}.\n",
                                         encoding="utf-8")
                codes.append(svc.add_dossier(f)["code"])
            got = []
            for k in range(8):
                text = ("Le conseil de la société a écrit à Maître Ardway hier soir pour la réunion." if k % 2
                        else "The board wrote to the lawyer last night about the meeting and the claim.")
                got.append(svc.guard_output(text, codes[k % 6]))
                if k == 3:
                    svc.register(codes[1], "ORG", "Quellmere Shipping Services Ltd")
                got.append(svc.guard_output("Quellmere Shipping Services sent the file.", codes[4]))
            results.append((got, _state(svc)))
        finally:
            svc.close()
    assert results[0] == results[1]


def test_every_dossier_left_out_by_the_index_finds_nothing(tmp_path, monkeypatch):
    """The superset rule of the index, read directly: a dossier that is not a candidate has no hit that the last
    check keeps."""
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    rng = random.Random(5)
    sc = _scenario(rng, 30)
    svc = Service(tmp_path / "home")
    svc._ci_mode = "off"
    try:
        for item in sc:
            f = tmp_path / "c" / item["name"]
            f.mkdir(parents=True)
            (f / "n.txt").write_text(item["text"] + "\n", encoding="utf-8")
            svc.add_dossier(f)
        index = ci.CanaryIndex()
        ds = svc._open_dossiers()
        for d in ds:
            index.refresh(d)
        checked = 0
        for i in range(60):
            text = _leak(rng, sc, len(sc) - 1) + " " + sc[rng.randrange(len(sc))]["text"]
            if "-\n" in text:
                continue
            prep = prepare_scan(text)
            primary = ds[rng.randrange(len(ds))]
            prose = svc._prose_judge(text, primary)
            for refine in (False, True):
                cands = index.candidates(text, prep, refine)
                for d in ds:
                    if d.code in cands or (refine and d.code == primary.code):
                        continue
                    hits = svc._leftovers(d, text, prep)
                    if refine:
                        hits = [h for h in hits if svc._foreign_hit(d, text, h, prose)]
                    assert hits == [], (d.code, refine)
                    checked += 1
        assert checked > 1000
    finally:
        svc.close()


def test_lenient_bodies_are_found_with_look_alikes_and_separators(tmp_path, monkeypatch):
    """The lenient body of an identifier (one separator between characters, O for 0, l for 1) is found by the old
    check: the index names the dossier for the same texts, and not for another number."""
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    svc = Service(tmp_path / "home")
    svc._ci_mode = "off"
    try:
        f = tmp_path / "a"
        f.mkdir()
        (f / "n.txt").write_text("Letter about the lease.\n", encoding="utf-8")
        code = svc.add_dossier(f)["code"]
        svc.register(code, "PHONE", "0113 496 0628")
        svc.register(code, "IBAN", "GB82 WEST 1234 5698 7654 32")
        svc.register(code, "ACCOUNT_NUMBER", "71523093")
        d = svc._dossier(code)
        index = ci.CanaryIndex()
        index.refresh(d)
        for text in ("phone O113-496-O628 today", "phone 0ll3 4960628", "iban GB82 WEST l234 5698 7654 32 ok",
                     "iban GB82WESTl2345698765432", "account 7l523O93"):
            prep = prepare_scan(text)
            assert svc._leftovers(d, text, prep), text  # the old check finds it ...
            assert code in index.candidates(text, prep, False), text  # ... so the index names the dossier
        text = "phone 0113 496 0629"
        assert not svc._leftovers(d, text, prepare_scan(text))
        assert code not in index.candidates(text, prepare_scan(text), False)
    finally:
        svc.close()


def test_a_skipped_dossier_costs_no_scan(tmp_path, monkeypatch):
    """The point of the fix: with many dossiers, one read scans a few of them, not all."""
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    rng = random.Random(3)
    sc = _scenario(rng, 120)
    counts = {}
    for mode in ("on", "off"):
        svc = Service(tmp_path / f"home_{mode}")
        svc._ci_mode = mode
        calls = []
        real = Service._leftovers

        def counted(self, d, text, prep=None, _real=real, _calls=calls):
            _calls.append(d.code)
            return _real(self, d, text, prep)

        monkeypatch.setattr(Service, "_leftovers", counted)
        try:
            for item in sc:
                f = tmp_path / mode / item["name"]
                f.mkdir(parents=True)
                (f / "n.txt").write_text(item["text"] + "\n", encoding="utf-8")
                code = svc.add_dossier(f)["code"]
            calls.clear()
            ref = svc._dossier(code).documents()[0]
            svc.read_document(code, ref.id, 0)
            counts[mode] = len(calls)
        finally:
            monkeypatch.setattr(Service, "_leftovers", real)
            svc.close()
    assert counts["off"] >= 100
    assert counts["on"] <= 20


def test_a_change_made_by_another_process_is_seen_at_once(tmp_path, monkeypatch):
    """vault_log: another connection (process) registers a name; the next last check of this one replaces it."""
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    home = tmp_path / "home"
    svc = Service(home)
    svc._ci_mode = "on"
    try:
        codes = []
        for i in range(3):
            f = tmp_path / f"m{i}"
            f.mkdir()
            (f / "n.txt").write_text(f"Letter number {i} about the lease.\n", encoding="utf-8")
            codes.append(svc.add_dossier(f)["code"])
        assert "Zebulon" in svc.guard_output("Zebulon Quarrington called.", codes[2])
        with V.Registry(home) as other:
            other.get(codes[0]).register("PERSON", "Zebulon Quarrington")
        out = svc.guard_output("Zebulon Quarrington called.", codes[2])
        assert "Zebulon" not in out and "Quarrington" not in out
    finally:
        svc.close()


def test_a_change_of_an_older_version_is_seen_by_the_full_check(tmp_path, monkeypatch):
    """An older version writes no vault_log: the full check of every vault (at most every second, longer when it is
    slow) still sees it."""
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    home = tmp_path / "home"
    svc = Service(home)
    svc._ci_mode = "on"
    try:
        codes = []
        for i in range(3):
            f = tmp_path / f"m{i}"
            f.mkdir()
            (f / "n.txt").write_text(f"Letter number {i} about the lease.\n", encoding="utf-8")
            codes.append(svc.add_dossier(f)["code"])
        svc.guard_output("warm up", codes[2])
        with V.Registry(home) as other:
            d = other.get(codes[0])
            d._on_change = None  # an older version: no notice, no vault_log row
            d.register("PERSON", "Zebulon Quarrington")
        svc._ci_every = 0.0  # the next call makes the full check
        out = svc.guard_output("Zebulon Quarrington called.", codes[2])
        assert "Zebulon" not in out and "Quarrington" not in out
    finally:
        svc.close()


def test_the_epoch_follows_the_revisions(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    svc = Service(tmp_path / "home")
    svc._ci_mode = "on"
    try:
        f = tmp_path / "m"
        f.mkdir()
        (f / "n.txt").write_text("Letter about the lease.\n", encoding="utf-8")
        code = svc.add_dossier(f)["code"]
        e1 = svc._guard_epoch()
        assert svc._guard_epoch() == e1
        svc._dossier(code).journal("read_document", chars=3)  # a journal write is no revision
        assert svc._guard_epoch() == e1
        svc.register(code, "PERSON", "Quillon Ardway")
        e2 = svc._guard_epoch()
        assert e2 != e1 and svc._guard_epoch() == e2
        g = tmp_path / "n"
        g.mkdir()
        svc.add_dossier(g)  # a new dossier, even without a value
        assert svc._guard_epoch() != e2
    finally:
        svc.close()


def test_the_registry_list_grows_without_a_full_read(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    with V.Registry(tmp_path / "home") as reg:
        for i in range(5):
            f = tmp_path / f"m{i}"
            f.mkdir()
            reg.add_dossier(f)
        assert [d.code for d in reg.open_all()] == [f"DOSSIER_{i}" for i in range(1, 6)]
        queries = []
        real = reg._db.query

        def spy(sql, args=()):
            queries.append(sql)
            return real(sql, args)

        reg._db.query = spy
        f = tmp_path / "m9"
        f.mkdir()
        reg.add_dossier(f)
        assert [d.code for d in reg.open_all()][-1] == "DOSSIER_6"
        assert not any("ORDER BY num" in q and "WHERE" not in q for q in queries)
        reg.remove("DOSSIER_2")
        assert [d.num for d in reg.open_all()] == [1, 3, 4, 5, 6]


def test_windows_keeps_its_vaults_open(monkeypatch):
    """SQLite on Windows uses Win32 handles, not the 512 files of the C runtime: no parking over 128 vaults."""
    monkeypatch.setattr(V, "_pool_auto", [])
    monkeypatch.setattr(V.os, "name", "nt")
    assert V._vault_connections_max() == V.VAULT_CONNECTIONS_CAP


def _child(script: str, tmp_path: Path, soft: int, hard: int) -> subprocess.CompletedProcess:
    pre = textwrap.dedent(f"""
        import resource
        cur = resource.getrlimit(resource.RLIMIT_NOFILE)
        hard = {hard} if {hard} > 0 else cur[1]
        resource.setrlimit(resource.RLIMIT_NOFILE, ({soft}, hard))
    """)
    env = dict(os.environ, RAGBASE_SHIELD_KEYRING="0", RAGBASE_SHIELD_HOME=str(tmp_path / "home"),
               RAGBASE_SHIELD_NER="off")
    return subprocess.run([sys.executable, "-c", pre + textwrap.dedent(script)], capture_output=True, text=True,
                          env=env, timeout=300)


@pytest.mark.skipif(os.name != "posix", reason="resource limits: POSIX only")
def test_the_open_file_limit_is_raised_for_many_vaults(tmp_path):
    hard = resource.getrlimit(resource.RLIMIT_NOFILE)[1]
    if hard != resource.RLIM_INFINITY and hard < 2048:
        pytest.skip("hard open-file limit too low on this machine")
    run = _child(f"""
        import resource
        from pathlib import Path
        from ragbase_shield import vault as V
        base = Path({str(tmp_path)!r})
        with V.Registry(base / "home") as reg:
            for i in range(140):
                f = base / "c" / f"m{{i:03d}}"
                f.mkdir(parents=True)
                reg.add_dossier(f).register("PERSON", f"Quillon Ardway{{i}}")
            parked = sum(1 for d in reg._open.values() if d._db._conn is None)
            print(resource.getrlimit(resource.RLIMIT_NOFILE)[0], parked)
    """, tmp_path, 256, 0)
    assert run.returncode == 0, run.stderr[-2000:]
    soft, parked = map(int, run.stdout.split())
    assert soft > 256 and parked == 0


@pytest.mark.skipif(os.name != "posix", reason="resource limits: POSIX only")
def test_a_low_hard_limit_still_parks_the_vaults(tmp_path):
    run = _child(f"""
        from pathlib import Path
        from ragbase_shield import vault as V
        base = Path({str(tmp_path)!r})
        with V.Registry(base / "home") as reg:
            for i in range(90):
                f = base / "c" / f"m{{i:03d}}"
                f.mkdir(parents=True)
                reg.add_dossier(f).register("PERSON", f"Quillon Ardway{{i}}")
            assert all(len(d.all()) == 1 for d in reg.open_all())
            print(sum(1 for d in reg._open.values() if d._db._conn is None))
    """, tmp_path, 160, 160)
    assert run.returncode == 0, run.stderr[-2000:]
    assert int(run.stdout.strip()) > 0


@pytest.mark.skipif(os.name != "posix", reason="resource limits: POSIX only")
def test_the_frozen_runner_masks_many_one_file_dossiers(tmp_path):
    """The run that broke: evaluation/laptop/run_shield_files.py (unchanged since 0.4.4), one dossier per file,
    under the open-file limit of 0.4.4's failure scaled down (256 files: 0.4.4 stops near 80 dossiers)."""
    hard = resource.getrlimit(resource.RLIMIT_NOFILE)[1]
    if hard != resource.RLIM_INFINITY and hard < 1024:
        pytest.skip("hard open-file limit too low on this machine")
    import json

    rng = random.Random(7)
    sc = _scenario(rng, 130)
    set_dir = tmp_path / "bulkset"
    tasks = []
    for i, item in enumerate(sc):
        rel = f"t{i:04d}/t{i:04d}.txt"
        p = set_dir / "input" / rel
        p.parent.mkdir(parents=True)
        p.write_text(item["text"].replace("-\n", "- ") + "\n", encoding="utf-8")
        tasks.append({"task": f"t{i:04d}", "files": [rel]})
    (set_dir / "tasks.json").write_text(json.dumps(tasks), encoding="utf-8")
    out = tmp_path / "out"
    runner = REPO / "evaluation" / "laptop" / "run_shield_files.py"
    pre = "import resource,runpy,sys; resource.setrlimit(resource.RLIMIT_NOFILE, (256, resource.getrlimit(" \
          "resource.RLIMIT_NOFILE)[1])); sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
    env = {k: v for k, v in os.environ.items() if not k.startswith("RAGBASE_SHIELD_")}
    run = subprocess.run([sys.executable, "-c", pre, str(runner), "--set-dir", str(set_dir), "--out", str(out),
                          "--mode", "rules"], capture_output=True, text=True, env=env, timeout=600)
    assert run.returncode == 0, run.stderr[-3000:]
    rows = [json.loads(x) for x in (out / "runlog.jsonl").read_text().splitlines()]
    assert len(rows) == 130 and all(r["status"] == "ok" for r in rows), [r for r in rows if r["status"] != "ok"][:3]


def test_a_vault_that_cannot_open_still_fails_the_check_closed(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    home = tmp_path / "home"
    svc = Service(home)
    svc._ci_mode = "on"
    try:
        codes = []
        for i in range(2):
            f = tmp_path / f"m{i}"
            f.mkdir()
            (f / "n.txt").write_text("Letter from Quillon Ardway about the lease.\n", encoding="utf-8")
            codes.append(svc.add_dossier(f)["code"])
        svc.close()
        reg = V.Registry(home)
        uuid = reg._db.query("SELECT uuid FROM dossiers WHERE num=1")[0][0]
        reg.close()
        (home / V.VAULTS_DIR_NAME / f"{uuid}.db").unlink()
        svc = Service(home)
        svc._ci_mode = "on"
        with pytest.raises(ShieldError) as err:
            svc.guard_output("Quillon Ardway", codes[1])
        assert "DOSSIER_1" in str(err.value) and err.value.kind == "vault_error"
    finally:
        svc.close()


def test_a_parked_vault_changed_by_an_older_version_is_seen(tmp_path, monkeypatch):
    """Over the open-vault maximum a vault is parked; the full check reads the files of a parked vault (size, time)
    instead of opening it, and opens only the ones that changed."""
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    monkeypatch.setattr(V, "VAULT_CONNECTIONS_MAX", 2)
    home = tmp_path / "home"
    svc = Service(home)
    svc._ci_mode = "on"
    try:
        codes = []
        for i in range(6):
            f = tmp_path / f"m{i}"
            f.mkdir()
            (f / "n.txt").write_text(f"Letter number {i} about the lease.\n", encoding="utf-8")
            codes.append(svc.add_dossier(f)["code"])
        svc.guard_output("warm up", codes[5])
        parked = [c for c in codes[:5] if svc._dossier(c)._db._conn is None]
        assert parked
        first = svc._dossier(parked[0])
        assert not first._db.parked_changed()
        with V.Registry(home) as other:
            d = other.get(parked[0])
            d._on_change = None  # an older version: no vault_log row
            d.register("PERSON", "Zebulon Quarrington")
        assert first._db.parked_changed()
        svc._ci_every = 0.0
        out = svc.guard_output("Zebulon Quarrington called.", codes[5])
        assert "Zebulon" not in out and "Quarrington" not in out
    finally:
        svc.close()


def test_the_least_recently_used_vault_is_parked_first(tmp_path, monkeypatch):
    """The last check opens only the vaults it needs, so the vaults in use stay open: over the maximum, the vault
    used longest ago is parked (0.4.5 parked the most recently used one, made for a check that read every vault)."""
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setattr(V, "VAULT_CONNECTIONS_MAX", 3)
    with V.Registry(tmp_path / "home") as reg:
        ds = []
        for i in range(3):
            f = tmp_path / f"m{i}"
            f.mkdir()
            ds.append(reg.add_dossier(f))
        ds[0].all()  # used last: the vault of ds[1] is now the least recently used
        g = tmp_path / "m3"
        g.mkdir()
        ds.append(reg.add_dossier(g))
        assert ds[1]._db._conn is None
        assert all(d._db._conn is not None for d in (ds[0], ds[2], ds[3]))


def test_a_background_reading_with_the_index_gives_the_same_answers(tmp_path, monkeypatch):
    """A background reading (protect_folder) masks in its own thread with its own rules maskers: their state follows
    the skipped scans as the service's maskers do."""
    monkeypatch.setenv("RAGBASE_SHIELD_KEYRING", "0")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    sc = _scenario(random.Random(61), 14)
    results = []
    for mode in ("on", "off"):
        svc = Service(tmp_path / f"home_{mode}")
        svc._ci_mode = mode
        try:
            for item in sc[:10]:
                f = tmp_path / mode / item["name"]
                f.mkdir(parents=True)
                (f / "n.txt").write_text(item["text"] + "\n", encoding="utf-8")
                svc.add_dossier(f)
            big = tmp_path / mode / "big"
            big.mkdir()
            for k, item in enumerate(sc[10:]):
                (big / f"doc{k}.txt").write_text(item["text"] + "\n" + sc[k]["who"] + " signed.\n", encoding="utf-8")
            code = svc.protect_folder(big)["code"]
            assert svc.wait_reading(code, 120)
            got = []
            for ref in svc._dossier(code).documents():
                got.append(svc.read_document(code, ref.id, 0)["text"])
            got.append([x["masked_name"] for x in svc.list_documents(code)])
            got.append(svc.guard_output(sc[0]["who"] + " and " + sc[3]["mail"], code))
            results.append((got, _state(svc)))
        finally:
            svc.close()
    assert results[0][0] == results[1][0]
    assert results[0][1] == results[1][1]

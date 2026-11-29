"""Seeded checks of the last-check walk against its index-disabled path."""
import random
from collections import Counter
from contextlib import ExitStack
from unicodedata import normalize

import pytest

from ragbase_shield.canary_index import CanaryIndex, _CLS, _Q
from ragbase_shield.service import Service, _CanaryWalk


_NAMES = (
    ("PERSON", "Zévrik Łumvoss"),
    ("PERSON", "Vraßik D’Urquelt"),
    ("PERSON", "Névrik-Ozxel Qalvorn"),
    ("ORG", "Quélvoss"),
    ("ORG", "Zorßelt Łavrix Shipping Ltd"),
    ("ORG", "D'Uzvel-Qorx Trading Services"),
    ("EMAIL", "zavrel@example.invalid"),
    ("ACCOUNT_NUMBER", "71523093"),
)


@pytest.fixture
def services(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    balances = Counter()
    apply = CanaryIndex._apply

    def checked_apply(index, code, item, delta):
        key = (index, code, item)
        balances[key] += delta
        assert balances[key] >= 0, (code, item, delta)
        apply(index, code, item, delta)

    monkeypatch.setattr(CanaryIndex, "_apply", checked_apply)
    with ExitStack() as stack:
        full, indexed = (Service(tmp_path / "home") for _ in range(2))
        for svc in (full, indexed):
            stack.callback(svc.close)
        full._ci_mode, indexed._ci_mode = "off", "on"
        # Exercise notifications without letting a timed sweep hide a missed one.
        indexed._ci_every = float("inf")
        yield full, indexed


def _add(svc, folder, values):
    folder.mkdir(exist_ok=True)
    code = svc.add_dossier(folder)["code"]
    for kind, value in values:
        svc.register(code, kind, value)
    return code


def _hits(svc, text, primary_code):
    primary = svc.registry.get(primary_code) if primary_code else None
    prose = svc._prose_judge(text, primary) if primary else None
    walk = _CanaryWalk(svc, text, primary, refine=primary is not None)
    assert (walk.index is not None) == (svc._ci_mode == "on")
    visited, hits = [], {}
    try:
        for dossier in walk:
            visited.append(dossier.code)
            spans = svc._leftovers(dossier, text, walk.prep(text))
            if dossier is primary:
                spans = [s for s in spans if not svc._own_lower_word(dossier, text, s, prose)]
            elif primary is not None:
                spans = [s for s in spans if svc._foreign_hit(dossier, text, s, prose)]
            if spans:
                hits[dossier.code] = spans
    finally:
        walk.finish()
    return visited, hits


def _compare(services, text, primary_code):
    full, indexed = services
    text = normalize("NFC", text)
    all_codes, expected = _hits(full, text, primary_code)
    visited, actual = _hits(indexed, text, primary_code)
    context = (text, primary_code)
    assert len(visited) == len(set(visited)), context
    assert visited == [code for code in all_codes if code in visited], context
    assert expected.keys() <= set(visited), (context, expected.keys() - set(visited))
    assert actual == expected, context
    return visited, expected


def _assert_counts(index):
    # Reconstruct owner counts from the per-entity keys so clamped or dropped
    # negative counts cannot silently erase an owner that should still exist.
    owners = {}
    for code, entry in index.entries.items():
        base = Counter(item for _, items in entry.ents.values() for item in items)
        assert all(n >= 0 for n in entry.base.values())
        assert entry.base == base
        base.update(entry.dir_items)
        for item, count in base.items():
            owners.setdefault(item, Counter())[code] = count

    actual = {("x", key): counts for key, counts in index._exact.items()}
    actual.update({("h", key): counts for key, counts in index._handles.items()})
    actual.update({("b", key): counts for key, counts in index._bown.items()})

    def read_trie(node, path=()):
        for code, counts in node.get(None, {}).items():
            assert all(n >= 0 for n in counts)
            for kind, i in _CLS.items():
                if counts[i]:
                    actual.setdefault(("p", path, kind), Counter())[code] = counts[i]
        for token, child in node.items():
            if token is not None:
                read_trie(child, (*path, token))

    read_trie(index._trie)
    assert all(n > 0 for counts in actual.values() for n in counts.values())
    assert actual == owners
    assert index._hlen == Counter(map(len, index._handles))
    assert all(n >= 0 for n in (*index._hlen.values(), *index._qcount.values()))
    assert index._qcount == Counter(
        gram for body in index._bodies
        for gram in {body[i:i + _Q] for i in range(len(body) - _Q + 1)}
    )


def _probe(rng, values):
    fragments = []
    for value in rng.sample(values, rng.randint(1, 3)):
        word = rng.choice((value, value.split()[0], value.split()[-1]))
        word = rng.choice((word, word.lower(), word.upper(), word.swapcase()))
        fragments.append(rng.choice((word, f"zz{word}zz", f"@{word}", word.replace("’", "'"))))
    return rng.choice(("Le conseil a transmis ", "The board forwarded ", "")) + " / ".join(fragments)


@pytest.mark.parametrize("seed", [46, 20652])
def test_seeded_canary_walk(services, tmp_path, seed):
    full, indexed = services
    rng = random.Random(seed)
    codes, values = [], [value for _, value in _NAMES]
    for i in range(66):
        selected = [_NAMES[i % len(_NAMES)]] if i < len(_NAMES) else []
        # Unique invented values alongside shared fragments and distracting dossiers.
        suffix = "".join(rng.choices("bcdfgjklmnpqrvxz", k=6))
        selected.append(("ORG", f"Zavréł{suffix} Qorvex Ltd"))
        codes.append(_add(full, tmp_path / f"matter-{i}", selected))
        values.append(selected[-1][1])

    probes = values[:8] + ["zzQuélvosszz", "Zorßelt", "zorßelt", "Zor-\nßelt Łavrix Shipping"]
    probes.extend(["zzQuélvossTrading", "account 7l523O93", "https://www.linkedin.com/in/zavrel"])
    probes += [_probe(rng, values) for _ in range(48)]
    pruned = False
    for text in probes:
        for primary in (None, rng.choice(codes)):
            visited, _ = _compare(services, text, primary)
            pruned |= len(visited) < len(codes)
        _assert_counts(indexed._ci)
    assert pruned


def _delete_value(svc, code, entity_code):
    # The snapshot has no public API for deleting a single entity.
    dossier = svc.registry.get(code)
    with dossier._db.write() as db:
        before = dossier._rev_of(db)
        assert db.execute("DELETE FROM entities WHERE code=?", (entity_code,)).rowcount == 1
        after = dossier._bump(db)
    dossier._after_write(before, after)


def test_canary_walk_after_changes(services, tmp_path):
    full, indexed = services
    folder = tmp_path / "matter"
    old, added, replacement = "Quélvoss", "Vraßik Łurvex", "Zélquor Trading"
    code = _add(full, folder, [("ORG", old), ("ACCOUNT_NUMBER", "71523093")])
    primary = _add(indexed, tmp_path / "primary", [])
    text = f"{old}; {added}; {replacement}"

    def check(expected_codes, epoch=None):
        for context in (None, primary):
            _, hits = _compare(services, text, context)
            assert set(hits) == expected_codes
        _assert_counts(indexed._ci)
        current = indexed._guard_epoch()
        if epoch is not None:
            assert current != epoch
        assert indexed._guard_epoch() == current
        return current

    epoch = check({code})
    # Another service writes the new value. Check the reader before consulting its epoch.
    entity = full.register(code, "PERSON", added)["code"]
    account = full.register(code, "ACCOUNT_NUMBER", "71523098")["code"]
    epoch = check({code}, epoch)
    assert code in _compare(services, added, primary)[1]

    _delete_value(full, code, entity)
    _delete_value(full, code, account)
    epoch = check({code}, epoch)
    assert not _compare(services, added, primary)[1]
    assert code in _compare(services, "account 7l523O93", None)[1]

    assert full.add_dossier(folder, title="Renamed synthetic matter")["title_updated"]
    epoch = check({code}, epoch)

    full.remove_dossier(code)
    epoch = check(set(), epoch)
    assert code not in indexed._ci.entries

    # Install a different source folder at the old path and register it as a new dossier.
    folder.rename(tmp_path / "retired")
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    incoming.rename(folder)
    new_code = _add(full, folder, [("ORG", replacement)])
    assert new_code != code
    check({new_code}, epoch)
    assert not _compare(services, old, primary)[1]


def test_new_dossier_from_another_service_is_indexed_before_the_next_walk(services, tmp_path):
    full, indexed = services
    value = "Quélvoss"
    _, hits = _compare(services, value, None)
    assert not hits
    epoch = indexed._guard_epoch()

    code = _add(full, tmp_path / "matter", [("ORG", value)])
    # Cached document reads consult the epoch before they decide to walk again.
    current = indexed._guard_epoch()
    _, hits = _compare(services, value, None)
    assert set(hits) == {code}
    assert current != epoch

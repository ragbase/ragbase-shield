"""v0.4.5 (robust group): the 338-folder limit.

Before: every dossier opened in one process kept its SQLite connection (3 open files in WAL mode: the vault, its
"-wal" and its "-shm") until the process ended. With the usual limit of 1,024 open files, the 339th or 340th
``add_dossier`` of one process failed with "vault error". Now only a bounded number of vault connections stay
open; an unused one is closed (parked) and opened again on its next use.

Every folder, name and value below is invented for these tests.
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from ragbase_shield import vault as V


def _folders(tmp_path: Path, n: int) -> list[Path]:
    out = []
    for i in range(n):
        f = tmp_path / "clients" / f"matter-{i:03d}"
        f.mkdir(parents=True)
        (f / "note.txt").write_text(f"Invented note {i}.\n", encoding="utf-8")
        out.append(f)
    return out


def _open_vault_connections(reg: V.Registry) -> int:
    return sum(1 for d in reg._open.values() if d._db._conn is not None)


def test_open_vault_connections_stay_bounded(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "VAULT_CONNECTIONS_MAX", 4)
    with V.Registry(tmp_path / "home") as reg:
        dossiers = [reg.add_dossier(f) for f in _folders(tmp_path, 12)]
        assert len(dossiers) == 12
        assert _open_vault_connections(reg) <= 4
        for i, d in enumerate(dossiers):  # every dossier still works after it was parked
            d.register("PERSON", f"Quillon Ardway{i}")
        assert _open_vault_connections(reg) <= 4
        assert [len(d.all()) for d in dossiers] == [1] * 12
        assert dossiers[0].all()[0].value == "Quillon Ardway0"


def test_a_parked_vault_sees_writes_of_another_process(tmp_path, monkeypatch):
    """data_version starts again when a connection is opened again: the snapshot must still be rebuilt."""
    monkeypatch.setattr(V, "VAULT_CONNECTIONS_MAX", 1)
    folder_a, folder_b = _folders(tmp_path, 2)
    home = tmp_path / "home"
    with V.Registry(home) as reg, V.Registry(home) as other:
        a = reg.add_dossier(folder_a)
        a.register("PERSON", "Quillon Ardway")
        assert len(a.all()) == 1                 # snapshot taken
        reg.add_dossier(folder_b)                # parks the connection of a
        assert a._db._conn is None
        same = other.get(a.code)                 # "another process": its own connection to the same vault
        same.register("PERSON", "Morwenna Thistlecombe")
        values = sorted(e.value for e in a.all())  # a opens again here
        assert values == ["Morwenna Thistlecombe", "Quillon Ardway"]


def test_a_closed_vault_stays_closed_even_when_parked(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "VAULT_CONNECTIONS_MAX", 1)
    folder_a, folder_b = _folders(tmp_path, 2)
    with V.Registry(tmp_path / "home") as reg:
        a = reg.add_dossier(folder_a)
        reg.add_dossier(folder_b)
        assert a._db._conn is None
        a.close()
        with pytest.raises(sqlite3.ProgrammingError):
            a._db.query("SELECT 1")


def test_service_masks_and_guards_with_parked_vaults(tmp_path, monkeypatch):
    """The cross-dossier canary still sees every dossier when most vault connections are parked."""
    from ragbase_shield.service import Service

    monkeypatch.setattr(V, "VAULT_CONNECTIONS_MAX", 2)
    svc = Service(tmp_path / "home")
    try:
        codes = []
        for i, f in enumerate(_folders(tmp_path, 6)):
            (f / "note.txt").write_text(f"Letter from Mr Quillon Ardway{chr(65 + i)} about the lease.\n",
                                        encoding="utf-8")
            codes.append(svc.add_dossier(f)["code"])
        for code in codes:
            d = svc._dossier(code)
            ref = d.documents(include_unsupported=True)[0]
            text = svc.read_document(code, ref.id, 0)["text"]
            assert "Ardway" not in text
        assert _open_vault_connections(svc.registry) <= 2
    finally:
        svc.close()


def test_many_dossiers_under_a_low_open_file_limit(tmp_path):
    """One process, a low open-file limit, more dossiers than 0.4.4 could open under it."""
    if os.name != "posix":
        pytest.skip("resource limits: POSIX only")
    script = textwrap.dedent(f"""
        import os, resource, sys
        from pathlib import Path
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        resource.setrlimit(resource.RLIMIT_NOFILE, (min(160, hard), hard))
        from ragbase_shield import vault as V
        base = Path({str(tmp_path)!r})
        with V.Registry(base / "home") as reg:
            for i in range(90):
                f = base / "c" / f"m{{i:03d}}"
                f.mkdir(parents=True)
                d = reg.add_dossier(f)
                d.register("PERSON", f"Quillon Ardway{{i}}")
            assert all(len(d.all()) == 1 for d in reg.list())
        print("OK")
    """)
    env = dict(os.environ, RAGBASE_SHIELD_KEYRING="0", RAGBASE_SHIELD_HOME=str(tmp_path / "home"))
    run = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, env=env, timeout=120)
    assert run.returncode == 0 and run.stdout.strip() == "OK", run.stderr[-2000:]

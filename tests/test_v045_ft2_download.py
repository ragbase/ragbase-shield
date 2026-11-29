"""0.4.5: ``ner download`` fetches the fine-tuned English member of Précis (``knowledgator_base_ft2``) from its
published release and checks every file (size and SHA-256) before the snapshot folder appears. No network: the
download is a fake ``urlopen`` (the suite blocks sockets)."""

from __future__ import annotations

import dataclasses
import hashlib
import io
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from ragbase_shield.engine import ner as nr
from ragbase_shield.engine import ner_en as ne
from ragbase_shield.engine import release_download as rd

KEY = "knowledgator_base_ft2"
REAL = nr.MODELS[KEY]
TEST_URL = rd.RELEASE_PREFIX + "gliner-test-0000"  # never fetched: urlopen is a fake


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


FILES = {"gliner_config.json": b'{"model_name": "test"}', "pytorch_model.bin": b"\x01weights\x02" * 100,
         "tokenizer.json": b'{"tok": 1}'}


def _spec(files: dict[str, bytes] = FILES) -> nr.ModelSpec:
    rev = _sha(files["pytorch_model.bin"])[:40]
    return dataclasses.replace(REAL, revision=rev, url=TEST_URL,
                               files=tuple((n, len(b), _sha(b)) for n, b in files.items()))


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def _serve(monkeypatch, served: dict[str, bytes], calls: list[str] | None = None):
    def fake_urlopen(req, timeout=None, context=None):
        url = req.full_url if isinstance(req, urllib.request.Request) else str(req)
        assert url.startswith(TEST_URL + "/")
        name = url.rsplit("/", 1)[1]
        if calls is not None:
            calls.append(name)
        if name not in served:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        return _Resp(served[name])

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)


def _snap(root: Path, spec: nr.ModelSpec) -> Path:
    return root / "models--ragbase-local--gliner-pii-base-ft-r3" / "snapshots" / spec.revision


def _leftovers(root: Path) -> list[Path]:
    snaps = root / "models--ragbase-local--gliner-pii-base-ft-r3" / "snapshots"
    return [p for p in snaps.iterdir() if p.name.startswith(".")] if snaps.is_dir() else []


def test_the_published_spec_names_the_measured_weights_and_every_file():
    files = {n: (size, sha) for n, size, sha in REAL.files}
    assert set(files) == {"added_tokens.json", "gliner_config.json", "pytorch_model.bin", "special_tokens_map.json",
                          "spm.model", "tokenizer.json", "tokenizer_config.json"}
    weights_sha = files["pytorch_model.bin"][1]
    assert weights_sha == "2c451d6e3f1c479a65daeeca6da19baf31f99297653d41440a2d573f18bb60ac"
    assert REAL.revision == weights_sha[:40]  # the revision of the measured snapshot
    assert REAL.repo == "ragbase-local/gliner-pii-base-ft-r3"
    assert REAL.url == ("https://github.com/ragbase/ragbase-shield-models/releases/download/"
                        "gliner-pii-base-ft2-2c451d6e")
    assert all(len(sha) == 64 and size > 0 for size, sha in files.values())
    assert "CC BY 4.0" in REAL.licence and "Ai4Privacy" in REAL.licence
    # the default download is the English set that the benchmark measures
    assert KEY in nr.PRECIS_KEYS and "knowledgator_base" not in nr.PRECIS_KEYS
    assert nr._download_keys("english") == (KEY, "urchade")
    assert nr._download_keys(KEY) == (KEY,)
    assert nr._download_keys("knowledgator_base") == ("knowledgator_base",)
    assert ne.CANDIDATES["knowledgator_ft2"].model_key == KEY


def test_download_writes_the_checked_files_in_the_cache_layout(tmp_path, monkeypatch):
    spec = _spec()
    monkeypatch.setitem(nr.MODELS, KEY, spec)
    _serve(monkeypatch, FILES)
    lines: list[str] = []
    out = nr.download_model(KEY, models_dir_path=tmp_path, log_fn=lines.append)
    snap = _snap(tmp_path, spec)
    assert out == [snap]
    assert {p.name: p.read_bytes() for p in snap.iterdir()} == FILES
    ref = tmp_path / "models--ragbase-local--gliner-pii-base-ft-r3" / "refs" / "main"
    assert ref.read_text(encoding="utf-8") == spec.revision
    assert _leftovers(tmp_path) == []
    assert sum("SHA-256 ok" in line for line in lines) == len(FILES)
    assert nr.check_files(spec, snap) == []


def test_a_file_that_differs_installs_nothing(tmp_path, monkeypatch):
    spec = _spec()
    monkeypatch.setitem(nr.MODELS, KEY, spec)
    served = dict(FILES, **{"tokenizer.json": b'{"tok": 2}'})  # same size, other bytes
    _serve(monkeypatch, served)
    with pytest.raises(RuntimeError, match="tokenizer.json differs from the published file"):
        nr.download_model(KEY, models_dir_path=tmp_path, log_fn=lambda _l: None)
    assert not _snap(tmp_path, spec).exists() and _leftovers(tmp_path) == []


def test_a_longer_or_shorter_file_installs_nothing(tmp_path, monkeypatch):
    spec = _spec()
    monkeypatch.setitem(nr.MODELS, KEY, spec)
    for bad in (FILES["pytorch_model.bin"] + b"x", FILES["pytorch_model.bin"][:-1]):
        _serve(monkeypatch, dict(FILES, **{"pytorch_model.bin": bad}))
        with pytest.raises(RuntimeError, match="pytorch_model.bin differs"):
            nr.download_model(KEY, models_dir_path=tmp_path, log_fn=lambda _l: None)
        assert not _snap(tmp_path, spec).exists() and _leftovers(tmp_path) == []


def test_a_network_error_installs_nothing(tmp_path, monkeypatch):
    spec = _spec()
    monkeypatch.setitem(nr.MODELS, KEY, spec)
    _serve(monkeypatch, {n: b for n, b in FILES.items() if n != "tokenizer.json"})  # 404 on one file
    with pytest.raises(RuntimeError, match="the download failed"):
        nr.download_model(KEY, models_dir_path=tmp_path, log_fn=lambda _l: None)
    assert not _snap(tmp_path, spec).exists() and _leftovers(tmp_path) == []


def test_right_files_on_disk_are_kept_and_wrong_ones_are_fetched_again(tmp_path, monkeypatch):
    spec = _spec()
    monkeypatch.setitem(nr.MODELS, KEY, spec)
    calls: list[str] = []
    _serve(monkeypatch, FILES, calls)
    nr.download_model(KEY, models_dir_path=tmp_path, log_fn=lambda _l: None)
    assert len(calls) == len(FILES)
    calls.clear()
    nr.download_model(KEY, models_dir_path=tmp_path, log_fn=lambda _l: None)
    assert calls == []  # present and right: no network
    snap = _snap(tmp_path, spec)
    (snap / "tokenizer.json").write_bytes(b'{"tok": 9}')  # same size, other bytes
    lines: list[str] = []
    nr.download_model(KEY, models_dir_path=tmp_path, log_fn=lines.append)
    assert len(calls) == len(FILES) and any("differ from the published files" in line for line in lines)
    assert nr.check_files(spec, snap) == []
    calls.clear()
    nr.download_model(KEY, models_dir_path=tmp_path, force=True, log_fn=lambda _l: None)
    assert len(calls) == len(FILES)
    assert nr.download_model(KEY, models_dir_path=tmp_path / "other", dry_run=True, log_fn=lambda _l: None) == []
    assert not (tmp_path / "other").exists()


def test_the_downloaded_fine_tune_takes_the_place_of_the_base_member(tmp_path, monkeypatch):
    spec = _spec()
    monkeypatch.setitem(nr.MODELS, KEY, spec)
    _serve(monkeypatch, FILES)
    monkeypatch.setenv("RAGBASE_SHIELD_MODELS_DIR", str(tmp_path))
    monkeypatch.setattr(nr, "_importable", lambda name: True)
    nr.download_model(KEY, models_dir_path=tmp_path, log_fn=lambda _l: None)
    urchade = tmp_path / ("models--" + nr.MODELS["urchade"].repo.replace("/", "--")) / "snapshots" / \
        nr.MODELS["urchade"].revision
    urchade.mkdir(parents=True)
    (urchade / "gliner_config.json").write_text("{}", encoding="utf-8")
    (urchade / "pytorch_model.bin").write_bytes(b"\0")
    assert [m.key for m in ne.active_members()] == ["knowledgator_ft2", "urchade_noplace"]
    assert ne.installed()  # the base member is not needed on disk


def test_check_files_names_missing_and_wrong_files(tmp_path):
    spec = _spec()
    snap = tmp_path / "s"
    snap.mkdir()
    (snap / "gliner_config.json").write_bytes(FILES["gliner_config.json"])
    (snap / "pytorch_model.bin").write_bytes(b"\0" * len(FILES["pytorch_model.bin"]))
    assert nr.check_files(spec, snap) == ["pytorch_model.bin", "tokenizer.json"]
    assert nr.check_files(spec, snap, hashes=False) == ["tokenizer.json"]


def test_every_model_of_the_default_download_is_pinned_to_the_measured_commit():
    # the English benchmark measures these exact snapshots (look 2 freeze): a download must give the same ones
    want = {"fastino": "1cb4166094dc58fa8d836429f060d6c95f62b495",
            "knowledgator_base_ft2": "2c451d6e3f1c479a65daeeca6da19baf31f99297",
            "urchade": "1fcf13e85f4eef5394e1fcd406cf2ca9ea82351d"}
    assert {k: nr.MODELS[k].revision for k in nr.PRECIS_KEYS} == want
    assert nr.MODELS["urchade"].extra_revisions == ("a0484667b22365f84929a935b5e50a51f71f159d",)

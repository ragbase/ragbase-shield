"""Integration review regressions. Model finds, identifiers and cache contents are synthetic."""

import hashlib
import io
import sys
from types import SimpleNamespace

import pytest

from ragbase_shield.engine import Masker, MemoryStore, merge, ner, ner_en


def _mask_en(text, monkeypatch, *, surface=None, kind=None, label=None, votes=()):
    if surface is not None:
        def run(model_text):
            start = model_text.index(surface)
            return [ner_en.EnSpan(start, start + len(surface), kind, label, 0.99, frozenset(votes))]

        monkeypatch.setattr(ner_en, "installed", lambda: True)
        monkeypatch.setattr(ner_en, "load_ensemble", lambda: SimpleNamespace(name="en:fake", run=run))
    return Masker(MemoryStore(locale="en"), locale="en", language="en",
                  use_ner=surface is not None).mask(text).text


@pytest.mark.parametrize("label", ["account number:", "account no. is", "acct -", "account #"])
def test_R1_account_with_digit_grouping_remains_private(monkeypatch, label):
    value = "982,764"
    result = _mask_en(f"Private {label} {value}.", monkeypatch,
                      surface=value, kind="ACCOUNT_NUMBER", label="fake:account number", votes=("a", "b"))
    assert value not in result


@pytest.mark.parametrize("prefix,suffix", [("Account number: ¥", ""), ("Account # ", " JPY"),
                                           ("Acct: ", " francs"), ("Account no. ", " ₹")])
def test_R1_currency_keeps_a_grouped_amount_readable(monkeypatch, prefix, suffix):
    value = "982,764"
    result = _mask_en(f"{prefix}{value}{suffix}.", monkeypatch, surface=value,
                      kind="ACCOUNT_NUMBER", label="fake:account number", votes=("a", "b"))
    assert value in result


def test_R2_private_application_numbers_before_related_case_remain_private(monkeypatch):
    text = "The applicant filed application no. 273994/08 and 834729/09, Keldamere v. Darnovia is the related case."
    result = _mask_en(text, monkeypatch)
    assert all(value not in result for value in ("273994/08", "834729/09"))


@pytest.mark.parametrize("label", ["ZIPs", "ZIP codes", "postcodes", "post codes", "postal codes"])
def test_R3_explicit_zip_list_remains_private(monkeypatch, label):
    values = "99273, 99416, 99428, 99437, 99447, 99453, 99464 and 99475"
    result = _mask_en(f"The recipients supplied {label} separately: {values}.", monkeypatch,
                      surface=values, kind="ADDRESS", label="fake:full address", votes=("a", "b"))
    assert label in result
    assert all(value not in result for value in values.replace(",", "").split() if value != "and")


@pytest.mark.parametrize("label", ["passcode", "pass code", "PIN", "password", "access code", "security code",
                                   "verification code", "one-time code", "OTP"])
def test_R4_high_confidence_labelled_passcode_remains_private(monkeypatch, label):
    value = "963275"
    result = _mask_en(f"Please enter {label} {value} to open the private file.", monkeypatch,
                      surface=value, kind="ID_CODE", label="fake:identity card number", votes=("a",))
    assert value not in result


def test_R5_confirmed_payee_with_dictionary_words_remains_private(monkeypatch):
    payee = "Bramble Lantern"
    result = _mask_en(f"We paid {payee} yesterday.", monkeypatch,
                      surface=payee, kind="ORG", label="fake:organization", votes=("a", "b"))
    assert payee not in result


def _cached_snapshot(root, spec, revision):
    snap = root / ("models--" + spec.repo.replace("/", "--")) / "snapshots" / revision
    snap.mkdir(parents=True)
    (snap / spec.config[0]).write_text("{}", encoding="utf-8")
    (snap / spec.weights[0]).write_bytes(b"synthetic weights")
    return snap


def test_R6_download_selects_pinned_multilingual_model(tmp_path, monkeypatch):
    spec = ner.MODELS["fastino"]
    old = _cached_snapshot(tmp_path, spec, "1" * 40)
    monkeypatch.setattr(ner, "_importable", lambda _name: True)
    monkeypatch.setenv("RAGBASE_SHIELD_MODELS_DIR", str(tmp_path))
    monkeypatch.setitem(sys.modules, "huggingface_hub", SimpleNamespace(
        snapshot_download=lambda _repo, **kw: _cached_snapshot(tmp_path, spec, kw["revision"])))
    assert ner.snapshot_dir(spec) == old
    installed, = ner.download_model("fastino", models_dir_path=tmp_path, log_fn=lambda _line: None)
    assert installed == old.with_name(spec.revision)
    assert ner.snapshot_dir(spec) == installed


def test_R7_english_set_rejects_incomplete_release_snapshot(tmp_path, monkeypatch):
    spec = ner.MODELS["knowledgator_base_ft2"]
    _cached_snapshot(tmp_path, spec, spec.revision)
    monkeypatch.setattr(ner, "_cache_roots", lambda: [tmp_path])
    assert ner_en._snapshot(spec.key) is None


def test_R8_failed_publish_keeps_previous_snapshot(tmp_path, monkeypatch):
    from ragbase_shield.engine import release_download as download

    final = tmp_path / "snapshot"
    final.mkdir()
    old_file = final / "weights.bin"
    old_file.write_bytes(b"previous snapshot")
    new = b"replacement snapshot"
    monkeypatch.setattr(download, "_urlopen", lambda *args, **kwargs: io.BytesIO(new))

    def fail_replace(*_args):
        raise OSError("synthetic publication failure")

    monkeypatch.setattr(download.os, "replace", fail_replace)
    with pytest.raises(RuntimeError, match="publication failure"):
        download.fetch_release(download.RELEASE_PREFIX + "test-release",
                               [("weights.bin", len(new), hashlib.sha256(new).hexdigest())],
                               final, key="test", user_agent="test", log_fn=lambda _line: None)
    assert old_file.is_file()
    assert old_file.read_bytes() == b"previous snapshot"
    assert list(tmp_path.iterdir()) == [final]


def test_R9_postcode_piece_evidence_does_not_rescan_all_pieces(monkeypatch):
    count = 128
    text = " — ".join(["ZZ9"] * count + ["q"])
    original = merge._address_marks
    calls = 0

    def count_marks(surface):
        nonlocal calls
        calls += 1
        return original(surface)

    monkeypatch.setattr(merge, "_address_marks", count_marks)
    merge._split_model_addresses(text, [(0, len(text), "ADDRESS", "fake:full address", 0.99)], {}, set())
    assert calls <= 2 * count


def test_R10_tls_setup_failure_leaves_no_staging_directory(tmp_path, monkeypatch):
    from ragbase_shield.engine import release_download as download

    def fail_tls():
        raise OSError("synthetic TLS setup failure")

    monkeypatch.setattr(download, "tls_context", fail_tls)
    with pytest.raises(RuntimeError, match=r"the download failed .*TLS setup failure.* Nothing was installed"):
        download.fetch_release(download.RELEASE_PREFIX + "test-release", (), tmp_path / "snapshot",
                               key="test", user_agent="test", log_fn=lambda _line: None)
    assert list(tmp_path.iterdir()) == []


def test_R11_release_does_not_follow_redirect_to_http(tmp_path, monkeypatch):
    from email.message import Message
    from urllib.response import addinfourl

    from ragbase_shield.engine import release_download as download

    payload = b"synthetic weights"
    requests = []

    def response(req, status, body=b"", location=None):
        requests.append(req.full_url)
        headers = Message()
        if location is not None:
            headers["Location"] = location
        result = addinfourl(io.BytesIO(body), headers, req.full_url, status)
        result.msg = "Found" if location is not None else "OK"
        return result

    def https_open(_handler, req):
        return response(req, 302, location="http://release-test.example/weights.bin")

    def http_open(_handler, req):
        return response(req, 200, body=payload)

    monkeypatch.setattr(download.urllib.request.HTTPSHandler, "https_open", https_open)
    monkeypatch.setattr(download.urllib.request.HTTPHandler, "http_open", http_open)
    with pytest.raises(RuntimeError):
        download.fetch_release(download.RELEASE_PREFIX + "test-release",
                               [("weights.bin", len(payload), hashlib.sha256(payload).hexdigest())],
                               tmp_path / "snapshot", key="test", user_agent="test", log_fn=lambda _line: None)
    assert len(requests) == 1


@pytest.mark.parametrize("name", [r"..\outside.bin", r"sub\weights.bin", "sub/weights.bin",
                                  "C:weights.bin", ".cache", ".", "..", ""])
def test_R12_release_rejects_unsafe_manifest_names(tmp_path, monkeypatch, name):
    from ragbase_shield.engine import release_download as download

    monkeypatch.setattr(download, "_urlopen", lambda *args, **kwargs: io.BytesIO(b"x"))

    with pytest.raises(RuntimeError, match="refused file name"):
        download.fetch_release(download.RELEASE_PREFIX + "test-release",
                               [(name, 1, hashlib.sha256(b"x").hexdigest())],
                               tmp_path / "snapshot", key="test", user_agent="test", log_fn=lambda _line: None)


@pytest.mark.parametrize("choice", ["english", "precis", "all"])
def test_R13_download_includes_the_members_selected_with_local_variants_off(monkeypatch, choice):
    monkeypatch.setenv("RAGBASE_SHIELD_NER_EN_LOCAL", "off")
    required = {member.model_key for member in ner_en.active_members()}
    keys = ner._download_keys(choice)
    assert required.issubset(keys)
    assert "knowledgator_base_ft2" not in keys

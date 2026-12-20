"""Fail closed on every surface, and the paid AWS Marketplace container (packaging/aws-marketplace). Synthetic data.

1. MCP tools, service and CLI: an engine, vault or service failure gives a code-only error, never raw text.
2. AWS License Manager entitlement (entitlement.py): any missing setting, denied, expired or malformed licence and
   any API error stops the job before its first S3 request; there is no bypass setting.
3. S3 batch (shield_batch.py), with stand-ins for S3, KMS and License Manager and the real engine: end-to-end
   round trip (masked outputs, separate encrypted vault, restore with the standard import), and every failure path
   writes no unprotected output.
4. Logs: one JSON object per line, fixed fields, never a name, an IBAN, an e-mail address, an object key or an
   exception message, also on a crash.
5. Image: one Dockerfile, default target unchanged (MCP), AWS target adds batch with a hashed boto3 lock.
6. CloudFormation template: private subnets, no public IP, VPC endpoints, private SSE-KMS buckets, KMS rotation,
   least-privilege roles, hardened Fargate container.
7. The new documents: no dash, no over-claim, no headcount, no city or practice-area story, unified messaging.

The stand-ins make no network call (tests/conftest.py blocks sockets) and need no AWS SDK.
"""
from __future__ import annotations

import ast
import hashlib
import io
import json
import logging
import os
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import pytest

from ragbase_shield import cli, mcp_server, service
from ragbase_shield.engine.masker import Masker
from ragbase_shield.service import Service, ShieldError
from ragbase_shield.vault import Registry, VaultError

ROOT = Path(__file__).resolve().parents[1]
AWS_DIR = ROOT / "packaging" / "aws-marketplace"
if str(AWS_DIR) not in sys.path:
    sys.path.insert(0, str(AWS_DIR))

import entitlement as ent  # noqa: E402
import entrypoint  # noqa: E402
import shield_batch as sb  # noqa: E402

TEMPLATE = AWS_DIR / "cloudformation" / "shield-batch-fargate.yaml"
DOCS_DIR = AWS_DIR / "docs"
NEW_DOCS = ("CUSTOMER_DEPLOYED_FTR_PACK.md", "PAID_SKU_AND_SCMP_SPEC.md", "AWS_FRANCE_BLOG_ABSTRACT.md",
            "PUBLIC_REPO_LEAK_AUDIT.md", "V047_RELEASE_CHECKLIST.md")
UNIFIED_MESSAGE = ("Pseudonymise inside your perimeter before Amazon Bedrock, on the workstation or in your AWS "
                   "account; the re-identification vault never leaves you.")

# ------------------------------------------------------------------------------------------ synthetic data

OWNER = "111122223333"
REGION = "eu-west-3"
OUTPUT_KEY = f"arn:aws:kms:{REGION}:{OWNER}:key/0f1e2d3c-4b5a-4978-8a9b-acbdcedf0102"
VAULT_KEY = f"arn:aws:kms:{REGION}:{OWNER}:key/9a8b7c6d-5e4f-4a3b-8c1d-0e1f2a3b4c5d"
BUCKETS = {"in": "shield-test-input-7f3a", "out": "shield-test-output-7f3a", "vault": "shield-test-vault-7f3a"}
JOB = "job-test-0001"
SKU = "4c1d7e2a-9b3f-4e8a-a6d2-5f0b1c3e7a90"
MATTER = "incoming/Quernardec c. Orbaline/"

DOC_ASSIGNATION = (
    "ASSIGNATION DEVANT LE TRIBUNAL JUDICIAIRE\n\n"
    "À la requête de Madame Maëlys QUERNARDEC, née le 14 mars 1981, demeurant 12 rue des Hortensias, "
    "44000 Nantes, courriel maelys.quernardec@courriel-exemple.fr, téléphone 06 12 34 56 78.\n\n"
    "CONTRE la société ORBALINE TRANSPORTS SAS, représentée par son président, Monsieur Théodore VASSELIN.\n\n"
    "Mme Quernardec demande le remboursement des sommes versées sur le compte IBAN "
    "FR76 3000 6000 0112 3456 7890 189.\n")
DOC_CONCLUSIONS = ("CONCLUSIONS POUR MADAME MAËLYS QUERNARDEC",
                   "La société ORBALINE TRANSPORTS SAS conteste devoir la somme réclamée par Mme Quernardec.",
                   "M. Vasselin a reconnu le paiement par courriel du 3 février 2026.")
DOC_ECHANGE = ("# Échange de courriels\n\nDe : Théodore Vasselin <t.vasselin@orbaline-transports.fr>\n"
               "À : Maëlys Quernardec <maelys.quernardec@courriel-exemple.fr>\n\n"
               "Bonjour Madame Quernardec, nous confirmons le virement vers FR76 3000 6000 0112 3456 7890 189.\n")

#: Values that must never leave the job unmasked (outputs, logs, manifest, object keys).
SECRETS = ("QUERNARDEC", "Quernardec", "Maëlys", "MAËLYS", "ORBALINE", "Orbaline", "VASSELIN", "Vasselin",
           "Théodore", "FR76 3000 6000 0112 3456 7890 189", "FR7630006000011234567890189", "maelys.quernardec",
           "t.vasselin", "Hortensias", "06 12 34 56 78")
#: Parts of the object keys: client names in folder and file names must never reach a log or the output bucket.
KEY_PARTS = ("Quernardec c. Orbaline", "Assignation Quernardec", "Conclusions Quernardec", "Échange Vasselin")
#: An AWS-style error message that names a key and a person: it must never be written anywhere.
LEAKY_MESSAGE = ("Access denied to incoming/Quernardec c. Orbaline/Conclusions Quernardec.docx for "
                 "Maëlys QUERNARDEC, IBAN FR76 3000 6000 0112 3456 7890 189")


def _docx(paragraphs) -> bytes:
    from docx import Document

    d = Document()
    for p in paragraphs:
        d.add_paragraph(p)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _scanned_pdf() -> bytes:
    from pypdf import PdfWriter

    w = PdfWriter()
    w.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def matter_files() -> dict[str, bytes]:
    return {
        MATTER + "Assignation Quernardec.txt": DOC_ASSIGNATION.encode("utf-8"),
        MATTER + "Conclusions Quernardec.docx": _docx(DOC_CONCLUSIONS),
        MATTER + "notes/Échange Vasselin.md": DOC_ECHANGE.encode("utf-8"),
    }


# ------------------------------------------------------------------------------------------ AWS stand-ins

class FakeClientError(Exception):
    """The shape of botocore's ClientError (``.response["Error"]["Code"]``). The message names a key and a
    person on purpose, as a real AWS message can: it must never reach a log."""

    def __init__(self, code: str, message: str = LEAKY_MESSAGE):
        super().__init__(f"An error occurred ({code}): {message}")
        self.response = {"Error": {"Code": code, "Message": message}}


class FakeBody:
    def __init__(self, data: bytes):
        self._f = io.BytesIO(data)

    def read(self, n: int = -1) -> bytes:
        return self._f.read(n)

    def close(self) -> None:
        self._f.close()


class FakeS3:
    """In-memory S3 with the checks the batch relies on: bucket owner, If-Match, If-None-Match, pagination."""

    def __init__(self, owner: str = OWNER, page_size: int = 1000):
        self.owner = owner
        self.page_size = page_size
        self.objects: dict[tuple[str, str], dict] = {}
        self.calls: list[tuple[str, str, str]] = []
        self.fail: dict[str, Callable[[dict], Optional[Exception]]] = {}
        self.size_lie: dict[str, int] = {}

    def add(self, bucket: str, key: str, body: bytes) -> None:
        self.objects[(bucket, key)] = {"Body": body, "ETag": '"%s"' % hashlib.md5(body).hexdigest(), "params": {}}

    def _check(self, op: str, kw: dict) -> None:
        self.calls.append((op, kw.get("Bucket", ""), kw.get("Key", kw.get("Prefix", ""))))
        if kw.get("ExpectedBucketOwner") != self.owner:
            raise FakeClientError("AccessDenied")
        hook = self.fail.get(op)
        if hook is not None:
            exc = hook(kw)
            if exc is not None:
                raise exc

    def list_objects_v2(self, **kw):
        self._check("list", kw)
        keys = sorted(k for (b, k) in self.objects if b == kw["Bucket"] and k.startswith(kw.get("Prefix", "")))
        start = int(kw.get("ContinuationToken") or 0)
        page = keys[start:start + min(self.page_size, kw.get("MaxKeys", 1000))]
        out = {"Contents": [{"Key": k, "Size": self.size_lie.get(k, len(self.objects[(kw["Bucket"], k)]["Body"])),
                             "ETag": self.objects[(kw["Bucket"], k)]["ETag"]} for k in page],
               "IsTruncated": start + len(page) < len(keys)}
        if out["IsTruncated"]:
            out["NextContinuationToken"] = str(start + len(page))
        return out

    def get_object(self, **kw):
        self._check("get", kw)
        obj = self.objects.get((kw["Bucket"], kw["Key"]))
        if obj is None:
            raise FakeClientError("NoSuchKey")
        if kw.get("IfMatch") and kw["IfMatch"] != obj["ETag"]:
            raise FakeClientError("PreconditionFailed")
        return {"Body": FakeBody(obj["Body"]), "ETag": obj["ETag"]}

    def put_object(self, **kw):
        self._check("put", kw)
        where = (kw["Bucket"], kw["Key"])
        if kw.get("IfNoneMatch") == "*" and where in self.objects:
            raise FakeClientError("PreconditionFailed")
        body = kw["Body"] if isinstance(kw["Body"], bytes) else kw["Body"].read()
        self.objects[where] = {"Body": body, "ETag": '"%s"' % hashlib.md5(body).hexdigest(),
                               "params": {k: v for k, v in kw.items() if k != "Body"}}
        return {"ETag": self.objects[where]["ETag"]}

    def written(self, bucket: str) -> dict[str, dict]:
        return {k: v for (b, k), v in self.objects.items() if b == bucket}

    def ops(self, op: str) -> list[tuple[str, str, str]]:
        return [c for c in self.calls if c[0] == op]


class FakeKMS:
    def __init__(self):
        self.calls: list[tuple[str, Optional[str], dict]] = []
        self.fail: Optional[Exception] = None
        self.key_id_override: Optional[str] = None
        self._blobs: dict[bytes, tuple[str, dict, bytes]] = {}

    def encrypt(self, **kw):
        self.calls.append(("encrypt", kw.get("KeyId"), dict(kw.get("EncryptionContext") or {})))
        if self.fail is not None:
            raise self.fail
        blob = b"fake-kms:" + secrets.token_hex(16).encode("ascii")
        self._blobs[blob] = (kw["KeyId"], dict(kw["EncryptionContext"]), kw["Plaintext"])
        return {"CiphertextBlob": blob, "KeyId": self.key_id_override or kw["KeyId"]}

    def decrypt(self, CiphertextBlob: bytes, EncryptionContext: dict, KeyId: Optional[str] = None):  # noqa: N803
        key, context, plaintext = self._blobs[CiphertextBlob]
        if context != EncryptionContext or (KeyId is not None and KeyId != key):
            raise FakeClientError("InvalidCiphertextException")
        return {"Plaintext": plaintext, "KeyId": key}


class FakeClock:
    """A clock that moves ``step`` forward at each call (for the licence expiry paths)."""

    def __init__(self, step: timedelta = timedelta(0)):
        self.now = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)
        self.step = step

    def __call__(self) -> datetime:
        current = self.now
        self.now += self.step
        return current


class FakeLicenseManager:
    def __init__(self, clock: Optional[Callable[[], datetime]] = None, *, valid_for=timedelta(hours=1)):
        self.clock = clock
        self.valid_for = valid_for
        self.checkouts: list[dict] = []
        self.extensions: list[dict] = []
        self.checkins: list[dict] = []
        self.checkout_error: Optional[Exception] = None
        self.extend_error: Optional[Exception] = None
        self.checkin_error: Optional[Exception] = None
        self.answer: Optional[Any] = None

    def _now(self) -> datetime:
        return self.clock.now if isinstance(self.clock, FakeClock) else datetime.now(timezone.utc)

    def _expiry(self) -> str:
        return (self._now() + self.valid_for).strftime("%Y-%m-%dT%H:%M:%SZ")

    def checkout_license(self, **kw):
        self.checkouts.append(kw)
        if self.checkout_error is not None:
            raise self.checkout_error
        if self.answer is not None:
            return self.answer
        return {"CheckoutType": "PROVISIONAL", "LicenseConsumptionToken": "token-" + secrets.token_hex(8),
                "Expiration": self._expiry(), "IssuedAt": self._now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "EntitlementsAllowed": [{"Name": e["Name"], "Unit": e["Unit"], "Value": e.get("Value", "")}
                                        for e in kw["Entitlements"]],
                "SignedToken": "signed", "LicenseArn": f"arn:aws:license-manager::{OWNER}:license:l-abc"}

    def extend_license_consumption(self, **kw):
        self.extensions.append(kw)
        if self.extend_error is not None:
            raise self.extend_error
        return {"LicenseConsumptionToken": kw["LicenseConsumptionToken"], "Expiration": self._expiry()}

    def check_in_license(self, **kw):
        self.checkins.append(kw)
        if self.checkin_error is not None:
            raise self.checkin_error
        return {}


def batch_env(**override: Optional[str]) -> dict[str, str]:
    env = {
        "AWS_REGION": REGION, "SHIELD_EXPECTED_BUCKET_OWNER": OWNER,
        "SHIELD_INPUT_BUCKET": BUCKETS["in"], "SHIELD_INPUT_PREFIX": "incoming/",
        "SHIELD_OUTPUT_BUCKET": BUCKETS["out"], "SHIELD_VAULT_BUCKET": BUCKETS["vault"],
        "SHIELD_OUTPUT_KMS_KEY_ARN": OUTPUT_KEY, "SHIELD_VAULT_KMS_KEY_ARN": VAULT_KEY, "SHIELD_JOB_ID": JOB,
        "SHIELD_LICENSE_PRODUCT_SKU": SKU, "SHIELD_LICENSE_ENTITLEMENT": "concurrent_batch_workers",
    }
    for name, value in override.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    return env


@dataclass
class Run:
    result: Optional[sb.JobResult]
    rc: int
    s3: FakeS3
    kms: FakeKMS
    lm: FakeLicenseManager
    log: str
    records: list[dict] = field(default_factory=list)

    def outputs(self) -> dict[str, dict]:
        return self.s3.written(BUCKETS["out"])

    def vaults(self) -> dict[str, dict]:
        return self.s3.written(BUCKETS["vault"])

    def events(self, name: str) -> list[dict]:
        return [r for r in self.records if r["event"] == name]


def make_s3(files: Optional[dict[str, bytes]] = None, **kw) -> FakeS3:
    s3 = FakeS3(**kw)
    for key, body in (matter_files() if files is None else files).items():
        s3.add(BUCKETS["in"], key, body)
    return s3


def run_batch(tmp_path: Path, s3: Optional[FakeS3] = None, *, env: Optional[dict] = None,
              kms: Optional[FakeKMS] = None, lm: Optional[FakeLicenseManager] = None,
              clock: Optional[Callable[[], datetime]] = None) -> Run:
    """One job through :func:`shield_batch.run_job` (the path ``main`` takes after the settings)."""
    s3 = make_s3() if s3 is None else s3
    kms = kms or FakeKMS()
    lm = lm or FakeLicenseManager(clock)
    stream = io.StringIO()
    env = batch_env() if env is None else env
    cfg = sb.BatchConfig.from_env(env)
    lic = ent.LicenseConfig.from_env(env)
    work = tmp_path / "work"
    work.mkdir(parents=True, exist_ok=True)
    kwargs = {"clock": clock} if clock is not None else {}
    result = sb.run_job(cfg, lic, s3=s3, kms=kms, license_client=lm, log=sb.SafeLog(stream), workdir=work, **kwargs)
    text = stream.getvalue()
    return Run(result, result.exit_code, s3, kms, lm, text, parse_log(text))


def run_main(tmp_path: Path, monkeypatch, s3: Optional[FakeS3] = None, *, env: Optional[dict] = None,
             kms: Optional[FakeKMS] = None, lm: Optional[FakeLicenseManager] = None) -> Run:
    """One job through :func:`shield_batch.main` (process guards, settings, then the job)."""
    import tempfile

    s3 = make_s3() if s3 is None else s3
    kms, lm = kms or FakeKMS(), lm or FakeLicenseManager()
    work = tmp_path / "work"
    work.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(tempfile, "tempdir", str(work))
    stream = io.StringIO()
    rc = sb.main([], clients=(s3, kms, lm), stream=stream, env=batch_env() if env is None else env)
    text = stream.getvalue()
    return Run(None, rc, s3, kms, lm, text, parse_log(text))


ALLOWED_LOG_KEYS = {"ts", "level", "logger", "event"} | set(sb.LOG_FIELDS)


def parse_log(text: str) -> list[dict]:
    """Every line is one JSON object with the fixed fields only, and no schema violation."""
    records = []
    for line in text.splitlines():
        record = json.loads(line)
        assert set(record) <= ALLOWED_LOG_KEYS, set(record) - ALLOWED_LOG_KEYS
        assert record["logger"] == "ragbase-shield-batch" and record["event"] in sb.EVENTS
        records.append(record)
    return records


def assert_clean(*texts: str) -> None:
    """No value, key part, bucket name or AWS error message in any of ``texts``."""
    for text in texts:
        for needle in SECRETS + KEY_PARTS + tuple(BUCKETS.values()) + ("Access denied", "Traceback"):
            assert needle not in text, f"leak of {needle!r}"


@pytest.fixture(autouse=True)
def _fresh_service(monkeypatch):
    """A fresh service and a fresh MCP dossier scope: another test file may have pinned a dossier of its own."""
    service.reset()
    monkeypatch.setattr(mcp_server, "_SCOPE", mcp_server._Scope())
    yield
    service.reset()


# ================================================================================== 1. MCP, service, CLI

@pytest.fixture
def dossier(tmp_path):
    folder = tmp_path / "Dossier Quernardec"
    folder.mkdir()
    (folder / "assignation.txt").write_text(DOC_ASSIGNATION * 3, encoding="utf-8")
    code = service.add_dossier(folder, "Quernardec c. Orbaline Transports SAS")["code"]
    return {"code": code, "folder": folder}


def _boom(*args, **kwargs):
    raise RuntimeError(LEAKY_MESSAGE)


MCP_CASES = [
    ("shield_list_dossiers", "list_dossiers", lambda code: ()),
    ("shield_list_documents", "list_documents", lambda code: (code,)),
    ("shield_read_document", "read_document", lambda code: (code, "DOC_1")),
    ("shield_search", "search", lambda code: (code, "Quernardec")),
    ("shield_save_draft", "save_draft_report", lambda code: (code, "Projet PERSONNE_A", "Texte PERSONNE_A", "md")),
    ("shield_status", "status", lambda code: ()),
]


@pytest.mark.parametrize("tool, function, args", MCP_CASES, ids=[c[0] for c in MCP_CASES])
def test_mcp_tool_fails_closed_on_any_service_error(dossier, monkeypatch, tool, function, args):
    from mcp.server.mcpserver.exceptions import ToolError

    monkeypatch.setattr(service, function, _boom)
    with pytest.raises(ToolError) as caught:
        getattr(mcp_server, tool)(*args(dossier["code"]))
    message = str(caught.value)
    assert_clean(message)
    assert "interne" in message and "internal" in message


def test_mcp_read_fails_closed_when_the_engine_raises(dossier, monkeypatch, caplog):
    """A real engine failure inside the service: code-only error, no raw text, no value in the local log."""
    from mcp.server.mcpserver.exceptions import ToolError

    caplog.set_level(logging.DEBUG)
    (dossier["folder"] / "assignation.txt").write_text(DOC_ASSIGNATION * 4, encoding="utf-8")
    monkeypatch.setattr(Masker, "mask", _boom)
    with pytest.raises(ToolError) as caught:
        mcp_server.shield_read_document(dossier["code"], "DOC_1")
    assert_clean(str(caught.value), caplog.text)
    assert "internal" in str(caught.value)


def test_mcp_vault_error_message_is_replaced(dossier, monkeypatch):
    from mcp.server.mcpserver.exceptions import ToolError

    def vault_boom(self, code):
        raise VaultError(LEAKY_MESSAGE)

    monkeypatch.setattr(Service, "_dossier", vault_boom)
    with pytest.raises(ToolError) as caught:
        mcp_server.shield_list_documents(dossier["code"])
    assert_clean(str(caught.value))
    assert "vault error" in str(caught.value)


def test_service_mask_text_fails_closed(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(Masker, "mask", _boom)
    with pytest.raises(ShieldError) as caught:
        service.mask_text(DOC_ASSIGNATION)
    assert caught.value.kind == "internal"
    assert_clean(str(caught.value), caplog.text)


def test_service_canary_fails_closed_when_a_vault_cannot_be_opened(dossier, monkeypatch):
    """The canary never answers "nothing found" when it could not read every dossier."""
    def unreadable(self, *a, **k):
        raise VaultError("vault key missing or wrong")

    monkeypatch.setattr(Registry, "open_all", unreadable)
    service.reset()
    with pytest.raises(ShieldError) as caught:
        service.scan_text("Madame Maëlys QUERNARDEC")
    assert caught.value.kind == "vault_error"
    assert_clean(str(caught.value))


@pytest.mark.parametrize("failure", ["service", "engine"])
def test_cli_mask_fails_closed(tmp_path, monkeypatch, capsys, failure):
    source = tmp_path / "note.txt"
    source.write_text(DOC_ASSIGNATION, encoding="utf-8")
    if failure == "service":
        monkeypatch.setattr(Service, "mask_text", _boom)
    else:
        monkeypatch.setattr(Masker, "mask", _boom)
    assert cli.main(["mask", str(source)]) == 1
    out, err = capsys.readouterr()
    assert out == ""  # no masked text, and never the raw text
    assert_clean(err)
    assert "Erreur" in err


def test_cli_restore_fails_closed(dossier, tmp_path, monkeypatch, capsys):
    for name in ("CLAUDECODE", "CODEX_SANDBOX", "CODEX_SANDBOX_NETWORK_DISABLED", "RAGBASE_SHIELD_AGENT"):
        monkeypatch.delenv(name, raising=False)
    answer = tmp_path / "answer.txt"
    answer.write_text("PERSONNE_A demande IBAN_1.", encoding="utf-8")
    monkeypatch.setattr(Service, "restore_report", _boom)
    assert cli.main(["restore", "--dossier", dossier["code"], str(answer)]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert_clean(err)


# ================================================================================== 2. entitlement

def lic_env(**override: Optional[str]) -> dict[str, str]:
    env = {"AWS_REGION": REGION, "SHIELD_LICENSE_PRODUCT_SKU": SKU,
           "SHIELD_LICENSE_ENTITLEMENT": "concurrent_batch_workers"}
    for name, value in override.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    return env


@pytest.mark.parametrize("missing", ["SHIELD_LICENSE_PRODUCT_SKU", "SHIELD_LICENSE_ENTITLEMENT", "AWS_REGION"])
def test_license_config_missing_setting(missing):
    with pytest.raises(ent.EntitlementError) as caught:
        ent.LicenseConfig.from_env(lic_env(**{missing: None}))
    assert caught.value.code == "license_config_missing"
    assert caught.value.env_var == missing


@pytest.mark.parametrize("name, value", [
    ("SHIELD_LICENSE_PRODUCT_SKU", "x"), ("SHIELD_LICENSE_PRODUCT_SKU", "prod id with spaces"),
    ("SHIELD_LICENSE_ENTITLEMENT", "bad name!"), ("SHIELD_LICENSE_UNIT", "Gigabytes"),
    ("AWS_REGION", "paris"), ("SHIELD_LICENSE_REGION", "eu_west_3"),
])
def test_license_config_invalid_setting(name, value):
    with pytest.raises(ent.EntitlementError) as caught:
        ent.LicenseConfig.from_env(lic_env(**{name: value}))
    assert caught.value.code == "license_config_invalid" and caught.value.env_var == name


def test_license_region_falls_back_to_aws_default_region():
    cfg = ent.LicenseConfig.from_env(lic_env(AWS_REGION=None, AWS_DEFAULT_REGION="eu-central-1"))
    assert cfg.region == "eu-central-1"
    assert ent.LicenseConfig.from_env(lic_env(SHIELD_LICENSE_REGION="us-east-1")).region == "us-east-1"


@pytest.mark.parametrize("unit, wanted", [
    ("Count", {"Name": "concurrent_batch_workers", "Value": "1", "Unit": "Count"}),
    ("None", {"Name": "concurrent_batch_workers", "Unit": "None"}),
])
def test_checkout_request_uses_the_marketplace_issuer(unit, wanted):
    lm = FakeLicenseManager()
    lease = ent.checkout_license(ent.LicenseConfig.from_env(lic_env(SHIELD_LICENSE_UNIT=unit)), lm)
    ent.checkout_license(ent.LicenseConfig.from_env(lic_env(SHIELD_LICENSE_UNIT=unit)), lm)
    first, second = lm.checkouts
    assert first["KeyFingerprint"] == "aws:294406891311:AWS/Marketplace:issuer-fingerprint"
    assert first["CheckoutType"] == "PROVISIONAL" and first["ProductSKU"] == SKU
    assert first["Entitlements"] == [wanted]
    assert first["ClientToken"] != second["ClientToken"]
    assert lease.token and lease.expiration > datetime.now(timezone.utc) + timedelta(minutes=30)
    assert "token" not in repr(lease)


@pytest.mark.parametrize("aws_code, code", [
    ("NoEntitlementsAllowedException", "license_denied"),
    ("ResourceNotFoundException", "license_not_found"),
    ("AccessDeniedException", "license_access_denied"),
    ("AuthorizationException", "license_access_denied"),
    ("RateLimitExceededException", "license_throttled"),
    ("ThrottlingException", "license_throttled"),
    ("ValidationException", "license_request_invalid"),
    ("InvalidParameterValueException", "license_request_invalid"),
    ("RedirectException", "license_wrong_region"),
    ("UnsupportedDigitalSignatureMethodException", "license_signature_unsupported"),
    ("ServerInternalException", "license_service_error"),
    ("SomethingNew", "license_check_failed"),
])
def test_checkout_errors_are_typed_and_code_only(aws_code, code):
    lm = FakeLicenseManager()
    lm.checkout_error = FakeClientError(aws_code)
    with pytest.raises(ent.EntitlementError) as caught:
        ent.checkout_license(ent.LicenseConfig.from_env(lic_env()), lm)
    assert caught.value.code == code
    assert_clean(str(caught.value), repr(caught.value))
    assert caught.value.__cause__ is None and caught.value.__suppress_context__


@pytest.mark.parametrize("answer, code", [
    ({"LicenseConsumptionToken": "t", "Expiration": "2020-01-01T00:00:00Z",
      "EntitlementsAllowed": [{"Name": "concurrent_batch_workers"}]}, "license_expired"),
    ({"LicenseConsumptionToken": "t", "EntitlementsAllowed": [{"Name": "concurrent_batch_workers"}]},
     "license_response_invalid"),
    ({"LicenseConsumptionToken": "t", "Expiration": "tomorrow",
      "EntitlementsAllowed": [{"Name": "concurrent_batch_workers"}]}, "license_response_invalid"),
    ({"Expiration": "2099-01-01T00:00:00Z", "EntitlementsAllowed": [{"Name": "concurrent_batch_workers"}]},
     "license_response_invalid"),
    ({"LicenseConsumptionToken": "t", "Expiration": "2099-01-01T00:00:00Z", "EntitlementsAllowed": []},
     "license_denied"),
    ({"LicenseConsumptionToken": "t", "Expiration": "2099-01-01T00:00:00Z",
      "EntitlementsAllowed": [{"Name": "another_dimension"}]}, "license_denied"),
    ({"LicenseConsumptionToken": "t", "Expiration": "2099-01-01T00:00:00Z", "CheckoutType": "PERPETUAL",
      "EntitlementsAllowed": [{"Name": "concurrent_batch_workers"}]}, "license_response_invalid"),
    (None, "license_response_invalid"),
    ("not a dict", "license_response_invalid"),
])
def test_checkout_answer_is_checked(answer, code):
    lm = FakeLicenseManager()
    lm.answer = answer if answer is not None else []
    with pytest.raises(ent.EntitlementError) as caught:
        ent.checkout_license(ent.LicenseConfig.from_env(lic_env()), lm)
    assert caught.value.code == code


def test_no_injected_client_and_no_aws_sdk_fails_closed(monkeypatch):
    monkeypatch.setitem(sys.modules, "boto3", None)  # import boto3 raises ImportError
    with pytest.raises(ent.EntitlementError) as caught:
        ent.checkout_license(ent.LicenseConfig.from_env(lic_env()))
    assert caught.value.code == "aws_sdk_missing"


def test_lease_is_extended_before_it_ends_and_fails_closed():
    clock = FakeClock()
    lm = FakeLicenseManager(clock)
    lease = ent.checkout_license(ent.LicenseConfig.from_env(lic_env()), lm, clock=clock)
    clock.now += timedelta(minutes=50)  # 10 minutes left: less than the renewal margin
    ent.ensure_valid(lease, lm, clock=clock)
    assert len(lm.extensions) == 1 and lease.expiration > clock.now + timedelta(minutes=50)
    lm.extend_error = FakeClientError("AccessDeniedException")
    clock.now += timedelta(minutes=55)
    with pytest.raises(ent.EntitlementError):
        ent.ensure_valid(lease, lm, clock=clock)
    clock.now += timedelta(hours=2)
    with pytest.raises(ent.EntitlementError) as caught:
        ent.ensure_valid(lease, lm, clock=clock)
    assert caught.value.code == "license_expired"


def test_check_in_failure_is_typed():
    lm = FakeLicenseManager()
    lease = ent.checkout_license(ent.LicenseConfig.from_env(lic_env()), lm)
    lm.checkin_error = FakeClientError("ServerInternalException")
    with pytest.raises(ent.EntitlementError) as caught:
        ent.check_in_license(lease, lm)
    assert caught.value.code == "license_checkin_failed" and not lease.checked_in


def _env_names_read(path: Path) -> set[str]:
    """Every string constant of a module that looks like an environment variable name."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and re.fullmatch(r"(?:SHIELD|RAGBASE_SHIELD|AWS)_[A-Z0-9_]+", n.value)}


def test_no_bypass_setting_exists():
    """The only settings are the documented ones: none can turn the licence check or a canary off."""
    scoped = {"RAGBASE_SHIELD_KEYRING", "RAGBASE_SHIELD_HOME", "RAGBASE_SHIELD_LOCALE", "RAGBASE_SHIELD_NER"}
    names = _env_names_read(AWS_DIR / "entitlement.py") | _env_names_read(AWS_DIR / "shield_batch.py")
    assert names <= set(sb.ENV_VARS) | scoped, names - set(sb.ENV_VARS) - scoped
    for name in names:
        assert not re.search(r"BYPASS|SKIP_LICEN|NO_LICEN|DISABLE|DEV|DEBUG|TEST|FAKE|MOCK|DRY|UNSAFE|INSECURE", name)
    for module in ("entitlement.py", "shield_batch.py", "entrypoint.py"):
        for word in _code_words(AWS_DIR / module):
            assert not re.search(r"(?i)bypass|skip_?licen|no_?licen|insecure|unsafe|force_?licen", word), (module, word)


def _code_words(path: Path) -> set[str]:
    """Identifiers, argument names and string constants of a module, docstrings left out."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = {id(n.body[0].value) for n in ast.walk(tree)
                  if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body
                  and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    words: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name):
            words.add(n.id)
        elif isinstance(n, ast.Attribute):
            words.add(n.attr)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            words.add(n.name)
        elif isinstance(n, ast.arg):
            words.add(n.arg)
        elif isinstance(n, ast.keyword) and n.arg:
            words.add(n.arg)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings:
            words.add(n.value)
    return words


# ================================================================================== 3. batch settings

@pytest.mark.parametrize("missing", ["AWS_REGION", "SHIELD_EXPECTED_BUCKET_OWNER", "SHIELD_INPUT_BUCKET",
                                     "SHIELD_INPUT_PREFIX", "SHIELD_OUTPUT_BUCKET", "SHIELD_VAULT_BUCKET",
                                     "SHIELD_OUTPUT_KMS_KEY_ARN", "SHIELD_VAULT_KMS_KEY_ARN"])
def test_batch_config_missing_setting(missing):
    with pytest.raises(sb.ConfigError) as caught:
        sb.BatchConfig.from_env(batch_env(**{missing: None}))
    assert caught.value.code == "config_missing" and caught.value.env_var == missing


@pytest.mark.parametrize("name, value", [
    ("SHIELD_INPUT_PREFIX", "incoming"), ("SHIELD_INPUT_PREFIX", "/incoming/"), ("SHIELD_INPUT_PREFIX", "a/../b/"),
    ("SHIELD_INPUT_PREFIX", "a//b/"), ("SHIELD_OUTPUT_PREFIX", "out\nput/"), ("SHIELD_VAULT_PREFIX", "v\\x/"),
    ("SHIELD_INPUT_BUCKET", "Bad_Bucket"), ("SHIELD_EXPECTED_BUCKET_OWNER", "1234"),
    ("SHIELD_OUTPUT_KMS_KEY_ARN", "alias/aws/s3"),
    ("SHIELD_OUTPUT_KMS_KEY_ARN", f"arn:aws:kms:{REGION}:{OWNER}:alias/aws/s3"),
    ("SHIELD_OUTPUT_KMS_KEY_ARN", f"arn:aws:kms:us-east-1:{OWNER}:key/0f1e2d3c-4b5a-4978-8a9b-acbdcedf0102"),
    ("SHIELD_VAULT_KMS_KEY_ARN", f"arn:aws:kms:{REGION}:999988887777:key/9a8b7c6d-5e4f-4a3b-8c1d-0e1f2a3b4c5d"),
    ("SHIELD_JOB_ID", "Dossier Quernardec"), ("SHIELD_JOB_ID", "UPPER-case"), ("SHIELD_LOCALE", "de"),
    ("SHIELD_MAX_DOCUMENTS", "0"), ("SHIELD_MAX_OBJECT_MB", "lots"), ("SHIELD_SKIP_UNPROCESSABLE", "maybe"),
    ("AWS_REGION", "Paris"),
])
def test_batch_config_invalid_setting(name, value):
    with pytest.raises(sb.ConfigError) as caught:
        sb.BatchConfig.from_env(batch_env(**{name: value}))
    assert caught.value.code == "config_invalid" and caught.value.env_var == name
    assert_clean(str(caught.value))


@pytest.mark.parametrize("pair", [("SHIELD_OUTPUT_BUCKET", "in"), ("SHIELD_VAULT_BUCKET", "out"),
                                  ("SHIELD_VAULT_BUCKET", "in")])
def test_vault_output_and_input_buckets_must_differ(pair):
    name, other = pair
    with pytest.raises(sb.ConfigError) as caught:
        sb.BatchConfig.from_env(batch_env(**{name: BUCKETS[other]}))
    assert caught.value.code == "buckets_not_distinct"


def test_generated_job_id_is_opaque():
    cfg = sb.BatchConfig.from_env(batch_env(SHIELD_JOB_ID=None))
    assert sb.JOB_ID_RE.match(cfg.job_id) and cfg.job_id.startswith("job-")


# ================================================================================== 4. batch runs

def _restore(run: Run, tmp_path: Path):
    """The re-identification path of the customer: decrypt the passphrase with KMS, import the standard export,
    restore with the public service function."""
    base = f"vaults/{JOB}/"
    blob = run.vaults()[base + sb.VAULT_PASSPHRASE_NAME]["Body"]
    passphrase = run.kms.decrypt(CiphertextBlob=blob, EncryptionContext=sb.vault_encryption_context(JOB),
                                 KeyId=VAULT_KEY)["Plaintext"].decode("ascii")
    export = tmp_path / "downloaded.shield-export"
    export.write_bytes(run.vaults()[base + sb.VAULT_EXPORT_NAME]["Body"])
    restored = tmp_path / "restored"
    restored.mkdir()
    svc = Service(home=tmp_path / "workstation-home")
    copy = svc.registry.import_(export, passphrase, folder=restored)
    return svc, copy, passphrase, export


def test_end_to_end_s3_masker_vault_round_trip(tmp_path, caplog, capsys):
    caplog.set_level(logging.DEBUG)
    run = run_batch(tmp_path)
    assert run.rc == 0 and run.result.status == "succeeded", run.log
    assert run.result.documents_written == 3 and run.result.file_count == 3

    outputs = run.outputs()
    base = f"pseudonymised/{JOB}/"
    assert set(outputs) == {base + "DOC_1.txt", base + "DOC_2.txt", base + "DOC_3.txt", base + sb.MANIFEST_NAME}
    assert set(run.vaults()) == {f"vaults/{JOB}/{sb.VAULT_EXPORT_NAME}", f"vaults/{JOB}/{sb.VAULT_PASSPHRASE_NAME}"}
    # every write: SSE-KMS with the right key, never an overwrite, bucket owner checked
    for bucket, key_arn in ((BUCKETS["out"], OUTPUT_KEY), (BUCKETS["vault"], VAULT_KEY)):
        for key, obj in run.s3.written(bucket).items():
            p = obj["params"]
            assert p["ServerSideEncryption"] == "aws:kms" and p["SSEKMSKeyId"] == key_arn, key
            assert p["IfNoneMatch"] == "*" and p["ExpectedBucketOwner"] == OWNER
            assert set(p["Metadata"]) == {"shield-job-id", "shield-engine-version", "shield-object"}
    # the vault never sits next to the masked output, and the output holds no value and no file name
    assert not any(k.endswith(".shield-export") or k.endswith(".kms") for k in outputs)
    texts = {k: v["Body"].decode("utf-8") for k, v in outputs.items()}
    assert_clean(*texts.values(), *texts.keys())
    assert all("PERSONNE_A" in t for k, t in texts.items() if k.endswith(".txt"))
    manifest = json.loads(texts[base + sb.MANIFEST_NAME])
    assert manifest["format"] == sb.MANIFEST_FORMAT and manifest["status"] == "succeeded"
    assert [d["doc_id"] for d in manifest["documents"]] and manifest["skipped"] == []
    # the passphrase is wrapped by the vault key with the job context, nothing else is sent to KMS
    assert run.kms.calls == [("encrypt", VAULT_KEY, sb.vault_encryption_context(JOB))]
    # the licence: one checkout before the first S3 request, one check-in at the end
    assert len(run.lm.checkouts) == 1 and len(run.lm.checkins) == 1

    svc, copy, passphrase, export = _restore(run, tmp_path)
    masker = Masker(copy)
    for key, text in texts.items():
        if not key.endswith(".txt"):
            continue
        report = svc.restore_report(text, copy.code)
        assert report["unknown_codes"] == [], key
        restored = masker.unmask(text)
        assert restored == report["text"]
        assert "QUERNARDEC" in restored or "Quernardec" in restored
    all_restored = " ".join(masker.unmask(t) for k, t in texts.items() if k.endswith(".txt"))
    for value in ("ORBALINE TRANSPORTS", "FR76 3000 6000 0112 3456 7890 189", "maelys.quernardec@courriel-exemple.fr"):
        assert value in all_restored
    # the vault maps every DOC id to its source key (relative to the input prefix)
    from ragbase_shield.vault import _read_export

    rels = {d["rel"] for d in _read_export(export, passphrase)["documents"]}
    assert rels == {k[len("incoming/"):] for k in matter_files()}
    svc.close()

    assert_clean(run.log, caplog.text, *capsys.readouterr())
    assert not list((tmp_path / "work").iterdir())  # the temporary folder is gone


def test_main_runs_the_job_with_process_guards(tmp_path, monkeypatch, caplog, capsys):
    before = (logging.root.manager.disable, sys.excepthook, signal.getsignal(signal.SIGTERM))
    run = run_main(tmp_path, monkeypatch)
    assert run.rc == 0 and run.events("job_finished")[-1]["status"] == "succeeded"
    assert run.events("config_checked")[0]["status"] == "ok"
    assert (logging.root.manager.disable, sys.excepthook, signal.getsignal(signal.SIGTERM)) == before
    assert_clean(run.log, caplog.text, *capsys.readouterr())


def test_logs_hold_safe_metadata_only(tmp_path):
    run = run_batch(tmp_path)
    done = run.events("document_done")
    assert len(done) == 3
    for record in done:
        assert re.fullmatch(r"DOC_[0-9]+", record["doc_id"]) and re.fullmatch(r"[0-9a-f]{12}",
                                                                              record["sha256_key_prefix"])
        assert set(record["entity_counts_by_kind"]) <= set(sb.KINDS) and record["status"] == "ok"
    finished = run.events("job_finished")[-1]
    assert finished["entity_counts_by_kind"]["PERSON"] >= 2 and finished["duration_ms"] >= 0
    # the key reference is an HMAC keyed with the vault passphrase: a log reader cannot test a guessed file name
    for key in matter_files():
        assert hashlib.sha256(key.encode("utf-8")).hexdigest()[:12] not in run.log


def test_entitlement_failure_stops_before_any_s3_request(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    lm = FakeLicenseManager()
    lm.checkout_error = FakeClientError("NoEntitlementsAllowedException")
    run = run_batch(tmp_path, lm=lm)
    assert run.rc == sb.EXIT_ENTITLEMENT and run.result.error_code == "license_denied"
    assert run.s3.calls == [] and run.kms.calls == [] and lm.checkins == []
    assert run.events("entitlement_checked")[0]["status"] == "failed"
    assert_clean(run.log, caplog.text)


@pytest.mark.parametrize("missing", ["SHIELD_LICENSE_PRODUCT_SKU", "SHIELD_LICENSE_ENTITLEMENT",
                                     "SHIELD_OUTPUT_KMS_KEY_ARN", "SHIELD_VAULT_BUCKET"])
def test_missing_setting_stops_before_any_aws_request(tmp_path, monkeypatch, missing):
    run = run_main(tmp_path, monkeypatch, env=batch_env(**{missing: None}))
    assert run.rc == sb.EXIT_CONFIG
    assert run.s3.calls == [] and run.kms.calls == [] and run.lm.checkouts == []
    [record] = run.records
    assert record["event"] == "config_checked" and record["error_code"] in ("config_missing",
                                                                           "license_config_missing")
    assert record["env_var"] == missing


def test_check_config_makes_no_aws_request(tmp_path, monkeypatch):
    s3, kms, lm = make_s3(), FakeKMS(), FakeLicenseManager()
    stream = io.StringIO()
    assert sb.main(["--check-config"], clients=(s3, kms, lm), stream=stream, env=batch_env()) == 0
    assert s3.calls == [] and kms.calls == [] and lm.checkouts == []
    assert json.loads(stream.getvalue())["status"] == "ok"


def _patched_read(monkeypatch, text_or_exc):
    """Make Service.read_document return a given page (or raise), as a faulty engine would."""
    def read(self, dossier_code, doc_id, start=0, max_chars=0):
        if isinstance(text_or_exc, BaseException):
            raise text_or_exc
        return {"id": doc_id, "text": text_or_exc, "start": 0, "next": None, "total_chars": len(text_or_exc),
                "needs_ocr": False, "pages": None, "warnings": []}

    monkeypatch.setattr(Service, "read_document", read)


def assert_nothing_written(run: Run) -> None:
    assert run.s3.ops("put") == [] and run.outputs() == {} and run.vaults() == {}


@pytest.mark.parametrize("page, code", [
    (RuntimeError(LEAKY_MESSAGE), "pseudonymisation_failed"),
    (ShieldError("Erreur interne (internal error).", "internal"), "pseudonymisation_failed"),
    (DOC_ASSIGNATION, "canary_leak"),  # the engine gave back the raw text
    ("Le dossier est clos. Virement depuis DE89 3704 0044 0532 0130 00.", "canary_leak"),  # IBAN left
    ("Écrire à un.inconnu@exemple-courriel.fr pour la suite.", "canary_leak"),  # e-mail left
    ("Le PERSONNE_ZZZ a signé.", "unknown_code_in_output"),  # a code the vault cannot restore
    ("Texte \ud800 cassé", "output_malformed"),
    ("Texte\x00cassé", "output_malformed"),
])
def test_pseudonymisation_or_canary_failure_writes_nothing(tmp_path, monkeypatch, caplog, page, code):
    caplog.set_level(logging.DEBUG)
    _patched_read(monkeypatch, page)
    run = run_batch(tmp_path)
    assert run.rc == sb.EXIT_FAILED and run.result.error_code == code
    assert_nothing_written(run)
    assert run.kms.calls == [] and len(run.lm.checkins) == 1
    assert_clean(run.log, caplog.text)
    assert not list((tmp_path / "work").iterdir())


def test_canary_that_cannot_run_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(Service, "scan_text", _boom)
    run = run_batch(tmp_path)
    assert run.result.error_code == "canary_failed"
    assert_nothing_written(run)


def test_unexpected_crash_is_an_internal_error_without_message(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(sb._Job, "scan", _boom)
    run = run_batch(tmp_path)
    assert run.result.error_code == "internal_error"
    assert_nothing_written(run)
    assert_clean(run.log, caplog.text)


def test_dossier_scan_failure_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(Service, "add_dossier", _boom)
    run = run_batch(tmp_path)
    assert run.result.error_code == "dossier_scan_failed"
    assert_nothing_written(run)


def test_kms_failure_writes_nothing(tmp_path):
    kms = FakeKMS()
    kms.fail = FakeClientError("AccessDeniedException")
    run = run_batch(tmp_path, kms=kms)
    assert run.result.error_code == "kms_encrypt_failed"
    assert_nothing_written(run)
    assert_clean(run.log)


def test_kms_answer_from_another_key_writes_nothing(tmp_path):
    kms = FakeKMS()
    kms.key_id_override = f"arn:aws:kms:{REGION}:{OWNER}:key/00000000-0000-4000-8000-000000000000"
    run = run_batch(tmp_path, kms=kms)
    assert run.result.error_code == "kms_encrypt_failed"
    assert_nothing_written(run)


def test_vault_verify_failure_writes_nothing(tmp_path, monkeypatch):
    def wrong_import(self, *a, **k):
        raise VaultError("wrong passphrase or file changed")

    monkeypatch.setattr(Registry, "import_", wrong_import)
    run = run_batch(tmp_path)
    assert run.result.error_code == "vault_verify_failed"
    assert_nothing_written(run)


def test_vault_write_failure_leaves_the_output_bucket_empty(tmp_path):
    s3 = make_s3()
    s3.fail["put"] = lambda kw: FakeClientError("InternalError") if kw["Bucket"] == BUCKETS["vault"] else None
    run = run_batch(tmp_path, s3)
    assert run.result.error_code == "s3_write_failed"
    assert run.outputs() == {}


def test_output_write_failure_leaves_no_manifest_and_no_plaintext(tmp_path):
    s3 = make_s3()
    s3.fail["put"] = lambda kw: FakeClientError("InternalError") if kw["Key"].endswith("DOC_2.txt") else None
    run = run_batch(tmp_path, s3)
    written = run.outputs()
    assert run.result.error_code == "s3_write_failed"
    assert run.result.documents_written == len([k for k in written if k.endswith(".txt")])
    assert not any(k.endswith(sb.MANIFEST_NAME) for k in written)  # the job is not committed
    assert_clean(*(v["Body"].decode("utf-8") for v in written.values()), *written)
    assert len(run.vaults()) == 2  # the vault came first: what was written can be restored


def test_existing_vault_is_never_overwritten(tmp_path):
    s3 = make_s3()
    s3.add(BUCKETS["vault"], f"vaults/{JOB}/{sb.VAULT_PASSPHRASE_NAME}", b"previous job")
    run = run_batch(tmp_path, s3)
    assert run.result.error_code == "s3_object_exists"
    assert s3.objects[(BUCKETS["vault"], f"vaults/{JOB}/{sb.VAULT_PASSPHRASE_NAME}")]["Body"] == b"previous job"
    assert run.outputs() == {}


def test_bucket_of_another_owner_is_refused(tmp_path):
    s3 = make_s3()
    s3.owner = "999988887777"
    run = run_batch(tmp_path, s3)
    assert run.result.error_code == "s3_list_failed"
    assert run.s3.ops("get") == [] and run.s3.ops("put") == []


def test_unsafe_key_is_refused_before_any_download(tmp_path):
    s3 = make_s3()
    s3.add(BUCKETS["in"], "incoming/a/../b.txt", b"x")
    run = run_batch(tmp_path, s3)
    assert run.result.error_code == "input_key_refused"
    assert run.s3.ops("get") == [] and run.s3.ops("put") == []


def test_key_typed_on_a_mac_nfd_is_processed(tmp_path):
    """An accented file name in NFD (as macOS writes it) is the same document for the vault (NFC)."""
    import unicodedata

    from ragbase_shield.vault import _read_export

    nfd = unicodedata.normalize("NFD", MATTER + "Échange Vasselin.md")
    run = run_batch(tmp_path, make_s3(files={nfd: DOC_ECHANGE.encode("utf-8")}))
    assert run.rc == 0, run.log
    svc, copy, passphrase, export = _restore(run, tmp_path)
    rels = {d["rel"] for d in _read_export(export, passphrase)["documents"]}
    assert rels == {unicodedata.normalize("NFC", nfd[len("incoming/"):])}
    svc.close()


@pytest.mark.parametrize("keys", [
    ("incoming/a/Note.txt", "incoming/a/Note.txt/b.txt"),  # one name is a file and a folder
    ("incoming/Échange.txt", "incoming/E\u0301change.txt"),  # NFC and NFD forms of one name
])
def test_keys_that_need_the_same_place_are_refused(tmp_path, keys):
    run = run_batch(tmp_path, make_s3(files={k: b"Note de travail." for k in keys}))
    assert run.result.error_code == "input_key_refused"
    assert_nothing_written(run)


def test_eu_sovereign_cloud_region_is_accepted():
    key = "arn:aws-eusc:kms:eusc-de-east-1:111122223333:key/0f1e2d3c-4b5a-4978-8a9b-acbdcedf0102"
    cfg = sb.BatchConfig.from_env(batch_env(AWS_REGION="eusc-de-east-1", SHIELD_OUTPUT_KMS_KEY_ARN=key,
                                            SHIELD_VAULT_KMS_KEY_ARN=key))
    assert cfg.region == "eusc-de-east-1"
    assert ent.LicenseConfig.from_env(lic_env(AWS_REGION="eusc-de-east-1")).region == "eusc-de-east-1"


def test_ignored_objects_are_never_downloaded(tmp_path):
    s3 = make_s3(page_size=2)  # several pages: the continuation token is followed
    for key in ("incoming/.DS_Store", "incoming/photo.png", MATTER + "~$Conclusions.docx", "incoming/folder/",
                "incoming/Shield - sorties/old.txt", MATTER + ".hidden/note.txt"):
        s3.add(BUCKETS["in"], key, "ignored content Maëlys QUERNARDEC".encode("utf-8"))
    run = run_batch(tmp_path, s3)
    assert run.rc == 0
    assert {c[2] for c in run.s3.ops("get")} == set(matter_files())
    assert run.events("inputs_listed")[0]["ignored_count"] == 6


def test_too_many_documents(tmp_path):
    run = run_batch(tmp_path, env=batch_env(SHIELD_MAX_DOCUMENTS="2"))
    assert run.result.error_code == "input_too_many_objects"
    assert run.s3.ops("get") == []


def test_input_changed_between_list_and_read(tmp_path):
    s3 = make_s3()
    s3.fail["get"] = lambda kw: FakeClientError("PreconditionFailed")
    run = run_batch(tmp_path, s3)
    assert run.result.error_code == "input_changed"
    assert_nothing_written(run)


def test_no_input_documents(tmp_path):
    run = run_batch(tmp_path, make_s3(files={}))
    assert run.result.error_code == "no_input_documents" and run.rc == sb.EXIT_FAILED
    assert_nothing_written(run)
    assert len(run.lm.checkins) == 1


@pytest.mark.parametrize("extra, code", [
    ({MATTER + "Scan signé.pdf": _scanned_pdf()}, "document_needs_ocr"),
    ({MATTER + "Contrat abîmé.docx": b"PK\x03\x04 not a real archive"}, "document_unreadable"),
])
def test_unprocessable_document(tmp_path, extra, code):
    files = {**matter_files(), **extra}
    run = run_batch(tmp_path, make_s3(files=files))
    assert run.result.error_code == code and run.rc == sb.EXIT_FAILED
    assert_nothing_written(run)

    run = run_batch(tmp_path / "skip", make_s3(files=files), env=batch_env(SHIELD_SKIP_UNPROCESSABLE="true"))
    assert run.rc == 0 and run.result.documents_skipped == 1 and run.result.documents_written == 3
    manifest = json.loads(run.outputs()[f"pseudonymised/{JOB}/{sb.MANIFEST_NAME}"]["Body"])
    [skipped] = manifest["skipped"]
    assert skipped["reason"] == code and re.fullmatch(r"DOC_[0-9]+", skipped["doc_id"])
    assert f"pseudonymised/{JOB}/{skipped['doc_id']}.txt" not in run.outputs()
    assert_clean(run.log)


def test_object_too_large(tmp_path):
    big = {**matter_files(), MATTER + "Gros fichier Quernardec.txt": b"x" * (1024 * 1024 + 10)}
    run = run_batch(tmp_path, make_s3(files=big), env=batch_env(SHIELD_MAX_OBJECT_MB="1"))
    assert run.result.error_code == "input_object_too_large"
    assert run.s3.ops("get") == []
    run = run_batch(tmp_path / "skip", make_s3(files=big),
                    env=batch_env(SHIELD_MAX_OBJECT_MB="1", SHIELD_SKIP_UNPROCESSABLE="true"))
    assert run.rc == 0 and run.result.documents_skipped == 1 and run.result.documents_written == 3


def test_listed_size_is_not_trusted(tmp_path):
    s3 = make_s3(files={**matter_files(), MATTER + "Annexe.txt": b"y" * (1024 * 1024 + 10)})
    s3.size_lie[MATTER + "Annexe.txt"] = 10
    run = run_batch(tmp_path, s3, env=batch_env(SHIELD_MAX_OBJECT_MB="1"))
    assert run.result.error_code == "input_object_too_large"
    assert_nothing_written(run)


def test_licence_is_extended_during_a_long_job(tmp_path):
    clock = FakeClock(step=timedelta(minutes=5))
    run = run_batch(tmp_path, lm=FakeLicenseManager(clock), clock=clock)
    assert run.rc == 0 and run.lm.extensions
    assert run.events("license_extended")[0]["extensions"] == len(run.lm.extensions)


def test_lost_licence_during_the_job_writes_nothing(tmp_path):
    clock = FakeClock(step=timedelta(minutes=25))
    lm = FakeLicenseManager(clock)
    lm.extend_error = FakeClientError("AccessDeniedException")
    run = run_batch(tmp_path, lm=lm, clock=clock)
    assert run.rc == sb.EXIT_ENTITLEMENT and run.result.error_code == "license_access_denied"
    assert_nothing_written(run)
    assert_clean(run.log)


def test_lease_keeper_thread_extends_in_the_background():
    clock = FakeClock()
    lm = FakeLicenseManager(clock)
    lease = ent.checkout_license(ent.LicenseConfig.from_env(lic_env()), lm, clock=clock)
    clock.now += timedelta(minutes=50)
    keeper = sb._LeaseKeeper(lease, lm, clock, interval=0.01)
    keeper.start()
    deadline = time.monotonic() + 10
    while not lm.extensions and time.monotonic() < deadline:
        time.sleep(0.01)
    keeper.stop()
    assert lm.extensions and keeper.error is None
    keeper.check()  # still valid


def test_check_in_failure_keeps_the_result(tmp_path):
    lm = FakeLicenseManager()
    lm.checkin_error = FakeClientError("ServerInternalException")
    run = run_batch(tmp_path, lm=lm)
    assert run.rc == 0
    [record] = run.events("license_checked_in")
    assert record["status"] == "failed" and record["error_code"] == "license_checkin_failed"
    assert_clean(run.log)


def test_sigterm_stops_the_job_cleanly(tmp_path, monkeypatch):
    if threading.current_thread() is not threading.main_thread():
        pytest.skip("signals need the main thread")

    def stopped(self):
        os.kill(os.getpid(), signal.SIGTERM)
        time.sleep(5)

    monkeypatch.setattr(sb._Job, "scan", stopped)
    run = run_main(tmp_path, monkeypatch)
    assert run.rc == sb.EXIT_FAILED and run.events("job_finished")[-1]["error_code"] == "interrupted"
    assert_nothing_written(run)
    assert not list((tmp_path / "work").iterdir())


def test_crash_hook_writes_no_traceback_and_no_value():
    stream = io.StringIO()
    guards = sb._ProcessGuards(sb.SafeLog(stream))
    try:
        raise KeyError(LEAKY_MESSAGE)
    except KeyError as exc:
        guards._excepthook_safe(type(exc), exc, exc.__traceback__)
    [record] = parse_log(stream.getvalue())
    assert record["error_code"] == "internal_error"
    assert_clean(stream.getvalue())


def test_safe_log_drops_unknown_fields_and_bad_values():
    stream = io.StringIO()
    log = sb.SafeLog(stream)
    log.emit("document_done", key=MATTER + "Conclusions Quernardec.docx", job_id="Maëlys QUERNARDEC",
             error_code=LEAKY_MESSAGE, doc_id="DOC_1", entity_counts_by_kind={"Quernardec": 1})
    log.emit("Maëlys QUERNARDEC", status="ok")
    text = stream.getvalue()
    assert_clean(text)
    first, second = (json.loads(line) for line in text.splitlines())
    assert first["schema_violation"] is True and first["doc_id"] == "DOC_1" and "job_id" not in first
    assert second["event"] == "schema_violation"


def test_batch_code_has_no_other_output_channel():
    """shield_batch and entitlement write only through SafeLog: no print, no logging call, no traceback."""
    for module in ("shield_batch.py", "entitlement.py"):
        tree = ast.parse((AWS_DIR / module).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ""
                assert name not in ("print", "print_exc", "format_exc", "exception", "debug", "info",
                                    "warning", "error", "critical", "log"), f"{module}: {name}"


# ================================================================================== 5. entrypoint and image

def _child_env(tmp_path: Path, **extra: str) -> dict[str, str]:
    keep = {k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT", "LANG", "LC_ALL")}
    return {**keep, "RAGBASE_SHIELD_HOME": str(tmp_path / "child-home"), "RAGBASE_SHIELD_KEYRING": "0", **extra}


def test_entrypoint_batch_check_config_in_isolated_mode(tmp_path):
    script = str(AWS_DIR / "entrypoint.py")
    ok = subprocess.run([sys.executable, "-I", script, "batch", "--check-config"], capture_output=True, text=True,
                        env=_child_env(tmp_path, **batch_env()), timeout=120)
    assert ok.returncode == 0, ok.stderr
    assert json.loads(ok.stdout)["status"] == "ok" and ok.stderr == ""
    bad = subprocess.run([sys.executable, "-I", script, "batch"], capture_output=True, text=True,
                         env=_child_env(tmp_path, **batch_env(SHIELD_LICENSE_PRODUCT_SKU=None)), timeout=120)
    assert bad.returncode == sb.EXIT_CONFIG and bad.stderr == ""
    record = json.loads(bad.stdout)
    assert record["error_code"] == "license_config_missing" and record["env_var"] == "SHIELD_LICENSE_PRODUCT_SKU"


def test_entrypoint_keeps_the_cli_for_every_other_command(tmp_path, capsys):
    assert entrypoint.main(["journal"]) == 0
    out = subprocess.run([sys.executable, "-I", str(AWS_DIR / "entrypoint.py"), "--help"], capture_output=True,
                         text=True, env=_child_env(tmp_path), timeout=120)
    assert out.returncode == 0 and "ragbase-shield" in out.stdout and "mcp" in out.stdout


def test_entrypoint_default_command_starts_the_same_mcp_server(tmp_path):
    """CMD ["mcp"] of the AWS image: the stdio MCP server with its six tools."""
    import asyncio

    from mcp import Client, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=sys.executable, args=["-I", str(AWS_DIR / "entrypoint.py"), "mcp"],
                                   env=_child_env(tmp_path))

    async def go():
        with open(tmp_path / "stderr.txt", "w", encoding="utf-8") as errlog:
            async with Client(stdio_client(params, errlog=errlog)) as client:
                tools = await client.list_tools()
                return {t.name for t in getattr(tools, "tools", tools)}

    assert asyncio.run(asyncio.wait_for(go(), 120)) == set(mcp_server.TOOL_NAMES)


def test_real_boto3_requests_match_the_aws_api_models(tmp_path, monkeypatch):
    """A whole job through real boto3 clients: botocore checks every request against the S3, KMS and License
    Manager models before the Stubber answers (nothing leaves the machine). Skipped without the AWS SDK (the image
    and the publish-aws-marketplace workflow install it from requirements-aws.lock)."""
    boto3 = pytest.importorskip("boto3")
    from botocore.response import StreamingBody
    from botocore.stub import ANY, Stubber

    for name, value in (("AWS_ACCESS_KEY_ID", "AKIAEXAMPLEEXAMPLE00"), ("AWS_SECRET_ACCESS_KEY", "x" * 40),
                        ("AWS_EC2_METADATA_DISABLED", "true")):
        monkeypatch.setenv(name, value)
    s3, kms = boto3.client("s3", region_name=REGION), boto3.client("kms", region_name=REGION)
    lm = boto3.client("license-manager", region_name=REGION)
    s3s, kmss, lms = Stubber(s3), Stubber(kms), Stubber(lm)
    key, body = MATTER + "Assignation Quernardec.txt", DOC_ASSIGNATION.encode("utf-8")
    expiry = (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    lms.add_response("checkout_license", {
        "CheckoutType": "PROVISIONAL", "LicenseConsumptionToken": "tok-1", "Expiration": expiry, "IssuedAt": expiry,
        "EntitlementsAllowed": [{"Name": "concurrent_batch_workers", "Value": "1", "Unit": "Count"}],
        "SignedToken": "s" * 4096, "LicenseArn": f"arn:aws:license-manager::{OWNER}:license:l-1"},
        {"ProductSKU": SKU, "CheckoutType": "PROVISIONAL", "KeyFingerprint": ent.KEY_FINGERPRINT,
         "Entitlements": [{"Name": "concurrent_batch_workers", "Value": "1", "Unit": "Count"}], "ClientToken": ANY})
    s3s.add_response("list_objects_v2", {"Contents": [{"Key": key, "Size": len(body), "ETag": '"e1"'}],
                                         "IsTruncated": False},
                     {"Bucket": BUCKETS["in"], "Prefix": "incoming/", "MaxKeys": 1000, "ExpectedBucketOwner": OWNER})
    s3s.add_response("get_object", {"Body": StreamingBody(io.BytesIO(body), len(body)), "ETag": '"e1"'},
                     {"Bucket": BUCKETS["in"], "Key": key, "IfMatch": '"e1"', "ExpectedBucketOwner": OWNER})
    kmss.add_response("encrypt", {"CiphertextBlob": b"wrapped", "KeyId": VAULT_KEY},
                      {"KeyId": VAULT_KEY, "Plaintext": ANY, "EncryptionContext": sb.vault_encryption_context(JOB)})
    for bucket, name, key_arn in ((BUCKETS["vault"], f"vaults/{JOB}/{sb.VAULT_PASSPHRASE_NAME}", VAULT_KEY),
                                  (BUCKETS["vault"], f"vaults/{JOB}/{sb.VAULT_EXPORT_NAME}", VAULT_KEY),
                                  (BUCKETS["out"], f"pseudonymised/{JOB}/DOC_1.txt", OUTPUT_KEY),
                                  (BUCKETS["out"], f"pseudonymised/{JOB}/{sb.MANIFEST_NAME}", OUTPUT_KEY)):
        s3s.add_response("put_object", {"ETag": '"p"'}, {
            "Bucket": bucket, "Key": name, "Body": ANY, "ContentType": ANY, "ServerSideEncryption": "aws:kms",
            "SSEKMSKeyId": key_arn, "BucketKeyEnabled": True, "ExpectedBucketOwner": OWNER, "IfNoneMatch": "*",
            "ChecksumAlgorithm": "SHA256", "Metadata": ANY})
    lms.add_response("check_in_license", {}, {"LicenseConsumptionToken": "tok-1"})
    stream = io.StringIO()
    work = tmp_path / "work"
    work.mkdir()
    with s3s, kmss, lms:
        result = sb.run_job(sb.BatchConfig.from_env(batch_env()), ent.LicenseConfig.from_env(batch_env()), s3=s3,
                            kms=kms, license_client=lm, log=sb.SafeLog(stream), workdir=work)
        for stubber in (s3s, kmss, lms):
            stubber.assert_no_pending_responses()
    assert result.status == "succeeded", stream.getvalue()
    assert_clean(stream.getvalue())
    # ExtendLicenseConsumption, and a real ClientError whose message names a person
    lease = ent.Lease(token="tok-1", expiration=datetime.now(timezone.utc) + timedelta(minutes=5), entitlement="x")
    lms.add_response("extend_license_consumption", {"LicenseConsumptionToken": "tok-1", "Expiration": expiry},
                     {"LicenseConsumptionToken": "tok-1"})
    lms.add_client_error("checkout_license", service_error_code="NoEntitlementsAllowedException",
                         service_message=LEAKY_MESSAGE)
    with lms:
        ent.ensure_valid(lease, lm)
        with pytest.raises(ent.EntitlementError) as caught:
            ent.checkout_license(ent.LicenseConfig.from_env(lic_env()), lm)
    assert caught.value.code == "license_denied" and str(caught.value) == "license_denied"


def test_aws_image_workflow_is_manual_and_pinned():
    """The AWS image workflow never runs on its own, and every third-party action is pinned to a commit."""
    path = ROOT / ".github" / "workflows" / "publish-aws-marketplace.yml"
    text = path.read_text(encoding="utf-8")
    assert re.search(r"^on:\n  workflow_dispatch:\n", text, re.M)
    assert not re.search(r"^  (push|pull_request|release|schedule|workflow_run):", text, re.M)
    for ref in re.findall(r"uses: (\S+)", text):
        owner = ref.split("/", 1)[0]
        if owner not in ("actions", "docker") or ref.startswith(("actions/attest", "actions/upload-artifact")):
            assert re.search(r"@[0-9a-f]{40}$", ref), f"not pinned to a commit: {ref}"
    assert "--require-hashes" in text and "pytest" in text


def _dockerfile_stages() -> dict[str, list[str]]:
    stages: dict[str, list[str]] = {}
    current = None
    lines: list[str] = []
    for raw in (ROOT / "Dockerfile").read_text(encoding="utf-8").splitlines():
        if raw.startswith("#") or not raw.strip():
            continue
        if raw.startswith(" ") and lines:
            lines[-1] += " " + raw.strip()
            continue
        if raw.startswith("FROM "):
            current = raw.split(" AS ")[1].strip()
            stages[current] = lines = [raw]
            continue
        lines.append(raw)
    return stages


def test_dockerfile_default_target_is_the_unchanged_mcp_image():
    stages = _dockerfile_stages()
    assert list(stages) == ["base", "aws-marketplace", "mcp"]  # the last stage is what "docker build ." makes
    assert stages["base"][0] == "FROM python:3.12-slim AS base"
    mcp = stages["mcp"]
    assert mcp[0] == "FROM base AS mcp" and "USER 10001:10001" in mcp
    assert 'ENTRYPOINT ["ragbase-shield"]' in mcp and 'CMD ["mcp"]' in mcp
    base_and_mcp = " ".join(stages["base"] + mcp)
    assert "boto3" not in base_and_mcp and "aws-marketplace" not in base_and_mcp and "USER" not in " ".join(
        stages["base"])
    workflow = (ROOT / ".github" / "workflows" / "publish-ghcr.yml").read_text(encoding="utf-8")
    assert "target:" not in workflow  # GHCR keeps building the default (MCP) target


def test_dockerfile_aws_target_adds_batch_with_a_hashed_lock():
    aws = " ".join(_dockerfile_stages()["aws-marketplace"])
    assert aws.startswith("FROM base AS aws-marketplace")
    assert "--require-hashes" in aws and "--no-deps" in aws and "requirements-aws.lock" in aws
    for module in ("entrypoint.py", "shield_batch.py", "entitlement.py"):
        assert f"packaging/aws-marketplace/{module}" in aws
    assert "USER 10001:10001" in aws and 'CMD ["mcp"]' in aws and 'ENTRYPOINT ["ragbase-shield"]' in aws
    assert "COPY packaging/aws-marketplace/bin/ragbase-shield /usr/local/bin/ragbase-shield" in aws


def test_aws_image_launcher_runs_the_entrypoint_in_isolated_mode():
    """In the AWS image, "ragbase-shield" is a launcher: "ragbase-shield batch" is the job, the rest is the CLI."""
    launcher = AWS_DIR / "bin" / "ragbase-shield"
    lines = [ln for ln in launcher.read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]
    assert launcher.read_text(encoding="utf-8").startswith("#!/bin/sh\n")
    assert lines == ['exec /usr/local/bin/python -I -u -X utf8 /opt/ragbase-shield-aws/entrypoint.py "$@"']
    assert os.access(launcher, os.X_OK)
    if sys.platform != "win32":
        assert subprocess.run(["/bin/sh", "-n", str(launcher)], timeout=30).returncode == 0


def test_aws_sdk_is_pinned_with_hashes_and_never_a_package_dependency():
    lock = (AWS_DIR / "requirements-aws.lock").read_text(encoding="utf-8")
    pins = re.findall(r"^([A-Za-z0-9_.-]+)==\S+ \\\n((?:\s+--hash=sha256:[0-9a-f]{64}(?: \\)?\n)+)", lock, re.M)
    names = re.findall(r"^([A-Za-z0-9_.-]+)==", lock, re.M)
    assert pins and len(pins) == len(names) and {"boto3", "botocore", "s3transfer"} <= set(names)
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    dependencies = pyproject.split("dependencies = [", 1)[1].split("]", 1)[0]
    assert "boto" not in dependencies
    assert "boto" not in pyproject.split("[project.optional-dependencies]", 1)[1].split("[project.scripts]", 1)[0]


def test_library_never_imports_the_aws_modules():
    """The local-only library (tests/test_local_only.py) never imports the AWS SDK or the AWS modules."""
    for path in (ROOT / "src" / "ragbase_shield").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert not names & {"boto3", "botocore", "shield_batch", "entitlement", "entrypoint"}, path


# ================================================================================== 6. CloudFormation

def load_template() -> dict:
    yaml = pytest.importorskip("yaml")

    class CfnLoader(yaml.SafeLoader):
        pass

    def intrinsic(loader, suffix, node):
        name = suffix if suffix in ("Ref", "Condition") else "Fn::" + suffix
        if isinstance(node, yaml.ScalarNode):
            value = loader.construct_scalar(node)
            if suffix == "GetAtt":
                value = value.split(".", 1)
        elif isinstance(node, yaml.SequenceNode):
            value = loader.construct_sequence(node, deep=True)
        else:
            value = loader.construct_mapping(node, deep=True)
        return {name: value}

    CfnLoader.add_multi_constructor("!", intrinsic)
    return yaml.load(TEMPLATE.read_text(encoding="utf-8"), Loader=CfnLoader)


def _walk(node: Any):
    yield node
    if isinstance(node, dict):
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def _resources(t: dict, kind: str) -> dict[str, dict]:
    return {name: r for name, r in t["Resources"].items() if r["Type"] == kind}


def _statements(doc: dict) -> list[dict]:
    st = doc["Statement"]
    return st if isinstance(st, list) else [st]


def _as_list(value: Any) -> list:
    return value if isinstance(value, list) else [value]


def test_template_network_has_no_way_out_of_the_vpc():
    t = load_template()
    types = {r["Type"] for r in t["Resources"].values()}
    for banned in ("AWS::EC2::InternetGateway", "AWS::EC2::NatGateway", "AWS::EC2::EgressOnlyInternetGateway",
                   "AWS::EC2::VPCGatewayAttachment", "AWS::EC2::VPCPeeringConnection", "AWS::EC2::VPNGateway",
                   "AWS::EC2::TransitGatewayAttachment", "AWS::EC2::Route", "AWS::EC2::EIP"):
        assert banned not in types, banned
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "0.0.0.0/0" not in text and "::/0" not in text
    for subnet in _resources(t, "AWS::EC2::Subnet").values():
        assert subnet["Properties"]["MapPublicIpOnLaunch"] is False
    assign = [n["AssignPublicIp"] for n in _walk(t) if isinstance(n, dict) and "AssignPublicIp" in n]
    assert assign and set(assign) == {"DISABLED"}
    [task_sg] = [r for name, r in _resources(t, "AWS::EC2::SecurityGroup").items() if name == "TaskSecurityGroup"]
    assert "SecurityGroupIngress" not in task_sg["Properties"]


def test_template_vpc_endpoints():
    t = load_template()
    endpoints = _resources(t, "AWS::EC2::VPCEndpoint").values()
    services = {}
    for e in endpoints:
        p = e["Properties"]
        name = p["ServiceName"]["Fn::Sub"].split("${AWS::Region}.", 1)[1]
        services[name] = p
        assert "PolicyDocument" in p, name
    assert services["s3"]["VpcEndpointType"] == "Gateway"
    for name in ("kms", "ecr.api", "ecr.dkr", "logs", "sts", "license-manager"):
        assert services[name]["VpcEndpointType"] == "Interface" and services[name]["PrivateDnsEnabled"] is True
        for st in _statements(services[name]["PolicyDocument"]):
            assert st["Condition"]["StringEquals"]["aws:PrincipalAccount"] == {"Ref": "AWS::AccountId"}
    for st in _statements(services["s3"]["PolicyDocument"]):
        assert "*" not in _as_list(st["Action"]) and "s3:*" not in _as_list(st["Action"])


def test_template_has_three_private_kms_buckets():
    t = load_template()
    buckets = _resources(t, "AWS::S3::Bucket")
    assert set(buckets) == {"InputBucket", "OutputBucket", "VaultBucket"}
    keys = {"InputBucket": "DocumentsKey", "OutputBucket": "DocumentsKey", "VaultBucket": "VaultKey"}
    for name, bucket in buckets.items():
        p = bucket["Properties"]
        assert p["PublicAccessBlockConfiguration"] == {"BlockPublicAcls": True, "BlockPublicPolicy": True,
                                                       "IgnorePublicAcls": True, "RestrictPublicBuckets": True}
        [rule] = p["BucketEncryption"]["ServerSideEncryptionConfiguration"]
        assert rule["ServerSideEncryptionByDefault"]["SSEAlgorithm"] == "aws:kms"
        assert rule["ServerSideEncryptionByDefault"]["KMSMasterKeyID"] == {"Fn::GetAtt": [keys[name], "Arn"]}
        assert p["OwnershipControls"]["Rules"] == [{"ObjectOwnership": "BucketOwnerEnforced"}]
        assert "BucketName" not in p and bucket["DeletionPolicy"] == "Retain"
    policies = {r["Properties"]["Bucket"]["Ref"]: r["Properties"]["PolicyDocument"]
                for r in _resources(t, "AWS::S3::BucketPolicy").values()}
    assert set(policies) == set(buckets)
    for name, doc in policies.items():
        tls = [s for s in _statements(doc) if s["Effect"] == "Deny"
               and s.get("Condition", {}).get("Bool", {}).get("aws:SecureTransport") == "false"]
        assert tls, f"{name}: no TLS-only statement"
    for name, key in (("OutputBucket", "DocumentsKey"), ("VaultBucket", "VaultKey")):
        enforce = [s for s in _statements(policies[name]) if s["Effect"] == "Deny" and s["Action"] == "s3:PutObject"]
        assert enforce[0]["Condition"]["StringNotEquals"][
            "s3:x-amz-server-side-encryption-aws-kms-key-id"] == {"Fn::GetAtt": [key, "Arn"]}


def test_template_kms_keys_rotate_and_the_vault_key_is_separate():
    t = load_template()
    keys = _resources(t, "AWS::KMS::Key")
    assert set(keys) == {"DocumentsKey", "VaultKey"}
    for key in keys.values():
        p = key["Properties"]
        assert p["EnableKeyRotation"] is True and p["MultiRegion"] is False and key["DeletionPolicy"] == "Retain"
    vault_principals = [s["Principal"] for s in _statements(keys["VaultKey"]["Properties"]["KeyPolicy"])]
    assert all("Service" not in p for p in vault_principals)


def _role_statements(t: dict) -> dict[str, list[dict]]:
    out = {}
    for name, role in _resources(t, "AWS::IAM::Role").items():
        out[name] = [s for pol in role["Properties"].get("Policies", []) for s in _statements(pol["PolicyDocument"])]
    return out


def test_template_iam_is_least_privilege():
    t = load_template()
    allow = [s for sts in _role_statements(t).values() for s in sts if s["Effect"] == "Allow"]
    allow += [s for e in _resources(t, "AWS::EC2::VPCEndpoint").values()
              for s in _statements(e["Properties"]["PolicyDocument"])]
    for st in allow:
        actions = _as_list(st["Action"])
        assert "*" not in actions, st.get("Sid")
        for action in actions:
            if action.startswith("s3:"):
                assert "*" not in action and action in ("s3:ListBucket", "s3:GetObject", "s3:PutObject"), action
                assert st["Resource"] != "*" and "*" not in _as_list(st["Resource"]), st.get("Sid")
    task = _role_statements(t)["TaskRole"]
    s3_actions = {a for s in task for a in _as_list(s["Action"]) if a.startswith("s3:")}
    assert s3_actions == {"s3:ListBucket", "s3:GetObject", "s3:PutObject"}
    for name, role in _resources(t, "AWS::IAM::Role").items():
        [trust] = _statements(role["Properties"]["AssumeRolePolicyDocument"])
        assert trust["Condition"]["StringEquals"]["aws:SourceAccount"] == {"Ref": "AWS::AccountId"}, name
    wildcard_resources = {s["Sid"] for s in allow if s.get("Resource") == "*"}
    assert wildcard_resources <= {"EcrAuthorizationTokenHasNoResourceLevelPermission",
                                  "LicenceCheckHasNoResourceLevelPermission", "PullImagesWithThisAccountOnly",
                                  "CallerIdentityOfThisAccountOnly", "LicenceCheckOfThisAccountOnly"}


def test_template_fargate_task_is_hardened():
    t = load_template()
    [task] = _resources(t, "AWS::ECS::TaskDefinition").values()
    p = task["Properties"]
    assert p["RequiresCompatibilities"] == ["FARGATE"] and p["NetworkMode"] == "awsvpc"
    [c] = p["ContainerDefinitions"]
    assert c["User"] == "10001:10001" and c["ReadonlyRootFilesystem"] is True and c["Privileged"] is False
    assert c["LinuxParameters"]["Capabilities"]["Drop"] == ["ALL"] and c["Command"] == ["batch"]
    assert c["LogConfiguration"]["LogDriver"] == "awslogs"
    [group] = _resources(t, "AWS::Logs::LogGroup").values()
    assert group["Properties"]["KmsKeyId"] == {"Fn::GetAtt": ["DocumentsKey", "Arn"]}
    assert c["LogConfiguration"]["Options"]["awslogs-group"] == {"Ref": "BatchLogGroup"}
    names = {e["Name"] for e in c["Environment"]}
    required = {"SHIELD_EXPECTED_BUCKET_OWNER", "SHIELD_INPUT_BUCKET", "SHIELD_INPUT_PREFIX", "SHIELD_OUTPUT_BUCKET",
                "SHIELD_VAULT_BUCKET", "SHIELD_OUTPUT_KMS_KEY_ARN", "SHIELD_VAULT_KMS_KEY_ARN",
                "SHIELD_LICENSE_PRODUCT_SKU", "SHIELD_LICENSE_ENTITLEMENT"}
    assert required <= names <= set(sb.ENV_VARS) | {"HOME", "TMPDIR"}
    [cluster] = _resources(t, "AWS::ECS::Cluster").values()
    assert cluster["Properties"]["Configuration"]["ManagedStorageConfiguration"][
        "FargateEphemeralStorageKmsKeyId"] == {"Fn::GetAtt": ["DocumentsKey", "Arn"]}
    [machine] = _resources(t, "AWS::StepFunctions::StateMachine").values()
    params = machine["Properties"]["Definition"]["States"]["RunShieldBatch"]["Parameters"]
    assert params["EnableExecuteCommand"] is False and params["LaunchType"] == "FARGATE"
    overridden = {e["Name"] for e in params["Overrides"]["ContainerOverrides"][0]["Environment"]}
    assert overridden == {"SHIELD_INPUT_PREFIX", "SHIELD_JOB_ID"}


def test_template_marketplace_metadata():
    meta = load_template()["Metadata"]["RAGbaseShield::Marketplace"]
    assert "annual contract" in meta["PricingModel"] and "No free SKU" in meta["PricingModel"]
    assert "SCMP" in meta["Eula"] and "private offers" in meta["Trials"]
    assert ent.KEY_FINGERPRINT in meta["LicenceCheck"] and meta["Messaging"] == UNIFIED_MESSAGE


# ================================================================================== 7. documents and new files

def _new_files() -> list[Path]:
    files = sorted(p for p in AWS_DIR.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return files + [ROOT / "Dockerfile", ROOT / ".github" / "workflows" / "publish-aws-marketplace.yml",
                    Path(__file__)]


_FORBIDDEN = [
    (re.compile(r"[\u2014\u2013]"), "an em or en dash"),
    (re.compile(r"hors\s+RGPD", re.I), "'hors RGPD'"),
    (re.compile(r"100\s*%"), "a 100% claim"),
    (re.compile(r"\banonymi[sz](e|es|ent|ed|ing)\b", re.I), "a claim that Shield anonymises"),
    (re.compile(r"\b(?:outil|logiciel)\s+d'anonymisation\b", re.I), "'outil d'anonymisation'"),
    (re.compile(r"\b\d{1,4}\s*[-\u2010]?\s*(?:lawyers?|avocats?|attorneys?|juristes?|solicitors?)\b", re.I),
     "a headcount"),
    (re.compile(r"\b\d{1,4}[- ](?:person|people|personnes?)[- ](?:firm|cabinet|team|équipe)\b", re.I), "a headcount"),
    (re.compile(r"\b(?:paris|lyon|marseille|bordeaux|lille|nantes|toulouse|strasbourg|nice|rennes|montpellier)"
                r"[- ]based\b", re.I), "a city story"),
    (re.compile(r"\bcabinet\s+(?:parisien|lyonnais|bordelais|lillois|nantais|marseillais|toulousain|rennais)\b",
                re.I), "a city story"),
    (re.compile(r"\b(?:employment|labou?r|corporate|tax|family|criminal|litigation)[- ]law\s+(?:firm|boutique)\b",
                re.I), "a practice-area story"),
    (re.compile(r"\b(?:cabinet|boutique)\s+(?:de|en)\s+droit\s+(?:social|du travail|des affaires|fiscal|de la "
                r"famille|pénal)\b", re.I), "a practice-area story"),
    (re.compile(r"/Users/[a-z]|/home/(?!shield\b)[a-z][a-z0-9_-]*/|[A-Z]:\\Users\\|\.claude/projects|"
                r"agent_transcript", re.I), "private host context"),
]


@pytest.mark.parametrize("path", _new_files(), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_new_files_have_no_dash_over_claim_headcount_or_story(path):
    text = path.read_text(encoding="utf-8")
    if path == Path(__file__):
        text = text.split("_FORBIDDEN = [", 1)[0]  # the patterns below name what they look for
    for rx, label in _FORBIDDEN:
        m = rx.search(text)
        assert m is None, f"{path.relative_to(ROOT)}: {label}: {text[max(0, m.start() - 40):m.end() + 40]!r}"


def test_the_new_documents_exist_and_carry_the_unified_messaging():
    for name in NEW_DOCS:
        assert (DOCS_DIR / name).is_file(), name
    for name in ("CUSTOMER_DEPLOYED_FTR_PACK.md", "PAID_SKU_AND_SCMP_SPEC.md", "AWS_FRANCE_BLOG_ABSTRACT.md"):
        text = (DOCS_DIR / name).read_text(encoding="utf-8")
        assert UNIFIED_MESSAGE in " ".join(text.split()), name
        assert "pseudonymisation" in text.lower(), name
    blog = (DOCS_DIR / "AWS_FRANCE_BLOG_ABSTRACT.md").read_text(encoding="utf-8").lower()
    assert "pseudonymisation locale et réversible" in " ".join(blog.split())


def test_sku_spec_is_paid_from_day_one():
    text = " ".join((DOCS_DIR / "PAID_SKU_AND_SCMP_SPEC.md").read_text(encoding="utf-8").split())
    for phrase in ("No free SKU", "AWS License Manager", "SCMP", "private offer", "annual contract",
                   ent.KEY_FINGERPRINT, "concurrent_batch_workers"):
        assert phrase in text, phrase


def test_ftr_pack_covers_the_evidence():
    text = " ".join((DOCS_DIR / "CUSTOMER_DEPLOYED_FTR_PACK.md").read_text(encoding="utf-8").split())
    for phrase in ("```mermaid", "AssignPublicIp", "syft", "trivy", "attest", "kms:Encrypt", "Partner Central",
                   "Fail-closed matrix", "SOC 2", "least privilege", "shield-batch-fargate.yaml"):
        assert phrase.lower() in text.lower(), phrase


def test_release_checklist_names_the_chain_and_the_beta_bump():
    text = (DOCS_DIR / "V047_RELEASE_CHECKLIST.md").read_text(encoding="utf-8")
    for phrase in ("Trusted Publishing", "server.json", "MCP Registry", "0.4.6", "0.4.7",
                   '"Development Status :: 3 - Alpha"', '"Development Status :: 4 - Beta"'):
        assert phrase in text, phrase


def test_leak_audit_records_commands_and_results():
    text = (DOCS_DIR / "PUBLIC_REPO_LEAK_AUDIT.md").read_text(encoding="utf-8")
    assert "git grep" in text and "Result" in text and "git log" in text


_FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")


def _code_blocks(text: str) -> list[tuple[str, list[str]]]:
    out, fence, tag, body = [], None, "", []
    for line in text.splitlines():
        m = _FENCE.match(line)
        if m and fence is None:
            fence, tag, body = m.group(1), m.group(2).strip().lower(), []
        elif m and fence is not None and m.group(1)[0] == fence[0] and not m.group(2).strip():
            out.append((tag, body))
            fence = None
        elif fence is not None:
            body.append(line)
    assert fence is None, "a code block is not closed"
    return out


@pytest.mark.parametrize("name", NEW_DOCS)
def test_new_docs_shell_blocks_paste_into_zsh(name):
    """Same rules as the user docs (tests/test_docs.py): no comment in a shell block, and no zsh pattern,
    redirection or command separator outside quotes in an sh block."""
    text = (DOCS_DIR / name).read_text(encoding="utf-8")
    for tag, body in _code_blocks(text):
        if tag not in ("sh", "bash", "zsh", "shell", "console", "powershell", ""):
            continue
        for line in body:
            assert not re.search(r"(^|[ \t])#", line), f"{name}: comment in a {tag or 'plain'} block: {line!r}"
            if tag in ("sh", "bash", "zsh", "shell", "console"):
                bare = re.sub(r"\"[^\"]*\"|'[^']*'", "", line)
                assert not re.findall(r"[\[\]<>;*?]", bare), f"{name}: {line!r}"


@pytest.mark.parametrize("name", NEW_DOCS)
def test_new_docs_local_links_resolve(name):
    path = DOCS_DIR / name
    for target in re.findall(r"\]\(([^)\s]+)\)", path.read_text(encoding="utf-8")):
        if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
            continue
        assert (path.parent / target.split("#", 1)[0]).resolve().exists(), f"{name}: broken link {target}"

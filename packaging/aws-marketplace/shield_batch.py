"""RAGbase Shield S3 batch runner of the customer-deployed AWS Marketplace container (``ragbase-shield batch``).

One run is one job. Every supported document under ``s3://SHIELD_INPUT_BUCKET/SHIELD_INPUT_PREFIX`` is
pseudonymised by the RAGbase Shield engine through the same ``Service`` that serves the MCP tools:
``add_dossier`` reads the whole set first (a name found in one document is known in all of them), then
``read_document`` gives each masked text after the last check of the engine. Each masked text is written to
``s3://SHIELD_OUTPUT_BUCKET/SHIELD_OUTPUT_PREFIX<job_id>/DOC_n.txt``. The re-identification vault (codes and real
values, as a standard RAGbase Shield export file) goes to a separate bucket, ``SHIELD_VAULT_BUCKET``.

Order of a job, fail closed at each step:

1. The settings are read and checked. Nothing else happens when one is missing or wrong (exit 2).
2. One unit of the AWS Marketplace contract entitlement is checked out from AWS License Manager. Any failure
   stops the job before the first S3 request (exit 3). The unit is extended while the job runs.
3. The input objects are listed and downloaded into a private temporary folder (0700, files 0600).
4. The engine reads and masks every document. Each masked text must pass :func:`verify_output`: no registered
   value left (``Service.scan_text``), no checksummed IBAN, NIR, card number or e-mail address left, every code
   known to the vault, valid UTF-8. One failure stops the job: nothing is written anywhere (exit 1).
5. The vault is exported (scrypt + Fernet, with a random passphrase per job) and imported again into a scratch
   registry, to prove that every code of every output restores. The passphrase is encrypted with the customer's
   KMS key (``kms:Encrypt`` with an encryption context that names the job).
6. Only then come the writes: the vault objects (vault bucket, SSE-KMS), the masked outputs (output bucket,
   SSE-KMS), and the manifest last. The manifest is the commit marker: a job without one is not complete. Every
   write is conditional (``If-None-Match: *``, never an overwrite) and checks the bucket owner.
7. The licence unit is checked in and the temporary folder is deleted, also after a failure.

Logs: one JSON object per line on stdout, through :class:`SafeLog`. It accepts a fixed set of fields and checks
every value (codes, counts, durations, statuses, error codes). No object key, document text, name, path, bucket
or exception message is ever written. In the container process, library logs and warnings are turned off.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import shutil
import signal
import sys
import tempfile
import threading
import time
import unicodedata
import warnings
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping, Optional, TextIO

import entitlement as ent
from ragbase_shield import __version__
from ragbase_shield.engine.types import CODE_RE, KINDS, PREFIXES

# ------------------------------------------------------------------------------------------ constants

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_CONFIG = 2
EXIT_ENTITLEMENT = 3

ENV_REGIONS = ent.ENV_REGIONS
ENV_EXPECTED_OWNER = "SHIELD_EXPECTED_BUCKET_OWNER"
ENV_INPUT_BUCKET = "SHIELD_INPUT_BUCKET"
ENV_INPUT_PREFIX = "SHIELD_INPUT_PREFIX"
ENV_OUTPUT_BUCKET = "SHIELD_OUTPUT_BUCKET"
ENV_OUTPUT_PREFIX = "SHIELD_OUTPUT_PREFIX"
ENV_VAULT_BUCKET = "SHIELD_VAULT_BUCKET"
ENV_VAULT_PREFIX = "SHIELD_VAULT_PREFIX"
ENV_OUTPUT_KEY = "SHIELD_OUTPUT_KMS_KEY_ARN"
ENV_VAULT_KEY = "SHIELD_VAULT_KMS_KEY_ARN"
ENV_LOCALE = "SHIELD_LOCALE"
ENV_JOB_ID = "SHIELD_JOB_ID"
ENV_MAX_DOCUMENTS = "SHIELD_MAX_DOCUMENTS"
ENV_MAX_OBJECT_MB = "SHIELD_MAX_OBJECT_MB"
ENV_SKIP_UNPROCESSABLE = "SHIELD_SKIP_UNPROCESSABLE"
ENV_VARS = frozenset({
    ENV_EXPECTED_OWNER, ENV_INPUT_BUCKET, ENV_INPUT_PREFIX, ENV_OUTPUT_BUCKET, ENV_OUTPUT_PREFIX, ENV_VAULT_BUCKET,
    ENV_VAULT_PREFIX, ENV_OUTPUT_KEY, ENV_VAULT_KEY, ENV_LOCALE, ENV_JOB_ID, ENV_MAX_DOCUMENTS, ENV_MAX_OBJECT_MB,
    ENV_SKIP_UNPROCESSABLE, *ent.ENV_VARS,
})

DEFAULT_OUTPUT_PREFIX = "pseudonymised/"
DEFAULT_VAULT_PREFIX = "vaults/"
DEFAULT_MAX_DOCUMENTS = 5000
DEFAULT_MAX_OBJECT_MB = 50

#: Names of the objects a job writes under ``<prefix><job_id>/``.
VAULT_EXPORT_NAME = "vault.shield-export"
VAULT_PASSPHRASE_NAME = "vault-passphrase.kms"
MANIFEST_NAME = "manifest.json"
MANIFEST_FORMAT = "ragbase-shield-batch-manifest"

#: Encryption context of the KMS-encrypted vault passphrase (the task role may encrypt with it only).
CONTEXT_JOB = "ragbase-shield-job"
CONTEXT_PURPOSE = "ragbase-shield-purpose"
PURPOSE_VAULT = "vault-passphrase"

#: Kinds whose checksummed or structured form must never be left in a masked output (second canary).
STRICT_KINDS = frozenset({"IBAN", "NIR", "CARD", "EMAIL"})

#: ShieldError kinds of one document that make it unprocessable (not a failure of the engine itself).
_UNPROCESSABLE = {
    "document_unreadable": "document_unreadable",
    "unsupported_format": "document_unreadable",
    "document_locked": "document_unreadable",
    "document_unavailable": "document_unreadable",
    "document_too_large": "document_too_large",
    "document_too_long": "document_too_long",
}

BATCH_ERROR_CODES = frozenset({
    "config_missing", "config_invalid", "buckets_not_distinct",
    "s3_list_failed", "s3_read_failed", "s3_write_failed", "s3_object_exists",
    "input_key_refused", "input_object_too_large", "input_too_many_objects", "input_changed", "no_input_documents",
    "dossier_scan_failed", "document_set_mismatch", "document_unreadable", "document_needs_ocr",
    "document_too_large", "document_too_long", "pseudonymisation_failed",
    "canary_leak", "canary_failed", "output_malformed", "unknown_code_in_output",
    "vault_export_failed", "vault_verify_failed", "kms_encrypt_failed",
    "interrupted", "internal_error",
})
ERROR_CODES = BATCH_ERROR_CODES | ent.ERROR_CODES

_BUCKET_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")
_ACCOUNT_RE = re.compile(r"^[0-9]{12}$")
_REGION_RE = re.compile(r"^[a-z]{2,4}(?:-[a-z]+)+-[0-9]{1,2}$")
_KMS_KEY_ARN_RE = re.compile(r"^arn:aws(?:-[a-z]+)*:kms:([a-z0-9-]+):([0-9]{12}):key/[A-Za-z0-9-]{1,128}$")
JOB_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,62}$")
DOC_ID_RE = re.compile(r"^DOC_[0-9]{1,7}$")
_HEX12_RE = re.compile(r"^[0-9a-f]{12}$")
_VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+[A-Za-z0-9.+-]{0,20}$")
_TRUE = ("1", "true", "yes", "on")
_FALSE = ("0", "false", "no", "off")

#: Code prefix (both locales) -> engine kind, to count the codes of an output.
_KIND_BY_PREFIX = {p: kind for kind, (fr, en, _letters) in PREFIXES.items() for p in (fr, en)}

_CHUNK = 1 << 20


# ------------------------------------------------------------------------------------------ errors

class BatchError(Exception):
    """The job failed. ``code`` is a short machine code (:data:`ERROR_CODES`); the message is that code only."""

    def __init__(self, code: str):
        if code not in ERROR_CODES:
            code = "internal_error"
        super().__init__(code)
        self.code = code


class ConfigError(BatchError):
    """A setting is missing or invalid. ``env_var`` names it (a name from :data:`ENV_VARS`, never a value)."""

    def __init__(self, code: str, env_var: Optional[str] = None):
        super().__init__(code)
        self.env_var = env_var if env_var in ENV_VARS else None


class JobInterrupted(BaseException):
    """SIGTERM (ECS StopTask): the job stops where it is; a BaseException so no library handler swallows it."""


class _Unprocessable(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _aws_error_code(exc: BaseException) -> str:
    response = getattr(exc, "response", None)
    if isinstance(response, dict):
        return str((response.get("Error") or {}).get("Code") or "")
    return ""


# ------------------------------------------------------------------------------------------ safe JSON log

EVENTS = frozenset({
    "config_checked", "job_started", "entitlement_checked", "inputs_listed", "inputs_staged", "dossier_scanned",
    "document_done", "vault_stored", "outputs_stored", "license_extended", "license_checked_in", "job_finished",
})
STATUSES = frozenset({"started", "ok", "failed", "skipped", "succeeded"})
LEVELS = frozenset({"INFO", "WARNING", "ERROR"})


def _is_count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 10 ** 12


def _matches(rx: "re.Pattern[str]") -> Callable[[Any], bool]:
    return lambda value: isinstance(value, str) and rx.fullmatch(value) is not None


def _is_kind_counts(value: Any) -> bool:
    return isinstance(value, dict) and all(k in KINDS and _is_count(n) for k, n in value.items())


#: The only fields a log line may hold, each with the check its value must pass.
LOG_FIELDS: dict[str, Callable[[Any], bool]] = {
    "job_id": _matches(JOB_ID_RE),
    "doc_id": _matches(DOC_ID_RE),
    "sha256_key_prefix": _matches(_HEX12_RE),
    "file_count": _is_count,
    "ignored_count": _is_count,
    "documents_written": _is_count,
    "documents_skipped": _is_count,
    "entity_counts_by_kind": _is_kind_counts,
    "duration_ms": _is_count,
    "exit_code": _is_count,
    "extensions": _is_count,
    "status": lambda v: v in STATUSES,
    "error_code": lambda v: v in ERROR_CODES,
    "env_var": lambda v: v in ENV_VARS,
    "engine_version": _matches(_VERSION_RE),
    "locale": lambda v: v in ("fr", "en"),
}


class SafeLog:
    """Structured JSON log on a text stream (stdout in the container: CloudWatch Logs through awslogs).

    Each line is ``{"ts", "level", "logger", "event", <fields>}``. A field outside :data:`LOG_FIELDS`, or a value
    that fails its check, is never written: the line gets ``"schema_violation": true`` instead, so a coding mistake
    shows up in tests and in the logs without the value."""

    LOGGER = "ragbase-shield-batch"

    def __init__(self, stream: Optional[TextIO] = None, *, clock: Callable[[], datetime] = ent._utcnow):
        self._stream = stream
        self._clock = clock
        self._lock = threading.Lock()

    def emit(self, event: str, level: str = "INFO", **fields: Any) -> dict:
        record: dict[str, Any] = {
            "ts": self._clock().strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "level": level if level in LEVELS else "ERROR",
            "logger": self.LOGGER,
            "event": event if event in EVENTS else "schema_violation",
        }
        violation = event not in EVENTS or level not in LEVELS
        for name, value in fields.items():
            if value is None:
                continue
            check = LOG_FIELDS.get(name)
            if check is None or not check(value):
                violation = True
                continue
            record[name] = value
        if violation:
            record["schema_violation"] = True
        line = json.dumps(record, ensure_ascii=True, separators=(",", ":")) + "\n"
        stream = self._stream if self._stream is not None else sys.stdout
        with self._lock:
            try:
                stream.write(line)
                stream.flush()
            except Exception:  # noqa: BLE001 - a broken log stream never stops or leaks the job
                pass
        return record


# ------------------------------------------------------------------------------------------ settings

@dataclass(frozen=True)
class BatchConfig:
    """Checked settings of one job (from the environment of the ECS task, see :meth:`from_env`)."""

    region: str
    expected_bucket_owner: str
    input_bucket: str
    input_prefix: str
    output_bucket: str
    output_prefix: str
    vault_bucket: str
    vault_prefix: str
    output_kms_key_arn: str
    vault_kms_key_arn: str
    job_id: str
    locale: str = "fr"
    max_documents: int = DEFAULT_MAX_DOCUMENTS
    max_object_bytes: int = DEFAULT_MAX_OBJECT_MB * 1024 * 1024
    skip_unprocessable: bool = False

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None, *,
                 clock: Callable[[], datetime] = ent._utcnow) -> "BatchConfig":
        """Read and check every setting. Raises :class:`ConfigError` (code and variable name only)."""
        env = os.environ if env is None else env
        region_var = next((v for v in ENV_REGIONS if (env.get(v) or "").strip()), ENV_REGIONS[0])
        region = (env.get(region_var) or "").strip()
        if not region:
            raise ConfigError("config_missing", ENV_REGIONS[0])
        if not _REGION_RE.match(region):
            raise ConfigError("config_invalid", region_var)
        owner = _text(env, ENV_EXPECTED_OWNER, _ACCOUNT_RE)
        buckets = {name: _text(env, name, _BUCKET_RE)
                   for name in (ENV_INPUT_BUCKET, ENV_OUTPUT_BUCKET, ENV_VAULT_BUCKET)}
        if len(set(buckets.values())) != 3:
            raise ConfigError("buckets_not_distinct")
        keys = {name: _text(env, name, _KMS_KEY_ARN_RE) for name in (ENV_OUTPUT_KEY, ENV_VAULT_KEY)}
        for name, arn in keys.items():
            key_region, key_account = _KMS_KEY_ARN_RE.match(arn).groups()
            if key_region != region or key_account != owner:
                raise ConfigError("config_invalid", name)
        job_id = (env.get(ENV_JOB_ID) or "").strip()
        if job_id:
            if not JOB_ID_RE.match(job_id):
                raise ConfigError("config_invalid", ENV_JOB_ID)
        else:
            job_id = clock().strftime("job-%Y%m%d-%H%M%S-") + secrets.token_hex(4)
        locale = (env.get(ENV_LOCALE) or "fr").strip().lower()
        if locale not in ("fr", "en"):
            raise ConfigError("config_invalid", ENV_LOCALE)
        return cls(
            region=region,
            expected_bucket_owner=owner,
            input_bucket=buckets[ENV_INPUT_BUCKET],
            input_prefix=_prefix(env, ENV_INPUT_PREFIX, None),
            output_bucket=buckets[ENV_OUTPUT_BUCKET],
            output_prefix=_prefix(env, ENV_OUTPUT_PREFIX, DEFAULT_OUTPUT_PREFIX),
            vault_bucket=buckets[ENV_VAULT_BUCKET],
            vault_prefix=_prefix(env, ENV_VAULT_PREFIX, DEFAULT_VAULT_PREFIX),
            output_kms_key_arn=keys[ENV_OUTPUT_KEY],
            vault_kms_key_arn=keys[ENV_VAULT_KEY],
            job_id=job_id,
            locale=locale,
            max_documents=_number(env, ENV_MAX_DOCUMENTS, DEFAULT_MAX_DOCUMENTS, 1, 100_000),
            max_object_bytes=_number(env, ENV_MAX_OBJECT_MB, DEFAULT_MAX_OBJECT_MB, 1, 1024) * 1024 * 1024,
            skip_unprocessable=_flag(env, ENV_SKIP_UNPROCESSABLE),
        )


def _text(env: Mapping[str, str], name: str, pattern: "re.Pattern[str]") -> str:
    value = (env.get(name) or "").strip()
    if not value:
        raise ConfigError("config_missing", name)
    if not pattern.match(value):
        raise ConfigError("config_invalid", name)
    return value


def _prefix(env: Mapping[str, str], name: str, default: Optional[str]) -> str:
    """An S3 key prefix: not empty, ends with "/", no leading "/", no empty, "." or ".." part, no control or
    backslash character, at most 512 characters. ``default`` None makes the setting required."""
    value = env.get(name)
    if value is None or value == "":
        if default is None:
            raise ConfigError("config_missing", name)
        value = default
    if (len(value) > 512 or value != value.strip() or not value.endswith("/") or value.startswith("/")
            or "\\" in value or any(ord(c) < 32 or ord(c) == 127 for c in value)
            or any(part in ("", ".", "..") for part in value[:-1].split("/"))):
        raise ConfigError("config_invalid", name)
    return value


def _number(env: Mapping[str, str], name: str, default: int, low: int, high: int) -> int:
    raw = (env.get(name) or "").strip()
    if not raw:
        return default
    if not raw.isdigit() or not low <= int(raw) <= high:
        raise ConfigError("config_invalid", name)
    return int(raw)


def _flag(env: Mapping[str, str], name: str) -> bool:
    raw = (env.get(name) or "").strip().lower()
    if raw in ("",) + _FALSE:
        return False
    if raw in _TRUE:
        return True
    raise ConfigError("config_invalid", name)


def vault_encryption_context(job_id: str) -> dict[str, str]:
    """KMS encryption context of the vault passphrase of ``job_id`` (also needed to decrypt it)."""
    return {CONTEXT_JOB: job_id, CONTEXT_PURPOSE: PURPOSE_VAULT}


# ------------------------------------------------------------------------------------------ output checks

def codes_by_kind(text: str, store: Any) -> dict[str, set[str]]:
    """The entity codes of ``text`` per kind. Raises BatchError("unknown_code_in_output") for a code that
    ``store`` does not know (it could never be restored)."""
    out: dict[str, set[str]] = {}
    for m in CODE_RE.finditer(text):
        code = m.group()
        if code.startswith(("DOC_", "DOSSIER_", "OUTPUT_")):
            continue
        entity = store.get_by_code(code)
        if entity is None or _KIND_BY_PREFIX.get(code.rsplit("_", 1)[0]) != entity.kind:
            raise BatchError("unknown_code_in_output")
        out.setdefault(entity.kind, set()).add(code)
    return out


def verify_output(service: Any, dossier: Any, masked: Any) -> dict[str, set[str]]:
    """The checks every masked text must pass before anything is written (fail closed):

    - a ``str`` that encodes to UTF-8 and holds no NUL character (malformed output);
    - every entity code is known to the vault being exported (a code that cannot be restored is malformed);
    - the public canary of the engine (``Service.scan_text``) finds no registered value of the job;
    - no checksummed or structured IBAN, NIR, card number or e-mail address (:data:`STRICT_KINDS`) is left.

    Returns the codes of the text per kind."""
    if not isinstance(masked, str) or "\x00" in masked:
        raise BatchError("output_malformed")
    try:
        masked.encode("utf-8")
    except UnicodeEncodeError:
        raise BatchError("output_malformed") from None
    codes = codes_by_kind(masked, dossier)
    try:
        hits = service.scan_text(masked)
        from ragbase_shield.engine import detect_structured

        structured = [s for s in detect_structured(masked) if s.kind in STRICT_KINDS]
    except Exception:  # noqa: BLE001 - a canary that cannot run is a failed canary
        raise BatchError("canary_failed") from None
    if hits or structured:
        raise BatchError("canary_leak")
    return codes


# ------------------------------------------------------------------------------------------ licence keeper

class _LeaseKeeper:
    """Keeps the provisional checkout alive while a long step runs (``add_dossier`` of a large set): every
    ``interval`` seconds a background thread extends it when it ends soon. The job calls :meth:`check` between
    steps; a failed extension stops the job (fail closed)."""

    def __init__(self, lease: ent.Lease, client: Any, clock: Callable[[], datetime], interval: float = 300.0):
        self.lease, self.client, self.clock, self.interval = lease, client, clock, interval
        self.error: Optional[str] = None
        self.extensions = 0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="shield-license-keeper", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _renew(self) -> None:
        with self._lock:
            if self.error:
                raise ent.EntitlementError(self.error)
            before = self.lease.expiration
            try:
                ent.ensure_valid(self.lease, self.client, clock=self.clock)
            except ent.EntitlementError as exc:
                self.error = exc.code
                raise
            if self.lease.expiration != before:
                self.extensions += 1

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                self._renew()
            except Exception:  # noqa: BLE001 - recorded in self.error, raised by check()
                return

    def check(self) -> None:
        """Raise EntitlementError when the checkout is lost; extend it when it ends soon."""
        self._renew()

    def stop(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=30)


# ------------------------------------------------------------------------------------------ job

@dataclass
class JobResult:
    job_id: str
    status: str
    exit_code: int
    error_code: Optional[str] = None
    file_count: int = 0
    documents_written: int = 0
    documents_skipped: int = 0
    entity_counts_by_kind: dict[str, int] = field(default_factory=dict)


@dataclass
class _Input:
    key: str = field(repr=False)
    rel: str = field(repr=False)
    size: int
    etag: Optional[str] = field(repr=False)
    ref: str


@dataclass
class _Output:
    doc_id: str
    kind: str
    path: Path = field(repr=False)
    chars: int
    codes: dict[str, set[str]]


class _Job:
    """The steps of one job. Every method raises BatchError or EntitlementError on failure."""

    def __init__(self, cfg: BatchConfig, *, s3: Any, kms: Any, keeper: _LeaseKeeper, log: SafeLog, work: Path,
                 timer: Callable[[], float]):
        self.cfg, self.s3, self.kms, self.keeper, self.log, self.work, self.timer = (
            cfg, s3, kms, keeper, log, work, timer)
        self.passphrase = secrets.token_urlsafe(32)
        self.dossier_dir = work / cfg.job_id
        self.inputs: list[_Input] = []
        self.ignored = 0
        self.skipped: list[tuple[Optional[str], str]] = []
        self.outputs: list[_Output] = []
        self.written = 0  # masked outputs really written to the output bucket
        self.service: Any = None
        self.dossier: Any = None
        self.entity_counts: dict[str, int] = {}

    # -- helpers
    def key_ref(self, key: str) -> str:
        """``sha256_key_prefix`` of the logs: HMAC-SHA256 of the object key, keyed with the vault passphrase of
        the job (12 hex characters). A log reader cannot test a guessed file name; the vault holder can."""
        mac = hmac.new(self.passphrase.encode("ascii"), b"s3-key\x00" + key.encode("utf-8"), hashlib.sha256)
        return mac.hexdigest()[:12]

    def _ms(self, start: float) -> int:
        return max(0, int((self.timer() - start) * 1000))

    def _unprocessable(self, doc_id: Optional[str], code: str, ref: Optional[str]) -> None:
        """A document the engine cannot read: the job stops, unless SHIELD_SKIP_UNPROCESSABLE lets it go on
        without that document (nothing is written for it)."""
        if not self.cfg.skip_unprocessable:
            raise BatchError(code)
        self.skipped.append((doc_id, code))
        self.log.emit("document_done", level="WARNING", job_id=self.cfg.job_id, doc_id=doc_id,
                      sha256_key_prefix=ref, status="skipped", error_code=code)

    # -- 3. inputs
    def list_inputs(self) -> None:
        start = self.timer()
        token: Optional[str] = None
        while True:
            params: dict[str, Any] = {"Bucket": self.cfg.input_bucket, "Prefix": self.cfg.input_prefix,
                                      "MaxKeys": 1000, "ExpectedBucketOwner": self.cfg.expected_bucket_owner}
            if token:
                params["ContinuationToken"] = token
            try:
                page = self.s3.list_objects_v2(**params)
            except Exception:  # noqa: BLE001
                raise BatchError("s3_list_failed") from None
            if not isinstance(page, dict):
                raise BatchError("s3_list_failed")
            for obj in page.get("Contents") or []:
                self._plan(obj)
            if not page.get("IsTruncated"):
                break
            token = page.get("NextContinuationToken")
            if not token:
                raise BatchError("s3_list_failed")
        self.log.emit("inputs_listed", job_id=self.cfg.job_id, file_count=len(self.inputs),
                      ignored_count=self.ignored, documents_skipped=len(self.skipped), duration_ms=self._ms(start))
        if not self.inputs:
            raise BatchError("no_input_documents")

    def _plan(self, obj: Any) -> None:
        from ragbase_shield import config, documents

        key = obj.get("Key") if isinstance(obj, dict) else None
        size = obj.get("Size") if isinstance(obj, dict) else None
        if not isinstance(key, str) or not key.startswith(self.cfg.input_prefix):
            raise BatchError("s3_list_failed")
        # The vault keeps relative paths in NFC (a file name typed on a Mac is often NFD): so does the local copy.
        rel = unicodedata.normalize("NFC", key[len(self.cfg.input_prefix):])
        if not rel or rel.endswith("/"):
            self.ignored += 1  # a folder marker
            return
        parts = rel.split("/")
        if (any(p in ("", ".", "..") for p in parts) or "\\" in rel or ":" in rel[:3]
                or any(ord(c) < 32 or ord(c) == 127 for c in rel)
                or any(len(p.encode("utf-8")) > 255 for p in parts) or len(rel.encode("utf-8")) > 1024):
            raise BatchError("input_key_refused")  # no local path and no vault entry could hold it as it is
        if any(p.startswith((".", "~$")) or p == config.OUTPUT_DIR_NAME for p in parts) \
                or documents.kind_of(rel) is None:
            self.ignored += 1  # hidden, Office lock file, Shield output folder, or a format the engine cannot read
            return
        if not _is_count(size):
            raise BatchError("s3_list_failed")
        ref = self.key_ref(key)
        if size > self.cfg.max_object_bytes:
            self._unprocessable(None, "input_object_too_large", ref)
            return
        etag = obj.get("ETag")
        self.inputs.append(_Input(key=key, rel=rel, size=size, etag=etag if isinstance(etag, str) else None,
                                  ref=ref))
        if len(self.inputs) > self.cfg.max_documents:
            raise BatchError("input_too_many_objects")

    def stage(self) -> None:
        start = self.timer()
        self.dossier_dir.mkdir(mode=0o700)
        kept: list[_Input] = []
        for item in self.inputs:
            self.keeper.check()
            path = self.dossier_dir.joinpath(*item.rel.split("/"))
            try:
                self._download(item, path)
            except BatchError as exc:
                if exc.code != "input_object_too_large":
                    raise
                path.unlink(missing_ok=True)
                self._unprocessable(None, exc.code, item.ref)
                continue
            kept.append(item)
        self.inputs = kept
        self.log.emit("inputs_staged", job_id=self.cfg.job_id, file_count=len(kept),
                      documents_skipped=len(self.skipped), duration_ms=self._ms(start))
        if not kept:
            raise BatchError("no_input_documents")

    def _download(self, item: _Input, path: Path) -> None:
        try:  # two keys that need the same place on disk ("a.pdf" and "a.pdf/b.pdf", NFC and NFD forms)
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except OSError:
            raise BatchError("input_key_refused") from None
        params: dict[str, Any] = {"Bucket": self.cfg.input_bucket, "Key": item.key,
                                  "ExpectedBucketOwner": self.cfg.expected_bucket_owner}
        if item.etag:
            params["IfMatch"] = item.etag  # the version that was listed, or a clean failure
        body: Any = None
        total = 0
        try:
            with os.fdopen(fd, "wb") as fh:
                try:
                    answer = self.s3.get_object(**params)
                except Exception as exc:  # noqa: BLE001
                    code = _aws_error_code(exc)
                    raise BatchError("input_changed" if code in ("PreconditionFailed", "NoSuchKey", "412") else
                                     "s3_read_failed") from None
                body = answer.get("Body") if isinstance(answer, dict) else None
                if body is None:
                    raise BatchError("s3_read_failed")
                while True:
                    chunk = body.read(_CHUNK)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > self.cfg.max_object_bytes:
                        raise BatchError("input_object_too_large")
                    fh.write(chunk)
        except BatchError:
            raise
        except Exception:  # noqa: BLE001
            raise BatchError("s3_read_failed") from None
        finally:
            close = getattr(body, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:  # noqa: BLE001
                    pass

    # -- 4. engine
    def scan(self) -> None:
        from ragbase_shield.service import Service

        start = self.timer()
        try:
            self.service = Service(home=self.work / "home")
            # No title: the folder name (the job id) is no "X c. Y" title, so no party is made from it.
            summary = self.service.add_dossier(self.dossier_dir)
            self.dossier = self.service.registry.get(summary["code"])
            refs = self.dossier.documents()
        except Exception:  # noqa: BLE001 - ShieldError, VaultError, anything: fail closed with a code
            raise BatchError("dossier_scan_failed") from None
        if sorted(r.rel for r in refs) != sorted(i.rel for i in self.inputs):
            raise BatchError("document_set_mismatch")
        self.entity_counts = {}
        for entity in self.dossier.all():
            self.entity_counts[entity.kind] = self.entity_counts.get(entity.kind, 0) + 1
        self.log.emit("dossier_scanned", job_id=self.cfg.job_id, file_count=len(refs),
                      entity_counts_by_kind=self.entity_counts, duration_ms=self._ms(start))

    def mask_all(self) -> None:
        out_dir = self.work / "out"
        out_dir.mkdir(mode=0o700)
        refs_by_rel = {r.rel: r for r in self.dossier.documents()}
        for item in self.inputs:
            self.keeper.check()
            ref = refs_by_rel[item.rel]
            start = self.timer()
            try:
                masked = self._read_masked(ref.id)
            except _Unprocessable as exc:
                self._unprocessable(ref.id, exc.code, item.ref)
                continue
            codes = verify_output(self.service, self.dossier, masked)
            path = out_dir / f"{ref.id}.txt"
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(masked.encode("utf-8"))
            self.outputs.append(_Output(doc_id=ref.id, kind=ref.kind, path=path, chars=len(masked), codes=codes))
            self.log.emit("document_done", job_id=self.cfg.job_id, doc_id=ref.id, sha256_key_prefix=item.ref,
                          entity_counts_by_kind={k: len(v) for k, v in codes.items()},
                          duration_ms=self._ms(start), status="ok")
        if not self.outputs:
            raise BatchError("no_input_documents")

    def _read_masked(self, doc_id: str) -> str:
        """The whole masked text of one document, page by page through ``Service.read_document`` (the path of
        the MCP tool ``shield_read_document``: each page went through the last check)."""
        from ragbase_shield.service import MAX_READ_CHARS, ShieldError

        parts: list[str] = []
        start = 0
        while True:
            try:
                page = self.service.read_document(self.dossier.code, doc_id, start, MAX_READ_CHARS)
            except ShieldError as exc:
                if exc.kind in _UNPROCESSABLE:
                    raise _Unprocessable(_UNPROCESSABLE[exc.kind]) from None
                raise BatchError("pseudonymisation_failed") from None
            except Exception:  # noqa: BLE001
                raise BatchError("pseudonymisation_failed") from None
            if page.get("needs_ocr"):
                raise _Unprocessable("document_needs_ocr")
            text = page.get("text")
            if not isinstance(text, str):
                raise BatchError("output_malformed")
            parts.append(text)
            nxt = page.get("next")
            if nxt is None:
                return "".join(parts)
            if not isinstance(nxt, int) or nxt <= start:
                raise BatchError("output_malformed")
            start = nxt

    # -- 5. vault
    def build_vault(self) -> tuple[Path, bytes]:
        vault_dir = self.work / "vault"
        vault_dir.mkdir(mode=0o700)
        export = vault_dir / VAULT_EXPORT_NAME
        try:
            self.dossier.export(export, self.passphrase)
        except Exception:  # noqa: BLE001
            raise BatchError("vault_export_failed") from None
        self._verify_vault(export)
        try:
            answer = self.kms.encrypt(KeyId=self.cfg.vault_kms_key_arn, Plaintext=self.passphrase.encode("ascii"),
                                      EncryptionContext=vault_encryption_context(self.cfg.job_id))
        except Exception:  # noqa: BLE001
            raise BatchError("kms_encrypt_failed") from None
        blob = answer.get("CiphertextBlob") if isinstance(answer, dict) else None
        key_id = answer.get("KeyId") if isinstance(answer, dict) else None
        if not isinstance(blob, (bytes, bytearray)) or not blob or (key_id is not None
                                                                     and key_id != self.cfg.vault_kms_key_arn):
            raise BatchError("kms_encrypt_failed")
        return export, bytes(blob)

    def _verify_vault(self, export: Path) -> None:
        """Restore drill: import the export into a scratch registry and check that every code of every output
        gives the same kind and value there."""
        from ragbase_shield.vault import Registry

        folder = self.work / "restore-drill"
        folder.mkdir(mode=0o700)
        try:
            with Registry(home=self.work / "restore-drill-home") as registry:
                copy = registry.import_(export, self.passphrase, folder=folder)
                if len(copy.all()) != len(self.dossier.all()):
                    raise BatchError("vault_verify_failed")
                for out in self.outputs:
                    for codes in out.codes.values():
                        for code in codes:
                            mine, theirs = self.dossier.get_by_code(code), copy.get_by_code(code)
                            if theirs is None or (theirs.kind, theirs.value) != (mine.kind, mine.value):
                                raise BatchError("vault_verify_failed")
        except BatchError:
            raise
        except Exception:  # noqa: BLE001
            raise BatchError("vault_verify_failed") from None

    # -- 6. writes
    def _put(self, bucket: str, key: str, body: bytes, kms_key: str, content_type: str, what: str) -> None:
        self.keeper.check()
        try:
            self.s3.put_object(
                Bucket=bucket, Key=key, Body=body, ContentType=content_type,
                ServerSideEncryption="aws:kms", SSEKMSKeyId=kms_key, BucketKeyEnabled=True,
                ExpectedBucketOwner=self.cfg.expected_bucket_owner, IfNoneMatch="*", ChecksumAlgorithm="SHA256",
                Metadata={"shield-job-id": self.cfg.job_id, "shield-engine-version": __version__,
                          "shield-object": what})
        except Exception as exc:  # noqa: BLE001
            code = _aws_error_code(exc)
            raise BatchError("s3_object_exists" if code in ("PreconditionFailed", "ConditionalRequestConflict",
                                                             "412") else "s3_write_failed") from None

    def store_vault(self, export: Path, blob: bytes) -> None:
        start = self.timer()
        base = f"{self.cfg.vault_prefix}{self.cfg.job_id}/"
        self._put(self.cfg.vault_bucket, base + VAULT_PASSPHRASE_NAME, blob, self.cfg.vault_kms_key_arn,
                  "application/octet-stream", "vault-passphrase")
        self._put(self.cfg.vault_bucket, base + VAULT_EXPORT_NAME, export.read_bytes(), self.cfg.vault_kms_key_arn,
                  "application/octet-stream", "vault-export")
        self.log.emit("vault_stored", job_id=self.cfg.job_id, status="ok", duration_ms=self._ms(start))

    def store_outputs(self) -> None:
        start = self.timer()
        base = f"{self.cfg.output_prefix}{self.cfg.job_id}/"
        for out in self.outputs:
            self._put(self.cfg.output_bucket, base + f"{out.doc_id}.txt", out.path.read_bytes(),
                      self.cfg.output_kms_key_arn, "text/plain; charset=utf-8", "masked-text")
            self.written += 1
        self._put(self.cfg.output_bucket, base + MANIFEST_NAME, self.manifest(), self.cfg.output_kms_key_arn,
                  "application/json", "manifest")
        self.log.emit("outputs_stored", job_id=self.cfg.job_id, documents_written=len(self.outputs),
                      duration_ms=self._ms(start))

    def manifest(self) -> bytes:
        """The commit marker of the job, written last: codes, kinds and counts only (no key, name or bucket)."""
        data = {
            "format": MANIFEST_FORMAT, "version": 1, "job_id": self.cfg.job_id, "engine_version": __version__,
            "locale": self.cfg.locale, "status": "succeeded",
            "documents": [{"doc_id": o.doc_id, "output": f"{o.doc_id}.txt", "kind": o.kind, "chars": o.chars,
                           "codes_by_kind": {k: len(v) for k, v in sorted(o.codes.items())}} for o in self.outputs],
            "skipped": [{"doc_id": doc, "reason": code} for doc, code in self.skipped],
            "entity_counts_by_kind": dict(sorted(self.entity_counts.items())),
            "vault": {"format": "ragbase-shield-export", "kms_encryption_context_keys": [CONTEXT_JOB,
                                                                                           CONTEXT_PURPOSE]},
        }
        return (json.dumps(data, ensure_ascii=True, indent=2) + "\n").encode("ascii")


class _ScopedEnv:
    """Set environment variables for the time of a job, then put the old values back."""

    def __init__(self, values: Mapping[str, str]):
        self.values = dict(values)
        self.saved: dict[str, Optional[str]] = {}

    def __enter__(self) -> "_ScopedEnv":
        for name, value in self.values.items():
            self.saved[name] = os.environ.get(name)
            os.environ[name] = value
        return self

    def __exit__(self, *exc: Any) -> None:
        for name, old in self.saved.items():
            if old is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = old


def run_job(cfg: BatchConfig, lic: ent.LicenseConfig, *, s3: Any, kms: Any, license_client: Any, log: SafeLog,
            workdir: Optional[os.PathLike] = None, clock: Callable[[], datetime] = ent._utcnow,
            timer: Callable[[], float] = time.monotonic, keeper_interval: float = 300.0) -> JobResult:
    """Run one job with the given AWS clients (boto3 clients in the container, stand-ins in unit tests).

    The licence is checked out before the first S3 request; everything is masked and verified before the first
    write. Returns a :class:`JobResult`; never raises for a job failure (except KeyboardInterrupt)."""
    started = timer()
    result = JobResult(job_id=cfg.job_id, status="failed", exit_code=EXIT_FAILED)
    log.emit("job_started", job_id=cfg.job_id, engine_version=__version__, locale=cfg.locale, status="started")
    try:
        lease = ent.checkout_license(lic, license_client, clock=clock)
    except ent.EntitlementError as exc:
        log.emit("entitlement_checked", level="ERROR", job_id=cfg.job_id, status="failed", error_code=exc.code)
        result.error_code, result.exit_code = exc.code, EXIT_ENTITLEMENT
        return _finish(log, result, started, timer)
    log.emit("entitlement_checked", job_id=cfg.job_id, status="ok")
    keeper = _LeaseKeeper(lease, license_client, clock, keeper_interval)
    work: Optional[Path] = None
    job: Optional[_Job] = None
    try:
        work = Path(tempfile.mkdtemp(prefix="shield-batch-", dir=workdir))
        os.chmod(work, 0o700)
        env = {"RAGBASE_SHIELD_KEYRING": "0", "RAGBASE_SHIELD_HOME": str(work / "home"),
               "RAGBASE_SHIELD_LOCALE": cfg.locale, "RAGBASE_SHIELD_NER": "off"}
        with _ScopedEnv(env):
            keeper.start()
            job = _Job(cfg, s3=s3, kms=kms, keeper=keeper, log=log, work=work, timer=timer)
            job.list_inputs()
            job.stage()
            job.scan()
            job.mask_all()
            export, blob = job.build_vault()
            job.store_vault(export, blob)
            job.store_outputs()
        result.status, result.exit_code = "succeeded", EXIT_OK
    except ent.EntitlementError as exc:  # the checkout was lost or could not be extended during the job
        result.error_code, result.exit_code = exc.code, EXIT_ENTITLEMENT
    except BatchError as exc:
        result.error_code = exc.code
    except JobInterrupted:
        result.error_code = "interrupted"
    except Exception:  # noqa: BLE001 - never a traceback or a message: it could hold a value
        result.error_code = "internal_error"
    finally:
        keeper.stop()
        if job is not None:
            result.file_count = len(job.inputs)
            result.documents_written = job.written  # after a failed write: written, but not committed
            result.documents_skipped = len(job.skipped)
            result.entity_counts_by_kind = dict(job.entity_counts)
            if job.service is not None:
                try:
                    job.service.close()
                except Exception:  # noqa: BLE001
                    pass
        if keeper.extensions:
            log.emit("license_extended", job_id=cfg.job_id, extensions=keeper.extensions)
        try:
            ent.check_in_license(lease, license_client)
            log.emit("license_checked_in", job_id=cfg.job_id, status="ok")
        except ent.EntitlementError as exc:
            log.emit("license_checked_in", level="WARNING", job_id=cfg.job_id, status="failed",
                     error_code=exc.code)
        if work is not None:
            shutil.rmtree(work, ignore_errors=True)
    return _finish(log, result, started, timer)


def _finish(log: SafeLog, result: JobResult, started: float, timer: Callable[[], float]) -> JobResult:
    log.emit("job_finished", level="INFO" if result.status == "succeeded" else "ERROR", job_id=result.job_id,
             status=result.status, error_code=result.error_code, exit_code=result.exit_code,
             file_count=result.file_count, documents_written=result.documents_written,
             documents_skipped=result.documents_skipped, entity_counts_by_kind=result.entity_counts_by_kind,
             duration_ms=max(0, int((timer() - started) * 1000)))
    return result


# ------------------------------------------------------------------------------------------ process

class _ProcessGuards:
    """For the container process: library logs and warnings off (they are not checked by SafeLog), no traceback
    on stderr (an exception message may hold a value), SIGTERM stops the job cleanly. Everything is put back on
    exit, so tests can run :func:`main` in their own process."""

    def __init__(self, log: SafeLog):
        self.log = log

    def __enter__(self) -> "_ProcessGuards":
        self._disable = logging.root.manager.disable
        self._filters = list(warnings.filters)
        self._excepthook = sys.excepthook
        self._thread_hook = threading.excepthook
        self._sigterm = None
        logging.disable(logging.CRITICAL)
        warnings.simplefilter("ignore")
        sys.excepthook = self._excepthook_safe
        threading.excepthook = lambda args: None
        if threading.current_thread() is threading.main_thread():
            self._sigterm = signal.signal(signal.SIGTERM, self._on_sigterm)
        return self

    def __exit__(self, *exc: Any) -> None:
        logging.disable(self._disable)
        warnings.filters[:] = self._filters
        sys.excepthook = self._excepthook
        threading.excepthook = self._thread_hook
        if self._sigterm is not None:
            signal.signal(signal.SIGTERM, self._sigterm)

    @staticmethod
    def _on_sigterm(signum: int, frame: Any) -> None:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)  # one stop is enough: the cleanup must not be cut short
        raise JobInterrupted()

    def _excepthook_safe(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.log.emit("job_finished", level="ERROR", status="failed", error_code="internal_error",
                      exit_code=EXIT_FAILED)


def _aws_clients(region: str) -> tuple[Any, Any]:
    """The S3 and KMS clients of the AWS SDK (bounded retries and timeouts). Creating them makes no request."""
    try:
        import boto3
        from botocore.config import Config
    except ImportError:
        raise ent.EntitlementError("aws_sdk_missing") from None
    cfg = Config(region_name=region, retries={"mode": "standard", "max_attempts": 5}, connect_timeout=5,
                 read_timeout=60)
    return boto3.client("s3", config=cfg), boto3.client("kms", config=cfg)


def main(argv: Optional[list[str]] = None, *, clients: Optional[tuple[Any, Any, Any]] = None,
         stream: Optional[TextIO] = None, env: Optional[Mapping[str, str]] = None) -> int:
    """``ragbase-shield batch [--check-config]``: run one job from the SHIELD_* environment of the ECS task.

    Exit codes: 0 succeeded, 1 job failed (nothing written, or outputs without a manifest), 2 setting missing or
    invalid, 3 licence check failed. ``clients`` (S3, KMS, License Manager) is for unit tests only: there is no
    setting or variable that changes how the licence is checked."""
    parser = argparse.ArgumentParser(
        prog="ragbase-shield batch",
        description="Pseudonymise the documents of an S3 prefix into another bucket (RAGbase Shield, AWS "
                    "Marketplace image). Settings come from the SHIELD_* environment variables.")
    parser.add_argument("--check-config", action="store_true",
                        help="check the settings and exit, without any AWS request")
    args = parser.parse_args(argv)
    log = SafeLog(stream)
    with _ProcessGuards(log):
        try:
            cfg = BatchConfig.from_env(env)
            lic = ent.LicenseConfig.from_env(env)
        except (ConfigError, ent.EntitlementError) as exc:
            log.emit("config_checked", level="ERROR", status="failed", error_code=exc.code,
                     env_var=getattr(exc, "env_var", None))
            return EXIT_CONFIG
        log.emit("config_checked", job_id=cfg.job_id, status="ok", locale=cfg.locale)
        if args.check_config:
            return EXIT_OK
        try:
            if clients is None:
                license_client = ent.make_client(lic.region)
                s3, kms = _aws_clients(cfg.region)
            else:
                s3, kms, license_client = clients
        except ent.EntitlementError as exc:
            log.emit("job_finished", level="ERROR", job_id=cfg.job_id, status="failed", error_code=exc.code,
                     exit_code=EXIT_ENTITLEMENT)
            return EXIT_ENTITLEMENT
        try:
            return run_job(cfg, lic, s3=s3, kms=kms, license_client=license_client, log=log).exit_code
        except JobInterrupted:
            log.emit("job_finished", level="ERROR", job_id=cfg.job_id, status="failed", error_code="interrupted",
                     exit_code=EXIT_FAILED)
            return EXIT_FAILED


if __name__ == "__main__":  # pragma: no cover - the image runs it through entrypoint.py
    sys.exit(main())

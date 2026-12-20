"""Fail-closed AWS License Manager entitlement check for the RAGbase Shield AWS Marketplace container.

The paid AWS Marketplace listing (annual contract, ``docs/PAID_SKU_AND_SCMP_SPEC.md``) grants the buyer's account a
licence in AWS License Manager. Before the batch job reads a single S3 object, it checks out one unit of the
contract entitlement with ``CheckoutLicense``; it checks the unit back in with ``CheckInLicense`` at the end.

Rules (fail closed):

- A missing or invalid setting, a missing AWS SDK, a denied, expired or unknown licence, any License Manager error
  and any malformed answer raise :class:`EntitlementError`. The caller stops before any S3 access.
- The licence issuer is fixed: :data:`KEY_FINGERPRINT` is the AWS Marketplace issuer. A licence that the buyer
  issues to itself (another issuer) never passes.
- A provisional checkout lasts 60 minutes (AWS Marketplace seller guide); a long job extends it with
  ``ExtendLicenseConsumption`` before it ends (:func:`ensure_valid`).
- There is no bypass setting. Unit tests pass a client object (``client=``) that stands in for License Manager;
  the answer of that client goes through the same checks as a real one.
- An :class:`EntitlementError` holds a short code (``.code``) and, for a setting, the name of the environment
  variable (``.env_var``). It never holds an AWS error message, an ARN or a token.

This licence check meters the Marketplace image. It is not a copy protection: the engine is Apache-2.0 and anyone
can build it from source.
"""
from __future__ import annotations

import os
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping, Optional

#: Issuer fingerprint of the licences that AWS Marketplace issues (AWS License Manager documentation).
KEY_FINGERPRINT = "aws:294406891311:AWS/Marketplace:issuer-fingerprint"

#: Environment variables read by :meth:`LicenseConfig.from_env`.
ENV_PRODUCT_SKU = "SHIELD_LICENSE_PRODUCT_SKU"
ENV_ENTITLEMENT = "SHIELD_LICENSE_ENTITLEMENT"
ENV_UNIT = "SHIELD_LICENSE_UNIT"
ENV_LICENSE_REGION = "SHIELD_LICENSE_REGION"
ENV_REGIONS = ("AWS_REGION", "AWS_DEFAULT_REGION")
ENV_VARS = (ENV_PRODUCT_SKU, ENV_ENTITLEMENT, ENV_UNIT, ENV_LICENSE_REGION) + ENV_REGIONS

#: Units of a contract dimension: "Count" checks out one unit (a configurable dimension, for example concurrent
#: batch workers); "None" checks that the entitlement exists (a tiered dimension, or AWS::Marketplace::Usage).
UNITS = ("Count", "None")

#: A provisional checkout lasts a limited time; the job extends it when less than this is left.
RENEW_MARGIN = timedelta(minutes=15)
#: The licence must stay valid at least this long after a checkout or an extension.
MIN_VALIDITY = timedelta(minutes=2)

_SKU_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{2,127}$")
_ENTITLEMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_REGION_RE = re.compile(r"^[a-z]{2,4}(?:-[a-z]+)+-[0-9]{1,2}$")

#: License Manager error codes (the ``Error.Code`` of an AWS error) -> stable short codes.
_ERROR_CODES = {
    "NoEntitlementsAllowedException": "license_denied",
    "EntitlementNotAllowedException": "license_denied",
    "ResourceNotFoundException": "license_not_found",
    "AccessDeniedException": "license_access_denied",
    "AuthorizationException": "license_access_denied",
    "ThrottlingException": "license_throttled",
    "RateLimitExceededException": "license_throttled",
    "ValidationException": "license_request_invalid",
    "InvalidParameterValueException": "license_request_invalid",
    "RedirectException": "license_wrong_region",
    "UnsupportedDigitalSignatureMethodException": "license_signature_unsupported",
    "ServerInternalException": "license_service_error",
}

#: Every code an EntitlementError may carry (the batch log accepts these only).
ERROR_CODES = frozenset(_ERROR_CODES.values()) | {
    "license_config_missing", "license_config_invalid", "aws_sdk_missing", "license_check_failed",
    "license_expired", "license_response_invalid", "license_extend_failed", "license_checkin_failed",
}


class EntitlementError(Exception):
    """The licence check failed: stop before any S3 access. ``code`` is a short machine code (see
    :data:`ERROR_CODES`); ``env_var`` names the setting at fault, when there is one. The message holds these two
    and nothing else."""

    def __init__(self, code: str, env_var: Optional[str] = None):
        if code not in ERROR_CODES:
            code = "license_check_failed"
        if env_var is not None and env_var not in ENV_VARS:
            env_var = None
        super().__init__(code if env_var is None else f"{code} ({env_var})")
        self.code = code
        self.env_var = env_var


@dataclass(frozen=True)
class LicenseConfig:
    """What to check out: the AWS Marketplace product (``product_sku``: the product ID of the licence, a GUID in
    AWS License Manager), the contract dimension (``entitlement``, its API name), its ``unit`` (:data:`UNITS`)
    and the Region of the License Manager endpoint."""

    product_sku: str
    entitlement: str
    region: str
    unit: str = "Count"

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "LicenseConfig":
        """Read the settings. A missing or malformed one raises EntitlementError (no AWS call is made)."""
        env = os.environ if env is None else env
        sku = _required(env, ENV_PRODUCT_SKU, _SKU_RE)
        name = _required(env, ENV_ENTITLEMENT, _ENTITLEMENT_RE)
        unit = (env.get(ENV_UNIT) or "Count").strip()
        if unit not in UNITS:
            raise EntitlementError("license_config_invalid", ENV_UNIT)
        region = (env.get(ENV_LICENSE_REGION) or "").strip()
        var = ENV_LICENSE_REGION
        if not region:
            var = next((v for v in ENV_REGIONS if (env.get(v) or "").strip()), ENV_REGIONS[0])
            region = (env.get(var) or "").strip()
        if not region:
            raise EntitlementError("license_config_missing", ENV_REGIONS[0])
        if not _REGION_RE.match(region):
            raise EntitlementError("license_config_invalid", var)
        return cls(product_sku=sku, entitlement=name, region=region, unit=unit)


def _required(env: Mapping[str, str], name: str, pattern: "re.Pattern[str]") -> str:
    value = (env.get(name) or "").strip()
    if not value:
        raise EntitlementError("license_config_missing", name)
    if not pattern.match(value):
        raise EntitlementError("license_config_invalid", name)
    return value


@dataclass
class Lease:
    """One checked-out unit of the entitlement. ``token`` is the LicenseConsumptionToken (never logged)."""

    token: str = field(repr=False)
    expiration: datetime
    entitlement: str
    checked_in: bool = False

    def needs_renewal(self, now: datetime) -> bool:
        return self.expiration - now < RENEW_MARGIN


def make_client(region: str) -> Any:
    """A License Manager client of the AWS SDK (boto3), with bounded retries and timeouts."""
    try:
        import boto3
        from botocore.config import Config
    except ImportError:
        raise EntitlementError("aws_sdk_missing") from None
    try:
        cfg = Config(region_name=region, retries={"mode": "standard", "max_attempts": 5},
                     connect_timeout=5, read_timeout=30)
        return boto3.client("license-manager", config=cfg)
    except Exception:  # noqa: BLE001 - any SDK failure is a failed check, never a pass
        raise EntitlementError("license_check_failed") from None


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _error_code(exc: BaseException) -> str:
    """The short code of an SDK exception, from its AWS error code only (never its message)."""
    response = getattr(exc, "response", None)
    aws_code = ""
    if isinstance(response, dict):
        aws_code = str((response.get("Error") or {}).get("Code") or "")
    return _ERROR_CODES.get(aws_code, "license_check_failed")


def _parse_time(value: Any) -> Optional[datetime]:
    """An ISO 8601 time of License Manager ("2026-12-20T18:30:00Z", or a datetime): aware UTC, else None."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _valid_until(answer: Any, now: datetime) -> datetime:
    """The expiration of a checkout or an extension. Raises when it is missing, malformed or too close."""
    if not isinstance(answer, dict):
        raise EntitlementError("license_response_invalid")
    expiration = _parse_time(answer.get("Expiration"))
    if expiration is None:
        raise EntitlementError("license_response_invalid")
    if expiration - now < MIN_VALIDITY:
        raise EntitlementError("license_expired")
    return expiration


def _wanted(config: LicenseConfig) -> dict[str, str]:
    """The entitlement asked for: one unit of a "Count" dimension, or the presence of a "None" one."""
    if config.unit == "None":
        return {"Name": config.entitlement, "Unit": "None"}
    return {"Name": config.entitlement, "Value": "1", "Unit": "Count"}


def checkout_license(config: LicenseConfig, client: Any = None, *,
                     clock: Callable[[], datetime] = _utcnow) -> Lease:
    """Check out one unit of ``config.entitlement`` of the AWS Marketplace licence. Fail closed.

    ``client``: a License Manager client; ``None`` builds the boto3 one. Tests pass a stand-in object with a
    ``checkout_license(**params)`` method: its answer is checked like a real one (there is no other way around
    the check)."""
    if not isinstance(config, LicenseConfig) or config.unit not in UNITS:
        raise EntitlementError("license_config_invalid")
    if client is None:
        client = make_client(config.region)
    request = {
        "ProductSKU": config.product_sku,
        "CheckoutType": "PROVISIONAL",
        "KeyFingerprint": KEY_FINGERPRINT,
        "Entitlements": [_wanted(config)],
        "ClientToken": uuid.uuid4().hex,
    }
    try:
        answer = client.checkout_license(**request)
    except EntitlementError:
        raise
    except Exception as exc:  # noqa: BLE001 - every SDK, network or stand-in failure denies
        raise EntitlementError(_error_code(exc)) from None
    now = clock()
    expiration = _valid_until(answer, now)
    token = answer.get("LicenseConsumptionToken")
    if not isinstance(token, str) or not token.strip():
        raise EntitlementError("license_response_invalid")
    allowed = answer.get("EntitlementsAllowed")
    if not isinstance(allowed, list) or not any(
            isinstance(e, dict) and e.get("Name") == config.entitlement for e in allowed):
        raise EntitlementError("license_denied")
    checkout_type = answer.get("CheckoutType")
    if checkout_type is not None and checkout_type != "PROVISIONAL":
        raise EntitlementError("license_response_invalid")
    return Lease(token=token, expiration=expiration, entitlement=config.entitlement)


def extend_license(lease: Lease, client: Any, *, clock: Callable[[], datetime] = _utcnow) -> Lease:
    """Extend a provisional checkout (``ExtendLicenseConsumption``). Fail closed: any error raises."""
    if lease.checked_in:
        raise EntitlementError("license_extend_failed")
    try:
        answer = client.extend_license_consumption(LicenseConsumptionToken=lease.token)
    except Exception as exc:  # noqa: BLE001
        code = _error_code(exc)
        raise EntitlementError("license_extend_failed" if code == "license_check_failed" else code) from None
    lease.expiration = _valid_until(answer, clock())
    token = answer.get("LicenseConsumptionToken") if isinstance(answer, dict) else None
    if isinstance(token, str) and token.strip():
        lease.token = token
    return lease


def ensure_valid(lease: Lease, client: Any, *, clock: Callable[[], datetime] = _utcnow) -> Lease:
    """Between two steps of a long job: extend the checkout when it ends soon; raise when it cannot be."""
    now = clock()
    if lease.checked_in or lease.expiration <= now:
        raise EntitlementError("license_expired")
    if lease.needs_renewal(now):
        extend_license(lease, client, clock=clock)
    return lease


def check_in_license(lease: Lease, client: Any) -> None:
    """Give the unit back (``CheckInLicense``). Raises EntitlementError("license_checkin_failed") on failure;
    a unit that is not checked in is freed by License Manager when the checkout expires."""
    if lease.checked_in:
        return
    try:
        client.check_in_license(LicenseConsumptionToken=lease.token)
    except Exception:  # noqa: BLE001
        raise EntitlementError("license_checkin_failed") from None
    lease.checked_in = True


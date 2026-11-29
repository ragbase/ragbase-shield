"""0.4.5: direct download of a published model release. The ONLY network client of the library.

Shield makes no network call at run time. ``ragbase-shield ner download`` is the one step that a user starts to
fetch the optional models of Précis. Most models come through ``huggingface_hub``. The fine-tuned English member
comes from its immutable GitHub release and is read here.

Limits, checked by tests (``tests/test_local_only.py``, ``tests/test_v045_ft2_download.py``):
- only ``ner.download_model`` imports this module;
- only HTTPS addresses under ``RELEASE_PREFIX`` are read (the redirect of GitHub to its file host is followed, the
  file is then checked);
- each file must have its published size and SHA-256, and the snapshot folder appears only when every file is
  right (one rename), so an interrupted or wrong download leaves nothing that Shield would use.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import ssl
import tempfile
import urllib.request
from pathlib import Path
from typing import Callable, Iterable, Optional

#: The public repository of the RAGbase Shield model releases (immutable releases).
RELEASE_PREFIX = "https://github.com/ragbase/ragbase-shield-models/releases/download/"

_BAD = ("..", "?", "#", "@", "\\", " ", "\t", "\n", "\r", "%")


def check_url(url: str) -> str:
    """The release address without a final ``/``, or ``ValueError`` when it is not ``RELEASE_PREFIX`` followed by
    one plain tag (no ``/``, ``..``, query, fragment, user part, escape or space)."""
    tag = url[len(RELEASE_PREFIX):].rstrip("/") if url.startswith(RELEASE_PREFIX) else ""
    if not tag or "/" in tag or any(b in tag for b in _BAD):
        raise ValueError(f"refused download address: {url!r} (only {RELEASE_PREFIX}<tag>)")
    return RELEASE_PREFIX + tag


def tls_context() -> ssl.SSLContext:
    """TLS context: the CA file of ``SSL_CERT_FILE`` / ``REQUESTS_CA_BUNDLE`` when set, else the certifi bundle
    (installed with huggingface_hub), else the system store."""
    cafile: Optional[str] = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
    if not cafile:
        try:
            import certifi  # type: ignore

            cafile = certifi.where()
        except Exception:  # noqa: BLE001  # no certifi: the system store
            cafile = None
    return ssl.create_default_context(cafile=cafile) if cafile else ssl.create_default_context()


def fetch_release(url: str, files: Iterable[tuple[str, int, str]], final: Path, *, key: str, user_agent: str,
                  log_fn: Callable[[str], None]) -> None:
    """Download each ``(name, size, sha256)`` of ``files`` from ``url/<name>`` into the folder ``final``.

    The files go to a temporary folder next to ``final``. ``final`` is replaced only when every file has its
    published size and SHA-256. Raises ``RuntimeError`` (nothing installed) on a wrong file or a network error."""
    base = check_url(url)
    files = tuple(files)
    final.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=f".{final.name[:8]}-", dir=str(final.parent)))
    ctx = tls_context()
    try:
        for name, size, sha in files:
            if "/" in name or name in ("", ".", ".."):
                raise RuntimeError(f"{key}: refused file name {name!r}. Nothing was installed.")
            h = hashlib.sha256()
            n = 0
            req = urllib.request.Request(f"{base}/{name}", headers={"User-Agent": user_agent})
            with urllib.request.urlopen(req, timeout=60, context=ctx) as resp, open(tmp / name, "wb") as out:
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    n += len(chunk)
                    if n > size:
                        break
                    h.update(chunk)
                    out.write(chunk)
            if n != size or h.hexdigest() != sha:
                raise RuntimeError(f"{key}: {name} differs from the published file ({n} bytes, SHA-256 "
                                   f"{h.hexdigest()[:12]}...; expected {size} bytes, {sha[:12]}...). Nothing was "
                                   f"installed.")
            log_fn(f"  {name}: {n} bytes, SHA-256 ok")
        if final.exists():
            shutil.rmtree(final)
        os.replace(tmp, final)
    except OSError as exc:  # network (URLError, timeouts) and disk errors
        raise RuntimeError(f"{key}: the download failed ({exc}). Nothing was installed.") from None
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)

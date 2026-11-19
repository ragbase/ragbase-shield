"""Development tools that run only on the cloud test machine, and only when a flag file is present.

The normal suite skips both tests. To run one, put an empty file RUN_B3 or RUN_SPEED next to this file in the
working copy, sync, and start the kit task pytest with ``--tests tests/devtools/test_cloud_devtools.py``. The
results are written next to the junit file of the run, so ``endev.py fetch --task pytest`` brings them back.
Never commit a flag file.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
SETS = Path("/opt/endev/work/sets")
VENVS = Path("/opt/endev/venvs")


def _out_dir(request) -> Path:
    xml = getattr(request.config.option, "xmlpath", None)
    return Path(xml).parent if xml else HERE


def _env() -> dict:
    return {k: v for k, v in os.environ.items() if not k.startswith("RAGBASE_SHIELD_")}


@pytest.mark.skipif(not (HERE / "RUN_B3").exists() or not (SETS / "privacybench").is_dir(),
                    reason="cloud development tool (flag file RUN_B3)")
def test_b3_dump_privacybench(request):
    out = _out_dir(request) / "b3_dump.json"
    p = subprocess.run([sys.executable, "-B", str(HERE / "b3_vault_dump.py"), str(SETS / "privacybench"), str(out)],
                       env=_env(), capture_output=True, text=True, timeout=3 * 3600)
    (out.parent / "b3_dump.log").write_text(p.stdout[-20000:] + "\n" + p.stderr[-20000:], encoding="utf-8")
    assert p.returncode == 0, p.stderr[-2000:]


@pytest.mark.skipif(not (HERE / "RUN_SPEED").exists() or not (VENVS / "base").exists(),
                    reason="cloud development tool (flag file RUN_SPEED)")
def test_speed_probe(request):
    out = _out_dir(request) / "speed.json"
    engines = [f"base={VENVS / 'base' / 'bin' / 'python'}"]
    if (VENVS / "merged1").exists():
        engines.append(f"merged1={VENVS / 'merged1' / 'bin' / 'python'}")
    engines.append(f"copy={sys.executable}")
    p = subprocess.run([sys.executable, "-B", str(HERE / "speed_probe.py"), str(out), *engines],
                       env=_env(), capture_output=True, text=True, timeout=3 * 3600)
    (out.parent / "speed.log").write_text(p.stdout[-20000:] + "\n" + p.stderr[-20000:], encoding="utf-8")
    assert p.returncode == 0, p.stderr[-2000:]

"""Entrypoint of the RAGbase Shield AWS Marketplace image (Docker target ``aws-marketplace``).

``batch`` runs the S3 batch job (:func:`shield_batch.main`). Every other command is the unchanged
``ragbase-shield`` command line (:func:`ragbase_shield.cli.main`), so the default ``CMD ["mcp"]`` starts the same
stdio MCP server as the default image, and ``doctor``, ``mask``, ``verify``... work as usual.

The image runs this file with ``python -I`` (isolated mode: no current folder, no user site, no PYTHON*
variables on ``sys.path``). The folder of this file is added explicitly; it is owned by root and read-only.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent


def main(argv: Optional[list[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["batch"]:
        if str(HERE) not in sys.path:
            sys.path.insert(0, str(HERE))
        import shield_batch

        return shield_batch.main(args[1:])
    from ragbase_shield.cli import main as cli_main

    return cli_main(args)


if __name__ == "__main__":
    sys.exit(main())

"""I18N-87 (DA-72): marcadores de deprecacao do check_semantic_drift em ingles.

Cada marcador ingles, numa linha com porte=solo, tira a violacao (vermelho antes).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import check_semantic_drift as drift

from test_check_semantic_drift import _minimal_plugin  # noqa: E402

MARCADORES_EN = ("do not write", "does not exist", "never write", "read as", "to early")


@pytest.mark.parametrize("marcador", MARCADORES_EN)
def test_marcador_ingles_de_deprecacao_permite_solo(tmp_path: Path, marcador: str) -> None:
    solo = "so" + "lo"
    linha = f"Porte={solo}: {marcador} early.\n"
    root = _minimal_plugin(tmp_path, extra_files={"docs/ORG.md": linha})
    report = drift.run(root)
    assert report.ok, [f.message for f in report.findings]

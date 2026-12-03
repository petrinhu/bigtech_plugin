"""Achado BAIXO (revisao de conferencia 2.3.14): git_cru definia _dentro duas vezes.

A segunda definicao, sem normcase/abspath, sombreava a primeira. No NT, um
repositorio legitimo cuja caixa difere entre gitdir e worktree era recusado.
"""
import os
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import git_cru  # noqa: E402


def test_so_existe_uma_definicao_de_dentro():
    fonte = (TOOLS / "git_cru.py").read_text(encoding="utf-8")
    assert fonte.count("\ndef _dentro(") == 1


def test_dentro_ignora_caixa_no_nt(tmp_path):
    if os.name != "nt":
        pytest.skip("diferenca de caixa so importa no NT (NTFS); nominal fora dele")
    raiz = tmp_path / "Repo"
    filho = raiz / "gitdir"
    filho.mkdir(parents=True)
    assert git_cru._dentro(str(filho).upper(), str(raiz).lower()) is True


def test_dentro_recusa_irmao_com_prefixo_comum(tmp_path):
    raiz = tmp_path / "repo"
    irmao = tmp_path / "repo2" / "x"
    assert git_cru._dentro(str(irmao), str(raiz)) is False

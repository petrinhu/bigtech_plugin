"""Lacunas r3 do comando (AP-3b, mutacao independente r2): identidade do executavel do claude.

A regra vem do docstring de _executavel_claude (autopilot_cmd.py): a identidade e pelo executavel
real (realpath), nunca pelo nome do link nem por argv[0]. A especificacao lida na rodada nao fixa
esse ponto (lacuna de teste), entao o teste pina o comportamento atual do codigo.
"""

from __future__ import annotations

import sys

import autopilot_cmd as cmd
import pytest

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"),
                                reason="secao 16: so Linux e macOS")


def test_link_com_nome_claude_para_executavel_sleep_nao_e_claude_C12(tmp_path):
    """Mutante C12: identidade pelo nome do link (basename do argumento) em vez do realpath.
    O controle com executavel real chamado claude garante que o teste mede o realpath."""
    outro = tmp_path / "outro"
    outro.mkdir()
    real = outro / "sleep"
    real.write_text("#!/bin/sh\n", encoding="utf-8")
    real.chmod(0o755)
    link = tmp_path / "claude"
    link.symlink_to(real)
    binario = tmp_path / "bin"
    binario.mkdir()
    controle = binario / "claude"
    controle.write_text("#!/bin/sh\n", encoding="utf-8")
    controle.chmod(0o755)

    assert cmd._executavel_claude(str(controle), [str(controle)]) is True
    assert cmd._executavel_claude(str(link), [str(link)]) is False

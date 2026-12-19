"""Banner do autopilot em yolo: o nivel aparece uma vez e a validade vem colada a ele.

Antes: "Autopilot ligado há 5h. nível yolo. yolo até 22:40. Regras: ..." (a palavra repetida).
Depois: "Autopilot ligado há 5h. nível yolo até 22:40. Regras: ...".
"""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import autopilot_cmd as cmd
import pytest
from autopilot_cmd_helpers import (
    cria_configuracao,
    cria_repositorio,
    grava_bandeira,
    payload_prompt,
)

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "bandeira ativa exige plataforma suportada (secao 16): so POSIX"))


class _Escritor:
    def __call__(self, cwd, prompt, **kwargs):
        return SimpleNamespace(
            acao="SEM_ESCRITA", motivo="", arquivo=None, registro=None, pendencias=()
        )


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    repo = cria_repositorio(tmp_path)
    config_dir, home, state_home = cria_configuracao(tmp_path)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(config_dir))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", str(Path(cmd.HOOKS_DIR).parent))
    monkeypatch.setattr(cmd, "sessao_nao_humana", lambda: False)
    return SimpleNamespace(repo=repo, config_dir=config_dir, state_home=state_home)


def _banner_yolo(ambiente, agora: int) -> str:
    grava_bandeira(
        ambiente.config_dir, ambiente.state_home, ambiente.repo, nivel="yolo", agora=agora
    )
    banner = cmd.processa(
        payload_prompt("oi", ambiente.repo), escritor=_Escritor(), plataforma="linux", agora=agora
    )
    assert banner is not None
    return banner


def test_yolo_mostra_nivel_e_validade_colados_uma_unica_vez(ambiente):
    agora = int(time.time())
    banner = _banner_yolo(ambiente, agora)
    assert re.search(r"nível yolo até \d{2}:\d{2}\. Regras: ", banner), banner


def test_yolo_nao_repete_a_palavra_yolo_no_banner(ambiente):
    agora = int(time.time())
    banner = _banner_yolo(ambiente, agora)
    assert banner.count("yolo") == 1, banner
    assert "nível yolo. yolo" not in banner

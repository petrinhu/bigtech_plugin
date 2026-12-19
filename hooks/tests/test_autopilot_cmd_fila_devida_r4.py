"""Rodada 4: a nota do hook avisa a fila devida quando /autopilot --on acorda uma sessao dormindo.

Contrato skills/autopilot/references/flag-v2.md, secoes 2.4 e 8 (tabela de --on): a partir de SLEEP,
--on "works as --wake (the queue is reported as due, never consumed)". O escritor ja devolve
Resultado.fila_devida; o hook precisa mostrar o aviso, porque a SKILL (secao 2) manda entregar a fila
quando a nota diz que ela esta devida.

Usa o escritor real (autopilot_flag.aplicar_ordem) em um repositorio temporario: a transicao e a do
disco, nao um gravador de mentira.
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import autopilot_cmd as cmd
import pytest
from autopilot_cmd_helpers import cria_configuracao, cria_repositorio, payload_prompt

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "bandeira ativa exige plataforma suportada (secao 16): so POSIX"))

AVISO_FILA = "Fila devida"


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    repo = cria_repositorio(tmp_path)
    config_dir, home, state_home = cria_configuracao(tmp_path)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(config_dir))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", str(Path(cmd.HOOKS_DIR).parent))
    monkeypatch.setattr(cmd, "sessao_nao_humana", lambda: False)
    return SimpleNamespace(repo=repo, state_home=state_home)


def _ordem(amb, texto: str) -> str | None:
    return cmd.processa(payload_prompt(texto, amb.repo), plataforma="linux")


def _fila_com_pendencia(amb):
    fila = amb.state_home / "bigtech-eficacia" / "fila.md"
    fila.parent.mkdir(parents=True, exist_ok=True)
    fila.write_text("## Pergunta pendente\n- opcao A\n", encoding="utf-8")
    return fila


def test_on_a_partir_de_sono_com_fila_reporta_fila_devida(ambiente):
    assert "Resultado: aplicada." in _ordem(ambiente, "/autopilot --sleep")
    fila = _fila_com_pendencia(ambiente)

    nota = _ordem(ambiente, "/autopilot --on")

    assert nota is not None
    assert AVISO_FILA in nota
    assert "entregue" in nota
    assert ("Fila devida: a sessão acordou; entregue a fila do eficacia antes de seguir (seção 2)."
            in nota)
    assert "há itens" not in nota
    assert fila.read_text(encoding="utf-8") == "## Pergunta pendente\n- opcao A\n"


def test_wake_a_partir_de_sono_com_fila_tambem_reporta_fila_devida(ambiente):
    _ordem(ambiente, "/autopilot --sleep")
    _fila_com_pendencia(ambiente)

    nota = _ordem(ambiente, "/autopilot --wake")

    assert nota is not None
    assert ("Fila devida: a sessão acordou; entregue a fila do eficacia antes de seguir (seção 2)."
            in nota)


def test_on_sem_sono_nao_reporta_fila_devida(ambiente):
    _ordem(ambiente, "/autopilot --on")
    _fila_com_pendencia(ambiente)

    nota = _ordem(ambiente, "/autopilot --on")

    assert AVISO_FILA not in nota

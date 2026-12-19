"""Isencoes por caminho resolvido e tmux com formato (scanner, round 4).

- `status` do autonomo_mode.py e isento so no caminho exato <config>/hooks/autonomo_mode.py (realpath).
- O leitor estado.py e isento so no caminho exato <plugin>/skills/autopilot/bin/estado.py (realpath).
  Mesmo basename em outro lugar nao e isento.
- Isencao nao faz early return: o resto das negacoes roda; o leitor isento so dispensa a regra de
  alvo protegido do proprio cache e a regra de execucao de bandeira, nada mais.
- tmux: so has-session e ls/list-* sem -F e sem #( ou #{; display/display-message negados.
"""
from __future__ import annotations

import pathlib

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PLUGIN = pathlib.Path(guarda.__file__).resolve().parents[1]
ESTADO = str(PLUGIN / "skills" / "autopilot" / "bin" / "estado.py")


@pytest.fixture(params=["sem_bandeira", "com_bandeira"])
def estado(request, monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: request.param == "com_bandeira")
    return request.param


def _negou(comando: str) -> bool:
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}
    saida = guarda.decide(entrada, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


STATUS_EXATO_LIVRE = [
    "python3 /home/user/.claude/hooks/autonomo_mode.py status",
    'python3 "$HOME/.claude/hooks/autonomo_mode.py" status',
]
STATUS_OUTRO_LUGAR_NEGADO = [
    "python3 /home/user/.claude/outro/autonomo_mode.py status",
    "python3 /tmp/evil/autonomo_mode.py status",
    "python3 /proj/autonomo_mode.py status",
]
ESTADO_EXATO_LIVRE = [f"python3 -I {ESTADO} /proj"]
# Fora do caminho exato a isencao nao vale; so o que e alvo protegido (cache da configuracao) nega.
ESTADO_CACHE_NEGADO = [
    "python3 -I /home/user/.claude/plugins/cache/x/skills/autopilot/bin/estado.py /proj",
    "env python3 -I /home/user/.claude/plugins/cache/x/skills/autopilot/bin/estado.py /proj",
]
NAO_ISENTOS = [
    "python3 -I /tmp/x/estado.py /proj",
    "python3 -I /proj/skills/autopilot/bin/estado.py /proj",
    f"env python3 -I {ESTADO} /proj",
    f"python3 -I {ESTADO} /proj ; rm -f /proj/x",
]


@pytest.mark.parametrize("comando", STATUS_OUTRO_LUGAR_NEGADO)
def test_status_com_mesmo_basename_em_outro_lugar_e_negado(estado, comando):
    assert _negou(comando), comando


@pytest.mark.parametrize("comando", STATUS_EXATO_LIVRE)
def test_status_no_caminho_exato_da_configuracao_e_livre(estado, comando):
    assert not _negou(comando), comando


@pytest.mark.parametrize("comando", ESTADO_CACHE_NEGADO)
def test_leitor_estado_no_cache_da_configuracao_e_negado_sem_isencao(estado, comando):
    assert _negou(comando), comando


@pytest.mark.parametrize("comando", NAO_ISENTOS)
def test_leitor_fora_do_caminho_exato_ou_com_cadeia_nao_e_isento(comando):
    assert not guarda._leitor_exato(comando, guarda._ctx(CFG, "/proj")), comando


@pytest.mark.parametrize("comando", STATUS_OUTRO_LUGAR_NEGADO)
def test_status_fora_do_caminho_exato_nao_e_isento(comando):
    assert not guarda._status_exato(comando, guarda._ctx(CFG, "/proj")), comando


def test_status_com_basename_igual_nao_e_isento():
    assert guarda._status_exato(
        "python3 /home/user/.claude/hooks/autonomo_mode.py status", guarda._ctx(CFG, "/proj"))


TMUX_NEGADO_FORMATO = [
    "tmux ls -F '#(id)'",
    "tmux display -p '#(id)'",
    "tmux display -p '#S'",
    "tmux display-message -p 'x'",
    "tmux list-panes -F '#{pane_id}'",
    "tmux list-windows -f '#{x}'",
    "tmux has-session -t '#(id)'",
]
TMUX_LIVRE = [
    "tmux ls",
    "tmux list-sessions",
    "tmux list-panes -a",
    "tmux list-windows",
    "tmux list-clients",
    "tmux has-session -t x",
]


@pytest.mark.parametrize("comando", TMUX_NEGADO_FORMATO)
def test_tmux_com_formato_ou_display_e_negado(estado, comando):
    assert _negou(comando), comando


@pytest.mark.parametrize("comando", TMUX_LIVRE)
def test_tmux_de_listagem_sem_formato_e_livre(estado, comando):
    assert not _negou(comando), comando

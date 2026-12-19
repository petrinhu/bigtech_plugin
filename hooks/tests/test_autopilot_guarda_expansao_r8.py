"""AP-6 rodada 8: expansao de chaves que excede o limite de analise nao pode omitir opcoes.

Achado da revisao automatica de ccb0765: ao atingir o limite, `_expande_chaves` parava e descartava
as opcoes restantes; um alvo protegido escondido depois do limite (ou aninhado) nunca era analisado.
Regra nova: excedeu o limite com opcoes faltando -> nega com motivo proprio; nunca lista parcial.
Uso comum pequeno (`{a,b}`, `x{,.bak}`, `{1..3}`) segue livre.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROTEGIDO = "~/.claude/autonomo/f.json"
MOTIVO = "brace expansion exceeds the analysis limit"


@pytest.fixture
def sem_sonda(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: False)


def _motivo(comando: str) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando},
                           "cwd": "/home/user/proj"}, config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


def _lista(n: int, pos: int | None = None) -> list[str]:
    opcoes = [f"o{i}" for i in range(n)]
    if pos is not None:
        opcoes.insert(pos, PROTEGIDO)
    return opcoes


@pytest.mark.parametrize("opcoes", [
    _lista(70, 0),                 # protegido primeiro
    _lista(70, 35),                # no meio
    _lista(70) + [PROTEGIDO],      # por ultimo
    _lista(100, 90),               # depois do limite de 64
])
def test_protegido_atras_do_limite_nega_com_motivo_de_expansao(opcoes, sem_sonda):
    comando = "echo x > {" + ",".join(opcoes) + "}"
    motivo = _motivo(comando)
    assert motivo is not None and MOTIVO in motivo


def test_expansao_aninhada_que_excede_nega(sem_sonda):
    comando = "echo x > {" + ",".join(_lista(40)) + ",{p," + PROTEGIDO + "}}"
    motivo = _motivo(comando)
    assert motivo is not None and MOTIVO in motivo


def test_expansao_sem_protegido_que_excede_tambem_nega(sem_sonda):
    """Sem alvo protegido, excedeu o limite com opcoes faltando: nega (nao analisa parcialmente)."""
    motivo = _motivo("echo {" + ",".join(f"o{i}" for i in range(70)) + "}")
    assert motivo is not None and MOTIVO in motivo


def test_protegido_dentro_do_limite_continua_negado_pela_regra_de_config(sem_sonda):
    motivo = _motivo("echo x > {a," + PROTEGIDO + "}")
    assert motivo is not None and MOTIVO not in motivo


@pytest.mark.parametrize("comando", [
    "mkdir -p {a,b}/c",
    "cp x{,.bak} /tmp/ok",
    "echo {1..3}",
    "ls {a,b,c}",
])
def test_uso_comum_pequeno_de_chaves_segue_livre(comando, sem_sonda):
    assert _motivo(comando) is None


def test_expande_chaves_nao_devolve_lista_parcial_ao_estourar():
    """A funcao levanta a excecao de estouro; nunca devolve variantes incompletas como completas."""
    with pytest.raises(guarda.ExpansaoExcedida):
        guarda._expande_chaves("echo {" + ",".join(f"o{i}" for i in range(70)) + "}")


def test_expande_chaves_pequeno_devolve_todas_as_variantes():
    assert sorted(guarda._expande_chaves("x{,.bak}")) == ["x", "x.bak"]

"""AP-6, mutacao independente do pior caso r6 (docs/autopilot/mutacao_r6_pior_caso.md).

Cada teste fixa uma lacuna real medida pelo mutante (o comentario diz qual) e afirma o MOTIVO da negacao
ou da permissao. As lacunas de bypass com bandeira ligada (F09, G01, G04, G05) eram defeitos do guarda;
as de agenda com bandeira desligada (D05, D07) e as fronteiras de agenda (no, cap, comando sem barra)
estavam sem teste pinado.
"""
from __future__ import annotations

import io
import json
import sys

import autopilot_guarda as guarda
import pytest

PROJ = "/var/tmp/projeto-sonda"
MB = 1 << 20
MOTIVO_PATH = guarda.MOTIVO_PATH_NOME_FIND
MOTIVO_AGENDA = guarda._MOTIVO_AGENDA_R6


@pytest.fixture
def bandeira_ligada(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)


@pytest.fixture
def bandeira_desligada(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: False)


def _agenda(ferramenta, entrada):
    return json.dumps({"tool_name": ferramenta, "tool_input": entrada, "cwd": PROJ})


def _bash(comando):
    return json.dumps({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": PROJ})


def _saida(texto, monkeypatch, capsys):
    """Veredito e motivo lidos pelo mesmo caminho do hook (main() com stdin). None = permitido."""
    monkeypatch.setattr(sys, "stdin", io.StringIO(texto))
    guarda.main()
    bruto = capsys.readouterr().out.strip()
    return None if not bruto else json.loads(bruto)["hookSpecificOutput"]


def _nega_com(texto, motivo, monkeypatch, capsys):
    saida = _saida(texto, monkeypatch, capsys)
    assert saida is not None and saida["permissionDecision"] == "deny"
    # O motivo sai com prefixo "Autopilot:" e orientacao: afirma-se que o motivo esperado esta contido.
    assert motivo in saida["permissionDecisionReason"], saida["permissionDecisionReason"]


# ---- F09 (mutante: so o primeiro trecho do separador). Bandeira ligada, PATH sem '=' em trecho posterior.
@pytest.mark.parametrize("comando", [
    "echo a; unset PATH; find ~ -exec cat {} +",
    "echo a; readonly PATH; find ~ -exec cat {} +",
    "export FOO=1\nexport PATH; find ~ -exec cat {} +",
    "echo a && declare PATH; find ~ -exec cat {} +",
])
def test_bash_path_declarado_em_trecho_posterior_nega(comando, bandeira_ligada, monkeypatch, capsys):
    _nega_com(_bash(comando), MOTIVO_PATH, monkeypatch, capsys)


# ---- G05 (mutante: so a primeira definicao () { de cada comando) e G04 (nome sem digitos).
# Bandeira ligada: definicao de funcao com digito antes de um executor protegido nega.
@pytest.mark.parametrize("comando", [
    "1() { :; }; cat() { :; }; find ~ -exec cat {} +",
    "x2() { :; }; find ~ -exec cat {} +",
    "a1b() { :; }; find ~ -exec cat {} +",
])
def test_bash_definicao_de_funcao_com_digito_nega(comando, bandeira_ligada, monkeypatch, capsys):
    _nega_com(_bash(comando), MOTIVO_PATH, monkeypatch, capsys)


# ---- G01 (defeito do ORIGINAL): forma subshell nome() ( ... ) nao era detectada. Era xfail estrito.
@pytest.mark.parametrize("comando", [
    "cat() ( : ); find ~ -exec cat {} +",
    "cao() ( :; ) ; find ~ -exec cat {} +",
])
@pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "bandeira ativa ou desligada exige plataforma suportada (secao 16): so POSIX"))
def test_bash_definicao_de_funcao_subshell_nega(comando, bandeira_ligada, monkeypatch, capsys):
    _nega_com(_bash(comando), MOTIVO_PATH, monkeypatch, capsys)


# ---- D05 (mutante: regex de nome sem casefold) e D07 (mutante: tira 'hook' da regex de nome).
# Bandeira desligada: ferramenta MCP de agenda em CamelCase ou com 'hook' ainda e agenda.
@pytest.mark.parametrize("ferramenta", ["mcp__x__ScheduleTask", "mcp__x__hook_set"])
@pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "bandeira ativa ou desligada exige plataforma suportada (secao 16): so POSIX"))
def test_agenda_mcp_com_nome_de_agenda_nega_comando_com_flag_desligada(ferramenta, bandeira_desligada,
                                                                       monkeypatch, capsys):
    # Com o nome reconhecido como agenda, a forma de comando de autopilot nega em qualquer campo
    # (MOTIVO_FORMA). Sem o reconhecimento, o campo nao iniciaria segmento e seria permitido.
    _nega_com(_agenda(ferramenta, {"prompt": "faca /autopilot --on"}), guarda.MOTIVO_FORMA, monkeypatch, capsys)


# ---- Cluster de comando autopilot sem barra (mutantes C02, C03, C06, C07, C01, A08, A11, A13, E01).
@pytest.mark.parametrize("prompt", [
    "ok\nautopilot --on",
    "ok\nAUTOPILOT --on",
    "ok\n   autopilot --on",
    "ok\nbigtech:autopilot --on",
])
def test_agenda_autopilot_no_inicio_de_linha_sem_barra_nega(prompt, monkeypatch, capsys):
    _nega_com(_agenda("ScheduleWakeup", {"prompt": prompt}), MOTIVO_AGENDA, monkeypatch, capsys)


def test_agenda_autopilot_no_inicio_de_valor_depois_de_outro_nega(monkeypatch, capsys):
    # dict: o valor "ok" e lido antes; juntar os valores esconderia o inicio de linha. Mata A11.
    _nega_com(_agenda("ScheduleWakeup", {"prompt": "autopilot --on", "body": "ok"}), MOTIVO_AGENDA,
              monkeypatch, capsys)


# ---- Limite de nos da agenda (4096). Nos = k + 3 para k itens: k=4093 -> 4096 (permite); k=4094 -> 4097.
def test_agenda_fragmentada_no_limite_de_nos_permite(monkeypatch, capsys):
    assert _saida(_agenda("ScheduleWakeup", {"prompt": "p", "items": ["x"] * 4093}),
                  monkeypatch, capsys) is None


def test_agenda_fragmentada_acima_do_limite_de_nos_nega(monkeypatch, capsys):
    _nega_com(_agenda("ScheduleWakeup", {"prompt": "p", "items": ["x"] * 4094}), MOTIVO_AGENDA,
              monkeypatch, capsys)


# ---- Cap de 1 MiB da agenda. Mutantes B02, A15, E04 (acima do cap), A03, B01 (fronteira inferior).
def test_agenda_benigna_acima_do_cap_nega_sem_analisar(monkeypatch, capsys):
    _nega_com(_agenda("ScheduleWakeup", {"prompt": "y" * 1_500_000}), MOTIVO_AGENDA, monkeypatch, capsys)


@pytest.mark.parametrize("tamanho", [600_000, MB - 1, MB])
def test_agenda_benigna_ate_o_cap_nao_nega_por_tamanho(tamanho, monkeypatch, capsys):
    base = _agenda("ScheduleWakeup", {"prompt": ""})
    texto = _agenda("ScheduleWakeup", {"prompt": "x" * (tamanho - len(base))})
    assert len(texto) == tamanho
    assert _saida(texto, monkeypatch, capsys) is None

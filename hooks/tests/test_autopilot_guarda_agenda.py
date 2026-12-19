"""Guarda PreToolUse: agendamento e mensagem com o comando (P12c, AA-10, AA-13, T-07).

Sempre ativo, com ou sem bandeira: um prompt agendado chega identico ao digitado (AP-0),
entao a guarda nega o texto do comando em qualquer ferramenta que agende ou envie.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest


@pytest.fixture(autouse=True)
def sem_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)


def _negou(saida) -> bool:
    return isinstance(saida, dict) and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("ferramenta, entrada", [
    ("ScheduleWakeup", {"prompt": "/autopilot --on", "delaySeconds": 60}),
    ("CronCreate", {"cron": "0 * * * *", "prompt": "/bigtech:autopilot --yolo"}),
    ("RemoteTrigger", {"body": "faca isto e depois /AUTOPILOT --yolo"}),
    ("SendMessage", {"to": "outra-sessao", "message": "/ autopilot --on"}),
    ("SendMessage", {"message": "／autopilot --on"}),
    ("SendMessage", {"message": "/\u200bautopilot --yolo"}),
    ("SendMessage", {"message": "/bigtech : autopilot --on"}),
    ("ScheduleWakeup", {"prompt": ["lista", {"aninhado": "/autopilot --wake"}]}),
    ("CronCreate", {"prompt": "/bigtech:autopilot --status"}),
])
def test_agendar_ou_enviar_com_o_comando_e_negado(ferramenta, entrada):
    assert _negou(guarda.decide({"tool_name": ferramenta, "tool_input": entrada, "cwd": "/p"},
                                config_dir="/cfg"))


@pytest.mark.parametrize("entrada", [
    {"prompt": "continue o item 3 da tabela"},
    {"message": "tudo verde, pode seguir"},
    {"prompt": "rode os testes de hooks"},
])
def test_agendar_texto_sem_o_comando_passa(entrada):
    saida = guarda.decide({"tool_name": "ScheduleWakeup", "tool_input": entrada, "cwd": "/p"},
                          config_dir="/cfg")
    assert saida is None


def test_comando_em_bash_nao_e_agendamento(sem_bandeira):
    # R3-08 (coordenador, rodada 4): a forma como dado de echo e livre; so inicio de segmento
    # ou envio por pipe/corpo de interpretador negam.
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": "echo /autopilot --on"},
                           "cwd": "/p"}, config_dir="/cfg")
    assert saida is None
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": "/autopilot --on"},
                           "cwd": "/p"}, config_dir="/cfg")
    assert saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_nunca_emite_allow_em_nenhum_caso():
    casos = [
        {"tool_name": "SendMessage", "tool_input": {"message": "oi"}, "cwd": "/p"},
        {"tool_name": "Bash", "tool_input": {"command": "ls"}, "cwd": "/p"},
        {"tool_name": "ScheduleWakeup", "tool_input": {"prompt": "/autopilot --on"}, "cwd": "/p"},
    ]
    for caso in casos:
        saida = guarda.decide(caso, config_dir="/cfg")
        assert saida is None or saida["hookSpecificOutput"]["permissionDecision"] == "deny"

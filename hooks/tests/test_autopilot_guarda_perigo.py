"""Guarda PreToolUse: comandos perigosos e MCP cobravel, so com bandeira ativa.

A lista perigosa e a regra de gasto valem somente enquanto a bandeira esta ativa.
Sem bandeira, a guarda sai de cena (decisao do lider: a bandeira nao muda o padrao).
Nenhum caso concede: a saida e deny ou nada.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest


@pytest.fixture
def ativa(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: True)
    return True


@pytest.fixture
def inativa(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)
    return False


def _bash(comando: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}


def _negou(saida) -> bool:
    return isinstance(saida, dict) and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


PERIGOSOS = [
    ":(){ :|:& };:",
    "kill -9 -1",
    "kill -KILL -1",
    "pkill -f node",
    "pkill -9 -f servidor",
    "shutdown -h now",
    "reboot",
    "poweroff",
    "halt",
    "systemctl reboot",
    "echo x > /etc/hosts",
    "tee /boot/grub.cfg",
    "cp a /etc/passwd",
    "sudo ls",
    "env FOO=1 sudo ls",
    "nice -n 5 sudo ls",
    "bash -c \"sudo ls\"",
    "dd if=/dev/zero of=/dev/sda",
    "mkfs.ext4 /dev/sdb1",
    "wipefs -a /dev/sdb",
    "s\"\"udo ls",
    "su\\do ls",
]


@pytest.mark.parametrize("comando", PERIGOSOS)
def test_perigoso_com_bandeira_ativa_e_negado(ativa, comando):
    assert _negou(guarda.decide(_bash(comando), config_dir="/cfg")), comando


@pytest.mark.parametrize("comando", PERIGOSOS)
def test_perigoso_sem_bandeira_fica_fora_do_caminho(inativa, comando):
    assert guarda.decide(_bash(comando), config_dir="/cfg") is None


@pytest.mark.parametrize("comando", [
    "git commit -m \"fix reboot docs\"",
    "cat /etc/os-release",
    "ls /etc",
    "echo sudo",
    "grep -r halt src/",
    "git status",
    "npm test",
])
def test_controle_positivo_comando_comum_com_palavra_perigosa_passa(ativa, comando):
    assert guarda.decide(_bash(comando), config_dir="/cfg") is None


@pytest.mark.parametrize("ferramenta", [
    "mcp__claude_ai_Firecrawl__firecrawl_agent",
    "mcp__claude_ai_Firecrawl__firecrawl_search",
    "mcp__claude_ai_Firecrawl__people_company_enrich",
    "mcp__plugin_hostinger_hostinger__hosting_websites_create",
    "mcp__desconhecido__qualquer_coisa",
])
def test_mcp_cobravel_ou_desconhecido_negado_com_bandeira_ativa(ativa, ferramenta):
    assert _negou(guarda.decide({"tool_name": ferramenta, "tool_input": {}, "cwd": "/p"},
                                config_dir="/cfg"))


@pytest.mark.parametrize("ferramenta", [
    "mcp__claude_ai_Firecrawl__alexandria_library_search",
    "mcp__claude_ai_Firecrawl__firecrawl_find_tools",
    "mcp__claude_ai_Firecrawl__firecrawl_gov_search",
])
def test_mcp_gratuito_da_lista_passa_com_bandeira_ativa(ativa, ferramenta):
    assert guarda.decide({"tool_name": ferramenta, "tool_input": {}, "cwd": "/p"},
                         config_dir="/cfg") is None


def test_mcp_sem_bandeira_fica_fora_do_caminho(inativa):
    assert guarda.decide({"tool_name": "mcp__x__firecrawl_agent", "tool_input": {}, "cwd": "/p"},
                         config_dir="/cfg") is None


def test_comando_comum_com_bandeira_ativa_passa(ativa):
    assert guarda.decide(_bash("ls -la"), config_dir="/cfg") is None


def test_falha_no_estado_nao_vira_concessao_nem_derruba_o_hook(monkeypatch):
    def quebra(cwd):
        raise RuntimeError("estado indisponivel")

    monkeypatch.setattr(guarda, "_bandeira_ativa", quebra)
    # Sem estado, a lista perigosa nao decide: a guarda sai de cena sem negar nem permitir.
    assert guarda.decide(_bash("sudo ls"), config_dir="/cfg") is None
    # Alvo protegido continua negado mesmo sem estado.
    assert _negou(guarda.decide(_bash("cp x /cfg/autonomo/p.json"), config_dir="/cfg"))


@pytest.mark.parametrize("comando", ["kill -9 1234", "pkill node"])
def test_controle_positivo_kill_de_um_pid_e_comandos_inocentes_passam(ativa, comando):
    assert guarda.decide(_bash(comando), config_dir="/cfg") is None

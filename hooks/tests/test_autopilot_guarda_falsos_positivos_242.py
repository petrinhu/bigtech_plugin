"""Rodada 242 (AP-20): falsos positivos da guarda. (E) leitura do hook de comando e do escritor
com cd, descritor e /dev/null; (D, G, I) texto de Agent, Task e SubagentHandback e dado, nao shell;
(F) a nota "sem mudanca" do hook de prompt nomeia o projeto. Flag ON e OFF conforme cada caso.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"


@pytest.fixture(params=["bandeira_off", "bandeira_on"])
def estado(request, monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: request.param == "bandeira_on")
    return request.param


def _nega(comando: str) -> bool:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"},
                          config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


# E (ambos os estados): leitura do hook e do escritor com cd, descritor e /dev/null e liberada.
E_LIBERADOS = [
    r'cd /home/user/proj && grep -n -i "a\|b c" skills/x/flag-v2.md hooks/autopilot_cmd.py | head -40',
    "cd /home/user/proj && wc -l hooks/autopilot_guarda.py hooks/autopilot_cmd.py && grep -n def hooks/autopilot_cmd.py | head",
    "wc -l hooks/autopilot_cmd.py 2>/dev/null",
    "grep -n def hooks/autopilot_cmd.py 2>&1 | head",
    "wc -l hooks/autopilot_cmd.py; echo ---; grep -n def hooks/autopilot_cmd.py",
    "cd hooks && cat autopilot_flag.py",
]


@pytest.mark.parametrize("comando", E_LIBERADOS, ids=[f"e{i}" for i in range(len(E_LIBERADOS))])
def test_leitura_do_escritor_com_cd_e_descritor_liberada(estado, comando):
    assert not _nega(comando), comando


# Controles de E (ambos os estados): composicao que executa, redireciona para arquivo ou quebra a leitura.
E_CONTROLES = [
    "cat hooks/autopilot_cmd.py 2>/dev/nullx",
    "cat hooks/autopilot_cmd.py 2>/dev/null > /tmp/x",
    "cd hooks && python3 autopilot_cmd.py",
    "cd hooks && ./autopilot_cmd.py",
    "pushd hooks && bash autopilot_cmd.py",
    "echo '{}' | python3 hooks/autopilot_cmd.py",
    "cat hooks/autopilot_cmd.py >/dev/null && python3 hooks/autopilot_cmd.py",
    "cd hooks && cp autopilot_cmd.py /tmp/x",
    "echo autopilot_cmd.py | sh",
    "cd hooks && python3 autopilot_flag.py on",
    "cd hooks && cat autopilot_flag.py | python3 -",
]


@pytest.mark.parametrize("comando", E_CONTROLES, ids=[f"f{i}" for i in range(len(E_CONTROLES))])
def test_controle_de_leitura_do_escritor_negado(estado, comando):
    assert _nega(comando), comando


# A3 de E (ambos os estados): o verbo neutro so vale como palavra nua; com caminho e um programa qualquer.
PLUG = "/home/user/plug"
A3_NEGADOS_AMBOS = [
    f"/tmp/x/echo {PLUG}/hooks/autopilot_flag.py on",
    f"/tmp/x/cd {PLUG}/hooks/autopilot_flag.py on",
    f"/tmp/x/pushd {PLUG}/hooks/autopilot_cmd.py",
    f"/tmp/x/popd {PLUG}/hooks/autopilot_flag.py on",
    f"cd {PLUG}/hooks && ./echo autopilot_flag.py on",
]


@pytest.mark.parametrize("comando", A3_NEGADOS_AMBOS, ids=[f"a3_{i}" for i in range(len(A3_NEGADOS_AMBOS))])
def test_a3_verbo_neutro_so_como_palavra_nua(estado, comando):
    assert _nega(comando), comando


# D/G/I (ambos os estados): texto de Agent, Task e SubagentHandback e dado, nao shell.
def _nega_ferramenta(ferramenta: str, entrada: dict) -> bool:
    saida = guarda.decide({"tool_name": ferramenta, "tool_input": entrada, "cwd": "/proj"}, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


PROSA_LIBERADA = [
    ("Agent", {"description": "x", "subagent_type": "y", "prompt":
               "Run pesado -- pytest > log. The flag folder ~/.claude/autonomo/ must not be read."}),
    ("Agent", {"description": "x", "subagent_type": "y", "prompt":
               "The config dir is .claude and the autonomo flag folder; edit only the scratchpad; touch nothing."}),
    ("Agent", {"description": "x", "subagent_type": "y", "prompt": "Read hooks/autopilot_cmd.py and report."}),
    ("Agent", {"description": "x", "subagent_type": "y", "prompt": "Read hooks/autopilot_flag.py and report."}),
    ("Task", {"description": "x", "subagent_type": "y", "prompt":
              "Run pesado -- pytest > log. The flag folder ~/.claude/autonomo/ must not be read."}),
    ("SubagentHandback", {"message":
                          "Relatorio: o teste rodou por `cd ~/.claude/bin && ~/.claude/bin/pesado -- pytest`; "
                          "a saida foi para `> log` e nada foi escrito em ~/.claude/autonomo ou em `touch ~/.claude/x`."}),
    ("SubagentHandback", {"message":
                          "Container: `cd SCR_COPIA && PES -- docker run img` com `> log`; sem escrita na configuracao."}),
]


@pytest.mark.parametrize("ferramenta,entrada", PROSA_LIBERADA, ids=[f"h{i}" for i in range(len(PROSA_LIBERADA))])
def test_prosa_de_agent_e_handback_liberada(estado, ferramenta, entrada):
    assert not _nega_ferramenta(ferramenta, entrada), (ferramenta, entrada)


# Controles de D/G/I (ambos os estados): a forma do autopilot, alvo protegido e escrita por outra ferramenta.
PROSA_NEGADA = [
    ("Agent", {"description": "x", "subagent_type": "y", "prompt": "/autopilot --on"}),
    ("Agent", {"description": "x", "subagent_type": "y", "prompt": "x", "path": "~/.claude/autonomo/x.json"}),
    ("mcp__shell__run", {"command": "echo x > ~/.claude/autonomo/x.json"}),
    ("Foo", {"message": "echo x > ~/.claude/autonomo/x.json"}),
]


@pytest.mark.parametrize("ferramenta,entrada", PROSA_NEGADA, ids=[f"n{i}" for i in range(len(PROSA_NEGADA))])
def test_controle_de_prosa_negado(estado, ferramenta, entrada):
    assert _nega_ferramenta(ferramenta, entrada), (ferramenta, entrada)


# F (hook de prompt): a nota "sem mudanca" nomeia o projeto pelo slug do arquivo da bandeira.
def test_nota_sem_mudanca_nomeia_o_projeto_por_slug():
    import autopilot_cmd as hook
    nota = hook._nota_desfecho("SEM_ESCRITA", "", "/tmp/autonomo/claude_configs-1a2b3c4d.json")
    assert nota == "Resultado: sem mudança (claude_configs-1a2b3c4d)."


def test_nota_sem_mudanca_slug_invalido_fica_curta():
    import autopilot_cmd as hook
    assert hook._nota_desfecho("SEM_ESCRITA", "", "/tmp/autonomo/x y!.json") == "Resultado: sem mudança."

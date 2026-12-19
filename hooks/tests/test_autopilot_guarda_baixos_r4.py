"""Rodada 4, itens de scanner e baixos da guarda e do hook de comando.

- 5a: a regra da configuracao usa o conjunto inerte unico (sem rg); `file -C` e negado.
- 5b: `cd`/`pushd`/`popd` para a configuracao, com verbo nao inerte que toca autonomo ou cache, nega.
- R3-07: Write/Edit/MCP para dispositivo de terminal ou /proc/*/fd nega, qualquer que seja o corpo.
- R3-13: payload com tool_input nao-dict ou sem tool_name cai na contingencia (nega se traz forma).
- R3-15: `_bandeira_ativa` le a bandeira com a mesma configuracao do guarda (CLAUDE_CONFIG_DIR).
- R3-11: settings com chave repetida e ilegivel para o hook (--on vira recusa visivel).
"""
from __future__ import annotations

import json
import sys

import autopilot_cmd as cmd
import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"


@pytest.fixture(params=["sem_bandeira", "com_bandeira"])
def estado(request, monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: request.param == "com_bandeira")
    return request.param


def _saida(entrada):
    return guarda.decide(entrada, config_dir=CFG)


def _negou(entrada) -> bool:
    saida = _saida(entrada)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _bash(comando: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}


# 5a
@pytest.mark.parametrize("comando", [
    "rg segredo /home/user/.claude/autonomo",
    "file -C -m /tmp/m /home/user/.claude/autonomo/x",
])
def test_scanner_5a_verbo_fora_do_conjunto_inerte_da_configuracao_e_negado(estado, comando):
    assert _negou(_bash(comando)), comando


# 5b
CD_NEGADOS = [
    "cd ~/.claude && sed -i s/x/y/ autonomo/a.json",
    "pushd ~/.claude >/dev/null && tee autonomo/a.json",
    "cd /home/user/.claude && cp /tmp/x plugins/cache/bigtech/autopilot/p",
]
CD_LIVRES = [
    "cd ~/.claude && ls",
    "cd ~/.claude && cat autonomo/x",
    "cd /proj && ls",
]


@pytest.mark.parametrize("comando", CD_NEGADOS)
def test_scanner_5b_cd_para_configuracao_com_verbo_que_toca_autonomo_e_negado(estado, comando):
    assert _negou(_bash(comando)), comando


@pytest.mark.parametrize("comando", CD_LIVRES)
def test_scanner_5b_cd_para_configuracao_com_leitura_inerte_e_livre(estado, comando):
    assert not _negou(_bash(comando)), comando


# R3-07
def test_r3_07_write_para_pts_ou_proc_fd_e_negado_qualquer_que_seja_o_corpo(estado):
    for caminho in ("/dev/pts/3", "/dev/tty1", "/dev/ptmx", "/proc/123/fd/1"):
        entrada = {"tool_name": "Write", "tool_input": {"file_path": caminho, "content": "oi"},
                   "cwd": "/proj"}
        assert _negou(entrada), caminho


def test_r3_07_mcp_para_dispositivo_de_terminal_e_negado(estado):
    entrada = {"tool_name": "mcp__x__escreve", "tool_input": {"path": "/dev/pts/3", "texto": "a"},
               "cwd": "/proj"}
    assert _negou(entrada)


def test_r3_07_write_com_texto_dev_pts_no_corpo_e_livre(estado):
    entrada = {"tool_name": "Write", "tool_input": {"file_path": "/proj/nota.md",
                                                     "content": "veja /dev/pts/3 no log"},
               "cwd": "/proj"}
    assert not _negou(entrada)


# R3-13
def test_r3_13_tool_input_nao_dict_cai_na_contingencia_e_nega_forma():
    assert _negou({"tool_name": "Bash", "tool_input": "/autopilot --on", "cwd": "/proj"})


def test_r3_13_tool_input_lista_com_forma_e_negado():
    assert _negou({"tool_name": "Bash", "tool_input": ["/autopilot --on"], "cwd": "/proj"})


def test_r3_13_sem_tool_name_com_forma_e_negado():
    assert _negou({"tool_input": {"command": "/autopilot --on"}, "cwd": "/proj"})


def test_r3_13_sem_tool_name_sem_forma_nao_decide(estado):
    assert _saida({"tool_input": {"command": "ls"}, "cwd": "/proj"}) is None


# R3-15
@pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "bandeira ativa exige plataforma suportada (secao 16): so POSIX"))
def test_r3_15_bandeira_le_com_a_configuracao_do_guarda(monkeypatch, tmp_path):
    import autopilot_flag as flag
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    capturado = {}

    def falso(cwd, **kwargs):
        capturado.update(kwargs)
        raise RuntimeError("so importa a chamada")

    monkeypatch.setattr(flag, "avaliar_projeto", falso)
    monkeypatch.setattr(guarda, "_FLAG_OK", True)
    monkeypatch.setattr(guarda.sys, "platform", "linux")
    guarda._bandeira_ativa("/proj")
    assert capturado.get("config_dir") == str(tmp_path)


# R3-11 (hook de comando): chave repetida em settings e ilegivel
def test_r3_11_settings_com_chave_repetida_e_ilegivel_para_o_hook(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "settings.json").write_text(
        '{"enabledPlugins": {"bigtech@x": false}, "enabledPlugins": {"bigtech@x": true}}')
    saida = cmd.processa({"prompt": "/autopilot --on", "cwd": str(tmp_path)}, config_dir=str(cfg),
                         plugin_root=str(tmp_path), plataforma="linux", agora=1)
    assert saida is not None and "nada foi gravado" in saida


def test_r3_11_settings_nao_dict_e_ilegivel_para_o_hook(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "settings.json").write_text("[1, 2]")
    saida = cmd.processa({"prompt": "/autopilot --on", "cwd": str(tmp_path)}, config_dir=str(cfg),
                         plugin_root=str(tmp_path), plataforma="linux", agora=1)
    assert saida is not None and "nada foi gravado" in saida
    assert json.dumps({}) == "{}"

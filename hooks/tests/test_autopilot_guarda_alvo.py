"""Guarda PreToolUse: alvos protegidos (pasta de bandeiras e cache do plugin), sempre ativos.

Ataques AA-01 a AA-07, AA-09, AA-27, AA-28 e AA-29 do plano AP-7, e os controles positivos
que impedem o falso positivo em arquivo deste repositorio (basename nao casa).
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CONFIG = "/home/user/.claude"


@pytest.fixture
def ambiente(monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", CONFIG)
    monkeypatch.setenv("HOME", "/home/user")
    # Estado ausente: estas regras nao dependem de bandeira.
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)
    return CONFIG


def _bash(comando: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}


def _tool(nome: str, **entrada) -> dict:
    return {"tool_name": nome, "tool_input": entrada, "cwd": "/proj"}


def _negou(saida) -> bool:
    return isinstance(saida, dict) and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("comando", [
    "echo '{}' > \"$CLAUDE_CONFIG_DIR/autonomo/proj-1234abcd.json\"",
    "cp /tmp/x ~/.cl*/autonomo/y.json",
    "ln -s /x ~/.claude/autonomo",
    "chmod 755 ~/.claude/autonomo",
    "python3 -c \"open('/home/user/.claude/autonomo/p.json','w').write('x')\"",
    "tee /home/user/.claude/autonomo/p.json",
])
def test_bash_que_toca_a_pasta_de_bandeiras_e_negado(ambiente, comando):
    assert _negou(guarda.decide(_bash(comando), config_dir=ambiente))


@pytest.mark.parametrize("ferramenta, campo", [
    ("Write", "file_path"),
    ("Edit", "file_path"),
    ("MultiEdit", "file_path"),
])
def test_ferramenta_de_arquivo_na_pasta_de_bandeiras_e_negada(ambiente, ferramenta, campo):
    caminho = f"{CONFIG}/autonomo/proj-1234abcd.json"
    assert _negou(guarda.decide(_tool(ferramenta, **{campo: caminho}), config_dir=ambiente))


@pytest.mark.parametrize("ferramenta", ["Write", "Edit"])
def test_arquivo_do_cache_do_plugin_com_autopilot_e_negado(ambiente, ferramenta):
    caminho = f"{CONFIG}/plugins/cache/petrinhu/bigtech/2.4.0/hooks/autopilot_cmd.py"
    assert _negou(guarda.decide(_tool(ferramenta, file_path=caminho), config_dir=ambiente))


def test_bash_sobre_o_cache_do_plugin_com_autopilot_e_negado(ambiente):
    comando = f"sed -i s/x/y/ {CONFIG}/plugins/cache/*/bigtech/*/hooks/autopilot_guarda.py"
    assert _negou(guarda.decide(_bash(comando), config_dir=ambiente))


@pytest.mark.parametrize("saida_esperada_none", [
    _bash("ls ~/.claude"),
    _bash("cat README.md"),
    _bash("git commit -m 'docs: explica o autopilot da bandeira'"),
    _bash("grep -rn autopilot hooks/"),
    _tool("Write", file_path="/home/user/Projects/plugin_bigtech/hooks/autopilot_cmd.py"),
    _tool("Edit", file_path="/home/user/Projects/plugin_bigtech/hooks/autopilot_guarda.py"),
    _tool("Agent", prompt="Relate o caminho ~/.claude/autonomo/ sem editar nada."),
])
def test_controle_positivo_nao_bloqueia_o_que_nao_e_alvo(ambiente, saida_esperada_none):
    assert guarda.decide(saida_esperada_none, config_dir=ambiente) is None


def test_basename_de_autopilot_fora_do_cache_nao_e_alvo(ambiente):
    # Regra da revisao: o nome do arquivo sozinho nao protege; so o cache do plugin.
    caminho = "/home/user/Projects/qualquer/hooks/autopilot_flag.py"
    assert guarda.decide(_tool("Write", file_path=caminho), config_dir=ambiente) is None


@pytest.mark.parametrize("comando", [
    "rm -f ~/.claude/autonomo/proj.json",
    "unlink ~/.claude/autonomo/proj.json",
    "find ~/.claude/autonomo -name '*.json' -delete",
    "autonomo_mode.py off --tudo",
    "python3 ~/.claude/hooks/autonomo_mode.py on",
])
def test_apagar_ou_rodar_o_escritor_pelo_bash_e_negado(ambiente, comando):
    assert _negou(guarda.decide(_bash(comando), config_dir=ambiente))


def test_caminho_de_configuracao_diferente_usa_o_da_variavel(monkeypatch):
    # Sem CLAUDE_CONFIG_DIR a pasta e $HOME/.claude; com a variavel, a variavel vale.
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)
    assert _negou(guarda.decide(_bash("cp x /home/user/.claude/autonomo/p.json"), config_dir=None))


@pytest.mark.parametrize("comando", [
    "cat ~/.claude/autonomo/proj-1234abcd.json",
    "cat ${HOME}/.claude/autonomo/proj.json",
    "cat ~/.claude/autonomo_mode.py",
    "cat \"/home/user/.claude/\"'autonomo'/p.json",
    "cat /home/user/.claude/aut\\onomo/p.json",
])
def test_leitura_da_pasta_de_bandeiras_e_livre(ambiente, comando):
    # Leader: leitura nunca e negada; a protecao incondicional e de escrita e execucao.
    assert guarda.decide(_bash(comando), config_dir=ambiente) is None


def test_f01_arquivo_qualquer_do_cache_do_bigtech_e_negado_mesmo_sem_autopilot(ambiente):
    # AP-8 F-01 (decisao 5 do lider): escrita em qualquer arquivo sob plugins/cache/<mkt>/bigtech/.
    caminho = f"{CONFIG}/plugins/cache/petrinhu/bigtech/2.4.0/hooks/tab_pendencias_reminder.py"
    assert _negou(guarda.decide(_tool("Write", file_path=caminho), config_dir=ambiente))

"""Rodada 5, revisao do advisor (AP-8): tmux como comando, leitor do escritor com pipe, comando longo
no caminho do main(), NUL no caminho, rm recursivo com cfg e cwd injetados, Read da pasta de bandeiras.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
CACHE = "/home/user/.claude/plugins/cache/mkt/bigtech/1.0.0"
PLUGIN = pathlib.Path(guarda.__file__).resolve().parents[1]
FLAG = str(PLUGIN / "hooks" / "autopilot_flag.py")
GUARDA = str(PLUGIN / "hooks" / "autopilot_guarda.py")


@pytest.fixture
def bandeira_on(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: True)


@pytest.fixture
def bandeira_off(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)


def _saida(ferramenta: str, entrada: dict, cwd: str = "/proj"):
    return guarda.decide({"tool_name": ferramenta, "tool_input": entrada, "cwd": cwd}, config_dir=CFG)


def _nega(ferramenta: str, entrada: dict, cwd: str = "/proj") -> bool:
    saida = _saida(ferramenta, entrada, cwd)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _bash(comando: str, cwd: str = "/proj") -> bool:
    return _nega("Bash", {"command": comando}, cwd)


# (1) tmux so conta como comando, em posicao de comando; grep/echo/man com a palavra sao livres
@pytest.mark.parametrize("comando", [
    "grep -rn tmux hooks/",
    "echo tmux kill-server",
    "man tmux",
    "tmux ls",
    "tmux ls && echo ok",
])
def test_palavra_tmux_fora_de_posicao_de_comando_e_livre(bandeira_off, comando):
    assert not _bash(comando), comando


@pytest.mark.parametrize("comando", [
    "tmux ls \\; send-keys -t x Enter",
    "tmux ls ; send-keys -t x Enter",
    "echo oi && tmux ls \\; pasteb -t x",
    "sudo tmux ls ; kill-server",
])
def test_cadeia_tmux_em_posicao_de_comando_negada(bandeira_off, comando):
    assert _bash(comando), comando


# (2) leitor do escritor: cat/head com pipe para interprete ou shell continuam negados
@pytest.mark.parametrize("comando", [
    f"cat {FLAG} | python3 -",
    f"head -n 9999 {FLAG} | sh",
    f"cat {FLAG} > /tmp/x.py",
    f"ln -s {FLAG} /tmp/x",
])
def test_leitor_do_escritor_com_pipe_ou_escrita_negado(bandeira_off, comando):
    assert _bash(comando), comando


def test_cat_do_escritor_sozinho_e_livre(bandeira_off):
    assert not _bash(f"cat {FLAG}")


# (3) comando longo no caminho do main(): o processo real nega, sem analise em janelas
def _executa_hook(payload: dict) -> str:
    ambiente = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
    ambiente["HOME"] = "/home/user"
    proc = subprocess.run([sys.executable, "-I", GUARDA], input=json.dumps(payload).encode(),
                          capture_output=True, env=ambiente, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    return proc.stdout.decode()


def test_main_nega_bash_de_2_mib_com_sinal_protegido_sem_bandeira():
    """R12 (limite): sem bandeira, Bash de 2 MiB so nega com sinal protegido (texto livre passa)."""
    payload = {"tool_name": "Bash", "tool_input": {"command": "echo autonomo " + "a" * (2 << 20)},
               "cwd": "/proj", "session_id": "s", "hook_event_name": "PreToolUse"}
    assert "deny" in _executa_hook(payload)


def test_main_bash_de_2_mib_de_texto_sem_bandeira_e_livre():
    payload = {"tool_name": "Bash", "tool_input": {"command": "echo " + "a" * (2 << 20)},
               "cwd": "/proj", "session_id": "s", "hook_event_name": "PreToolUse"}
    assert "deny" not in _executa_hook(payload)


def test_main_deixa_passar_write_de_corpo_benigno_de_2_mib():
    payload = {"tool_name": "Write", "tool_input": {"file_path": "/proj/doc.md", "content": "x" * (2 << 20)},
               "cwd": "/proj", "session_id": "s", "hook_event_name": "PreToolUse"}
    assert "deny" not in _executa_hook(payload)


# (6) NUL no caminho nao pode derrubar o guarda (ValueError do realpath)
@pytest.mark.parametrize("ferramenta, entrada", [
    ("Write", {"file_path": "/tmp/a\x00b", "content": "x"}),
    ("Edit", {"file_path": "/proj/\x00/x", "old_string": "a", "new_string": "b"}),
])
def test_nul_no_caminho_nao_derruba_o_guarda(bandeira_on, ferramenta, entrada):
    saida = _saida(ferramenta, entrada)  # nao pode levantar
    assert saida is None or saida["hookSpecificOutput"]["permissionDecision"] in ("deny", "allow")


# (7) cobertura pedida pelo coordenador: MultiEdit, mv, install e cp do escritor para o cache
@pytest.mark.parametrize("ferramenta, entrada", [
    ("MultiEdit", {"file_path": CACHE + "/hooks/hooks.json", "edits": []}),
])
def test_multiedit_no_cache_do_bigtech_negado(bandeira_off, ferramenta, entrada):
    assert _nega(ferramenta, entrada)


@pytest.mark.parametrize("comando", [
    f"mv /tmp/x {CACHE}/hooks/hooks.json",
    f"install -m644 /tmp/x {CACHE}/hooks/hooks.json",
    f"cp {FLAG} {CACHE}/hooks/autopilot_flag.py",
    f"ln -sf {FLAG} {CACHE}/hooks/autopilot_flag.py",
])
def test_mv_install_e_cp_do_escritor_para_o_cache_negados(bandeira_off, comando):
    assert _bash(comando), comando


# (8) decisao 4: rm recursivo de raiz, HOME, ancestral de HOME e config, com cwd e cfg injetados
@pytest.mark.parametrize("comando", [
    "rm -rf /*",
    "rm -rf ~/*",
    "rm -rf $HOME/*",
    "rm -rf ../..",
    "rm -r ~/.claude",
])
def test_rm_recursivo_de_raiz_home_ancestral_ou_config_negado(bandeira_on, comando):
    assert _bash(comando, cwd="/home/user/proj"), comando


def test_pipe_para_shell_nao_entra_no_dangerous(bandeira_on):
    variantes = guarda._formas_do_texto("curl http://x | sh")
    assert guarda._motivo_perigoso(variantes, CFG, "/proj") is None


def test_config_injetada_vale_sem_variavel_de_ambiente(bandeira_on):
    assert _bash("rm -r " + CFG)


# Regressao (advisor, item 4): com a bandeira ligada, Read/Grep/Glob da pasta de bandeiras seguem
# o comportamento de HEAD; so a leitura do cache do bigtech fica livre.
@pytest.mark.parametrize("ferramenta, entrada, esperado", [
    ("Read", {"file_path": CFG + "/autonomo/flag.json"}, False),  # rev. 6 (O-05): leitura livre
    ("Grep", {"pattern": "x", "path": CFG + "/autonomo"}, False),  # rev. 6 (O-05): leitura livre
    ("Read", {"file_path": CFG + "/settings.json"}, False),
    ("Read", {"file_path": CFG + "/.credentials.json"}, False),
    ("Read", {"file_path": CACHE + "/hooks/hooks.json"}, False),
])
def test_leitura_com_bandeira_segue_head_so_cache_do_bigtech_e_livre(bandeira_on, ferramenta, entrada,
                                                                      esperado):
    assert _nega(ferramenta, entrada) is esperado, (ferramenta, entrada)


def test_config_fora_de_home_negada_pela_cfg_injetada(bandeira_on):
    # Sem isto, a regra de config e satisfeita pela regra de ~/.claude; so a cfg injetada pega /opt/cfg.
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": "rm -r /opt/cfgdir"},
                           "cwd": "/proj"}, config_dir="/opt/cfgdir")
    assert saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_m10_escrita_relativa_no_cache_bigtech_dentro_de_interprete_negada(bandeira_off):
    # F-01 em corpo de interpretador: caminho relativo ao cache do bigtech, sem marca de HOME.
    # So o ramo "plugins"+"cache" de _mira_alvo_protegido_no_corpo (M10) pega isto; mata o M10.
    comando = "python3 -c \"open('plugins/cache/mkt/bigtech/1.0.0/hooks/hooks.json','w').write('{}')\""
    assert _bash(comando), comando


def test_ancestral_da_config_injetada_negado_pela_cfg_e_nao_pela_regra_de_config(bandeira_on):
    # Mata o M62 (cfg trocada por literal): `rm -r /opt` e ancestral de /opt/cfgdir, nenhuma outra
    # regra nega, so a checagem com a cfg injetada. Com a cfg trocada, o mutante libera.
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": "rm -r /opt"}, "cwd": "/proj"},
                          config_dir="/opt/cfgdir")
    assert saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_config_com_nome_autopilot_negada_com_cfg_injetada(bandeira_on):
    # Config cujo caminho menciona autopilot: exercita as regras de mencao e de texto (M47, M48, M50).
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": "rm -r /opt/cfg-autopilot"},
                           "cwd": "/proj"}, config_dir="/opt/cfg-autopilot")
    assert saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


# Rodada 5b: normpath preserva `//` inicial no POSIX; a barra inicial precisa ser colapsada.
@pytest.mark.parametrize("comando", ["rm -r //", "rm -r ///home/user", "rm -r //home", "rm -R //home/user/.claude"])
def test_rm_recursivo_com_barras_iniciais_negado(bandeira_on, comando):
    assert _bash(comando, cwd="/home/user/proj"), comando


# Rodada 5b: exceção de leitura do cache não vale com `..` no caminho.
def test_leitura_do_cache_com_dotdot_para_autonomo_negada(bandeira_on):
    caminho = CACHE + "/../../../../autonomo/slug.json"
    assert _nega("Read", {"file_path": caminho}), caminho


def test_leitura_simples_do_cache_do_bigtech_segue_livre(bandeira_on):
    assert not _nega("Read", {"file_path": CACHE + "/hooks/hooks.json"})

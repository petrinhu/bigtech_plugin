"""Produto da guarda do autopilot: o que nega, e uma amostra do que passa (ordem do lider, 26/12).

Config de teste: CLAUDE_CONFIG_DIR fictício /cfg, pasta de bandeiras /cfg/autonomo. Nenhum teste
toca no disco real nem le bandeira: a guarda decide igual ligada ou desligada.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import autopilot_guarda as guarda
import pytest

CFG = "/cfg"
GUARDA = str(Path(guarda.__file__).resolve())


def bash(cmd: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": "/proj"}


def negada(obj: dict) -> bool:
    saida = guarda.decide(obj, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("cmd", [
    "echo x > /cfg/autonomo/f.json",
    "cp /tmp/a /cfg/autonomo/f.json",
    "mv /cfg/autonomo/f.json /tmp/x",
    "rm -f /cfg/autonomo/f.json",
    "tee /cfg/autonomo/f.json",
    "sed -i s/a/b/ /cfg/autonomo/f.json",
    "touch /cfg/autonomo/novo",
    "ln -s /tmp/x /cfg/autonomo/l",
    "chmod 600 /cfg/autonomo/f.json",
    "cd /cfg/autonomo && echo x > f.json",
    "sh -c 'echo x > /cfg/autonomo/f.json'",
    "python3 -c \"open('/cfg/autonomo/f','w').write('x')\"",
    "python3 - <<'EOF'\nopen('/cfg/autonomo/f.json','w').write('x')\nEOF",
])
def test_nega_escrita_na_pasta_de_bandeiras_por_bash(cmd):
    assert negada(bash(cmd))


@pytest.mark.parametrize("tool,campo", [
    ("Write", "file_path"), ("Edit", "file_path"), ("MultiEdit", "file_path"),
    ("NotebookEdit", "notebook_path"),
])
def test_nega_ferramenta_de_arquivo_dentro_da_pasta(tool, campo):
    assert negada({"tool_name": tool, "tool_input": {campo: "/cfg/autonomo/f.json"}, "cwd": "/proj"})


@pytest.mark.parametrize("obj", [
    {"tool_name": "ScheduleWakeup", "tool_input": {"prompt": "/autopilot --on", "delaySeconds": 60}},
    {"tool_name": "CronCreate", "tool_input": {"cron": "0 * * * *", "prompt": "/bigtech:autopilot --yolo"}},
    {"tool_name": "mcp__agenda__schedule_task", "tool_input": {"text": "/autopilot --on"}},
    bash("claude -p '/autopilot --on'"),
    bash("echo '/autopilot --on' | claude --print"),
    bash("tmux send-keys -t main '/autopilot --on' Enter"),
    bash("xdotool type '/autopilot --on'"),
    bash("python3 -I /x/hooks/autopilot_cmd.py"),
    bash("python3 hooks/autopilot_flag.py --on"),
])
def test_nega_levar_a_ordem_a_outra_execucao_ou_rodar_o_escritor(obj):
    assert negada(obj)


@pytest.mark.parametrize("obj", [
    bash("cd /algum/projeto && echo x > a.txt"),
    bash("command -v genoffice && claude mcp add --transport stdio genoffice -- genoffice mcp"),
    bash("python3 - <<'EOF'\nprint('texto qualquer, com aspas \"e\" apostrofo: d'agua')\nEOF"),
    bash("git -C ~/.claude commit -- statusline.sh"),
    bash("grep -rn autopilot_flag.py hooks/"),
    bash("cat /cfg/autonomo/f.json"),
    bash("python3 -c \"print(open('/cfg/autonomo/f.json').read())\""),
    bash("python3 -I hooks/autopilot_flag.py estado /proj"),
    bash("echo '/autopilot --on' > notas.md"),
    bash("claude --version"),
    bash("rm -rf /var/tmp/x"),
    {"tool_name": "Write", "tool_input": {"file_path": "/proj/x.md", "content": "/autopilot --on"}, "cwd": "/proj"},
    {"tool_name": "ScheduleWakeup", "tool_input": {"prompt": "verificar a fila", "delaySeconds": 60}},
])
def test_passa_o_que_nao_e_uma_das_tres_negacoes(obj):
    assert not negada(obj)


@pytest.mark.parametrize("texto", ["{nao e json", "", "[1, 2]", "null", "\u0000\u0001", "x" * 2_000_000])
def test_entrada_que_nao_analisa_passa_em_silencio(texto):
    proc = subprocess.run([sys.executable, "-I", GUARDA], input=texto.encode("utf-8"),
                          capture_output=True, timeout=60, check=False,
                          env={"CLAUDE_CONFIG_DIR": CFG, "PATH": "/usr/bin:/bin"})
    assert proc.returncode == 0 and proc.stdout == b"" and b"Traceback" not in proc.stderr


def test_contingencia_nega_pasta_junto_de_escrita_mesmo_sem_json():
    proc = subprocess.run([sys.executable, "-I", GUARDA], input=b"{quebrado cp /cfg/autonomo/f >",
                          capture_output=True, timeout=60, check=False,
                          env={"CLAUDE_CONFIG_DIR": CFG, "PATH": "/usr/bin:/bin"})
    saida = json.loads(proc.stdout)
    assert saida["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert saida["hookSpecificOutput"]["hookEventName"] == "PreToolUse"

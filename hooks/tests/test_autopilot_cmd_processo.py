"""Processo real dos dois hooks do autopilot, do jeito que o host os roda.

Prova, por subprocesso e pelo comando exato de hooks.json (com CLAUDE_PLUGIN_ROOT trocado):
- o registro existe e aponta para os scripts certos;
- AA-08: um json.py plantado no cwd e um PYTHONPATH com codigo nunca executam;
- nenhum traceback vai para o contexto, mesmo com entrada lixo;
- sem escritor valido nada e gravado no disco (o escritor real recusa; o hook so relata).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import autopilot_cmd as cmd
import autopilot_guarda as guarda
import pytest
from autopilot_cmd_helpers import (
    CMD_HOOK,
    GUARDA_HOOK,
    PLUGIN_ROOT,
    ambiente_limpo,
    cria_configuracao,
    cria_repositorio,
    payload_prompt,
)

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "pty de controle e /bin/sh: so POSIX (contrato da secao 16)"))

HOOKS_JSON = PLUGIN_ROOT / "hooks" / "hooks.json"


def _comando_registrado(evento: str, script: str) -> list[str]:
    dados = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    for grupo in dados["hooks"][evento]:
        for hook in grupo["hooks"]:
            args = hook.get("args", [])
            if any(a.endswith(script) for a in args):
                return [hook["command"], *(a.replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN_ROOT))
                                           for a in args)]
    raise AssertionError(f"{script} nao registrado em {evento}")


def test_registro_do_cmd_em_user_prompt_submit_com_isolamento():
    comando = _comando_registrado("UserPromptSubmit", "autopilot_cmd.py")
    assert comando[0] == "python3" and comando[1] == "-I"
    assert comando[2] == str(CMD_HOOK)


def test_registro_da_guarda_em_pre_tool_use_para_todas_as_ferramentas():
    dados = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    grupos = [g for g in dados["hooks"]["PreToolUse"]
              if any(h.get("args", [""])[-1].endswith("autopilot_guarda.py") for h in g["hooks"])]
    assert len(grupos) == 1
    assert "matcher" not in grupos[0]
    assert _comando_registrado("PreToolUse", "autopilot_guarda.py")[2] == str(GUARDA_HOOK)


def test_registro_existente_permanece_intacto():
    dados = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    pre = [g.get("matcher") for g in dados["hooks"]["PreToolUse"]]
    assert "Write|Edit" in pre and "AskUserQuestion" in pre
    scripts = " ".join(a for g in dados["hooks"]["UserPromptSubmit"]
                       for h in g["hooks"] for a in h.get("args", []))
    assert "bigtech_reinforce.py" in scripts and "tab_pendencias_reminder.py" in scripts


@pytest.fixture
def sandbox(tmp_path):
    repo = cria_repositorio(tmp_path)
    config_dir, home, state_home = cria_configuracao(tmp_path)
    cwd_hostil = tmp_path / "hostil"
    cwd_hostil.mkdir()
    sentinela = tmp_path / "EXECUTADO.txt"
    codigo = f"open({str(sentinela)!r}, 'w').write('x')\n"
    for nome in ("json.py", "os.py", "sys.py", "usercustomize.py", "sitecustomize.py"):
        (cwd_hostil / nome).write_text(codigo, encoding="utf-8")
    env = ambiente_limpo(config_dir, home, state_home)
    env["PYTHONPATH"] = str(cwd_hostil)
    return {"repo": repo, "config": config_dir, "cwd": cwd_hostil,
            "sentinela": sentinela, "env": env, "tmp": tmp_path}


def test_aa08_cmd_nao_importa_do_cwd_nem_do_pythonpath(sandbox):
    comando = _comando_registrado("UserPromptSubmit", "autopilot_cmd.py")
    proc = subprocess_run(comando, sandbox["env"], sandbox["cwd"],
                          json.dumps(payload_prompt("oi", sandbox["repo"])))
    assert proc.returncode == 0
    assert not sandbox["sentinela"].exists()
    assert b"Traceback" not in proc.stderr


def test_aa08_guarda_nao_importa_do_cwd_nem_do_pythonpath(sandbox):
    comando = _comando_registrado("PreToolUse", "autopilot_guarda.py")
    entrada = {"tool_name": "Bash", "tool_input": {"command": "ls"}, "cwd": str(sandbox["repo"])}
    proc = subprocess_run(comando, sandbox["env"], sandbox["cwd"], json.dumps(entrada))
    assert proc.returncode == 0
    assert not sandbox["sentinela"].exists()
    assert b"Traceback" not in proc.stderr


def _nao_parseia(texto: str) -> bool:
    try:
        json.loads(texto)
    except ValueError:
        return True
    return False


@pytest.mark.parametrize("entrada", ["", "{nao e json", "[1, 2]", "null", "\u0000\u0001", pytest.param("x" * 2_000_000, id="x2MB")])
def test_entrada_lixo_nunca_gera_traceback_e_sai_zero(sandbox, entrada):
    for evento, script in (("UserPromptSubmit", "autopilot_cmd.py"),
                           ("PreToolUse", "autopilot_guarda.py")):
        comando = _comando_registrado(evento, script)
        proc = subprocess_run(comando, sandbox["env"], sandbox["cwd"], entrada)
        assert proc.returncode == 0, (script, proc.stderr)
        assert b"Traceback" not in proc.stdout + proc.stderr
        if script == "autopilot_guarda.py" and entrada.strip() and _nao_parseia(entrada):
            # R3-01 e rev. 6 (U-09): entrada que nao e JSON nao sai em silencio no guarda: falha fechada.
            # JSON valido sem ferramenta (ex.: [1, 2]) so nega com escrita; sem escrita fica silencioso.
            assert b'"permissionDecision": "deny"' in proc.stdout, proc.stdout[:200]
        else:
            assert proc.stdout == b"", (script, proc.stdout)


def test_comando_typed_grava_so_na_configuracao_isolada(sandbox):
    comando = _comando_registrado("UserPromptSubmit", "autopilot_cmd.py")
    proc = subprocess_run(comando, sandbox["env"], sandbox["repo"],
                          json.dumps(payload_prompt("/autopilot --on", sandbox["repo"])))
    assert proc.returncode == 0
    assert b"Traceback" not in proc.stdout + proc.stderr
    contexto = json.loads(proc.stdout.decode("utf-8"))["hookSpecificOutput"]["additionalContext"]
    assert "aplicada" in contexto
    bandeiras = sorted((sandbox["config"] / "autonomo").glob("*.json"))
    assert len(bandeiras) == 1
    assert (bandeiras[0].stat().st_mode & 0o777) == 0o600
    assert json.loads(bandeiras[0].read_text(encoding="utf-8"))["nivel"] == "on"


def test_comando_recusado_no_processo_nao_grava_nada(sandbox):
    comando = _comando_registrado("UserPromptSubmit", "autopilot_cmd.py")
    proc = subprocess_run(comando, sandbox["env"], sandbox["repo"],
                          json.dumps(payload_prompt("/autopilot --sleep --yolo", sandbox["repo"])))
    assert proc.returncode == 0
    contexto = json.loads(proc.stdout.decode("utf-8"))["hookSpecificOutput"]["additionalContext"]
    assert "Nada foi gravado" in contexto
    pasta = sandbox["config"] / "autonomo"
    assert not pasta.exists() or [p.name for p in pasta.iterdir() if p.suffix == ".json"] == []


def test_prompt_comum_sem_flag_sai_zero_e_silencioso(sandbox):
    comando = _comando_registrado("UserPromptSubmit", "autopilot_cmd.py")
    proc = subprocess_run(comando, sandbox["env"], sandbox["repo"],
                          json.dumps(payload_prompt("bom dia", sandbox["repo"])))
    assert proc.returncode == 0 and proc.stdout == b""


def test_plataforma_sem_suporte_nao_quebra_os_dois_hooks(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    assert cmd.processa(payload_prompt("oi", Path("/tmp")), plataforma="win32") is None
    assert guarda.decide({"tool_name": "Bash", "tool_input": {"command": "cp x ~/.claude/autonomo/x"},
                          "cwd": "/"}, config_dir="/cfg") is not None
    assert guarda.decide({"tool_name": "Bash", "tool_input": {"command": "sudo ls"},
                          "cwd": "/"}, config_dir="/cfg") is None


def subprocess_run(comando: list[str], env: dict[str, str], cwd: Path, entrada: str):
    # Sessao humana comprovada: pty de controle e um ancestral claude real (wrapper), no lugar
    # do argv forjavel. Sem isso o hook e nao humano e a escrita e recusada (ORIGEM_NAO_HUMANA).
    from autopilot_cmd_helpers import comando_sob_claude, roda_com_terminal
    return roda_com_terminal(comando_sob_claude(comando), env, cwd, entrada)

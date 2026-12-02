"""Testes do hook SessionStart `bigtech_porte_reminder.py` (AUD-F08).

Exercita a função pura `is_code_project` (detecção de projeto de código por
manifesto/glob) com asserts de VALOR, mais os dois ramos de `main()`
(já classificado vs. código sem porte vs. silêncio) e um contrato via subprocess
(exit 0 + JSON parseável).

`main()` é rodada in-process com stdin simulado e stdout capturado, sempre com
`cwd` explícito no payload para não depender do os.getcwd() do runner.
"""
import io
import json
import os
import re
import subprocess
import sys

import bigtech_porte_reminder as p

MARKER = p.MARKER     # ".bigtech-porte"

# Comando de skill sem o prefixo do plugin: `/bigtech` que nao seja
# `/bigtech:<skill>` (pasta como `/bigtech/` nao conta) e `/proj_software`
# (a forma certa, `/bigtech:proj_software`, nao tem barra antes do nome).
SEM_PREFIXO = re.compile(r"/bigtech(?![\w/-]|:[\w-])|/proj_software(?![\w/-])")


# ---------------------------------------------------------------------------
# is_code_project: equivalence partitioning sobre marcadores e globs.
# ---------------------------------------------------------------------------
def test_is_code_project_falso_em_dir_vazio(tmp_path):
    assert p.is_code_project(str(tmp_path)) is False


def test_is_code_project_falso_so_com_claude_md_ou_git(tmp_path):
    # CLAUDE.md / .git sozinhos são amplos demais e NÃO contam como projeto.
    (tmp_path / "CLAUDE.md").write_text("doc\n")
    (tmp_path / ".git").mkdir()
    assert p.is_code_project(str(tmp_path)) is False


def test_is_code_project_verdadeiro_por_manifesto(tmp_path):
    # Cobre um representante de cada classe de manifesto exato.
    for marker in ("CMakeLists.txt", "package.json", "pyproject.toml",
                   "go.mod", "Cargo.toml", "Makefile"):
        d = tmp_path / marker.replace(".", "_")
        d.mkdir()
        (d / marker).write_text("x\n")
        assert p.is_code_project(str(d)) is True, marker


def test_is_code_project_verdadeiro_por_glob(tmp_path):
    # Marcadores por extensão (ex.: *.csproj, *.pro).
    for fname in ("App.csproj", "projeto.pro", "Solution.sln"):
        d = tmp_path / fname.replace(".", "_")
        d.mkdir()
        (d / fname).write_text("x\n")
        assert p.is_code_project(str(d)) is True, fname


# ---------------------------------------------------------------------------
# Helper para main() in-process.
# ---------------------------------------------------------------------------
def _run_main(monkeypatch, payload):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    captured = io.StringIO()
    monkeypatch.setattr(sys, "stdout", captured)
    rc = p.main()
    return rc, captured.getvalue()


# --- main(): projeto JÁ classificado (.bigtech-porte presente) --------------

def test_main_ancora_modo_quando_ja_classificado(tmp_path, monkeypatch):
    (tmp_path / MARKER).write_text("porte=scale\n")
    rc, out = _run_main(monkeypatch, {"cwd": str(tmp_path)})
    assert rc == 0
    obj = json.loads(out)
    ctx = obj["hookSpecificOutput"]["additionalContext"]
    assert obj["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert "porte=scale" in ctx          # porte lido do marcador
    assert "Cosimo" in ctx               # ancora o orquestrador


def test_main_classificado_porte_default_quando_marcador_sem_campo(tmp_path, monkeypatch):
    (tmp_path / MARKER).write_text("sem campo de porte aqui\n")
    rc, out = _run_main(monkeypatch, {"cwd": str(tmp_path)})
    assert rc == 0
    ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert "porte=classificado" in ctx   # fallback seguro


def test_main_classificado_alias_solo_normaliza_para_early(tmp_path, monkeypatch):
    # BT-5: marcador legado porte=solo exposto como early.
    (tmp_path / MARKER).write_text("porte=solo\n")
    rc, out = _run_main(monkeypatch, {"cwd": str(tmp_path)})
    assert rc == 0
    ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert "porte=early" in ctx
    assert "porte=solo" not in ctx
    assert p.normalize_porte("solo") == "early"
    assert p.read_porte(str(tmp_path / MARKER)) == "early"


# --- main(): projeto de código SEM porte -> lembra /bigtech:bigtech ---------

def test_main_lembra_bigtech_em_projeto_de_codigo_sem_porte(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text("[project]\n")
    rc, out = _run_main(monkeypatch, {"cwd": str(tmp_path)})
    assert rc == 0
    ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert "/bigtech:bigtech" in ctx
    assert not SEM_PREFIXO.search(ctx), SEM_PREFIXO.findall(ctx)
    assert ".bigtech-porte" in ctx       # instrui a gravar o marcador
    assert "early|scale|bigtech" in ctx or "early" in ctx
    assert "solo/early" not in ctx


# --- Comandos de skill com o prefixo do plugin -------------------------------

# --- main(): silêncio em dir que não é projeto de código --------------------

def test_main_silencia_em_dir_nao_codigo(tmp_path, monkeypatch):
    (tmp_path / "README.md").write_text("doc\n")
    rc, out = _run_main(monkeypatch, {"cwd": str(tmp_path)})
    assert rc == 0
    assert out == ""


def test_main_cwd_inexistente_exit_0_silencioso(tmp_path, monkeypatch):
    rc, out = _run_main(monkeypatch, {"cwd": str(tmp_path / "fantasma")})
    assert rc == 0
    assert out == ""


# ---------------------------------------------------------------------------
# Contrato end-to-end via subprocess: exit 0 + JSON parseável.
# ---------------------------------------------------------------------------
HOOKS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_subprocess_classificado_exit_0_json(tmp_path):
    (tmp_path / MARKER).write_text("porte=early\n")
    proc = subprocess.run(
        [sys.executable, os.path.join(HOOKS_DIR, "bigtech_porte_reminder.py")],
        input=json.dumps({"cwd": str(tmp_path)}),
        text=True, capture_output=True,
    )
    assert proc.returncode == 0
    obj = json.loads(proc.stdout)
    assert obj["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert "porte=early" in obj["hookSpecificOutput"]["additionalContext"]


def test_subprocess_stdin_invalido_exit_0(tmp_path):
    proc = subprocess.run(
        [sys.executable, os.path.join(HOOKS_DIR, "bigtech_porte_reminder.py")],
        input="nao eh json", text=True, capture_output=True,
    )
    assert proc.returncode == 0


# ---------------------------------------------------------------------------
# FAIL-OPEN: stdin com JSON VALIDO porem NAO-dict (null, [], "x", 12).
# Antes do fix, data.get(...) lancava AttributeError -> exit 1 (bloqueava).
# ---------------------------------------------------------------------------
import pytest

NON_DICT_JSON = ("null", "[]", '"x"', "12", "[1, 2, 3]", "true", "3.14")


def _run_main_raw(monkeypatch, raw_text):
    """Como _run_main, mas injeta o texto bruto de stdin (sem json.dumps)."""
    monkeypatch.setattr(sys, "stdin", io.StringIO(raw_text))
    captured = io.StringIO()
    monkeypatch.setattr(sys, "stdout", captured)
    rc = p.main()
    return rc, captured.getvalue()


@pytest.mark.parametrize("raw", NON_DICT_JSON)
def test_main_json_valido_nao_dict_exit_0(tmp_path, monkeypatch, raw):
    # Sem cwd no payload (nao e dict): cai no os.getcwd(); apontamos para um
    # diretorio sem marcadores -> silencio, e o essencial: NAO quebra (exit 0).
    monkeypatch.chdir(tmp_path)
    rc, out = _run_main_raw(monkeypatch, raw)
    assert rc == 0
    assert out == ""


@pytest.mark.parametrize("raw", NON_DICT_JSON)
def test_subprocess_json_valido_nao_dict_exit_0(raw):
    proc = subprocess.run(
        [sys.executable, os.path.join(HOOKS_DIR, "bigtech_porte_reminder.py")],
        input=raw, text=True, capture_output=True,
    )
    assert proc.returncode == 0


# ---------------------------------------------------------------------------
# TIPOS DE PAYLOAD INVALIDOS (F2, OT-A): mesmo contrato do reinforce. Antes do
# fix, cwd=5 ou cwd=["x"] levantavam AttributeError; getcwd apagado levantava
# FileNotFoundError. Esperado: exit 0, stdout vazio ou JSON valido.
# ---------------------------------------------------------------------------
PAYLOADS_TIPO_INVALIDO = (
    {"prompt": 5, "cwd": "/tmp"},
    {"cwd": 5},
    {"cwd": ["x"]},
    {"prompt": None},
    {"cwd": {"a": 1}},
)


def _assert_silencioso_ou_json(rc, out):
    assert rc == 0
    if out:
        json.loads(out)


@pytest.mark.parametrize("payload", PAYLOADS_TIPO_INVALIDO)
def test_main_tipo_invalido_nao_quebra(tmp_path, monkeypatch, payload):
    monkeypatch.chdir(tmp_path)
    rc, out = _run_main(monkeypatch, payload)
    _assert_silencioso_ou_json(rc, out)


def test_main_cwd_do_processo_apagado_exit_0(tmp_path, monkeypatch):
    def _getcwd_apagado():
        raise FileNotFoundError("cwd apagado")
    monkeypatch.setattr(os, "getcwd", _getcwd_apagado)
    rc, out = _run_main(monkeypatch, {})
    _assert_silencioso_ou_json(rc, out)


@pytest.mark.parametrize("payload", PAYLOADS_TIPO_INVALIDO)
def test_subprocess_tipo_invalido_exit_0(tmp_path, payload):
    proc = subprocess.run(
        [sys.executable, p.__file__],
        input=json.dumps(payload), text=True, capture_output=True,
        cwd=str(tmp_path),
    )
    assert proc.returncode == 0, proc.stderr
    _assert_silencioso_ou_json(proc.returncode, proc.stdout)


# Windows nao remove diretorio que e o cwd de um processo vivo (WinError 32):
# o cenario nao existe ali. Pular com motivo, sem enfraquecer a asercao no POSIX.
@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Windows nao apaga diretorio que e o cwd de processo vivo; cenario impossivel la",
)
def test_subprocess_cwd_apagado_exit_0(tmp_path):
    # Processo filho herda um cwd ja removido do disco (caso real de F2).
    alvo = tmp_path / "apagado"
    alvo.mkdir()
    driver = (
        "import os, subprocess, sys\n"
        "os.chdir(sys.argv[1]); os.rmdir(sys.argv[1])\n"
        "proc = subprocess.run([sys.executable, sys.argv[2]], input='{}', "
        "text=True, capture_output=True)\n"
        "sys.stdout.write(str(proc.returncode) + '|' + proc.stdout)\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", driver, str(alvo), p.__file__],
        text=True, capture_output=True, cwd=str(tmp_path),
    )
    rc_str, _, out = proc.stdout.partition("|")
    assert rc_str == "0", proc.stderr
    _assert_silencioso_ou_json(0, out)

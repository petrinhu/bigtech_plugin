import json
import os
import subprocess
import sys

import pytest
import tdd_common as c
import tdd_guard as g


def _h(tmp_path):
    """HOME de teste (o do fixture autouse): fora do projeto, porque o HOME
    nunca e raiz (F6) e um trust store dentro do projeto nao vale (F3)."""
    return os.environ["HOME"]


@pytest.fixture(autouse=True)
def _home(tmp_path_factory, monkeypatch):
    """Isola HOME (estado, trust store, avisos) em todo teste deste arquivo."""
    home = str(tmp_path_factory.mktemp("home"))
    monkeypatch.setenv("HOME", home)
    monkeypatch.setenv("USERPROFILE", home)


def _project(tmp_path, raw=None, aprovar=True):
    """Repo git temporario (raiz = tmp_path) com a config aprovada no trust store
    temporario (CONS hooks F3), para o guard agir pelo motivo testado."""
    raw = raw or {"preset": "python-pytest"}
    (tmp_path / ".git").mkdir()
    d = tmp_path / ".claude"
    d.mkdir()
    (d / "tdd-guard.json").write_text(json.dumps(raw))
    (tmp_path / "src").mkdir()
    (tmp_path / "tests").mkdir()
    if aprovar:
        c.aprova(os.path.realpath(str(tmp_path)), raw)
    return tmp_path


def _write(tmp_path, name="Write", fp="src/x.py"):
    return {"tool_name": name, "tool_input": {"file_path": str(tmp_path / fp)}}


def test_no_config_is_inert(tmp_path):
    code, _ = g.evaluate({"tool_input": {"file_path": str(tmp_path / "x.py")}}, {})
    assert code == 0


def test_guard_off_permits(tmp_path, monkeypatch):
    _project(tmp_path)
    code, _ = g.evaluate(_write(tmp_path), {"TDD_GUARD": "off"})
    assert code == 0


def test_writing_test_is_always_allowed(tmp_path, monkeypatch):
    _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    code, _ = g.evaluate(_write(tmp_path, fp="tests/test_x.py"), {})
    assert code == 0


def test_nested_conftest_is_test_not_blocked(tmp_path, monkeypatch):
    """conftest.py aninhado (pkg/conftest.py) e arquivo de TESTE: nunca deve
    ser bloqueado, mesmo sem estado de teste registrado (preset python-pytest).
    Antes do fix, so o conftest.py da raiz era reconhecido."""
    _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    (tmp_path / "pkg").mkdir()
    code, _ = g.evaluate(_write(tmp_path, fp="pkg/conftest.py"), {})
    assert code == 0          # classificado como teste -> permite


def test_production_blocked_when_state_absent(tmp_path, monkeypatch):
    _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    code, msg = g.evaluate(_write(tmp_path, fp="src/x.py"), {})
    assert code == 2
    assert "nenhuma execucao de teste registrada" in msg


def test_production_allowed_when_red(tmp_path, monkeypatch):
    root = _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    c.write_state(os.path.realpath(str(root)), {"ran": True, "has_red": True})
    code, _ = g.evaluate(_write(tmp_path, fp="src/x.py"), {})
    assert code == 0


def test_production_blocked_when_all_green(tmp_path, monkeypatch):
    root = _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    c.write_state(os.path.realpath(str(root)), {"ran": True, "has_red": False})
    code, msg = g.evaluate(_write(tmp_path, fp="src/x.py"), {})
    assert code == 2
    assert "TDD_PHASE" not in msg and "TDD_GUARD" not in msg
    assert "peça ao usuário" in msg


def test_refactor_toggle_permits_green(tmp_path, monkeypatch):
    root = _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    c.write_state(os.path.realpath(str(root)), {"ran": True, "has_red": False})
    code, _ = g.evaluate(_write(tmp_path, fp="src/x.py"), {"TDD_PHASE": "refactor"})
    assert code == 0


def test_runner_broken_fails_open(tmp_path, monkeypatch):
    root = _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    c.write_state(os.path.realpath(str(root)), {"ran": False, "reason": "timeout"})
    code, msg = g.evaluate(_write(tmp_path, fp="src/x.py"), {})
    assert code == 0
    assert msg != ""        # avisa, mas nao bloqueia


def test_state_io_error_fails_open(tmp_path, monkeypatch):
    """read_state lancando OSError (HOME read-only, sem permissao, disco cheio)
    NAO pode bloquear producao legitima: o guard FAIL-OPEN (exit 0) com aviso.
    Distinto de estado AUSENTE (None), que continua bloqueando (exit 2)."""
    _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))

    def boom(_root):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(c, "read_state", boom)
    code, msg = g.evaluate(_write(tmp_path, fp="src/x.py"), {})
    assert code == 0          # NAO bloqueia
    assert msg != ""          # mas avisa: aviso em JSON no stdout, nao em stderr (ver teste de subprocesso)


def test_state_io_oserror_fails_open(tmp_path, monkeypatch):
    _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))

    def boom(_root):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(c, "read_state", boom)
    code, _ = g.evaluate(_write(tmp_path, fp="src/x.py"), {})
    assert code == 0


def test_state_absent_still_blocks(tmp_path, monkeypatch):
    """Contraste explicito: estado AUSENTE (None) continua bloqueando (exit 2).
    Garante que o fix de I/O nao afrouxou o caminho legitimo de bloqueio."""
    _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    monkeypatch.setattr(c, "read_state", lambda _root: None)
    code, msg = g.evaluate(_write(tmp_path, fp="src/x.py"), {})
    assert code == 2
    assert "nenhuma execucao de teste registrada" in msg


def test_excluded_file_permitted(tmp_path, monkeypatch):
    _project(tmp_path, {"preset": "python-pytest", "exclude_globs": ["src/**"]})
    monkeypatch.setenv("HOME", _h(tmp_path))
    code, _ = g.evaluate(_write(tmp_path, fp="src/x.py"), {})
    assert code == 0


def test_file_outside_root_is_inert(tmp_path, monkeypatch):
    """Arquivo fora da raiz do projeto (relpath começa com '..') retorna 0 sem bloquear."""
    _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    # fora.py está no diretório pai de tmp_path, fora da raiz do projeto
    outside_fp = str(tmp_path.parent / "fora.py")
    data = {"tool_input": {"file_path": outside_fp}}
    code, msg = g.evaluate(data, {})
    assert code == 0


def test_relpath_valueerror_fails_open(tmp_path, monkeypatch):
    """OS-5: no Windows, fp e root em drives distintos (C:\\ vs D:\\) fazem
    os.path.relpath lancar ValueError. O guard deve FAIL-OPEN (exit 0),
    simetrico ao tdd_runner._under(), e nao subir o erro nem bloquear."""
    _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))

    real_relpath = os.path.relpath

    def boom(path, start=None):
        # so explode na chamada do guard (fp x root); deixa as demais passar.
        raise ValueError("path is on mount 'C:', start on mount 'D:'")

    monkeypatch.setattr(os.path, "relpath", boom)
    code, msg = g.evaluate(_write(tmp_path, fp="src/x.py"), {})
    assert code == 0          # NAO bloqueia
    # restaura para nao afetar outros testes (monkeypatch ja desfaz, mas garante)
    monkeypatch.setattr(os.path, "relpath", real_relpath)


# ---------------------------------------------------------------------------
# Task 8: contrato end-to-end via subprocess
# ---------------------------------------------------------------------------

HOOKS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _perfil_no_tmp(home):
    """Windows: o perfil do hook e a pasta do teste (SEC-ES1, W-MODO), nunca o do runner.
    SYSTEMROOT e os demais vem do os.environ de cada chamada."""
    local = os.path.join(str(home), "AppData", "Local")
    os.makedirs(local, exist_ok=True)
    return {"USERPROFILE": str(home), "LOCALAPPDATA": local, "TEMP": local, "TMP": local}


def _run_guard(payload, env):
    full = dict(os.environ)
    full.update(env)
    if "HOME" in env:
        full.update(_perfil_no_tmp(env["HOME"]))
    return subprocess.run(
        [sys.executable, os.path.join(HOOKS_DIR, "tdd_guard.py")],
        input=json.dumps(payload), text=True, capture_output=True, env=full,
    )


def test_subprocess_blocks_production_green(tmp_path, monkeypatch):
    root = _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))   # processo de teste e subprocess no mesmo HOME
    c.write_state(os.path.realpath(str(root)), {"ran": True, "has_red": False})
    proc = _run_guard(_write(tmp_path, fp="src/x.py"), {"HOME": _h(tmp_path)})
    assert proc.returncode == 2
    assert "TDD_PHASE" not in proc.stderr and "TDD_GUARD" not in proc.stderr
    assert "peça ao usuário" in proc.stderr


def test_subprocess_invalid_stdin_fails_open(tmp_path):
    proc = subprocess.run(
        [sys.executable, os.path.join(HOOKS_DIR, "tdd_guard.py")],
        input="nao eh json", text=True, capture_output=True,
    )
    assert proc.returncode == 0


# ---------------------------------------------------------------------------
# CONS-R2: avisos com exit 0 saem em JSON no stdout (o Claude nao le stderr
# de hook com exit 0; a doc diz "Claude never sees stderr from a hook that
# exits 0"). Bloqueio com exit 2 continua em stderr.
# ---------------------------------------------------------------------------

def test_aviso_exit0_sai_em_json_no_stdout(tmp_path, monkeypatch):
    root = _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    c.write_state(os.path.realpath(str(root)), {"ran": False, "reason": "timeout"})
    proc = _run_guard(_write(tmp_path, fp="src/x.py"), {"HOME": _h(tmp_path)})
    assert proc.returncode == 0
    assert proc.stderr == ""
    saida = json.loads(proc.stdout)
    assert "TDD guard" in saida["systemMessage"]
    assert "Permitindo a edicao" in saida["systemMessage"]        # tela: pt-br
    hso = saida["hookSpecificOutput"]
    assert hso["hookEventName"] == "PreToolUse"
    assert "Allowing the edit" in hso["additionalContext"]        # modelo: EN
    assert "timeout" in saida["systemMessage"] and "timeout" in hso["additionalContext"]
    assert "Permitindo" not in hso["additionalContext"]


def test_bloqueio_exit2_fica_em_stderr_e_stdout_vazio(tmp_path, monkeypatch):
    root = _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    c.write_state(os.path.realpath(str(root)), {"ran": True, "has_red": False})
    proc = _run_guard(_write(tmp_path, fp="src/x.py"), {"HOME": _h(tmp_path)})
    assert proc.returncode == 2
    assert proc.stdout == ""
    assert "TDD guard" in proc.stderr


def test_permissao_sem_aviso_nao_emite_nada(tmp_path, monkeypatch):
    root = _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    c.write_state(os.path.realpath(str(root)), {"ran": True, "has_red": True})
    proc = _run_guard(_write(tmp_path, fp="src/x.py"), {"HOME": _h(tmp_path)})
    assert proc.returncode == 0
    assert proc.stdout == ""
    assert proc.stderr == ""


def test_erro_interno_exit0_sai_em_json(monkeypatch, capsys):
    import io
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))

    def boom(data, env):
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(g, "evaluate", boom)
    assert g.main() == 0
    saida = json.loads(capsys.readouterr().out)
    assert "falha simulada" in saida["systemMessage"]
    assert "erro interno, permitindo" in saida["systemMessage"]
    assert "internal error, allowing" in saida["hookSpecificOutput"]["additionalContext"]
    assert saida["hookSpecificOutput"]["hookEventName"] == "PreToolUse"


# ---------------------------------------------------------------------------
# CONS-R10 (N1): config invalida nao desliga o guard em silencio. O motivo sai
# em JSON no stdout (exit 0, stderr vazio), para o Claude e o usuario verem.
# ---------------------------------------------------------------------------

def _config_invalida(tmp_path, conteudo):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "tdd-guard.json").write_text(conteudo)
    (tmp_path / "src").mkdir()


def _assert_aviso_json_guard(proc):
    assert proc.returncode == 0
    assert proc.stderr == ""
    saida = json.loads(proc.stdout)
    assert "tdd-guard.json" in saida["systemMessage"]
    assert "config do projeto foi ignorada" in saida["systemMessage"]   # tela: pt-br
    hso = saida["hookSpecificOutput"]
    assert hso["hookEventName"] == "PreToolUse"
    assert "tdd-guard.json" in hso["additionalContext"]
    assert "the project config was ignored" in hso["additionalContext"]  # modelo: EN
    assert hso["additionalContext"] != saida["systemMessage"]


def test_guard_config_json_invalida_avisa_em_json(tmp_path):
    _config_invalida(tmp_path, "{ nao eh json")
    proc = _run_guard(_write(tmp_path, fp="src/x.py"), {"HOME": _h(tmp_path)})
    _assert_aviso_json_guard(proc)
    saida = json.loads(proc.stdout)
    assert "invalid JSON" in saida["systemMessage"]
    assert "invalid JSON" in saida["hookSpecificOutput"]["additionalContext"]


def test_guard_preset_desconhecido_avisa_em_json(tmp_path):
    _config_invalida(tmp_path, json.dumps({"preset": "python_pytest"}))
    proc = _run_guard(_write(tmp_path, fp="src/x.py"), {"HOME": _h(tmp_path)})
    _assert_aviso_json_guard(proc)
    saida = json.loads(proc.stdout)
    assert "unknown preset" in saida["systemMessage"]
    assert "unknown preset" in saida["hookSpecificOutput"]["additionalContext"]


def test_guard_campo_de_tipo_errado_avisa_em_json(tmp_path):
    _config_invalida(tmp_path, json.dumps({"timeout_sec": "30"}))
    proc = _run_guard(_write(tmp_path, fp="src/x.py"), {"HOME": _h(tmp_path)})
    _assert_aviso_json_guard(proc)
    assert "timeout_sec" in json.loads(proc.stdout)["systemMessage"]


@pytest.mark.parametrize("valor", ["NaN", "Infinity", "-Infinity", "-5"])
def test_guard_timeout_nao_finito_ou_negativo_avisa_em_json(tmp_path, valor):
    _config_invalida(tmp_path, f'{{"timeout_sec": {valor}}}')
    proc = _run_guard(_write(tmp_path, fp="src/x.py"), {"HOME": _h(tmp_path)})
    _assert_aviso_json_guard(proc)
    assert "timeout_sec" in json.loads(proc.stdout)["systemMessage"]


def test_state_io_aviso_sai_em_json_com_os_dois_canais(tmp_path, monkeypatch):
    """Aviso exit 0 de I/O: tela em pt-br (systemMessage) e modelo em ingles
    (additionalContext), por subprocesso (stdout JSON, stderr vazio).
    Leitura falha de forma real: o caminho do estado e um diretorio (IsADirectoryError)."""
    root = _project(tmp_path)
    monkeypatch.setenv("HOME", _h(tmp_path))
    estado = c.state_path(os.path.realpath(str(root)))
    os.makedirs(estado)                      # open(estado) levanta IsADirectoryError (OSError)
    proc = _run_guard(_write(tmp_path, fp="src/x.py"), {"HOME": _h(tmp_path)})
    assert proc.returncode == 0
    assert proc.stderr == ""
    saida = json.loads(proc.stdout)
    assert "falha de I/O ao ler o estado de teste" in saida["systemMessage"]
    hso = saida["hookSpecificOutput"]
    assert hso["hookEventName"] == "PreToolUse"
    assert "I/O error reading the test state" in hso["additionalContext"]
    assert "Permitindo" not in hso["additionalContext"]


# ---------------------------------------------------------------------------
# CONS hooks F5: nome que COMECA com ".." (ex.: "..cache") esta DENTRO do
# projeto; so ".." ou "../" (e "..\\" no Windows) esta fora.
# ---------------------------------------------------------------------------

def test_t7_prefixo_ponto_ponto_no_nome_e_dentro_e_bloqueia(tmp_path):
    root = _project(tmp_path)
    (root / "..cache").mkdir()
    code, msg = g.evaluate(_write(tmp_path, fp="..cache/x.py"), {})
    assert code == 2, "arquivo em '..cache/' tratado como fora do projeto (fail-open)"
    assert "nenhuma execucao de teste registrada" in msg


def test_t7_ponto_ponto_de_verdade_continua_fora(tmp_path):
    _project(tmp_path)
    fora = os.path.join(str(tmp_path), "src", "..", "..", "x.py")
    code, _ = g.evaluate({"tool_input": {"file_path": fora}}, {})
    assert code == 0


# ---------------------------------------------------------------------------
# CONS hooks F3: guard com config nao aprovada fica inerte (nao bloqueia) e
# avisa uma vez; textos de bloqueio do DA-88 intactos.
# ---------------------------------------------------------------------------

def test_guard_nao_aprovado_inerte_com_aviso(tmp_path):
    _project(tmp_path, aprovar=False)
    data = {**_write(tmp_path, fp="src/x.py"), "session_id": "sx"}
    code, msg = g.evaluate(data, {})
    assert code == 0
    assert "ainda nao foi aprovada" in msg.tela
    assert "tdd_trust" not in msg.modelo
    assert "Do not approve it on the user's behalf" in msg.modelo
    code, msg = g.evaluate(data, {})
    assert code == 0 and msg == ""


def test_textos_de_bloqueio_do_da88_intactos():
    assert g.MSG_NO_STATE == (
        "TDD guard: nenhuma execucao de teste registrada para este projeto.\n"
        "Voce esta tentando escrever codigo de producao ({rel}) sem um teste "
        "vermelho.\nEscreva primeiro um teste que falhe (red). Para refatorar ou "
        "desligar o guard, pe\u00e7a ao usu\u00e1rio."
    )
    assert g.MSG_ALL_GREEN == (
        "TDD guard: a suite esta toda verde.\n"
        "Nao ha teste vermelho que justifique escrever producao ({rel}).\n"
        "Escreva um teste que falhe primeiro (red). Para refatorar ou desligar o "
        "guard, pe\u00e7a ao usu\u00e1rio."
    )

import json
import os
import subprocess
import sys

import pytest
import tdd_common as c
import tdd_runner as r


@pytest.fixture(autouse=True)
def _home_isolado(tmp_path_factory, monkeypatch):
    """HOME temporario FORA do projeto em todo teste (estado, trust store,
    avisos): um trust store dentro do projeto nao vale (CONS hooks F3)."""
    home = str(tmp_path_factory.mktemp("home"))
    monkeypatch.setenv("HOME", home)
    monkeypatch.setenv("USERPROFILE", home)


def _hh(tmp_path):
    return os.path.realpath(os.environ["HOME"])


def _aprova(root, raw):
    """Grava a confianca no trust store do HOME temporario (CONS hooks F3)."""
    c.aprova(os.path.realpath(str(root)), raw)


class _FakeProc:
    def __init__(self, returncode, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_run_suite_red_when_nonzero():
    def fake(cmd, **kw):
        return _FakeProc(1, "=== 1 failed, 2 passed ===")
    st = r.run_suite({"test_command": "pytest", "timeout_sec": 30}, "/proj", fake)
    assert st["ran"] is True
    assert st["has_red"] is True
    assert st["exit_code"] == 1
    assert st["totals"] == {"passed": 2, "failed": 1}


def test_run_suite_green_when_zero():
    def fake(cmd, **kw):
        return _FakeProc(0, "=== 3 passed ===")
    st = r.run_suite({"test_command": "pytest", "timeout_sec": 30}, "/proj", fake)
    assert st["has_red"] is False


def test_run_suite_uses_fast_command_when_present():
    seen = {}
    def fake(cmd, **kw):
        seen["cmd"] = cmd
        return _FakeProc(0)
    r.run_suite({"test_command": "slow", "fast_command": "fast",
                 "timeout_sec": 30}, "/proj", fake)
    assert seen["cmd"] == "fast"


def test_run_suite_file_not_found_handler():
    # handler defensivo: FileNotFoundError nao dispara com shell=True, mas cobre shell=False futuro
    def fake(cmd, **kw):
        raise FileNotFoundError("no such file")
    st = r.run_suite({"test_command": "naoexiste", "timeout_sec": 30}, "/proj", fake)
    assert st["ran"] is False


def test_run_suite_timeout_is_not_ran():
    def fake(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd="x", timeout=30)
    st = r.run_suite({"test_command": "x", "timeout_sec": 30}, "/proj", fake)
    assert st["ran"] is False


def test_run_suite_command_not_found_is_not_ran():
    def fake(cmd, **kw):
        return _FakeProc(127, "", "sh: pytst: command not found")
    st = r.run_suite({"test_command": "pytst", "timeout_sec": 30}, "/proj", fake)
    assert st["ran"] is False


def test_run_suite_not_executable_is_not_ran():
    def fake(cmd, **kw):
        return _FakeProc(126)
    st = r.run_suite({"test_command": "x", "timeout_sec": 30}, "/proj", fake)
    assert st["ran"] is False


def test_run_suite_windows_command_not_found_is_not_ran():
    # OS-5: cmd.exe usa exit 9009 para "comando nao encontrado". Deve ser
    # tratado como nao-rodou (igual 126/127 no POSIX), nao como has_red.
    def fake(cmd, **kw):
        return _FakeProc(9009, "", "'pytest' is not recognized")
    st = r.run_suite({"test_command": "pytest", "timeout_sec": 30}, "/proj", fake)
    assert st["ran"] is False
    assert "has_red" not in st          # nao registra falso vermelho


def test_run_suite_no_command_is_not_ran():
    st = r.run_suite({"timeout_sec": 30}, "/proj", lambda *a, **k: _FakeProc(0))
    assert st["ran"] is False


# ---------------------------------------------------------------------------
# Task 10: Integracao real - ciclo red -> green
# ---------------------------------------------------------------------------
HOOKS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run_hook(script, payload, home):
    return subprocess.run(
        [sys.executable, os.path.join(HOOKS_DIR, script)],
        input=json.dumps(payload), text=True, capture_output=True, env=_env_hook(home),
    )


def _perfil_no_tmp(home):
    """Windows: o perfil do hook e a pasta do teste (SEC-ES1, W-MODO), nunca o do runner.
    SYSTEMROOT e os demais vem do os.environ de cada chamada."""
    local = os.path.join(str(home), "AppData", "Local")
    os.makedirs(local, exist_ok=True)
    return {"USERPROFILE": str(home), "LOCALAPPDATA": local, "TEMP": local, "TMP": local}


def _env_hook(home):
    import site
    env = dict(os.environ)
    home = os.path.realpath(home)
    # Windows: expanduser("~") prefere USERPROFILE (e HOMEDRIVE/HOMEPATH).
    env["HOME"] = home
    env["USERPROFILE"] = home
    env.update(_perfil_no_tmp(home))
    if os.name == "nt":
        drive, path = os.path.splitdrive(home)
        if drive:
            env["HOMEDRIVE"] = drive
        env["HOMEPATH"] = path if path else "\\"
    # Preserva site-packages do usuario real para que pytest seja importavel
    # mesmo quando HOME aponta para tmp_path (que nao tem .local/lib)
    user_site = site.getusersitepackages()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        os.pathsep.join([user_site, existing]) if existing else user_site
    )
    return env


def _state_file(home, project_root):
    """Caminho do last-run.json sob o home de teste (sem depender de expanduser do host)."""
    import hashlib
    h = hashlib.sha256(os.path.realpath(str(project_root)).encode()).hexdigest()[:16]
    return os.path.join(
        os.path.realpath(str(home)),
        ".claude", "state", "tdd-guard", h, "last-run.json",
    )


def test_full_cycle_red_then_green(tmp_path, monkeypatch):
    import pytest
    home = _hh(tmp_path)
    # Mesmo env do hook (HOME temporario + site-packages do usuario real).
    check = subprocess.run([sys.executable, "-m", "pytest", "--version"],
                           capture_output=True, env=_env_hook(home))
    if check.returncode != 0:
        pytest.skip("pytest indisponivel no subprocess; pulando integracao")

    # Projeto pytest minimo com config opt-in, aprovada pelo usuario
    (tmp_path / ".git").mkdir()
    (tmp_path / ".claude").mkdir()
    raw = {"preset": "python-pytest", "timeout_sec": 60}
    (tmp_path / ".claude" / "tdd-guard.json").write_text(json.dumps(raw))
    _aprova(tmp_path, raw)
    (tmp_path / "tests").mkdir()
    # conftest.py vazio na raiz garante que pytest adicione rootdir ao sys.path
    (tmp_path / "conftest.py").write_text("")

    # Teste que importa funcao ainda inexistente -> RED
    (tmp_path / "tests" / "test_soma.py").write_text(
        "from soma import soma\n\ndef test_soma():\n    assert soma(2, 3) == 5\n")

    payload_test = {"tool_name": "Write",
                    "cwd": str(tmp_path),
                    "tool_input": {"file_path": str(tmp_path / "tests" / "test_soma.py")}}
    proc = _run_hook("tdd_runner.py", payload_test, home)
    assert proc.returncode == 0   # runner nunca quebra o fluxo

    found = _state_file(home, tmp_path)
    assert os.path.exists(found), f"estado nao gravado em {found}"

    st = json.load(open(found, encoding="utf-8"))
    assert st["ran"] is True and st["has_red"] is True   # RED confirmado

    # Implementa soma -> GREEN
    (tmp_path / "soma.py").write_text("def soma(a, b):\n    return a + b\n")
    payload_prod = {"tool_name": "Write",
                    "cwd": str(tmp_path),
                    "tool_input": {"file_path": str(tmp_path / "soma.py")}}
    _run_hook("tdd_runner.py", payload_prod, home)

    st = json.load(open(found, encoding="utf-8"))
    assert st["ran"] is True and st["has_red"] is False  # GREEN confirmado


def test_file_outside_session_cwd_does_not_run_suite(tmp_path):
    """IMP-2: arquivo de um projeto VIZINHO (fora do cwd da sessao) nao dispara
    o test_command desta sessao, mesmo que o vizinho traga .claude/tdd-guard.json.
    Sem estado gravado para o projeto vizinho."""
    session = tmp_path / "sessao"
    neighbor = tmp_path / "vizinho"
    (session / ".claude").mkdir(parents=True)
    (session / ".claude" / "tdd-guard.json").write_text(
        json.dumps({"preset": "python-pytest"}))

    # Projeto vizinho com config propria e um test_command que, se rodasse,
    # gravaria estado (e o sentinela provaria a execucao indevida).
    (neighbor / ".claude").mkdir(parents=True)
    sentinel = neighbor / "RAN"
    raw_vizinho = {
        "preset": "python-pytest",
        "test_command": f"touch {sentinel}",
    }
    (neighbor / ".claude" / "tdd-guard.json").write_text(json.dumps(raw_vizinho))
    # Aprovada: o teste prova a cerca do cwd da sessao, nao a falta de confianca.
    _aprova(neighbor, raw_vizinho)
    neighbor_file = neighbor / "mod.py"
    neighbor_file.write_text("x = 1\n")

    home = _hh(tmp_path)
    # A sessao esta em `session`, mas o arquivo editado e do `vizinho`.
    payload = {"tool_name": "Write",
               "cwd": str(session),
               "tool_input": {"file_path": str(neighbor_file)}}
    proc = _run_hook("tdd_runner.py", payload, home)
    assert proc.returncode == 0          # silent-fail preservado

    # A suite do vizinho NAO rodou: nenhum sentinela, nenhum estado.
    assert not sentinel.exists(), "test_command do projeto vizinho foi executado"
    state = _state_file(home, neighbor)
    assert not os.path.exists(state), "estado gravado para projeto fora do cwd da sessao"


# ---------------------------------------------------------------------------
# CONS-R2: aviso do runner com exit 0 sai em JSON no stdout (PostToolUse),
# nao em stderr, que o Claude nunca lê nesse caso.
# ---------------------------------------------------------------------------

def test_runner_nao_rodou_avisa_em_json_posttooluse(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".claude").mkdir()
    raw = {
        "preset": "python-pytest",
        "test_command": "comando_inexistente_cons_r2_xyz",
    }
    (tmp_path / ".claude" / "tdd-guard.json").write_text(json.dumps(raw))
    _aprova(tmp_path, raw)
    home = _hh(tmp_path)
    payload = {"tool_name": "Write", "cwd": str(tmp_path),
               "tool_input": {"file_path": str(tmp_path / "soma.py")}}
    proc = _run_hook("tdd_runner.py", payload, home)
    assert proc.returncode == 0
    assert proc.stderr == ""
    assert proc.stdout.strip(), (
        f"sem aviso em stdout (exit {proc.returncode}); stderr={proc.stderr!r}")
    saida = json.loads(proc.stdout)
    assert "testes nao rodaram" in saida["systemMessage"]         # tela: pt-br
    hso = saida["hookSpecificOutput"]
    assert hso["hookEventName"] == "PostToolUse"
    assert "tests did not run" in hso["additionalContext"]       # modelo: EN
    assert "command not executable" in saida["systemMessage"]
    assert "command not executable" in hso["additionalContext"]


def test_runner_erro_interno_avisa_em_json(tmp_path, monkeypatch, capsys):
    import io
    (tmp_path / ".git").mkdir()
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "tdd-guard.json").write_text(
        json.dumps({"preset": "python-pytest"}))
    _aprova(tmp_path, {"preset": "python-pytest"})
    data = {"tool_input": {"file_path": str(tmp_path / "soma.py")}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data)))
    monkeypatch.setattr(r, "run_suite", lambda cfg, root, runner=None: {"ran": True, "has_red": True})

    def boom(*a, **k):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(r.c, "write_state", boom)
    assert r.main() == 0
    saida = json.loads(capsys.readouterr().out)
    assert "No space left" in saida["systemMessage"]
    assert "erro interno ignorado" in saida["systemMessage"]
    assert "internal error, ignored" in saida["hookSpecificOutput"]["additionalContext"]
    assert saida["hookSpecificOutput"]["hookEventName"] == "PostToolUse"


# ---------------------------------------------------------------------------
# CONS-R10 (N1): config invalida no runner sai em JSON no stdout (PostToolUse,
# exit 0, stderr vazio), e a suite nao roda.
# ---------------------------------------------------------------------------

def _runner_config_invalida(tmp_path, conteudo):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "tdd-guard.json").write_text(conteudo)
    payload = {"tool_name": "Write", "cwd": str(tmp_path),
               "tool_input": {"file_path": str(tmp_path / "soma.py")}}
    proc = _run_hook("tdd_runner.py", payload, _hh(tmp_path))
    assert proc.returncode == 0
    assert proc.stderr == ""
    saida = json.loads(proc.stdout)
    assert "tdd-guard.json" in saida["systemMessage"]
    assert "config ignorada" in saida["systemMessage"]            # tela: pt-br
    hso = saida["hookSpecificOutput"]
    assert hso["hookEventName"] == "PostToolUse"
    assert "tdd-guard.json" in hso["additionalContext"]
    assert "config ignored" in hso["additionalContext"]            # modelo: EN
    assert hso["additionalContext"] != saida["systemMessage"]
    return saida


def test_runner_config_json_invalida_avisa_em_json(tmp_path):
    saida = _runner_config_invalida(tmp_path, "{ nao eh json")
    assert "invalid JSON" in saida["systemMessage"]
    assert "invalid JSON" in saida["hookSpecificOutput"]["additionalContext"]


def test_runner_preset_desconhecido_avisa_em_json(tmp_path):
    saida = _runner_config_invalida(tmp_path, json.dumps({"preset": "python_pytest"}))
    assert "unknown preset" in saida["systemMessage"]
    assert "unknown preset" in saida["hookSpecificOutput"]["additionalContext"]


# ---------------------------------------------------------------------------
# CONS-R11: comando ausente no Windows sai com codigo 1 (cmd.exe), nao 9009.
# Vermelho real so quando o programa existe e falha; ausente vira "nao rodou".
# ---------------------------------------------------------------------------

def test_nt_comando_ausente_nao_e_vermelho_real():
    assert r._nao_executou("comando_xyz --flag", 1, nt=True, which=lambda t: None)


def test_nt_programa_presente_com_falha_e_vermelho_real():
    assert not r._nao_executou("python -m pytest", 1, nt=True, which=lambda t: "C:/py.exe")


def test_nt_builtin_do_cmd_nao_conta_como_ausente():
    assert not r._nao_executou("cd sub && pytest", 1, nt=True, which=lambda t: None)


def test_posix_codigo_1_continua_vermelho_real():
    assert not r._nao_executou("comando_xyz", 1, nt=False, which=lambda t: None)


def test_sucesso_nunca_e_nao_executou():
    assert not r._nao_executou("comando_xyz", 0, nt=True, which=lambda t: None)


def test_codigos_posix_de_nao_executavel_continuam_valendo():
    assert r._nao_executou("comando_xyz", 127, nt=False, which=lambda t: None)
    assert r._nao_executou("comando_xyz", 9009, nt=False, which=lambda t: None)


# ---------------------------------------------------------------------------
# CONS hooks F4: teto de 170 s e morte do grupo de processos no timeout.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("pedido,efetivo", [(None, 170), (999, 170), (60, 60)])
def test_t5_timeout_repassado_ao_executor_tem_teto(pedido, efetivo):
    visto = {}

    def fake(cmd, **kw):
        visto.update(kw)
        return _FakeProc(0, "=== 1 passed ===")
    st = r.run_suite({"test_command": "x", "timeout_sec": pedido}, "/proj", fake)
    assert visto["timeout"] == efetivo
    assert st["ran"] is True


def test_t5_sem_timeout_na_config_usa_default_120():
    visto = {}

    def fake(cmd, **kw):
        visto.update(kw)
        return _FakeProc(0)
    r.run_suite({"test_command": "x"}, "/proj", fake)
    assert visto["timeout"] == 120


def _vivo(pid):
    """True se o pid existe e nao e zumbi (Linux: /proc; outros: os.kill 0)."""
    stat = f"/proc/{pid}/stat"
    if os.path.exists("/proc"):
        try:
            with open(stat) as f:
                return f.read().rsplit(")", 1)[1].split()[0] != "Z"
        except (FileNotFoundError, ProcessLookupError):
            return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


@pytest.mark.skipif(os.name == "nt", reason="grupo de processos: POSIX")
def test_t6_timeout_mata_o_grupo_inclusive_o_neto(tmp_path):
    import signal
    import time
    pidfile = tmp_path / "neto.pid"
    # Neto em background herda o stdout do shell e o segura; sleeps limitados
    # para o red nao deixar orfao por muito tempo.
    cmd = f"sleep 20 & echo $! > {pidfile}; sleep 20"
    t0 = time.monotonic()
    st = r.run_suite({"test_command": cmd, "timeout_sec": 2}, str(tmp_path))
    dur = time.monotonic() - t0
    neto = int(pidfile.read_text().strip())
    try:
        assert dur < 10, f"run_suite levou {dur:.1f}s"
        assert st["ran"] is False and st["reason"] == "timeout"
        fim = time.monotonic() + 3
        while _vivo(neto) and time.monotonic() < fim:
            time.sleep(0.05)
        assert not _vivo(neto), "neto sobreviveu ao timeout (sem killpg)"
    finally:
        try:
            os.kill(neto, signal.SIGKILL)
        except ProcessLookupError:
            pass


# ---------------------------------------------------------------------------
# CONS hooks F5, gemeo no runner (L-17): _under usa a mesma regra do guard.
# ---------------------------------------------------------------------------

def test_t7_under_nome_com_prefixo_ponto_ponto_esta_dentro(tmp_path):
    (tmp_path / "..cache").mkdir()
    assert r._under(str(tmp_path / "..cache" / "x.py"), str(tmp_path))


def test_t7_under_ponto_ponto_de_verdade_esta_fora(tmp_path):
    (tmp_path / "proj").mkdir()
    assert not r._under(os.path.join(str(tmp_path / "proj"), "..", "x.py"),
                        str(tmp_path / "proj"))

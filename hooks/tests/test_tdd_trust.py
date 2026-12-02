"""Confianca por repositorio (CONS hooks F3): trust-on-first-use do test_command.

Um .claude/tdd-guard.json de repo executa comando (shell=True) a cada Edit. O
runner so roda depois que o usuario aprova a config UMA vez por raiz, fora do
modelo (CLI com TTY). Fixtures: HOME em diretorio temporario e repo temporario;
o trust store real nunca e tocado.
"""
import importlib
import json
import os
import subprocess
import sys

import pytest
import tdd_common as c

HOOKS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSIX = os.name != "nt"


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    return home


def _repo(tmp_path, cfg=None, sentinela=None):
    """Repo git temporario (fora do HOME) com tdd-guard.json; test_command cria a sentinela."""
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    (root / ".claude").mkdir()
    (root / "src").mkdir()
    (root / "tests").mkdir()
    sentinela = sentinela or (tmp_path / "RAN")
    raw = cfg if cfg is not None else {
        "preset": "python-pytest",
        "test_command": f'"{sys.executable}" -c "open(r\'{sentinela}\', \'a\').write(\'x\')"',
        "timeout_sec": 30,
    }
    (root / ".claude" / "tdd-guard.json").write_text(json.dumps(raw))
    return os.path.realpath(str(root)), raw, sentinela


def _env(home, **extra):
    env = dict(os.environ)
    env["HOME"] = str(home)
    env["USERPROFILE"] = str(home)
    env.update(extra)
    return env


def _run(script, payload, home, **extra):
    return subprocess.run(
        [sys.executable, os.path.join(HOOKS_DIR, script)],
        input=json.dumps(payload), text=True, capture_output=True,
        env=_env(home, **extra), timeout=60,
    )


def _edit(root, sessao="s1", fp="src/x.py"):
    return {"tool_name": "Edit", "session_id": sessao, "cwd": root,
            "tool_input": {"file_path": os.path.join(root, fp)}}


def _saida(proc):
    return json.loads(proc.stdout) if proc.stdout.strip() else None


# --- T1: config nao aprovada nao roda e pede aprovacao -------------------------

def test_t1_config_nao_aprovada_nao_roda_e_avisa(tmp_path, _home):
    root, _, sentinela = _repo(tmp_path)
    proc = _run("tdd_runner.py", _edit(root), _home)
    assert proc.returncode == 0, proc.stderr
    assert not sentinela.exists(), "test_command rodou sem aprovacao"
    saida = _saida(proc)
    assert saida is not None, "sem aviso de config nao aprovada"
    tela = saida["systemMessage"]
    modelo = saida["hookSpecificOutput"]["additionalContext"]
    assert "ainda nao foi aprovada" in tela
    assert root in tela
    assert "tdd_trust.py" in tela and " approve " in tela
    assert str(sentinela) in tela, "a tela nao mostra o comando que sera executado"
    assert "not approved by the user" in modelo
    assert "tdd_trust" not in modelo
    linha = tela.rsplit("rode num terminal: ", 1)[1]
    assert " approve " in linha and linha not in modelo, "comando de aprovacao vazou ao modelo"
    assert not os.path.exists(c.state_path(root)), "estado gravado sem aprovacao"


def test_t1_guard_inerte_sem_aprovacao(tmp_path, _home):
    root, _, _ = _repo(tmp_path)
    proc = _run("tdd_guard.py", _edit(root), _home)
    assert proc.returncode == 0, "guard bloqueou repo nao aprovado (travaria o repo)"
    assert proc.stderr == ""


# --- T11: aviso uma vez por (sessao, raiz, hash), guard e runner juntos --------

def test_t11_aviso_uma_vez_por_sessao(tmp_path, _home):
    root, _, _ = _repo(tmp_path)
    primeiro = _run("tdd_guard.py", _edit(root, "s1"), _home)
    assert _saida(primeiro) is not None
    assert "ainda nao foi aprovada" in _saida(primeiro)["systemMessage"]
    for script in ("tdd_runner.py", "tdd_guard.py", "tdd_runner.py"):
        proc = _run(script, _edit(root, "s1"), _home)
        assert proc.returncode == 0
        assert proc.stdout.strip() == "", f"{script} repetiu o aviso na mesma sessao"
    outra = _run("tdd_runner.py", _edit(root, "s2"), _home)
    assert _saida(outra) is not None and "ainda nao foi aprovada" in _saida(outra)["systemMessage"]


# --- T2: aprovada pela API do store, roda ---------------------------------------

def test_t2_config_aprovada_roda(tmp_path, _home):
    root, raw, sentinela = _repo(tmp_path)
    c.aprova(root, raw)
    proc = _run("tdd_runner.py", _edit(root), _home)
    assert proc.returncode == 0, proc.stderr
    assert sentinela.exists(), f"nao rodou apos aprovar: {proc.stdout}"
    st = json.load(open(c.state_path(root), encoding="utf-8"))
    assert st["ran"] is True


# --- T3: mudar a config invalida a confianca ------------------------------------

@pytest.mark.parametrize("mudanca", [
    {"test_command": "echo outro"},
    {"timeout_sec": 31},
    {"production_globs": ["nada/**"]},
])
def test_t3_config_alterada_pede_de_novo(tmp_path, _home, mudanca):
    root, raw, sentinela = _repo(tmp_path)
    c.aprova(root, raw)
    novo = {**raw, **mudanca}
    with open(os.path.join(root, ".claude", "tdd-guard.json"), "w") as f:
        json.dump(novo, f)
    proc = _run("tdd_runner.py", _edit(root), _home)
    assert not sentinela.exists(), "config alterada rodou com a aprovacao antiga"
    assert _saida(proc) is not None
    assert "ainda nao foi aprovada" in _saida(proc)["systemMessage"]


def test_t3_hash_depende_da_raiz_e_dos_campos(tmp_path):
    raw = {"preset": "python-pytest"}
    h = c.config_hash("/a", raw)
    assert h == c.config_hash("/a", dict(raw))
    assert h != c.config_hash("/b", raw)
    assert h != c.config_hash("/a", {**raw, "fast_command": "x"})
    assert len(h) == 64


# --- T4a/T4b: config acima da raiz git ou acima de $HOME nunca e lida -------------

def test_t4a_config_acima_do_repo_nunca_e_lida(tmp_path, _home):
    sentinela = tmp_path / "RAN"
    (tmp_path / ".claude").mkdir()
    pai = {"test_command": f'"{sys.executable}" -c "open(r\'{sentinela}\', \'a\')"',
           "production_globs": ["**/*.py"]}
    (tmp_path / ".claude" / "tdd-guard.json").write_text(json.dumps(pai))
    c.aprova(os.path.realpath(str(tmp_path)), pai)   # nem aprovada ela pode valer
    proj = tmp_path / "proj"
    (proj / ".git").mkdir(parents=True)
    (proj / "src").mkdir()
    assert c.find_project_root(str(proj / "src")) is None
    proc = _run("tdd_runner.py", _edit(str(proj)), _home)
    assert proc.returncode == 0 and not sentinela.exists()
    assert _run("tdd_guard.py", _edit(str(proj)), _home).returncode == 0


def test_t4b_config_acima_de_home_nunca_e_lida(tmp_path, _home):
    acima = _home.parent / ".claude"
    acima.mkdir()
    (acima / "tdd-guard.json").write_text(json.dumps({"preset": "python-pytest"}))
    proj = _home / "proj" / "src"
    proj.mkdir(parents=True)
    assert c.find_project_root(str(proj)) is None


def test_t4b_raiz_acima_do_home_nunca_e_lida(tmp_path, _home):
    """Arquivo fora do $HOME num repo cuja raiz CONTEM o $HOME: nunca e raiz."""
    (tmp_path / ".git").mkdir()
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "tdd-guard.json").write_text(json.dumps({"preset": "python-pytest"}))
    (tmp_path / "src").mkdir()
    assert c.find_project_root(str(tmp_path / "src")) is None


def test_t4b_home_nunca_vira_raiz(tmp_path, _home):
    (_home / ".claude").mkdir()
    (_home / ".claude" / "tdd-guard.json").write_text(json.dumps({"preset": "python-pytest"}))
    (_home / "proj").mkdir()
    assert c.find_project_root(str(_home / "proj")) is None
    assert c.find_project_root(str(_home)) is None


# --- T9: approve sem TTY sai 1 e nao grava ---------------------------------------

def test_t9_approve_sem_tty_sai_1_e_nao_grava(tmp_path, _home):
    root, _, _ = _repo(tmp_path)
    proc = subprocess.run(
        [sys.executable, os.path.join(HOOKS_DIR, "tdd_trust.py"), "approve", root],
        input=root + "\n", text=True, capture_output=True, env=_env(_home), timeout=30,
    )
    assert proc.returncode == 1
    assert not os.path.exists(c.trust_path()), "approve sem TTY gravou o trust store"
    assert c.lista() == {}


# --- T10: nenhuma variavel de ambiente libera execucao sem confianca -------------

@pytest.mark.parametrize("extra", [
    {"TDD_GUARD": "on"},
    {"TDD_GUARD": "trust"},
    {"TDD_PHASE": "refactor"},
    {"TDD_TRUST": "1", "TDD_GUARD_TRUST": "1", "TDD_APPROVE": "1"},
])
def test_t10_env_nao_libera_execucao(tmp_path, _home, extra):
    root, _, sentinela = _repo(tmp_path)
    proc = _run("tdd_runner.py", _edit(root), _home, **extra)
    assert proc.returncode == 0
    assert not sentinela.exists(), f"env {extra} liberou execucao sem confianca"


def test_t10_home_dentro_do_repo_nao_vale(tmp_path, monkeypatch):
    """O repo controla o env (.claude/settings.json): HOME apontando para dentro
    do repo, com trust store plantado, nao pode valer como aprovacao."""
    root, raw, sentinela = _repo(tmp_path)
    falso = os.path.join(root, "fakehome")
    os.makedirs(falso)
    monkeypatch.setenv("HOME", falso)          # Windows: expanduser le USERPROFILE
    monkeypatch.setenv("USERPROFILE", falso)
    c.aprova(root, raw)                        # store plantado sob o proprio repo
    assert os.path.exists(c.trust_path())
    assert not c.confiavel(root, c.config_hash(root, raw))
    proc = _run("tdd_runner.py", _edit(root), falso)
    assert proc.returncode == 0, proc.stderr
    assert not sentinela.exists(), "trust store dentro do repo foi aceito"


# --- store: leitura fail-closed ---------------------------------------------------

@pytest.mark.skipif(not POSIX, reason="modo e symlink: POSIX")
def test_store_com_modo_aberto_nao_vale(tmp_path, _home):
    root, raw, _ = _repo(tmp_path)
    c.aprova(root, raw)
    h = c.config_hash(root, raw)
    assert c.confiavel(root, h)
    assert os.stat(c.trust_path()).st_mode & 0o777 == 0o600
    assert os.stat(os.path.dirname(c.trust_path())).st_mode & 0o777 == 0o700
    os.chmod(c.trust_path(), 0o644)
    assert not c.confiavel(root, h)


@pytest.mark.skipif(not POSIX, reason="symlink: POSIX")
def test_store_symlink_nao_vale(tmp_path, _home):
    root, raw, _ = _repo(tmp_path)
    c.aprova(root, raw)
    h = c.config_hash(root, raw)
    real = tmp_path / "outro.json"
    os.replace(c.trust_path(), real)
    os.symlink(real, c.trust_path())
    assert not c.confiavel(root, h)


def test_store_corrompido_nao_vale(tmp_path, _home):
    root, raw, _ = _repo(tmp_path)
    c.aprova(root, raw)
    with open(c.trust_path(), "w") as f:
        f.write("{ quebrado")
    assert not c.confiavel(root, c.config_hash(root, raw))


def test_revoga_remove_a_confianca(tmp_path, _home):
    root, raw, _ = _repo(tmp_path)
    c.aprova(root, raw)
    assert root in c.lista()
    assert c.revoga(root) is True
    assert not c.confiavel(root, c.config_hash(root, raw))
    assert c.revoga(root) is False


# --- CLI approve: confirmacao exige a raiz digitada --------------------------------

def test_cli_approve_raiz_errada_nao_grava(tmp_path, _home, capsys):
    t = importlib.import_module("tdd_trust")
    root, _, _ = _repo(tmp_path)
    rc = t.approve(root, isatty=lambda: True, entrada=lambda _p="": "/outra/raiz")
    assert rc == 1
    assert c.lista() == {}


def test_cli_approve_mostra_comando_com_controle_escapado(tmp_path, _home, capsys):
    t = importlib.import_module("tdd_trust")
    root, _, _ = _repo(tmp_path, cfg={"test_command": "echo ok\x1b[2K\rpytest",
                                      "production_globs": ["**/*.py"]})
    rc = t.approve(root, isatty=lambda: True, entrada=lambda _p="": root)
    assert rc == 0
    out = capsys.readouterr().out
    assert "\x1b" not in out and "\\x1b" in out
    assert root in c.lista()


def test_cli_approve_sem_config_sai_1(tmp_path, _home):
    t = importlib.import_module("tdd_trust")
    vazio = tmp_path / "vazio"
    (vazio / ".git").mkdir(parents=True)
    assert t.approve(str(vazio), isatty=lambda: True, entrada=lambda _p="": str(vazio)) == 1


@pytest.mark.skipif(not POSIX, reason="pty: POSIX")
def test_cli_approve_com_pty_real_e_hook_roda(tmp_path, _home):
    """Caminho feliz ponta a ponta: approve num TTY real (pty), raiz digitada,
    e o runner, com o mesmo interpretador, passa a rodar a suite."""
    import pty
    import select
    root, _, sentinela = _repo(tmp_path)
    pid, fd = pty.fork()
    if pid == 0:
        os.environ["HOME"] = str(_home)
        os.execv(sys.executable, [sys.executable, os.path.join(HOOKS_DIR, "tdd_trust.py"),
                                  "approve", root])
    buf = b""
    enviado = False
    status = None
    while True:
        r, _, _ = select.select([fd], [], [], 20)
        if not r:
            break
        try:
            chunk = os.read(fd, 4096)
        except OSError:
            break
        if not chunk:
            break
        buf += chunk
        if not enviado and b"confirmar" in buf:
            os.write(fd, root.encode() + b"\n")
            enviado = True
    _, status = os.waitpid(pid, 0)
    assert enviado, buf.decode(errors="replace")
    assert os.waitstatus_to_exitcode(status) == 0, buf.decode(errors="replace")
    proc = _run("tdd_runner.py", _edit(root), _home)
    assert sentinela.exists(), proc.stdout


# --- T5 (aviso de teto no canal dual, via runner real) ------------------------------

def test_t5_runner_avisa_teto_nos_dois_canais(tmp_path, _home):
    root, raw, sentinela = _repo(tmp_path)
    raw = {**raw, "timeout_sec": None}
    with open(os.path.join(root, ".claude", "tdd-guard.json"), "w") as f:
        json.dump(raw, f)
    c.aprova(root, raw)
    proc = _run("tdd_runner.py", _edit(root), _home)
    assert sentinela.exists()
    saida = _saida(proc)
    assert saida is not None, "sem aviso de teto"
    assert "limitado a 170 s" in saida["systemMessage"]
    assert "capped at 170 s" in saida["hookSpecificOutput"]["additionalContext"]
    # aviso unico: a segunda execucao na mesma sessao nao repete
    proc2 = _run("tdd_runner.py", _edit(root), _home)
    assert proc2.stdout.strip() == ""

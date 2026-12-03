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


def _perfil_no_tmp(home):
    """Windows: o perfil do hook e a pasta do teste (SEC-ES1, W-MODO), nunca o do runner.
    SYSTEMROOT e os demais vem do os.environ de cada chamada."""
    local = os.path.join(str(home), "AppData", "Local")
    os.makedirs(local, exist_ok=True)
    return {"USERPROFILE": str(home), "LOCALAPPDATA": local, "TEMP": local, "TMP": local}


def _env(home, **extra):
    env = dict(os.environ)
    env["HOME"] = str(home)
    env["USERPROFILE"] = str(home)
    env.update(_perfil_no_tmp(home))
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


# --- RACE (Windows): _altera_store so tinha flock (POSIX). Sem fcntl, o
# read-modify-write do trust store corria sem lock e last-writer-wins podia
# reverter uma revogacao. Prova deterministica: a ordem e trava -> le -> grava
# -> destrava, com o backend msvcrt simulado.
def test_altera_store_pega_lock_msvcrt_sem_fcntl(tmp_path, _home, monkeypatch):
    ordem = []

    class FakeMsvcrt:
        LK_NBLCK = 2
        LK_UNLCK = 0

        @staticmethod
        def locking(fd, modo, n):
            ordem.append("lock" if modo == FakeMsvcrt.LK_NBLCK else "unlock")

    monkeypatch.setitem(sys.modules, "msvcrt", FakeMsvcrt)
    monkeypatch.setattr(c, "fcntl", None)
    monkeypatch.setattr(c, "trust_path",
                        lambda: str(tmp_path / "trust" / "trust.json"))
    le_real, grava_real = c._le_store, c._grava_store

    def le():
        ordem.append("le")
        return le_real()

    def grava(aprovados):
        ordem.append("grava")
        return grava_real(aprovados)

    monkeypatch.setattr(c, "_le_store", le)
    monkeypatch.setattr(c, "_grava_store", grava)
    c._altera_store(lambda aprovados: aprovados.__setitem__("raiz", "h"))
    assert ordem == ["lock", "le", "grava", "unlock"]


# Sem simulacao: N escritores reais em threads. Com lock, nenhuma chave some.
# No Linux prova a serializacao via flock; no Windows o CI (que roda
# hooks/tests) exercita o msvcrt.locking de verdade.
def test_altera_store_n_threads_nao_perde_atualizacao(tmp_path, _home, monkeypatch):
    import threading
    monkeypatch.setattr(c, "trust_path",
                        lambda: str(tmp_path / "trust" / "trust.json"))
    erros = []

    def escreve(i):
        try:
            c._altera_store(lambda a: a.__setitem__(f"raiz{i}", f"h{i}"))
        except Exception as exc:   # qualquer falha do escritor conta como erro
            erros.append(exc)

    ts = [threading.Thread(target=escreve, args=(i,)) for i in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(30)
    assert not erros, erros
    aprovados = c._le_store()
    assert aprovados == {f"raiz{i}": f"h{i}" for i in range(8)}


# --- RETRY (Windows) no trust store: os.replace do _grava_store repete.
def test_trust_store_windows_recupera_permission_error(tmp_path, _home, monkeypatch):
    real = os.replace
    falhas = {"n": 2}

    def flaky(src, dst):
        if falhas["n"] > 0:
            falhas["n"] -= 1
            raise PermissionError(13, "sharing violation simulada")
        return real(src, dst)

    monkeypatch.setattr(c._estado_seguro, "_IS_WINDOWS", True)
    monkeypatch.setattr(c._estado_seguro, "_sleep", lambda s: None)
    monkeypatch.setattr(os, "replace", flaky)
    monkeypatch.setattr(c, "trust_path",
                        lambda: str(tmp_path / "trust" / "trust.json"))
    c._altera_store(lambda a: a.__setitem__("raiz", "h"))
    assert falhas["n"] == 0
    assert c._le_store() == {"raiz": "h"}


# --- LEAK (Windows): timeout do lock msvcrt nao pode vazar o fd de trust.json.lock.
def test_altera_store_fecha_fd_do_lock_no_timeout(tmp_path, _home, monkeypatch):
    class FakeMsvcrt:
        LK_NBLCK = 2
        LK_UNLCK = 0

        @staticmethod
        def locking(fd, modo, n):
            raise OSError(13, "lock ocupado simulado")

    monkeypatch.setitem(sys.modules, "msvcrt", FakeMsvcrt)
    monkeypatch.setattr(c, "fcntl", None)
    monkeypatch.setattr(c, "trust_path",
                        lambda: str(tmp_path / "trust" / "trust.json"))
    # relogio que estoura o prazo de 10 s no primeiro cheque (sem esperar de verdade)
    relogio = {"t": 0.0}

    def monotonic():
        relogio["t"] += 100.0
        return relogio["t"]

    monkeypatch.setattr(c.time, "monotonic", monotonic)
    abertos = []
    fdopen_real = os.fdopen

    def fdopen_rastreado(*a, **k):
        f = fdopen_real(*a, **k)
        abertos.append(f)
        return f

    monkeypatch.setattr(os, "fdopen", fdopen_rastreado)
    with pytest.raises(OSError):
        c._altera_store(lambda a: None)
    assert abertos and all(f.closed for f in abertos)


def test_trust_store_windows_esgota_5_tentativas_sem_deixar_tmp(tmp_path, monkeypatch):
    # Falha final do os.replace no Windows: o .tmp do trust store nao pode ficar no disco.
    chamadas = {"n": 0}

    def sempre_falha(src, dst):
        chamadas["n"] += 1
        raise PermissionError(13, "sharing violation simulada")

    pasta = tmp_path / "trust"
    monkeypatch.setattr(c._estado_seguro, "_IS_WINDOWS", True)
    monkeypatch.setattr(c._estado_seguro, "_sleep", lambda s: None)
    monkeypatch.setattr(os, "replace", sempre_falha)
    monkeypatch.setattr(c, "trust_path", lambda: str(pasta / "trust.json"))
    with pytest.raises(PermissionError):
        c._grava_store({})
    assert chamadas["n"] == 5
    assert not [f for f in os.listdir(pasta) if f.endswith(".tmp")]

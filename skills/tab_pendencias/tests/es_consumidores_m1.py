"""SEC-ES1 (decisao CISO, secao 7.2, fatia M1): cenarios de CLI dos consumidores M1.

Cada cenario recebe uma caixa (pasta temporaria) e roda o PONTO DE ENTRADA real do
consumidor, nunca `es.*` direto. Todo cenario tem:
  - controle positivo: o caminho e tocado e o resultado e o esperado;
  - pelo menos uma recusa: link, FIFO ou outro motivo, com rc ou resultado explicito.
A caixa isola HOME e XDG_RUNTIME_DIR; nada e escrito fora dela.

Consumidores M1 (linhas do REGISTRO com dono M1): todo_sync, todo_health,
todo_freshness, session_signals, todo_lib, lock, reminder_topo,
reminder_sessionstart, reminder_userprompt.
"""

import contextlib
import importlib.util
import io
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(TESTS, "..", "tools"))
PLUGIN = os.path.normpath(os.path.join(TESTS, "..", "..", ".."))
HOOK_TOPO = os.path.join(PLUGIN, "hooks", "tab_pendencias_reminder.py")
HOOK_SKILL = os.path.join(TOOLS, "hooks", "tab_pendencias_reminder.py")
TODO_LINHA = "| V-01 | W1 | Core | Fund | Alta | - | Média | ⏳ Pendente | - |\n"
TODO_TABELA = (
    "| ID | Onda | Grupo | Descrição | Prioridade | Pré-requisito | Dificuldade | Status | Estado Auditado |\n"
    "| :- | :- | :- | :- | :- | :- | :- | :- | :- |\n" + TODO_LINHA
)


def _sys_path():
    for p in (TOOLS, TESTS):
        if p not in sys.path:
            sys.path.insert(0, p)


@contextlib.contextmanager
def _ambiente(caixa):
    """HOME e XDG_RUNTIME_DIR dentro da caixa; restaurados ao sair."""
    home = os.path.join(caixa, "home")
    run = os.path.join(home, "run")  # dentro do perfil: W1 exige a base de estado no perfil (nt)
    os.makedirs(home, exist_ok=True)
    os.makedirs(run, mode=0o700, exist_ok=True)
    antigo = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE", "XDG_RUNTIME_DIR")}
    os.environ["HOME"] = home
    os.environ["USERPROFILE"] = home
    os.environ["XDG_RUNTIME_DIR"] = run
    try:
        yield run
    finally:
        for k, v in antigo.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _repo(caixa):
    """Repo git de fixture com TODO.md (tabela valida), pronto para os cenarios."""
    _sys_path()
    from tab_helpers import git_init_isolado
    repo = os.path.join(caixa, "repo")
    os.makedirs(repo, exist_ok=True)
    git_init_isolado(repo)
    with open(os.path.join(repo, "TODO.md"), "w", encoding="utf-8") as fh:
        fh.write(TODO_TABELA)
    return repo


def _fora(caixa, nome="fora.txt", texto="CANARIO-FORA\n"):
    """Alvo de fora da raiz: um arquivo na caixa, fora do repo."""
    caminho = os.path.join(caixa, nome)
    with open(caminho, "w", encoding="utf-8") as fh:
        fh.write(texto)
    return caminho


def _link(alvo, folha):
    os.symlink(alvo, folha)


def _mkfifo_ou_pula(caminho):
    if not hasattr(os, "mkfifo"):
        return False
    os.mkfifo(caminho)
    return True


# ---------------------------------------------------------------- todo_sync

def cenario_todo_sync(caixa):
    _sys_path()
    import todo_sync as TS
    with _ambiente(caixa):
        repo = _repo(caixa)
        rc, _flip, _ap = TS.run([], root=repo)  # positivo: le e segue (1a execucao)
        assert rc == 0, f"todo_sync positivo rc={rc}"
        assert os.path.isfile(os.path.join(repo, ".git", "HEAD"))
        # recusa: TODO.md como link para fora do repo; nada e lido nem gravado la
        repo2 = os.path.join(caixa, "repo2")
        os.makedirs(repo2)
        from tab_helpers import git_init_isolado
        git_init_isolado(repo2)
        fora = _fora(caixa, "fora_sync.md", TODO_TABELA)
        _link(fora, os.path.join(repo2, "TODO.md"))
        rc2, _f, _a = TS.run(["--apply"], root=repo2)
        assert rc2 == 1, f"todo_sync: link de TODO tem de dar rc 1, deu {rc2}"
        with open(fora, encoding="utf-8") as fh:
            assert fh.read() == TODO_TABELA, "todo_sync alterou o alvo de fora"


# -------------------------------------------------------------- todo_health

def cenario_todo_health(caixa):
    _sys_path()
    import todo_health as H
    with _ambiente(caixa):
        repo = _repo(caixa)
        res = H.run(root=repo)  # positivo: a tabela e lida
        assert isinstance(res, dict), f"todo_health positivo: {res!r}"
        repo2 = os.path.join(caixa, "repo2")
        os.makedirs(repo2)
        from tab_helpers import git_init_isolado
        git_init_isolado(repo2)
        _link(_fora(caixa, "fora_health.md", TODO_TABELA), os.path.join(repo2, "TODO.md"))
        assert H.run(root=repo2) is H.ERRO_LEITURA, "todo_health: link de TODO tem de ser erro de leitura"


# ----------------------------------------------------------- todo_freshness

def cenario_todo_freshness(caixa):
    _sys_path()
    import todo_freshness as F
    with _ambiente(caixa):
        repo = _repo(caixa)
        atual = os.getcwd()
        os.chdir(repo)
        try:
            assert F.main([]) == 0  # positivo: log de adesao gravado na raiz gitdir
            log = os.path.join(repo, ".git", "todo-freshness.log")
            assert os.path.isfile(log), "todo_freshness positivo: log nao foi criado"
            repo2 = os.path.join(caixa, "repo2")
            os.makedirs(repo2)
            from tab_helpers import git_init_isolado
            git_init_isolado(repo2)
            with open(os.path.join(repo2, "TODO.md"), "w", encoding="utf-8") as fh:
                fh.write(TODO_TABELA)
            fora = _fora(caixa, "fora_fresh.log", "INTACTO\n")
            _link(fora, os.path.join(repo2, ".git", "todo-freshness.log"))
            os.chdir(repo2)
            with _silencio_stderr() as err:
                assert F.main([]) == 0  # warn-only: rc 0 mesmo com a recusa
            assert "recusado" in err.getvalue() or "log de adesao" in err.getvalue(), err.getvalue()
            with open(fora, encoding="utf-8") as fh:
                assert fh.read() == "INTACTO\n", "todo_freshness anexou no alvo de fora"
        finally:
            os.chdir(atual)


@contextlib.contextmanager
def _silencio_stderr():
    buf = io.StringIO()
    antigo = sys.stderr
    sys.stderr = buf
    try:
        yield buf
    finally:
        sys.stderr = antigo


# ------------------------------------------------------------ session_signals

def cenario_session_signals(caixa):
    _sys_path()
    import session_signals as SS
    with _ambiente(caixa):
        repo = _repo(caixa)
        rep = SS.collect_signals(repo)  # positivo: coleta sem erro
        assert rep is not None
        repo2 = os.path.join(caixa, "repo2")
        os.makedirs(repo2)
        from tab_helpers import git_init_isolado
        git_init_isolado(repo2)
        _link(_fora(caixa, "fora_sig.md", TODO_TABELA), os.path.join(repo2, "TODO.md"))
        try:
            SS.collect_signals(repo2)
        except BaseException as exc:  # es.Recusa herda de BaseException (principio 6)
            assert getattr(exc, "motivo", None) == "link", exc
            return
        raise AssertionError("session_signals: link de TODO tem de recusar")


# --------------------------------------------------------------------- todo_lib

def cenario_todo_lib(caixa):
    _sys_path()
    import todo_lib as L
    with _ambiente(caixa):
        repo = _repo(caixa)
        assert L.find_todo(repo) == os.path.join(repo, "TODO.md")  # positivo
        assert "V-01" in (L.ler_todo_texto(repo) or "")
        repo2 = os.path.join(caixa, "repo2")
        os.makedirs(repo2)
        from tab_helpers import git_init_isolado
        git_init_isolado(repo2)
        _link(_fora(caixa, "fora_lib.md", TODO_TABELA), os.path.join(repo2, "TODO.md"))
        try:
            L.ler_todo_texto(repo2)
        except BaseException as exc:
            assert getattr(exc, "motivo", None) == "link", exc
            return
        raise AssertionError("todo_lib: link de TODO tem de recusar")


# ------------------------------------------------------------------------ lock

def cenario_lock(caixa):
    _sys_path()
    import todo_lock as LK
    with _ambiente(caixa):
        repo = _repo(caixa)
        todo = os.path.join(repo, "TODO.md")
        with LK.TodoWriteLock(todo, timeout=1.0):  # positivo: adquire e solta
            pass
        assert os.path.isfile(LK.default_lock_path(todo))
        repo2 = os.path.join(caixa, "repo2")
        os.makedirs(repo2)
        from tab_helpers import git_init_isolado
        git_init_isolado(repo2)
        todo2 = os.path.join(repo2, "TODO.md")
        with open(todo2, "w", encoding="utf-8") as fh:
            fh.write(TODO_TABELA)
        pasta = os.path.join(repo2, ".git", "tab-pendencias")
        os.makedirs(pasta)
        fora = _fora(caixa, "fora_lock.txt", "NAO-TRUNCAR\n")
        _link(fora, os.path.join(pasta, "todo.write.lock"))
        try:
            with LK.TodoWriteLock(todo2, timeout=0.5):
                raise AssertionError("lock por link nao pode ser adquirido")
        except LK.TodoLockError:
            pass
        with open(fora, encoding="utf-8") as fh:
            assert fh.read() == "NAO-TRUNCAR\n", "lock truncou o alvo de fora"


# ------------------------------------------------------------- hooks (topo)

def _modulo_topo():
    spec = importlib.util.spec_from_file_location("tp_reminder_topo_cenario", HOOK_TOPO)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cenario_reminder_topo(caixa):
    if not hasattr(os, "mkfifo"):
        return  # sem FIFO nesta plataforma: o caso de recusa nao se aplica
    _sys_path()
    t = _modulo_topo()
    with _ambiente(caixa):
        repo = _repo(caixa)
        with open(os.path.join(repo, t.CONFIG_FILE), "w", encoding="utf-8") as fh:
            json.dump({"horas_sessao": 3}, fh)
        assert t.carregar_config(repo)["horas_sessao"] == 3  # positivo
        repo2 = os.path.join(caixa, "repo2")
        os.makedirs(repo2)
        from tab_helpers import git_init_isolado
        git_init_isolado(repo2)
        assert _mkfifo_ou_pula(os.path.join(repo2, t.CONFIG_FILE))
        try:
            t.carregar_config(repo2)
        except BaseException as exc:
            assert getattr(exc, "motivo", None) == "nao_regular", exc
            return
        raise AssertionError("reminder_topo: FIFO de config tem de recusar")


def _modulo_skill():
    _sys_path()
    spec = importlib.util.spec_from_file_location("tp_reminder_skill_cenario", HOOK_SKILL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cenario_reminder_sessionstart(caixa):
    _sys_path()
    m = _modulo_skill()
    with _ambiente(caixa):
        repo = _repo(caixa)
        out = m.run_hook(json.dumps({"hook_event_name": "SessionStart", "cwd": repo,
                                     "session_id": "cen-ss"}))
        assert out.get("continue") is True  # positivo
        repo2 = os.path.join(caixa, "repo2")
        os.makedirs(repo2)
        from tab_helpers import git_init_isolado
        git_init_isolado(repo2)
        _link(_fora(caixa, "fora_ss.md", TODO_TABELA), os.path.join(repo2, "TODO.md"))
        out2 = m.run_hook(json.dumps({"hook_event_name": "SessionStart", "cwd": repo2,
                                      "session_id": "cen-ss2"}))
        assert out2.get("continue") is True
        texto = json.dumps(out2)
        assert "recusado" in texto, texto


def cenario_reminder_userprompt(caixa):
    _sys_path()
    m = _modulo_skill()
    with _ambiente(caixa) as run:
        repo = _repo(caixa)
        os.makedirs(os.path.join(repo, "inbox"))
        with open(os.path.join(repo, "inbox", "x.md"), "w", encoding="utf-8") as fh:
            fh.write("pendente\n")  # sinal ativo: sem ele o dedupe nao grava nada
        m.run_hook(json.dumps({"hook_event_name": "UserPromptSubmit", "cwd": repo,
                               "session_id": "cen-up"}))  # positivo: estado gravado
        estado = os.path.join(run, "tab_pendencias_hook_state")
        assert os.path.isdir(estado), "reminder_userprompt positivo: estado nao criado"
        # recusa: pasta de estado como link para fora; o dedupe recusa, o hook segue rc 0
        fora = os.path.join(caixa, "fora_estado")
        os.makedirs(fora)
        import shutil
        shutil.rmtree(estado)
        _link(fora, estado)
        out = m.run_hook(json.dumps({"hook_event_name": "UserPromptSubmit", "cwd": repo,
                                     "session_id": "cen-up2"}))
        assert out.get("continue") is True
        assert os.listdir(fora) == [], "reminder_userprompt gravou no link de fora"


CENARIOS = {
    "todo_sync": cenario_todo_sync,
    "todo_health": cenario_todo_health,
    "todo_freshness": cenario_todo_freshness,
    "session_signals": cenario_session_signals,
    "todo_lib": cenario_todo_lib,
    "lock": cenario_lock,
    "reminder_topo": cenario_reminder_topo,
    "reminder_sessionstart": cenario_reminder_sessionstart,
    "reminder_userprompt": cenario_reminder_userprompt,
}

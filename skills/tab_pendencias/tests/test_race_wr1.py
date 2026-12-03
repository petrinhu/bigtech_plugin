"""tests/test_race_wr1.py -- RACE-WR1: escritas que sobraram sem lock/atomicidade.

Cada teste foi escrito VERMELHO antes da correcao (falta de TodoWriteLock,
escrita nao atomica, OSError engolido em silencio, TOCTOU no nome do inbox,
gitdir alheio, TODO.md symlink).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import concurrent_inbox as CI
import diretorio_seguro as DS
import todo_sync as S

TOOLS_DIR = os.path.dirname(os.path.abspath(S.__file__))
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}

TABELA = (
    "| ID | Onda | Grupo | Descrição | Prioridade | Pré-requisito | "
    "Dificuldade | Status | Estado Auditado |\n"
    "| :- | :- | :- | :- | :- | :- | :- | :- | :- |\n"
    "| V-12 | W2 | Auth | Login | Alta | - | Média | ⏳ Pendente | - |\n"
    "| V-20 | W3 | UI | Tela | Baixa | - | Baixa | ⏳ Pendente | - |\n"
)


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=str(cwd), env=ENV,
                          capture_output=True, text=True, check=True).stdout


def _repo(root: Path):
    """Repo com TODO.md commitado; devolve (todo, sha_base)."""
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "-q")
    todo = root / "TODO.md"
    todo.write_text(TABELA, encoding="utf-8")
    _git(root, "add", "TODO.md")
    _git(root, "commit", "-qm", "tabela")
    base = _git(root, "rev-parse", "HEAD").strip()
    return todo, base


def _entrega_v12(root: Path):
    (root / "auth.py").write_text("x = 1\n", encoding="utf-8")
    _git(root, "add", "auth.py")
    _git(root, "commit", "-qm", "feat: termina login V-12")


def _mais_lento(monkeypatch):
    """Timeout curto no lock, para o teste de contencao nao esperar 10 s."""
    orig = S.TL.TodoWriteLock

    def curto(path, **kw):
        kw.setdefault("timeout", 0.5)
        return orig(path, **kw)

    monkeypatch.setattr(S.TL, "TodoWriteLock", curto)


# --- todo_sync: TODO.md sob TodoWriteLock -----------------------------------

HOLDER = """
import sys
sys.path.insert(0, sys.argv[1])
import todo_lock as TL
lk = TL.TodoWriteLock(sys.argv[2], timeout=5)
lk.__enter__()
print("LOCKED", flush=True)
sys.stdin.read()          # segura o lock ate o pai fechar stdin
lk.__exit__(None, None, None)
"""


def test_apply_sob_lock_de_outro_processo_nao_escreve(tmp_path, monkeypatch,
                                                       capsys):
    todo, base = _repo(tmp_path / "repo")
    _entrega_v12(tmp_path / "repo")
    antes = todo.read_bytes()
    holder = subprocess.Popen(
        [sys.executable, "-c", HOLDER, TOOLS_DIR, str(todo)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "LOCKED"
        _mais_lento(monkeypatch)
        rc, _flip, applied = S.run(["--apply", "--since", base],
                                   root=str(tmp_path / "repo"))
    finally:
        holder.stdin.close()
        holder.wait(timeout=10)
    assert rc == 1 and not applied
    assert todo.read_bytes() == antes
    assert "lock" in capsys.readouterr().err.lower()


def _temporario_no_mesmo_dir_e_fs(src, kwargs, destino):
    """Prova comportamental da troca atomica: o temporario esta no MESMO
    diretorio e no MESMO filesystem do destino (rename so e atomico assim).
    Resolve o src pelo dir_fd quando o chamador o passa; nao depende de quais
    kwargs a implementacao escolhe, so de onde o arquivo de fato esta."""
    pasta = os.path.dirname(os.path.abspath(destino))
    dir_fd = kwargs.get("src_dir_fd")
    if dir_fd is not None:
        mesmo_dir = os.path.samestat(os.fstat(dir_fd), os.stat(pasta))
        st_src = os.stat(src, dir_fd=dir_fd)
    else:
        mesmo_dir = os.path.dirname(os.path.abspath(src)) == pasta
        st_src = os.stat(src)
    return mesmo_dir and st_src.st_dev == os.stat(pasta).st_dev


def test_apply_grava_por_tmp_no_mesmo_dir_e_os_replace(tmp_path, monkeypatch):
    todo, base = _repo(tmp_path / "repo")
    _entrega_v12(tmp_path / "repo")
    antes = todo.read_bytes()
    provas = []
    real = os.replace

    def espia(src, dst, **kwargs):
        # A prova roda AQUI, no instante da troca: depois, o temporario ja sumiu.
        if os.path.realpath(dst) == os.path.realpath(str(todo)):
            provas.append(_temporario_no_mesmo_dir_e_fs(src, kwargs, str(todo)))
        return real(src, dst, **kwargs)

    monkeypatch.setattr(os, "replace", espia)
    rc, _flip, applied = S.run(["--apply", "--since", base],
                               root=str(tmp_path / "repo"))
    assert rc == 0 and applied
    assert provas, "TODO.md deve ser trocado por os.replace de um temporario"
    assert all(provas), "temporario fora do diretorio/FS do TODO.md"
    assert todo.read_bytes() != antes, "a troca tem que efetivar a escrita"


def test_falha_na_troca_deixa_todo_intacto_e_sem_tmp(tmp_path, monkeypatch):
    todo, base = _repo(tmp_path / "repo")
    _entrega_v12(tmp_path / "repo")
    antes = todo.read_bytes()

    def falha(src, dst):
        raise OSError("falha simulada na troca")

    monkeypatch.setattr(os, "replace", falha)
    rc, _flip, applied = S.run(["--apply", "--since", base],
                               root=str(tmp_path / "repo"))
    assert rc == 1 and not applied
    assert todo.read_bytes() == antes
    assert not [f for f in os.listdir(tmp_path / "repo") if f.endswith(".tmp")]


# --- todo_sync: TODO.md symlink nao e seguido --------------------------------

def test_todo_symlink_para_fora_nao_e_gravado(tmp_path):
    if os.name == "nt":
        import pytest
        pytest.skip("criar symlink exige privilegio no Windows")
    repo = tmp_path / "repo"
    _todo, base = _repo(repo)
    fora = tmp_path / "fora.md"
    fora.write_text(TABELA, encoding="utf-8")
    antes = fora.read_bytes()
    (repo / "TODO.md").unlink()
    os.symlink(fora, repo / "TODO.md")
    _entrega_v12(repo)
    rc, _flip, applied = S.run(["--apply", "--since", base], root=str(repo))
    assert rc == 1 and not applied
    assert fora.read_bytes() == antes


# --- todo_sync: _save_sync_ref ------------------------------------------------

def test_save_ref_avisa_quando_a_troca_falha(tmp_path, monkeypatch, capsys):
    _repo(tmp_path / "repo")

    def falha(src, dst, **kwargs):
        raise OSError("falha simulada")

    monkeypatch.setattr(os, "replace", falha)
    gravou = S._save_sync_ref(str(tmp_path / "repo"))
    assert gravou is False
    assert "ref nao gravado" in capsys.readouterr().err
    gd = tmp_path / "repo" / ".git"
    assert not (gd / S.REF).exists()
    assert not [f for f in os.listdir(gd) if f.endswith(".tmp")]


def test_ref_que_nao_grava_vira_rc1_no_apply(tmp_path, monkeypatch, capsys):
    """O TODO e gravado, mas a ref nao: a execucao nao pode terminar com rc 0
    (a proxima rodada releria a linha de base errada)."""
    todo, base = _repo(tmp_path / "repo")
    _entrega_v12(tmp_path / "repo")
    real = os.replace

    def falha_so_na_ref(src, dst, **kwargs):
        if os.path.basename(dst) == S.REF:
            raise OSError("falha simulada na ref")
        return real(src, dst, **kwargs)

    monkeypatch.setattr(os, "replace", falha_so_na_ref)
    rc, _flip, _applied = S.run(["--apply", "--since", base],
                                root=str(tmp_path / "repo"))
    assert rc == 1
    assert "ref nao gravado" in capsys.readouterr().err


def test_save_ref_recusa_gitdir_alheio(tmp_path, capsys):
    _repo(tmp_path / "victim")
    atk = tmp_path / "atk"
    atk.mkdir()
    (atk / ".git").write_text(f"gitdir: {tmp_path / 'victim' / '.git'}\n",
                              encoding="utf-8")
    S._save_sync_ref(str(atk))
    assert not (tmp_path / "victim" / ".git" / "todo-sync-ref").exists()
    assert "ref nao gravado" in capsys.readouterr().err


def test_save_ref_grava_em_worktree_legitimo(tmp_path):
    _repo(tmp_path / "repo")
    wt = tmp_path / "wt"
    _git(tmp_path / "repo", "worktree", "add", "-q", str(wt), "-b", "wt-br")
    S._save_sync_ref(str(wt))
    head = _git(tmp_path / "repo", "rev-parse", "HEAD").strip()
    ref = tmp_path / "repo" / ".git" / "worktrees" / "wt" / "todo-sync-ref"
    assert ref.read_text(encoding="utf-8").strip() == head


# --- diretorio_seguro.replace_com_retry (Windows: so PermissionError) -------

def _troca_que_falha(n_falhas, erro):
    chamadas = []

    def fake(src, dst):
        chamadas.append((src, dst))
        if len(chamadas) <= n_falhas:
            raise erro
    return chamadas, fake


def test_retry_windows_repete_permission_error(monkeypatch):
    chamadas, fake = _troca_que_falha(2, PermissionError(13, "sharing"))
    monkeypatch.setattr(os, "replace", fake)
    monkeypatch.setattr(DS, "_sleep", lambda s: None)
    DS.replace_com_retry("a", "b", nt=True)
    assert len(chamadas) == 3


def test_retry_windows_desiste_apos_cinco(monkeypatch):
    chamadas, fake = _troca_que_falha(99, PermissionError(13, "sharing"))
    monkeypatch.setattr(os, "replace", fake)
    monkeypatch.setattr(DS, "_sleep", lambda s: None)
    try:
        DS.replace_com_retry("a", "b", nt=True)
    except PermissionError:
        pass
    else:
        raise AssertionError("deveria desistir")
    assert len(chamadas) == 5


def test_retry_nao_repete_fora_do_windows(monkeypatch):
    chamadas, fake = _troca_que_falha(99, PermissionError(13, "x"))
    monkeypatch.setattr(os, "replace", fake)
    monkeypatch.setattr(DS, "_sleep", lambda s: None)
    try:
        DS.replace_com_retry("a", "b", nt=False)
    except PermissionError:
        pass
    assert len(chamadas) == 1


def test_retry_nao_repete_oserror_generico_mesmo_no_windows(monkeypatch):
    chamadas, fake = _troca_que_falha(99, OSError(5, "io"))
    monkeypatch.setattr(os, "replace", fake)
    monkeypatch.setattr(DS, "_sleep", lambda s: None)
    try:
        DS.replace_com_retry("a", "b", nt=True)
    except OSError:
        pass
    assert len(chamadas) == 1


# --- concurrent_inbox: TOCTOU entre lexists e publicacao --------------------

def test_colisao_entre_checagem_e_publicacao_preserva_os_dois(tmp_path,
                                                             monkeypatch):
    """Vencedor concorrente publica o MESMO nome entre a checagem do nome e a
    publicacao (TOCTOU). A checagem pode ser lexists (codigo antigo) ou o
    proprio link (codigo novo); em ambos, o arquivo do outro nao pode sumir."""
    root = str(tmp_path)
    ts = "20260101-000000"
    d = CI.inbox_dir(root)
    os.makedirs(d, exist_ok=True)
    alvo = os.path.join(d, f"{ts}-sess-slug.md")
    real_lexists = os.path.lexists
    real_link = os.link
    criado = []

    def concorrente():
        with open(alvo, "w", encoding="utf-8") as fh:
            fh.write("CONCORRENTE\n")
        criado.append(True)

    def lexists_com_corrida(p):
        if p == alvo and not criado:
            concorrente()
            return False          # a checagem ficou desatualizada
        return real_lexists(p)

    def link_com_corrida(src, dst, *a, **kw):
        if dst == alvo and not criado:
            concorrente()
        return real_link(src, dst, *a, **kw)

    monkeypatch.setattr(os.path, "lexists", lexists_com_corrida)
    monkeypatch.setattr(os, "link", link_com_corrida)
    path = CI.write_discovery(root, session_id="sess", slug="slug",
                              body_md="MEU\n", timestamp=ts)
    assert path != alvo
    with open(alvo, encoding="utf-8") as fh:
        assert fh.read() == "CONCORRENTE\n"
    with open(path, encoding="utf-8") as fh:
        assert fh.read() == "MEU\n"

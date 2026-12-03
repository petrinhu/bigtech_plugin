"""tests/test_race_wr1.py -- RACE-WR1: escritas que sobraram sem lock/atomicidade.

Cada teste foi escrito VERMELHO antes da correcao (falta de TodoWriteLock,
escrita nao atomica, OSError engolido em silencio, TOCTOU no nome do inbox,
gitdir alheio, TODO.md symlink).
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path

import concurrent_inbox as CI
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


def _linha_v12(conteudo: bytes) -> str:
    return next(linha for linha in conteudo.decode("utf-8").splitlines() if "V-12" in linha)


def test_apply_troca_o_todo_inteiro_sem_temporario_e_sem_leitor_ver_meio(tmp_path):
    """RACE-WR1, comportamento observavel do --apply: o TODO.md recebe o conteudo novo, por
    troca (inode novo, nao escrita no lugar), sem temporario sobrando na pasta; um leitor
    concorrente so ve o conteudo velho inteiro ou o novo inteiro, nunca metade.
    Autorizado pelo lider para substituir a espia de os.replace (detalhes internos)."""
    raiz = tmp_path / "repo"
    todo, base = _repo(raiz)
    _entrega_v12(raiz)
    antes = todo.read_bytes()
    ino_antes = os.stat(todo).st_ino
    nomes_antes = sorted(os.listdir(raiz))

    leituras: list[bytes] = []
    parar = threading.Event()

    def leitor():
        while not parar.is_set():
            try:
                leituras.append(todo.read_bytes())
            except OSError:
                pass  # janela de troca no Windows: nao conta como leitura parcial

    thread = threading.Thread(target=leitor)
    thread.start()
    try:
        rc, _flip, applied = S.run(["--apply", "--since", base], root=str(raiz))
    finally:
        parar.set()
        thread.join()

    depois = todo.read_bytes()
    assert leituras, "o leitor concorrente nao leu nada"
    parciais = [leitura for leitura in leituras if leitura not in (antes, depois)]
    assert not parciais, f"leitor viu {len(parciais)} leitura(s) pela metade"
    if os.name == "nt" and rc != 0:
        # No NT o open() do CPython nao pede FILE_SHARE_DELETE: o leitor concorrente segura o
        # TODO, o os.replace esgota o retry e a recusa e aceita. A falha tem de ser segura:
        # TODO intacto, conteudo velho inteiro, nenhum temporario.
        assert depois == antes, "falha no NT deixou o TODO alterado"
        assert sorted(os.listdir(raiz)) == nomes_antes, "falha no NT deixou temporario"
        return
    assert rc == 0 and applied
    assert _linha_v12(depois) != _linha_v12(antes), "o TODO.md deve ter o conteudo novo"
    assert os.stat(todo).st_ino != ino_antes, "a troca deve dar inode novo (troca, nao escrita)"
    assert sorted(os.listdir(raiz)) == nomes_antes, "nenhum temporario pode sobrar na pasta"


def test_falha_na_troca_deixa_todo_intacto_e_sem_tmp(tmp_path, monkeypatch):
    todo, base = _repo(tmp_path / "repo")
    _entrega_v12(tmp_path / "repo")
    antes = todo.read_bytes()

    def falha(*args, **kwargs):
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
    # Comportamento: o vencedor concorrente ja publicou o MESMO nome. A
    # gravacao nova nao pode sobrescreve-lo; tem de cair em outro nome.
    with open(alvo, "w", encoding="utf-8") as fh:
        fh.write("CONCORRENTE\n")
    path = CI.write_discovery(root, session_id="sess", slug="slug",
                              body_md="MEU\n", timestamp=ts)
    assert path != alvo
    with open(alvo, encoding="utf-8") as fh:
        assert fh.read() == "CONCORRENTE\n"
    with open(path, encoding="utf-8") as fh:
        assert fh.read() == "MEU\n"

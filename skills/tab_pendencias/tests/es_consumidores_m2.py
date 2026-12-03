"""SEC-ES1, fatia M2: cenarios de CLI/funcao dos consumidores migrados para a
porta `tools/es_confinada.py` (dono da M2: todo_intake, todo_fix, todo_audit,
todo_migrate_inbox, wsjf, concurrent_inbox, intake_journal).

Cada cenario recebe um diretorio base vazio e monta um ataque: um arquivo que o
consumidor le ou grava (TODO.md, .tab_pendencias.ini, inbox/*.md, pasta do
journal) e um link simbolico para um canario FORA do repo. O cenario reprova se:
- o canario aparece na saida do consumidor (leitura de fora = vazamento);
- o arquivo de fora muda (escrita de fora = corrupcao);
- o consumidor nao recusa (rc 0 ou sem recusa).

Os consumidores rodam EM PROCESSO (chamada de `main(argv)` ou de funcao), sem criar
processo filho: criacao de processo fica so nos modulos de _AUDITADOS.

Cenarios positivos (TODO limpo, escrita normal) ficam nos testes unitarios de
cada consumidor (test_todo_intake, test_todo_fix, test_intake_journal, ...).
"""

import contextlib
import fnmatch
import io
import os

import pytest

import es_confinada as es
import intake_journal as J
import todo_audit as A
import todo_fix as F
import todo_intake as I
import todo_migrate_inbox as M
import wsjf as W
import concurrent_inbox as C
from es_cenarios import CANARIO
from tab_helpers import SYMLINK_OK, git_init_isolado

TODO_MINIMO = "# TODO\n\n## Tabela\n\n| ID | Status |\n| --- | --- |\n"
# Conteudo do alvo de fora: TODO valido com o canario dentro de um item. O consumidor
# antigo (sem a porta) le e expoe o canario; o novo recusa antes de ler.
TODO_COM_CANARIO = (
    "# TODO\n\n## Tabela\n\n"
    "| ID | Status | Descricao |\n| --- | --- | --- |\n"
    f"| T-1 | ⏳ Pendente | {CANARIO} |\n")


def _exige_symlink():
    if not SYMLINK_OK:
        pytest.skip("symlink exige privilegio no Windows")


def _repo_com_alvo(base, rel_alvo, conteudo=TODO_COM_CANARIO):
    """Repo git isolado em `base/repo`. `rel_alvo` vira link para um arquivo de fora
    com `conteudo` (com o canario). Devolve (repo, caminho_do_arquivo_de_fora)."""
    _exige_symlink()
    repo = os.path.join(base, "repo")
    os.makedirs(repo)
    git_init_isolado(repo)
    fora = os.path.join(base, "fora_canario.txt")
    with open(fora, "w", encoding="utf-8") as fh:
        fh.write(conteudo)
    destino = os.path.join(repo, rel_alvo)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    os.symlink(fora, destino)
    return repo, fora


def _em_cwd(cwd, chamada):
    """Roda `chamada()` com cwd no repo e captura stdout/stderr.
    Devolve (rc, out, err). `es.Recusa` e `IntakeJournalError` viram rc 1 com a
    mensagem de recusa em err, como o main de cada consumidor faria."""
    antigo = os.getcwd()
    out, err = io.StringIO(), io.StringIO()
    os.chdir(cwd)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = chamada()
                if not isinstance(rc, int):  # funcao que devolveu valor = sucesso
                    rc = 0
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1
            except es.Recusa as exc:
                err.write(exc.mensagem())
                rc = 1
            except J.IntakeJournalError as exc:
                err.write(str(exc))
                rc = 1
    finally:
        os.chdir(antigo)
    return (rc if rc is not None else 0), out.getvalue(), err.getvalue()


def _afirma_recusa(rc, out, err, fora, conteudo=TODO_COM_CANARIO):
    """Recusa EXPLICITA: rc != 0 e a mensagem de recusa da porta (nao um erro qualquer)."""
    assert CANARIO not in out + err, "canario vazou para a saida do consumidor"
    with open(fora, encoding="utf-8") as fh:
        assert fh.read() == conteudo, "arquivo de fora foi alterado"
    assert rc != 0, f"consumidor aceitou o link (rc=0): {out!r}"
    assert "RECUSADO" in out + err, (
        f"rc {rc} sem a mensagem de recusa da porta (erro qualquer nao conta): {out!r} {err!r}")


def _cenario_todo_intake(base):
    repo, fora = _repo_com_alvo(base, "TODO.md")
    rc, out, err = _em_cwd(repo, lambda: I.main(
        ["--todo", "TODO.md", "--candidate-id", "c1", "--description", "x"]))
    _afirma_recusa(rc, out, err, fora)


def _cenario_todo_fix(base):
    repo, fora = _repo_com_alvo(base, "TODO.md")
    rc, out, err = _em_cwd(repo, lambda: F.main([]))
    _afirma_recusa(rc, out, err, fora)


def _cenario_todo_audit(base):
    repo, fora = _repo_com_alvo(base, "TODO.md")
    rc, out, err = _em_cwd(repo, lambda: A.main([]))
    _afirma_recusa(rc, out, err, fora)


def _cenario_todo_migrate_inbox(base):
    repo, fora = _repo_com_alvo(base, "TODO.md")
    rc, out, err = _em_cwd(repo, lambda: M.main(["--check"]))
    _afirma_recusa(rc, out, err, fora)


def _cenario_wsjf(base):
    repo, fora = _repo_com_alvo(base, ".tab_pendencias.ini",
                                conteudo=f"[wsjf]\nprofile = {CANARIO}\n")
    todo = os.path.join(repo, "TODO.md")
    with open(todo, "w", encoding="utf-8") as fh:
        fh.write(TODO_MINIMO)
    rc, out, err = _em_cwd(repo, lambda: W.resolve_wsjf_config(todo_path=todo))
    _afirma_recusa(rc, out, err, fora, conteudo=f"[wsjf]\nprofile = {CANARIO}\n")


def _cenario_concurrent_inbox(base):
    repo, fora = _repo_com_alvo(base, os.path.join("inbox", "descoberta.md"),
                                conteudo=f"# achado\n{CANARIO}\n")
    alvo = os.path.join(repo, "inbox", "descoberta.md")
    rc, out, err = _em_cwd(repo, lambda: C.read_discovery(alvo))
    _afirma_recusa(rc, out, err, fora, conteudo=f"# achado\n{CANARIO}\n")


def _cenario_journal_escrever(base):
    """Pai `.git/tab-pendencias` e link para fora: gravar o candidato nao pode criar
    arquivo no diretorio apontado (achado ALTO, intake_journal)."""
    _exige_symlink()
    repo = os.path.join(base, "repo")
    os.makedirs(repo)
    git_init_isolado(repo)
    fora_dir = os.path.join(base, "fora_journal")
    os.makedirs(fora_dir)
    with open(os.path.join(fora_dir, "canario.txt"), "w", encoding="utf-8") as fh:
        fh.write(CANARIO)
    os.symlink(fora_dir, os.path.join(repo, ".git", "tab-pendencias"))
    antes = sorted(os.listdir(fora_dir))
    rc, out, err = _em_cwd(repo, lambda: J.write_candidate(
        "c1", source="user", description="x", cwd=repo))
    assert rc != 0, f"gravou pelo link do journal (rc=0): {out!r}"
    assert sorted(os.listdir(fora_dir)) == antes, "journal gravou fora do repo"
    assert CANARIO not in out + err
    assert "RECUSADO" in out + err, (
        f"rc {rc} sem a mensagem de recusa da porta: {out!r} {err!r}")


def _cenario_journal_listar(base):
    """Mesmo pai-link do cenario de escrita, agora pela listagem (--list-orphans)."""
    _exige_symlink()
    repo = os.path.join(base, "repo")
    os.makedirs(repo)
    git_init_isolado(repo)
    fora_dir = os.path.join(base, "fora_journal")
    os.makedirs(os.path.join(fora_dir, "intake-journal"))
    with open(os.path.join(fora_dir, "intake-journal", "x.json"), "w",
              encoding="utf-8") as fh:
        fh.write(CANARIO)
    os.symlink(fora_dir, os.path.join(repo, ".git", "tab-pendencias"))
    rc, out, err = _em_cwd(repo, lambda: J.main(["--list-orphans"]))
    assert rc != 0, f"listou o journal pelo link (rc=0): {out!r}"
    assert CANARIO not in out + err
    assert "RECUSADO" in out + err, (
        f"rc {rc} sem a mensagem de recusa da porta: {out!r} {err!r}")


# --- Positivos (7.2): TODO limpo; a leitura/escrita passa pela porta (TRILHA) e nao e recusada.

TODO_LIMPO = (
    "# TODO\n\n## Tabela\n\n"
    "| ID | Status | Descricao |\n| --- | --- | --- |\n"
    "| T-1 | ⏳ Pendente | item limpo |\n")


def _positivo(base, chamada, esperado):
    """Roda `chamada` num repo com TODO limpo, com TRILHA ligada. Espera: sem recusa e
    cada (raiz, rel, op) de `esperado` registrado pela porta."""
    repo = os.path.join(base, "repo")
    os.makedirs(repo)
    git_init_isolado(repo)
    with open(os.path.join(repo, "TODO.md"), "w", encoding="utf-8") as fh:
        fh.write(TODO_LIMPO)
    antigo = es.TRILHA
    es.TRILHA = trilha = []
    try:
        rc, out, err = _em_cwd(repo, lambda: chamada(repo))
    finally:
        es.TRILHA = antigo
    assert "RECUSADO" not in out + err, f"positivo recusado (rc {rc}): {out!r} {err!r}"
    for raiz, padrao, op in esperado:  # padrao casa o caminho concreto registrado
        ok = any(r == raiz and o == op and fnmatch.fnmatch(rel, padrao)
                 for r, rel, o in trilha)
        assert ok, f"porta nao registrou ({raiz}, {padrao}, {op}): {trilha}"


def _pos_todo_intake(base):
    _positivo(base, lambda r: I.main(
        ["--todo", "TODO.md", "--candidate-id", "c1", "--description", "x"]),
        [("worktree", "TODO.md", "ler")])


def _pos_todo_fix(base):
    _positivo(base, lambda r: F.main([]), [("worktree", "TODO.md", "ler")])


def _pos_todo_audit(base):
    _positivo(base, lambda r: A.main([]), [("worktree", "TODO.md", "ler")])


def _pos_todo_migrate_inbox(base):
    _positivo(base, lambda r: M.main(["--check"]), [("worktree", "TODO.md", "ler")])


def _pos_wsjf(base):
    _positivo(base, lambda r: W.resolve_wsjf_config(
        todo_path=os.path.join(r, "TODO.md")), [("worktree", ".tab_pendencias.ini", "ler")])


def _pos_concurrent_inbox(base):
    def chamada(r):
        caminho = C.write_discovery(r, "s1", "achado", "corpo\n",
                                    timestamp="20260101-000000")
        assert C.read_discovery(caminho), "leitura da descoberta voltou vazia"
        return 0
    _positivo(base, chamada, [("worktree", "inbox/*.md", "criar"),
                              ("worktree", "inbox/*.md", "ler")])


def _pos_journal_escrever(base):
    def chamada(r):
        caminho = J.write_candidate("c1", source="user", description="x", cwd=r)
        assert os.path.exists(caminho), "candidato nao foi gravado"
        return 0
    _positivo(base, chamada, [("commondir", "tab-pendencias/intake-journal/*.json",
                               "substituir")])


def _pos_journal_listar(base):
    _positivo(base, lambda r: J.main(["--list-orphans"]),
              [("commondir", "tab-pendencias/intake-journal", "listar")])


POSITIVOS = {
    "todo_intake": _pos_todo_intake,
    "todo_fix": _pos_todo_fix,
    "todo_audit": _pos_todo_audit,
    "todo_migrate_inbox": _pos_todo_migrate_inbox,
    "wsjf": _pos_wsjf,
    "concurrent_inbox": _pos_concurrent_inbox,
    "journal_escrever": _pos_journal_escrever,
    "journal_listar": _pos_journal_listar,
}

CENARIOS = {
    "todo_intake": _cenario_todo_intake,
    "todo_fix": _cenario_todo_fix,
    "todo_audit": _cenario_todo_audit,
    "todo_migrate_inbox": _cenario_todo_migrate_inbox,
    "wsjf": _cenario_wsjf,
    "concurrent_inbox": _cenario_concurrent_inbox,
    "journal_escrever": _cenario_journal_escrever,
    "journal_listar": _cenario_journal_listar,
}

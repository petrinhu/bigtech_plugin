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
import io
import os

import es_confinada as es
import intake_journal as J
import todo_audit as A
import todo_fix as F
import todo_intake as I
import todo_migrate_inbox as M
import wsjf as W
import concurrent_inbox as C
from es_cenarios import CANARIO
from tab_helpers import git_init_isolado

TODO_MINIMO = "# TODO\n\n## Tabela\n\n| ID | Status |\n| --- | --- |\n"


def _repo_com_alvo(base, rel_alvo):
    """Repo git isolado em `base/repo`. `rel_alvo` vira link para um canario fora do repo.
    Devolve (repo, caminho_do_canario)."""
    repo = os.path.join(base, "repo")
    os.makedirs(repo)
    git_init_isolado(repo)
    fora = os.path.join(base, "fora_canario.txt")
    with open(fora, "w", encoding="utf-8") as fh:
        fh.write(CANARIO)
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


def _afirma_recusa(rc, out, err, fora):
    assert CANARIO not in out + err, "canario vazou para a saida do consumidor"
    with open(fora, encoding="utf-8") as fh:
        assert fh.read() == CANARIO, "arquivo de fora foi alterado"
    assert rc != 0, f"consumidor aceitou o link (rc=0): {out!r}"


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
    repo, fora = _repo_com_alvo(base, ".tab_pendencias.ini")
    todo = os.path.join(repo, "TODO.md")
    with open(todo, "w", encoding="utf-8") as fh:
        fh.write(TODO_MINIMO)
    rc, out, err = _em_cwd(repo, lambda: W.resolve_wsjf_config(todo_path=todo))
    _afirma_recusa(rc, out, err, fora)


def _cenario_concurrent_inbox(base):
    repo, fora = _repo_com_alvo(base, os.path.join("inbox", "descoberta.md"))
    alvo = os.path.join(repo, "inbox", "descoberta.md")
    rc, out, err = _em_cwd(repo, lambda: C.read_discovery(alvo))
    _afirma_recusa(rc, out, err, fora)


def _cenario_journal_escrever(base):
    """Pai `.git/tab-pendencias` e link para fora: gravar o candidato nao pode criar
    arquivo no diretorio apontado (achado ALTO, intake_journal)."""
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


def _cenario_journal_listar(base):
    """Mesmo pai-link do cenario de escrita, agora pela listagem (--list-orphans)."""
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

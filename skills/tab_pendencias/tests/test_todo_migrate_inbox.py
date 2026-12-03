"""RACE: todo_migrate_inbox lia, reordenava e regravava o TODO.md sem
TodoWriteLock -- uma edicao concorrente de intake/fix era sobrescrita. Aqui
um detentor do lock segura o TODO.md; a migracao NAO pode gravar enquanto ele
segura, e so grava depois de liberado (e relendo o arquivo ja sob lock)."""
import threading
import time

import todo_lock as TL
import todo_migrate_inbox as M

LEGADO = (
    "# TODO\n\n"
    "| ID | Status | Item |\n"
    "|---|---|---|\n"
    "| X-1 | ⬜ | item da tabela |\n\n"
    "## INBOX\n\n"
    "- entrada da inbox\n"
)


def test_migracao_nao_grava_enquanto_outro_escritor_segura_o_lock(tmp_path):
    todo = tmp_path / "TODO.md"
    todo.write_text(LEGADO, encoding="utf-8", newline="")
    antes = todo.read_text(encoding="utf-8")

    segurando = threading.Event()
    soltar = threading.Event()

    def detentor():
        with TL.TodoWriteLock(str(todo), timeout=5):
            segurando.set()
            soltar.wait(5)

    t_det = threading.Thread(target=detentor)
    t_det.start()
    assert segurando.wait(5)

    resultado = {}
    t_mig = threading.Thread(
        target=lambda: resultado.setdefault("rc", M.main(["--apply", str(todo)])))
    t_mig.start()
    time.sleep(0.3)   # tempo de sobra para uma escrita sem lock acontecer
    try:
        assert todo.read_text(encoding="utf-8") == antes, \
            "migracao gravou o TODO.md enquanto outro escritor segurava o lock"
    finally:
        soltar.set()
        t_det.join(5)
        t_mig.join(10)
    assert resultado.get("rc") == 0
    assert todo.read_text(encoding="utf-8") != antes

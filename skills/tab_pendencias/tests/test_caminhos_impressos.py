"""Caminho que uma ferramenta imprime existe na maquina de quem le.

As ferramentas rodam no projeto do usuario, que nao tem as pastas tools/ nem
references/ da skill: cada caminho impresso e absoluto e aponta arquivo real.
"""
import os
import re

import pytest
import todo_audit
import todo_health
import todo_migrate_inbox
from checks import chk_frescor
from tab_helpers import REPO_ROOT, git_init_isolado

CAB = "| ID | Onda | Descrição | Pré-requisito | Status |\n|---|---|---|---|---|\n"
LEGADO = "# T\n\n" + CAB + "| A-1 | W1 | x | — | ⏳ Pendente |\n\n## INBOX\n\n- A-9: y\n"
RABO = "# T\n\n" + CAB + "| A-1 | W1 | x | — | ⏳ Pendente |\n\ntexto depois\n"
DUAS = "# T\n\n" + CAB + "| A-1 | W1 | x | — | ⏳ Pendente |\n\n" + CAB + "| B-1 | W1 | y | — | ⏳ Pendente |\n"
CASA = ("# T\n\n## INBOX\n\n- linha sem separador\n\n" + CAB
        + "| TST-1 | W1 | teste | — | ⏳ Pendente |\n")
# pasta da skill sem nada antes: caminho relativo ao plugin
RELATIVO = re.compile(r"(?<![\w\\/.-])(?:tools|references)[\\/]")


@pytest.mark.parametrize("texto, ferramenta, args, partes", [
    (LEGADO, todo_health, [], [("tools", "todo_migrate_inbox.py"), ("tools", "todo_sync.py")]),
    (RABO, todo_health, [], [("tools", "todo_migrate_inbox.py")]),
    (DUAS, todo_migrate_inbox, ["--check"],
     [("tools", "todo_audit.py"), ("references", "frescor-da-tabela.md")]),
    (DUAS, todo_audit, [], [("references", "frescor-da-tabela.md")]),
    (CASA, todo_audit, ["--profile", "casa"],
     [("references", "catalogo-testes-auditorias.md"), ("references", "frescor-da-tabela.md")]),
], ids=["legado", "texto-depois", "duas-tabelas", "audit-core", "audit-casa"])
def test_caminho_impresso_e_absoluto_e_existe(
        tmp_path, monkeypatch, capsys, texto, ferramenta, args, partes):
    git_init_isolado(tmp_path)
    (tmp_path / "TODO.md").write_text(texto, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    ferramenta.main(args)
    capturado = capsys.readouterr()
    saida = capturado.out + capturado.err
    for parte in partes:
        caminho = os.path.join(REPO_ROOT, *parte)
        assert os.path.isfile(caminho)
        assert caminho in saida, saida
    assert not RELATIVO.search(saida), saida


def test_aviso_da_proposta_de_sync_aponta_referencia_que_existe():
    caminho = os.path.join(REPO_ROOT, "references", "frescor-da-tabela.md")
    assert os.path.isfile(caminho)
    assert caminho in chk_frescor._AVISO_CANONICO

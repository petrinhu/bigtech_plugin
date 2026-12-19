"""Log de decisoes do projeto (contrato skills/autopilot/references/flag-v2.md, 2.4, revisao 7).

Regras: nome por padrao (case-insensitive) em <raiz> e <raiz>/docs; contagem por caminho real;
valido so se o caminho real for arquivo regular .md dentro da raiz; zero candidatos usa
docs/decisoes_autopilot.md; dois ou mais recusam com DECISOES_AMBIGUO. DEC-02 e o caso do
link interno, que antes era ignorado.
"""

from __future__ import annotations

import os
import sys

import autopilot_flag as af
import pytest

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "links simbolicos e leitura POSIX: so Linux e macOS (secao 16)"))

PADRAO = "decisoes_autopilot.md"


def _raiz(tmp_path):
    raiz = os.path.realpath(tmp_path / "proj")
    os.makedirs(os.path.join(raiz, "docs"))
    return raiz


def _escreve(caminho, texto="# log\n"):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arq:
        arq.write(texto)
    return caminho


def _padrao(raiz):
    return os.path.join(raiz, "docs", PADRAO)


def test_sem_candidato_o_log_e_o_do_autopilot(tmp_path):
    raiz = _raiz(tmp_path)
    assert af.decisoes_do_projeto(raiz) == _padrao(raiz)
    assert not os.path.exists(_padrao(raiz))  # 2.4: nada e criado


@pytest.mark.parametrize("nome", [
    "decisions.md", "DECISOES.md", "Decisões.md", "DECISOES_AUTONOMAS.md",
    "decision_log.md", "Decisions.md",
])
def test_nome_de_log_na_raiz_ou_em_docs_e_reconhecido(tmp_path, nome):
    raiz = _raiz(tmp_path)
    esperado = _escreve(os.path.join(raiz, nome))
    assert af.decisoes_do_projeto(raiz) == os.path.realpath(esperado)


def test_log_em_docs_com_nome_de_log_e_reconhecido(tmp_path):
    raiz = _raiz(tmp_path)
    esperado = _escreve(os.path.join(raiz, "docs", "DECISOES.md"))
    assert af.decisoes_do_projeto(raiz) == os.path.realpath(esperado)


@pytest.mark.parametrize("nome", [
    "registro_decisoes.md", "decisoes.txt", "decisoes.md.bak", "ADR-0001.md",
])
def test_nome_fora_do_padrao_nao_conta(tmp_path, nome):
    raiz = _raiz(tmp_path)
    _escreve(os.path.join(raiz, nome))
    assert af.decisoes_do_projeto(raiz) == _padrao(raiz)


def test_pasta_mais_funda_que_docs_nao_conta(tmp_path):
    raiz = _raiz(tmp_path)
    _escreve(os.path.join(raiz, "docs", "adr", "decisoes.md"))
    assert af.decisoes_do_projeto(raiz) == _padrao(raiz)


def test_link_interno_para_md_dentro_da_raiz_e_o_log(tmp_path):
    # DEC-02: docs/decisoes.md -> ../real/log.md, ambos dentro da raiz. Conta, pelo caminho real.
    raiz = _raiz(tmp_path)
    alvo = _escreve(os.path.join(raiz, "real", "log.md"))
    os.symlink("../real/log.md", os.path.join(raiz, "docs", "decisoes.md"))
    assert af.decisoes_do_projeto(raiz) == os.path.realpath(alvo)


def test_link_e_o_proprio_alvo_contam_uma_vez_so(tmp_path):
    # Um candidato por caminho real: o arquivo e o link que aponta para ele sao um log so.
    raiz = _raiz(tmp_path)
    alvo = _escreve(os.path.join(raiz, "decisoes.md"))
    os.symlink("../decisoes.md", os.path.join(raiz, "docs", "decisoes.md"))
    assert af.decisoes_do_projeto(raiz) == os.path.realpath(alvo)


def test_docs_que_e_link_para_fora_da_raiz_e_rejeitado(tmp_path):
    raiz = _raiz(tmp_path)
    os.rmdir(os.path.join(raiz, "docs"))
    fora = tmp_path / "fora"
    _escreve(str(fora / "decisoes.md"))
    os.symlink(str(fora), os.path.join(raiz, "docs"))
    # O log de fora nunca vira o log do projeto; sem outro candidato, cai no padrao.
    assert af.decisoes_do_projeto(raiz) == os.path.join(raiz, "docs", PADRAO)


def test_link_para_fora_da_raiz_nao_conta_mesmo_com_nome_valido(tmp_path):
    raiz = _raiz(tmp_path)
    fora = _escreve(str(tmp_path / "fora.md"))
    os.symlink(fora, os.path.join(raiz, "decisoes.md"))
    assert af.decisoes_do_projeto(raiz) == _padrao(raiz)


def test_link_para_alvo_que_nao_e_md_e_ignorado(tmp_path):
    raiz = _raiz(tmp_path)
    _escreve(os.path.join(raiz, "notas.txt"))
    os.symlink("notas.txt", os.path.join(raiz, "decisoes.md"))
    assert af.decisoes_do_projeto(raiz) == _padrao(raiz)


def test_diretorio_com_nome_de_log_e_ignorado(tmp_path):
    raiz = _raiz(tmp_path)
    os.mkdir(os.path.join(raiz, "decisoes.md"))
    assert af.decisoes_do_projeto(raiz) == _padrao(raiz)


def test_link_pendurado_e_ignorado(tmp_path):
    raiz = _raiz(tmp_path)
    os.symlink(os.path.join(raiz, "nao-existe.md"), os.path.join(raiz, "decisoes.md"))
    assert af.decisoes_do_projeto(raiz) == _padrao(raiz)


def test_dois_candidatos_em_docs_recusam_com_decisoes_ambiguo(tmp_path):
    # Rev 8 (2.4 regra 4): docs/ tem prioridade; dois candidatos la dentro recusam, mesmo com um na raiz.
    raiz = _raiz(tmp_path)
    _escreve(os.path.join(raiz, "decisoes.md"))
    _escreve(os.path.join(raiz, "docs", "decisoes.md"))
    _escreve(os.path.join(raiz, "docs", "decisions.md"))
    with pytest.raises(af._Recusa) as erro:
        af.decisoes_do_projeto(raiz)
    assert erro.value.codigo == "DECISOES_AMBIGUO"


def test_extensao_md_maiuscula_e_ignorada_como_o_e21(tmp_path):
    # E21 confere ".md" em minusculas. Um DECISOES.MD regular fica fora: a regra e a mesma nos dois lados.
    raiz = _raiz(tmp_path)
    _escreve(os.path.join(raiz, "DECISOES.MD"))
    assert af.decisoes_do_projeto(raiz) == _padrao(raiz)

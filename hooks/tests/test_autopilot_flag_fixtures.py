"""Conformidade da bandeira v2: cada fixture e cada caso de grant, em modo puro.

Contrato skills/autopilot/references/flag-v2.md, secoes 13.2 a 13.7 (revisao 2). Os
numeros esperados (FIXTURES-COUNT, FIXTURES-SHA256) vem do cabecalho do contrato, lido
aqui; nada e fixado no codigo. Roda em todos os SOs: so le a pasta de fixtures.
"""

from __future__ import annotations

import json
import shutil

import autopilot_flag as af
import pytest
from autopilot_flag_harness import (
    FIXTURES,
    avalia_caso,
    cabecalho_do_contrato,
    contexto_de,
    executa,
    sha256_do_diretorio,
)

CABECALHO = cabecalho_do_contrato()
CONTAGEM = int(CABECALHO["FIXTURES-COUNT"])
SHA = CABECALHO["FIXTURES-SHA256"]
CASOS = sorted(p.name[: -len(".verdict.json")] for p in FIXTURES.iterdir()
               if p.name.endswith(".verdict.json"))
GRANTS = [
    (caso, idx, item)
    for caso in CASOS
    for idx, item in enumerate(json.loads((FIXTURES / f"{caso}.verdict.json")
                                          .read_text(encoding="utf-8")).get("grants", []))
]
TOTAL_GRANTS = len(GRANTS)


def _ctx(caso):
    dados = json.loads((FIXTURES / f"{caso}.verdict.json").read_text(encoding="utf-8"))
    return contexto_de(dados, af)


def test_cabecalho_do_contrato_declara_revisao_numerica_e_formato_2():
    # Nao fixa a revisao: o contrato esta sendo reescrito (rev 3 em curso). Contagem e hash
    # vem do cabecalho e nunca de constante no codigo.
    assert CABECALHO["CONTRACT-ID"] == "bigtech-autopilot-flag"
    assert CABECALHO["CONTRACT-REVISION"].isdigit()
    assert CABECALHO["FLAG-VERSION"] == "2"
    assert len(SHA) == 64


def test_cabecalho_fixado_na_revisao_8_com_150_casos_e_o_hash_da_pasta():
    # Repin deliberado da revisao 8 (18/12/2026): 5 casos alterados, 5 novos, 30 arquivos com a chave git_common_dir.
    assert CABECALHO["CONTRACT-REVISION"] == "8"
    assert CONTAGEM == 150
    assert SHA == "fd32e6511ea1de1d277e3314b773b3104f08989750634986401a1a0e1d4365f2"


def test_contagem_do_cabecalho_bate_com_os_casos_no_disco():
    assert len(CASOS) == CONTAGEM


def test_pasta_de_fixtures_bate_com_o_hash_do_cabecalho():
    assert sha256_do_diretorio(FIXTURES) == SHA


def test_harness_totais_sem_falha_e_com_todos_os_grants():
    rel = executa(af, FIXTURES, CONTAGEM, SHA)
    print(rel.resumo())
    assert rel.falhas == []
    assert (rel.encontrados, rel.analisados, rel.grants) == (CONTAGEM, CONTAGEM, TOTAL_GRANTS)
    assert rel.ok


@pytest.mark.parametrize("caso", CASOS)
def test_fixture_veredito(caso):
    assert avalia_caso(af, FIXTURES, caso) == []


@pytest.mark.parametrize(("caso", "idx", "item"), GRANTS,
                         ids=[f"{c}#{i}" for c, i, _ in GRANTS])
def test_fixture_caso_de_grant(caso, idx, item):
    veredito = af.validate((FIXTURES / f"{caso}.json").read_bytes(), _ctx(caso))
    assert af.authorize(veredito, item["operation"]) is item["allowed"]


# ---------------------------------------------------------------------------
# Controles vermelhos do harness: ele tem de falhar quando deve falhar.
# ---------------------------------------------------------------------------


def test_controle_pasta_vazia_falha(tmp_path):
    rel = executa(af, tmp_path)
    assert not rel.ok and rel.encontrados == 0


def test_controle_verdict_sem_flag_falha(tmp_path):
    shutil.copytree(FIXTURES, tmp_path / "f")
    (tmp_path / "f" / "v2-on-ok.json").unlink()
    rel = executa(af, tmp_path / "f")
    assert any("verdict sem arquivo de flag" in f for f in rel.falhas)


def test_controle_flag_sem_verdict_falha(tmp_path):
    shutil.copytree(FIXTURES, tmp_path / "f")
    (tmp_path / "f" / "v2-on-ok.verdict.json").unlink()
    rel = executa(af, tmp_path / "f")
    assert any("arquivo de flag sem verdict" in f for f in rel.falhas)


def test_controle_um_byte_alterado_muda_o_hash(tmp_path):
    shutil.copytree(FIXTURES, tmp_path / "f")
    alvo = tmp_path / "f" / "v2-on-ok.json"
    alvo.write_bytes(alvo.read_bytes().replace(b'"nivel": "on"', b'"nivel": "on "', 1))
    rel = executa(af, tmp_path / "f", CONTAGEM, SHA)
    assert any("FIXTURES-SHA256 divergente" in f for f in rel.falhas)


def test_controle_contagem_declarada_diferente_falha(tmp_path):
    rel = executa(af, FIXTURES, CONTAGEM + 1, None)
    assert any("FIXTURES-COUNT" in f for f in rel.falhas)


def test_controle_forma_de_operacao_fora_das_seis_e_erro_de_fixture(tmp_path):
    shutil.copytree(FIXTURES, tmp_path / "f")
    verdict = tmp_path / "f" / "v2-on-ok.verdict.json"
    dados = json.loads(verdict.read_text(encoding="utf-8"))
    dados["grants"].append({"operation": {"op": "tag", "target": "x"}, "allowed": True})
    verdict.write_text(json.dumps(dados), encoding="utf-8")
    rel = executa(af, tmp_path / "f")
    assert any("fixture error" in f for f in rel.falhas)


@pytest.mark.parametrize("operacao", [
    {"op": "tag", "target": "x"},
    {"op": "push"},
    {"op": "push", "target": "elsewhere"},
    {"op": "force-push"},
    {"op": "data-delete", "target": "default"},
    {"op": "nope"},
    ["push"],
    None,
])
def test_authorize_nega_formas_fora_das_quinze_sem_levantar(operacao):
    # Secao 5.5 (rev 3): forma desconhecida ou malformada e falso; nunca levanta.
    veredito = af.validate((FIXTURES / "v2-on-ok.json").read_bytes(), _ctx("v2-on-ok"))
    assert af.authorize(veredito, operacao) is False
    assert af.op_key(operacao) is None


def test_quinze_formas_da_tabela_estao_todas_reconhecidas():
    formas = [{"op": "push", "target": "other"}, {"op": "push", "target": "default"},
              {"op": "merge", "target": "other"}, {"op": "merge", "target": "default"},
              {"op": "tag"}, {"op": "tag-rewrite"}, {"op": "clean"},
              {"op": "force-push", "target": "other"}, {"op": "force-push", "target": "default"},
              {"op": "history-rewrite"}, {"op": "data-delete"}, {"op": "deploy-irreversible"},
              {"op": "legal"}, {"op": "secret-key"}, {"op": "install"}]
    assert len(formas) == 15
    assert all(af.op_key(f) is not None for f in formas)


@pytest.mark.parametrize("operacao", [
    {"op": "tag", "target": "x"},
    {"op": "push"},
    ["push"],
    {"op": "force-push"},
])
def test_pode_autorizar_nega_formas_invalidas_sem_excecao(operacao):
    # Gate de producao: qualquer forma fora das seis vira negacao, nunca permissao.
    veredito = af.validate((FIXTURES / "v2-on-ok.json").read_bytes(), _ctx("v2-on-ok"))
    assert af.pode_autorizar(veredito, operacao) is False


def test_authorize_nunca_concede_com_flag_invalida():
    veredito = af.validate((FIXTURES / "v1-flag.json").read_bytes(), _ctx("v1-flag"))
    assert af.authorize(veredito, {"op": "push", "target": "other"}) is False


def test_caminho_canonico_recusa_componente_ponto_sem_fixture():
    # Secao 4.1: nenhum componente pode ser "." ou "..". Fixa a regra direto (E1 vem antes de H).
    bruto = (FIXTURES / "v2-on-ok.json").read_bytes()
    assert bruto.count(b'"/work/proj"') == 1
    veredito = af.validate(bruto.replace(b'"/work/proj"', b'"/work/./proj"'), _ctx("v2-on-ok"))
    assert (veredito.valid, veredito.reason) == (False, "BAD_VALUE")


def test_controle_de_caractere_em_decisoes_e_fila_sem_fixture_extra():
    # Secao 4.1: U+0001 e U+007F sao invalidos em qualquer caminho (decisoes e fila).
    bruto = (FIXTURES / "v2-on-ok.json").read_bytes()
    assert bruto.count(b'"/work/proj/docs/decisoes_autopilot.md"') == 1
    com_bel = bruto.replace(b'"/work/proj/docs/decisoes_autopilot.md"',
                            b'"/work/proj/docs/dec\\u0001isoes.md"')
    veredito = af.validate(com_bel, _ctx("v2-on-ok"))
    assert (veredito.valid, veredito.reason) == (False, "BAD_VALUE")

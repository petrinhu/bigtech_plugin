"""R-08 (revisao AP-6): uma so gramatica. `autopilot_origem.interpreta` aceita exatamente o que o
escritor `autopilot_flag._gramatica` aceita; antes aceitava mais (espaco duplo, tab, \\x0b,
linha vazia).
"""
from __future__ import annotations

import autopilot_flag as flag
import autopilot_origem as origem
import pytest

FORMA = "/" + "autopilot"


@pytest.mark.parametrize("bruto", [
    FORMA + " --on",
    FORMA + " --on\n",
    FORMA + " --off",
    FORMA + " --wake --yolo",
    FORMA,
])
def test_aceitos_pelo_escritor_sao_aceitos_aqui(bruto):
    resultado = origem.interpreta(bruto)
    assert isinstance(resultado, origem.Comando), resultado


@pytest.mark.parametrize("bruto", [
    FORMA + " --on ",            # espaco final
    FORMA + "  --on",            # espaco duplo
    FORMA + "\t--on",            # tab
    FORMA + " --on\x0b",         # tabulacao vertical
    FORMA + " --on\n\n",         # linha vazia
    FORMA + " --on\r\n",         # retorno de carro
    FORMA + "x --on",            # falso prefixo
])
def test_recusados_pelo_escritor_sao_recusados_aqui(bruto):
    try:
        flag._gramatica(bruto, FORMA)
        escritor_aceita = True
    except flag._Recusa:
        escritor_aceita = False
    resultado = origem.interpreta(bruto)
    assert escritor_aceita is False, "premissa: o escritor recusa"
    assert isinstance(resultado, origem.Recusa), resultado


def test_sem_forma_nao_e_comando():
    assert origem.interpreta("nada a ver com isso") is None


@pytest.mark.parametrize("bruto", [" " + FORMA + " --on", "explica o " + FORMA + " --on pra mim"])
def test_forma_sem_ancora_e_silencio_r3_10(bruto):
    # R3-10: forma exata apos espacos ou no meio do texto nao e ordem: silencio, sem recusa.
    assert origem.interpreta(bruto) is None

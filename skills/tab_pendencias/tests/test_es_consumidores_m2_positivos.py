"""SEC-ES1 (7.2): cenarios positivos dos consumidores M2. O consumidor passa pela porta
(TRILHA registrada) e nao e recusado num TODO limpo. O ataque fica em es_consumidores_m2."""

import pytest
from es_consumidores_m2 import POSITIVOS


@pytest.mark.parametrize("consumidor", sorted(POSITIVOS))
def test_positivo_consumidor_m2_passa_pela_porta(consumidor, tmp_path):
    POSITIVOS[consumidor](str(tmp_path))

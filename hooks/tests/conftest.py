import os
import sys

import ci_plataforma
import pytest

# Permite `import tdd_common` etc. ao rodar pytest de qualquer cwd.
HOOKS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Anexado (nao prefixado): um PYTHONPATH explicito, como o da matriz de sabotagem,
# precisa vencer a copia do repositorio ao importar autopilot_flag.
if HOOKS_DIR not in sys.path:
    sys.path.append(HOOKS_DIR)


def pytest_collection_modifyitems(config, items):
    """No Windows, pula os modulos do autopilot que so valem em Linux/macOS (AP-9)."""
    pulados = ci_plataforma.ids_a_pular(items, sys.platform)
    if not pulados:
        return
    marca = pytest.mark.skip(reason=ci_plataforma.MOTIVO_POSIX_ONLY)
    for item in items:
        if item.nodeid in pulados:
            item.add_marker(marca)

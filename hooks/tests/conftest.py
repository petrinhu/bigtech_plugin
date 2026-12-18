import os
import sys

# Permite `import tdd_common` etc. ao rodar pytest de qualquer cwd.
HOOKS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Anexado (nao prefixado): um PYTHONPATH explicito, como o da matriz de sabotagem,
# precisa vencer a copia do repositorio ao importar autopilot_flag.
if HOOKS_DIR not in sys.path:
    sys.path.append(HOOKS_DIR)

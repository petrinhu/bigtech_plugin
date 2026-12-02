"""Configuracao da suite do tab_pendencias dentro do plugin.

Os helpers compartilhados (git_init_isolado, ENV_GIT_TESTE) ficam em
tab_helpers.py: o nome `conftest` colide com o conftest.py de hooks/tests e de
scripts/tests quando as tres pastas rodam numa unica invocacao do pytest.

Aqui ficam: o caminho das tools da skill, a lista dos testes que dependem de
arquivos que NAO estao no plugin, e os arquivos que nao entram no plugin publico.
"""
import os
import sys

import pytest

# Os modulos da skill moram em tools/ (um nivel acima de tests/).
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS_DIR = os.path.join(REPO_ROOT, "tools")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

# Arquivos que NAO sao coletados no plugin publico: usam fixtures reais de
# projetos privados (variaveis TAB_PENDENCIAS_FIXTURE_A/B) e carregam contagens
# e IDs desses projetos. Ficam fora do repo publico; ver o relatorio do ramo.
collect_ignore = [
    "test_ac_real.py",
    "test_contract_real_corpus.py",
    "test_chk_core.py",
]

# (trecho do nodeid, caminho relativo a skills/tab_pendencias que o teste exige, motivo).
# O teste so roda se o caminho existir; sem ele, sai SKIPPED com o motivo visivel no -rs.
_EXIGE = [
    ("test_dogfood_metrics.py", "scripts/dogfood_metrics.py",
     "scripts/dogfood_metrics.py nao esta no plugin (portar ou descartar: decisao do lider)"),
    ("test_recovery_drill.py", "scripts/recovery_drill.py",
     "scripts/recovery_drill.py nao esta no plugin (portar ou descartar: decisao do lider)"),
    ("test_fase10_e2e_install.py::test_e2e_recovery_drill_smoke", "scripts/recovery_drill.py",
     "scripts/recovery_drill.py nao esta no plugin (portar ou descartar: decisao do lider)"),
    ("test_fase10_e2e_install.py::test_e2e_session_hook_adapter_smoke", "tools/session_hook_adapter.py",
     "tools/session_hook_adapter.py nao esta no plugin (decisao do lider)"),
    ("test_fase10_compat_sec.py::test_compat_guard_stdlib_imports_exit_0", "tools/ci/guard_stdlib_imports.py",
     "tools/ci/guard_stdlib_imports.py nao esta no plugin (decisao do lider)"),
    ("test_fase10_compat_sec.py::test_compat_guard_no_real_fixtures_still_runs", "tools/ci/guard_no_real_fixtures.py",
     "tools/ci/guard_no_real_fixtures.py nao esta no plugin (decisao do lider)"),
    ("dogfood", "TODO.md",
     "depende do TODO.md do proprio repo antigo; a skill do plugin nao tem TODO.md na raiz da skill"),
]


def pytest_collection_modifyitems(config, items):
    for item in items:
        for trecho, caminho, motivo in _EXIGE:
            if trecho in item.nodeid and not os.path.exists(os.path.join(REPO_ROOT, caminho)):
                item.add_marker(pytest.mark.skip(reason=motivo))
                break

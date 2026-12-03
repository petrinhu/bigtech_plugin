"""B-3 (decisao 6.1): lembrete de topo com repositorio nao verificavel emite nota, nao silencio."""
import importlib.util
import sys
from pathlib import Path


TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import git_cru  # noqa: E402

HOOK = Path(__file__).resolve().parents[3] / "hooks" / "tab_pendencias_reminder.py"


def _carrega():
    spec = importlib.util.spec_from_file_location("tab_reminder_b3", HOOK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_repo_nao_verificavel_gera_nota(tmp_path, monkeypatch):
    mod = _carrega()

    def nao_verifica(_raiz):
        raise git_cru.GitCruErro("nao verificavel: .git e link")
    monkeypatch.setattr(git_cru, "raizes", nao_verifica)
    monkeypatch.setattr(mod, "ler_sessao", lambda sid: {"start": 0.0, "avisado": False})
    monkeypatch.setattr(mod, "modo_operacao", lambda: "on")
    nota = mod.avaliar_userprompt({"session_id": "s1", "cwd": str(tmp_path)}, 10 ** 9)
    assert nota is not None
    assert "nao verificavel" in nota

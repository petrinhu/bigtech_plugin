"""Hook UserPromptSubmit do autopilot: nota, banner, mapeamento para o escritor (in-process).

O escritor e substituido por um gravador: estes testes provam o que o hook pede
e o que mostra, nao o efeito em disco (isso esta em test_autopilot_cmd_processo.py).
"""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import autopilot_cmd as cmd
import pytest
from autopilot_cmd_helpers import (
    cria_configuracao,
    cria_repositorio,
    grava_bandeira,
    payload_prompt,
)

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "bandeira ativa exige plataforma suportada (secao 16): so POSIX"))


class EscritorGravador:
    """Substitui aplicar_ordem: grava as chamadas e devolve o resultado pedido."""

    def __init__(self, acao: str = "GRAVADO", motivo: str = "") -> None:
        self.chamadas: list[dict] = []
        self.acao = acao
        self.motivo = motivo

    def __call__(self, cwd, prompt, **kwargs):
        self.chamadas.append({"cwd": cwd, "prompt": prompt, **kwargs})
        return SimpleNamespace(acao=self.acao, motivo=self.motivo, arquivo=None, registro=None,
                               pendencias=())


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    repo = cria_repositorio(tmp_path)
    config_dir, home, state_home = cria_configuracao(tmp_path)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(config_dir))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.setenv("CLAUDE_PLUGIN_ROOT", str(Path(cmd.HOOKS_DIR).parent))
    monkeypatch.setattr(cmd, "sessao_nao_humana", lambda: False)
    return SimpleNamespace(repo=repo, config_dir=config_dir, home=home, state_home=state_home)


def _processa(ambiente, prompt, escritor, **extra):
    return cmd.processa(payload_prompt(prompt, ambiente.repo), escritor=escritor,
                        plataforma="linux", **extra)


def test_prompt_comum_sem_flag_fica_silencioso(ambiente):
    escritor = EscritorGravador()
    assert _processa(ambiente, "oi, tudo bem?", escritor) is None
    assert escritor.chamadas == []


def test_comando_valido_entrega_prompt_cru_ao_escritor(ambiente):
    escritor = EscritorGravador()
    _processa(ambiente, "/autopilot --on", escritor)
    assert len(escritor.chamadas) == 1
    chamada = escritor.chamadas[0]
    assert chamada["prompt"] == "/autopilot --on"
    assert chamada["prompt_id"] == "p-teste-1"
    assert chamada["session_id"] == "s-teste-1"
    assert chamada["sessao_interativa"] is True


def test_yolo_grava_as_oito_classes_do_escritor(ambiente):
    escritor = EscritorGravador()
    _processa(ambiente, "/bigtech:autopilot --yolo", escritor)
    assert escritor.chamadas[0]["prompt"] == "/bigtech:autopilot --yolo"


def test_awake_e_alias_de_wake(ambiente):
    escritor = EscritorGravador()
    _processa(ambiente, "/autopilot --awake", escritor)
    assert escritor.chamadas[0]["prompt"] == "/autopilot --awake"


def test_combinacao_do_leitor_chega_ao_escritor_uma_vez(ambiente):
    escritor = EscritorGravador()
    _processa(ambiente, "/autopilot --wake --off", escritor)
    assert len(escritor.chamadas) == 1
    assert escritor.chamadas[0]["prompt"] == "/autopilot --wake --off"


@pytest.mark.parametrize("acao, texto", [
    ("GRAVADO", "aplicada"),
    ("SEM_ESCRITA", "sem mudança"),
    ("RECUSADO", "recusada"),
    ("FALHOU", "falhou"),
])
def test_resultado_do_escritor_vira_um_dos_quatro_desfechos(ambiente, acao, texto):
    escritor = EscritorGravador(acao=acao, motivo="MOTIVO_X")
    nota = _processa(ambiente, "/autopilot --on", escritor)
    assert texto in nota
    if acao in ("RECUSADO", "FALHOU"):
        assert "MOTIVO_X" in nota


@pytest.mark.parametrize("prompt", ["/autopilot --bogus", "/AUTOPILOT --on"])
def test_recusa_da_gramatica_nao_chama_escritor_e_explica(ambiente, prompt):
    escritor = EscritorGravador()
    nota = _processa(ambiente, prompt, escritor)
    assert escritor.chamadas == []
    assert "Recusada" in nota
    assert "Nada foi gravado" in nota


def test_combinacao_proibida_chega_ao_escritor_que_recusa(ambiente):
    # Uma so gramatica (R-08): a origem aceita a forma; sono+yolo e recusado pela validacao de escrita.
    escritor = EscritorGravador()
    _processa(ambiente, "/autopilot --sleep --yolo", escritor)
    assert len(escritor.chamadas) == 1


def test_status_nao_chama_escritor_e_mostra_desligado(ambiente):
    escritor = EscritorGravador()
    nota = _processa(ambiente, "/autopilot --status", escritor)
    assert escritor.chamadas == []
    assert "desligado" in nota


def test_sem_argumento_mostra_estado_sem_escrever(ambiente):
    escritor = EscritorGravador()
    nota = _processa(ambiente, "/autopilot", escritor)
    assert escritor.chamadas == []
    assert "desligado" in nota


def test_nota_mostra_a_ordem_verbatim(ambiente):
    escritor = EscritorGravador()
    nota = _processa(ambiente, "/autopilot --sleep", escritor)
    assert "/autopilot --sleep" in nota


def test_banner_aparece_em_todo_prompt_com_flag_ativa(ambiente):
    grava_bandeira(ambiente.config_dir, ambiente.state_home, ambiente.repo, agora=int(time.time()))
    escritor = EscritorGravador()
    for prompt in ("oi", "/autopilot --status", "segunda mensagem qualquer"):
        nota = _processa(ambiente, prompt, escritor, agora=int(time.time()))
        assert nota is not None, prompt
        assert "Autopilot ligado há 2h" in nota
        assert "nível on" in nota
        assert "skills/autopilot/references/protocolo.md" in nota


def test_banner_mostra_dormindo_com_fim_da_janela(ambiente):
    agora = int(time.time())
    grava_bandeira(ambiente.config_dir, ambiente.state_home, ambiente.repo, dormindo=True, agora=agora)
    nota = _processa(ambiente, "oi", EscritorGravador(), agora=agora)
    assert "dormindo até" in nota


def test_banner_mostra_yolo_com_fim_da_janela(ambiente):
    agora = int(time.time())
    grava_bandeira(ambiente.config_dir, ambiente.state_home, ambiente.repo, nivel="yolo", agora=agora)
    nota = _processa(ambiente, "oi", EscritorGravador(), agora=agora)
    assert "nível yolo" in nota
    assert "yolo até" in nota


def test_plataforma_sem_suporte_fica_silenciosa_no_prompt_e_recusa_o_comando(ambiente):
    escritor = EscritorGravador()
    assert cmd.processa(payload_prompt("oi", ambiente.repo), escritor=escritor,
                        plataforma="win32") is None
    nota = cmd.processa(payload_prompt("/autopilot --on", ambiente.repo), escritor=escritor,
                        plataforma="win32")
    assert escritor.chamadas == []
    assert "não suportado" in nota


def test_excecao_do_escritor_vira_falhou_sem_traceback(ambiente):
    def explode(cwd, ordem, **kwargs):
        raise RuntimeError("segredo_interno_123")

    nota = _processa(ambiente, "/autopilot --on", explode)
    assert "falhou" in nota
    assert "segredo_interno_123" not in nota
    assert "Traceback" not in nota


def test_main_entrada_invalida_sai_zero_e_silencioso(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("isto nao e json {"))
    assert cmd.main() == 0
    assert capsys.readouterr().out == ""


def test_main_sem_campo_prompt_sai_zero_e_silencioso(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"cwd": "/"})))
    assert cmd.main() == 0
    assert capsys.readouterr().out == ""


def test_main_saida_e_json_ascii_do_contexto_do_hook(ambiente, monkeypatch, capsys):
    grava_bandeira(ambiente.config_dir, ambiente.state_home, ambiente.repo, agora=int(time.time()))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload_prompt("oi", ambiente.repo))))
    assert cmd.main() == 0
    bruto = capsys.readouterr().out
    assert bruto.isascii()
    saida = json.loads(bruto)["hookSpecificOutput"]
    assert saida["hookEventName"] == "UserPromptSubmit"
    assert "Autopilot ligado" in saida["additionalContext"]


def test_plugin_desabilitado_fica_silencioso_mesmo_com_comando_e_bandeira(ambiente):
    import json as _json
    settings = ambiente.config_dir / "settings.json"
    settings.write_text(_json.dumps({"enabledPlugins": {"bigtech@petrinhu": False}}), encoding="utf-8")
    agora = int(time.time())
    grava_bandeira(ambiente.config_dir, ambiente.state_home, ambiente.repo, agora=agora)
    escritor = EscritorGravador()
    assert _processa(ambiente, "/autopilot --on", escritor, agora=agora) is None
    assert _processa(ambiente, "oi", escritor, agora=agora) is None
    assert escritor.chamadas == []




def test_prompt_nao_texto_com_bandeira_ativa_fica_silencioso(ambiente):
    from autopilot_cmd_helpers import grava_bandeira
    agora = 1_800_000_000
    grava_bandeira(ambiente.config_dir, ambiente.state_home, ambiente.repo, agora=agora)
    nota = cmd.processa({"prompt": 123, "cwd": str(ambiente.repo)}, escritor=EscritorGravador(),
                        plataforma="linux", agora=agora)
    assert nota is None

"""Rodada 5 (AP-8 F-02): o hook emite o aviso de --yolo da SKILL, secao 4, quando a ordem gravada ativa yolo.

O teste le a linha do bullet --yolo em skills/autopilot/SKILL.md e extrai as frases entre aspas. So o
horario de exemplo (22:40) e trocado pelo horario real de expiracao. Nada e inventado: o texto vem da SKILL.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import types

import autopilot_cmd as cmd
import pytest

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "bandeira ativa exige plataforma suportada (secao 16): so POSIX"))

SKILL = pathlib.Path(cmd.__file__).resolve().parents[1] / "skills" / "autopilot" / "SKILL.md"
FIM = 1_700_028_800


def _cfg(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "settings.json").write_text(json.dumps({"enabledPlugins": {cmd.PLUGIN_ID: True}}))
    return str(cfg)


def _escritor_gravado(expira: int):
    def escrever(*_a, **_k):
        return types.SimpleNamespace(acao="GRAVADO", motivo="", registro={"yolo_expira_epoch": expira})
    return escrever


def _processa(tmp_path, prompt: str, expira: int = FIM):
    return cmd.processa({"prompt": prompt, "cwd": str(tmp_path)}, escritor=_escritor_gravado(expira),
                        config_dir=_cfg(tmp_path), plugin_root=str(tmp_path), plataforma="linux",
                        agora=1_700_000_000)


def _frases_da_skill() -> list[str]:
    """Frases entre aspas do bullet --yolo da SKILL (secao 4), na ordem em que aparecem."""
    linha = next(l for l in SKILL.read_text(encoding="utf-8").splitlines() if l.startswith("- `--yolo`"))
    return re.findall(r'"([^"]+)"', linha)


def test_skill_tem_as_tres_frases_do_aviso_de_yolo():
    frases = _frases_da_skill()
    assert len(frases) == 3
    assert frases[0].startswith("ATENÇÃO: --yolo ligado até 22:40 (8 h).")
    assert frases[1].startswith("Com gates que leiam a flag")
    assert frases[2].startswith("Até o plugin provar")


def test_yolo_gravado_emite_as_frases_da_skill_com_o_horario_real(tmp_path):
    saida = _processa(tmp_path, "/autopilot --yolo")
    assert saida is not None
    hora = cmd._hora(FIM)
    for frase in _frases_da_skill():
        esperada = frase.replace("22:40", hora)
        assert esperada in saida, esperada


def test_aviso_de_yolo_vem_logo_apos_a_linha_de_banner_da_ordem(tmp_path):
    # A SKILL abre a resposta com a linha de ordem e manda o aviso de yolo antes do resto do conteudo.
    saida = _processa(tmp_path, "/autopilot --yolo")
    linhas = [l for l in saida.splitlines() if l]
    assert linhas[0].startswith("Ordem: ")
    assert linhas[1].startswith("ATENÇÃO: --yolo ligado até ")


def test_on_gravado_nao_traz_o_aviso_de_yolo(tmp_path):
    saida = _processa(tmp_path, "/autopilot --on")
    assert saida is None or "ATENÇÃO" not in saida

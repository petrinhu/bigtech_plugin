"""Selecao dos modulos POSIX-only do autopilot na matriz Windows do CI (AP-9).

A funcao recebe a plataforma como parametro: a regra e testada sem trocar
sys.platform. Sem os modulos reais no Linux, ela nao sabe o que pular.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import ci_plataforma

TESTES = Path(__file__).resolve().parent


def _item(modulo: str, nome: str = "test_x") -> SimpleNamespace:
    return SimpleNamespace(nodeid=f"hooks/tests/{modulo}::{nome}", path=TESTES / modulo)


def test_win32_pula_modulo_autopilot_posix_only():
    item = _item("test_autopilot_guarda_r5.py", "test_caso")
    assert ci_plataforma.ids_a_pular([item], "win32") == {item.nodeid}


def test_win32_mantem_teste_de_recusa_de_plataforma_do_autopilot():
    # test_autopilot_flag_vivo.py verifica o UNSUPPORTED_PLATFORM: deve rodar no Windows.
    item = _item("test_autopilot_flag_vivo.py", "test_leitor_nao_aceita_plataforma_nao_suportada")
    assert ci_plataforma.ids_a_pular([item], "win32") == frozenset()


def test_win32_mantem_modulo_nao_autopilot():
    itens = [_item("test_tdd_common.py", "test_write_state_windows_recupera_apos_permission_error"),
             _item("test_bigtech_reinforce.py")]
    assert ci_plataforma.ids_a_pular(itens, "win32") == frozenset()


def test_linux_e_darwin_nao_pulam_nada():
    itens = [_item("test_autopilot_guarda_r5.py"), _item("test_autopilot_flag_maquina.py")]
    assert ci_plataforma.ids_a_pular(itens, "linux") == frozenset()
    assert ci_plataforma.ids_a_pular(itens, "darwin") == frozenset()


def test_selecao_mista_devolve_so_os_nodeids_pulados():
    pulado = _item("test_autopilot_guarda_u07_paridade.py", "test_a")
    mantido = _item("test_autopilot_origem_unica.py", "test_b")
    outro = _item("test_hook_event_stdin.py", "test_c")
    assert ci_plataforma.ids_a_pular([pulado, mantido, outro], "win32") == {pulado.nodeid}


def test_todo_modulo_listado_existe_na_pasta_de_testes():
    # Um modulo renomeado nao pode sair da lista em silencio.
    ausentes = sorted(m for m in ci_plataforma.AUTOPILOT_POSIX_ONLY_WIN
                      if not (TESTES / m).is_file())
    assert ausentes == []


def test_lista_so_tem_modulos_de_autopilot():
    assert all(m.startswith("test_autopilot_") for m in ci_plataforma.AUTOPILOT_POSIX_ONLY_WIN)

#!/usr/bin/env python3
# Tabela de decisao do fim de turno (skills/eficacia/bin/fim_turno.py): casos positivos e negativos.
# Sandbox: HOME, XDG_STATE_HOME e XDG_CONFIG_HOME em diretorio temporario. Nunca le a config real.
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(DIR, "bin"))
import fim_turno as ft

BRT = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 23, 10, 0, 0, tzinfo=BRT)
EPOCH = AGORA.timestamp()
GIB_KIB = 1024 * 1024


def entrada(**kw):
    e = {"session_id": "sess-01", "stop_hook_active": False, "background_tasks": [],
         "hook_event_name": "Stop", "transcript_path": "/x/y.jsonl", "cwd": "/x"}
    e.update(kw)
    return e


def amb(**kw):
    a = {"ativo": True, "agora": AGORA, "agora_epoch": EPOCH, "carga": 1.0,
         "ram_livre_kib": 8 * GIB_KIB, "nucleos": 16, "declaracao": None, "ultima_limpeza": None}
    a.update(kw)
    return a


def agente(status="running", tipo="subagent"):
    return {"id": "t", "type": tipo, "status": status, "description": "d"}


class TabelaDecisao(unittest.TestCase):
    def test_tudo_verdadeiro_bloqueia(self):
        self.assertEqual(ft.decidir(entrada(), amb()), {"limpeza": True})

    def test_recurso_desligado_nao_bloqueia(self):
        self.assertIsNone(ft.decidir(entrada(), amb(ativo=False)))

    def test_stop_hook_active_verdadeiro_nao_bloqueia(self):
        self.assertIsNone(ft.decidir(entrada(stop_hook_active=True), amb()))

    def test_stop_hook_active_ausente_conta_como_falso(self):
        e = entrada()
        del e["stop_hook_active"]
        self.assertIsNotNone(ft.decidir(e, amb()))

    def test_prazo_exato_nao_bloqueia(self):
        self.assertIsNone(ft.decidir(entrada(), amb(agora=ft.PRAZO, agora_epoch=ft.PRAZO.timestamp())))

    def test_um_segundo_antes_do_prazo_bloqueia(self):
        t = ft.PRAZO - timedelta(seconds=1)
        self.assertIsNotNone(ft.decidir(entrada(), amb(agora=t, agora_epoch=t.timestamp())))

    def test_prazo_tem_fuso_explicito_de_menos_tres(self):
        self.assertEqual(ft.PRAZO.utcoffset(), timedelta(hours=-3))
        self.assertEqual((ft.PRAZO.year, ft.PRAZO.month, ft.PRAZO.day, ft.PRAZO.hour, ft.PRAZO.minute),
                         (2026, 12, 25, 4, 59))

    def test_tres_agentes_vivos_bloqueia(self):
        t = [agente(), agente(), agente()]
        self.assertIsNotNone(ft.decidir(entrada(background_tasks=t), amb()))

    def test_quatro_agentes_vivos_nao_bloqueia(self):
        t = [agente()] * 4
        self.assertIsNone(ft.decidir(entrada(background_tasks=t), amb()))

    def test_agentes_terminais_nao_contam(self):
        t = [agente("completed"), agente("failed"), agente("killed"), agente("running"), agente("running")]
        self.assertIsNotNone(ft.decidir(entrada(background_tasks=t), amb()))

    def test_teammate_conta_como_agente(self):
        t = [agente(tipo="teammate")] * 4
        self.assertIsNone(ft.decidir(entrada(background_tasks=t), amb()))

    def test_shell_e_monitor_nao_contam_como_agente(self):
        t = [{"id": "s", "type": "shell", "status": "running"}] * 6
        self.assertIsNotNone(ft.decidir(entrada(background_tasks=t), amb()))

    def test_status_desconhecido_conta_como_vivo(self):
        t = [agente("weird-state")] * 4
        self.assertIsNone(ft.decidir(entrada(background_tasks=t), amb()))

    def test_background_tasks_ausente_nao_bloqueia(self):
        e = entrada()
        del e["background_tasks"]
        self.assertIsNone(ft.decidir(e, amb()))

    def test_background_tasks_nao_lista_nao_bloqueia(self):
        self.assertIsNone(ft.decidir(entrada(background_tasks="nada"), amb()))

    def test_carga_igual_a_nucleos_menos_dois_nao_bloqueia(self):
        self.assertIsNone(ft.decidir(entrada(), amb(carga=14.0)))

    def test_carga_logo_abaixo_de_nucleos_menos_dois_bloqueia(self):
        self.assertIsNotNone(ft.decidir(entrada(), amb(carga=13.99)))

    def test_ram_igual_a_4_gib_nao_bloqueia(self):
        self.assertIsNone(ft.decidir(entrada(), amb(ram_livre_kib=4 * GIB_KIB)))

    def test_ram_acima_de_4_gib_bloqueia(self):
        self.assertIsNotNone(ft.decidir(entrada(), amb(ram_livre_kib=4 * GIB_KIB + 1)))

    def test_carga_ram_ou_nucleos_desconhecidos_nao_bloqueia(self):
        self.assertIsNone(ft.decidir(entrada(), amb(carga=None)))
        self.assertIsNone(ft.decidir(entrada(), amb(ram_livre_kib=None)))
        self.assertIsNone(ft.decidir(entrada(), amb(nucleos=None)))

    def test_declaracao_valida_nao_bloqueia(self):
        for motivo in ("lider", "pausa", "sem_trabalho"):
            d = {"motivo": motivo, "ate": EPOCH + 600}
            self.assertIsNone(ft.decidir(entrada(), amb(declaracao=d)), motivo)

    def test_declaracao_vencida_bloqueia(self):
        d = {"motivo": "pausa", "ate": EPOCH - 1}
        self.assertIsNotNone(ft.decidir(entrada(), amb(declaracao=d)))

    def test_declaracao_com_motivo_invalido_bloqueia(self):
        d = {"motivo": "cansado", "ate": EPOCH + 600}
        self.assertIsNotNone(ft.decidir(entrada(), amb(declaracao=d)))

    def test_declaracao_mal_formada_bloqueia(self):
        self.assertIsNotNone(ft.decidir(entrada(), amb(declaracao="lider")))
        self.assertIsNotNone(ft.decidir(entrada(), amb(declaracao={"motivo": "lider", "ate": "amanha"})))

    def test_session_id_invalido_nao_bloqueia(self):
        for sid in ("", "../x", "a b", "a" * 200, None):
            self.assertIsNone(ft.decidir(entrada(session_id=sid), amb()), repr(sid))

    def test_entrada_nao_objeto_nao_bloqueia(self):
        self.assertIsNone(ft.decidir(None, amb()))
        self.assertIsNone(ft.decidir(["x"], amb()))

    def test_limpeza_so_quando_passou_uma_hora(self):
        self.assertEqual(ft.decidir(entrada(), amb(ultima_limpeza=EPOCH - 3600)), {"limpeza": False})
        self.assertEqual(ft.decidir(entrada(), amb(ultima_limpeza=EPOCH - 3601)), {"limpeza": True})
        self.assertEqual(ft.decidir(entrada(), amb(ultima_limpeza=EPOCH - 60)), {"limpeza": False})


class CLI(unittest.TestCase):
    """Ponta a ponta do fim_turno.py com HOME e XDG temporarios e a injecao de teste ligada."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.sb = self._tmp.name
        self.env = dict(os.environ)
        self.env.update({
            "HOME": os.path.join(self.sb, "home"),
            "XDG_STATE_HOME": os.path.join(self.sb, "state"),
            "XDG_CONFIG_HOME": os.path.join(self.sb, "conf"),
            "FIM_TURNO_TEST": "1",
            "FIM_TURNO_AGORA": "2026-12-23T10:00:00-03:00",
            "FIM_TURNO_CARGA": "1.0",
            "FIM_TURNO_RAM_KIB": str(8 * GIB_KIB),
            "FIM_TURNO_NUCLEOS": "16",
        })
        os.makedirs(os.path.join(self.sb, "conf", "bigtech"))
        self.script = os.path.join(DIR, "bin", "fim_turno.py")

    def tearDown(self):
        self._tmp.cleanup()

    def config(self, conteudo):
        with open(os.path.join(self.sb, "conf", "bigtech", "eficacia.json"), "w", encoding="utf-8") as f:
            f.write(conteudo)

    def stop(self, **kw):
        return subprocess.run([sys.executable, "-I", self.script, "stop"], input=json.dumps(entrada(**kw)),
                              capture_output=True, text=True, env=self.env, timeout=20)

    def declarar(self, sid, motivo):
        return subprocess.run([sys.executable, "-I", self.script, "declarar", sid, motivo],
                              capture_output=True, text=True, env=self.env, timeout=20)

    def test_sem_config_fica_calado(self):
        r = self.stop()
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_config_desligada_fica_calada(self):
        self.config('{"fim_de_turno": false}')
        self.assertEqual(self.stop().stdout, "")

    def test_config_invalida_fica_calada(self):
        self.config("{nao e json")
        r = self.stop()
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_config_com_tipo_errado_fica_calada(self):
        self.config('{"fim_de_turno": "sim"}')
        self.assertEqual(self.stop().stdout, "")

    def test_ligada_bloqueia_com_motivo_de_duas_linhas(self):
        self.config('{"fim_de_turno": true}')
        r = self.stop()
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertEqual(out["decision"], "block")
        linhas = out["reason"].split("\n")
        self.assertEqual(len(linhas), 2)
        self.assertIn("declarar sess-01", linhas[1])
        self.assertIn("lider|pausa|sem_trabalho", linhas[1])
        self.assertIn("apague SO os builds e temporarios que ESTA sessao criou", linhas[0])

    def test_depois_de_declarar_nao_bloqueia(self):
        self.config('{"fim_de_turno": true}')
        self.assertIn("declarado", self.declarar("sess-01", "pausa").stdout)
        self.assertEqual(self.stop().stdout, "")

    def test_declaracao_de_outra_sessao_nao_vale(self):
        self.config('{"fim_de_turno": true}')
        self.declarar("outra-sessao", "lider")
        self.assertNotEqual(self.stop().stdout, "")

    def test_declarar_motivo_invalido_falha(self):
        r = self.declarar("sess-01", "cansei")
        self.assertEqual(r.returncode, 2)

    def test_declarar_sid_invalido_falha(self):
        r = self.declarar("../fora", "lider")
        self.assertEqual(r.returncode, 2)

    def test_limpeza_so_na_primeira_vez_dentro_da_hora(self):
        self.config('{"fim_de_turno": true}')
        primeira = json.loads(self.stop().stdout)["reason"]
        self.assertIn("apague SO os builds e temporarios que ESTA sessao criou", primeira)
        segunda = json.loads(self.stop().stdout)["reason"]
        self.assertNotIn("apague SO os builds e temporarios que ESTA sessao criou", segunda)

    def test_limpeza_e_por_sessao(self):
        # A marca de limpeza de uma sessao nao zera o relogio da outra.
        self.config('{"fim_de_turno": true}')
        a = json.loads(self.stop(session_id="sess-A").stdout)["reason"]
        self.assertIn("apague SO os builds e temporarios que ESTA sessao criou", a)
        b = json.loads(self.stop(session_id="sess-B").stdout)["reason"]
        self.assertIn("apague SO os builds e temporarios que ESTA sessao criou", b)
        a2 = json.loads(self.stop(session_id="sess-A").stdout)["reason"]
        self.assertNotIn("apague SO os builds e temporarios que ESTA sessao criou", a2)
        self.assertTrue(os.path.exists(os.path.join(self.sb, "state", "bigtech-eficacia", "fim_turno",
                                                    "sess-B.limpeza.json")))

    def test_stop_hook_active_fica_calado(self):
        self.config('{"fim_de_turno": true}')
        self.assertEqual(self.stop(stop_hook_active=True).stdout, "")

    def test_prazo_passado_fica_calado(self):
        self.config('{"fim_de_turno": true}')
        self.env["FIM_TURNO_AGORA"] = "2026-12-25T04:59:00-03:00"
        self.assertEqual(self.stop().stdout, "")

    def test_entrada_invalida_fica_calada(self):
        self.config('{"fim_de_turno": true}')
        r = subprocess.run([sys.executable, "-I", self.script, "stop"], input="nao json",
                           capture_output=True, text=True, env=self.env, timeout=20)
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_injecao_de_teste_so_vale_com_flag(self):
        # Sem FIM_TURNO_TEST=1 a variavel de injecao e ignorada e vale o valor real.
        antes = (ft.TESTE, os.environ.get("FIM_TURNO_CARGA"))
        try:
            ft.TESTE = False
            os.environ["FIM_TURNO_CARGA"] = "999"
            self.assertEqual(ft._num_teste("FIM_TURNO_CARGA", 1.5), 1.5)
            ft.TESTE = True
            self.assertEqual(ft._num_teste("FIM_TURNO_CARGA", 1.5), 999.0)
        finally:
            ft.TESTE = antes[0]
            if antes[1] is None:
                os.environ.pop("FIM_TURNO_CARGA", None)
            else:
                os.environ["FIM_TURNO_CARGA"] = antes[1]


if __name__ == "__main__":
    unittest.main(verbosity=2)

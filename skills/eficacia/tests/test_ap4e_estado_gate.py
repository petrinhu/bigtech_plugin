"""AP-4e: the read-only gate skills/autopilot/bin/estado.py, schema and reader-failure reasons.

The mutation report (AP-4c) showed that the suites checked only the ERRO prefix, never the reason,
and that the schema rules of one field each survived. These tests pin the exact verdict line
(TAB-separated reason) for each rule of the sleeping gate (protocolo.md section 10; flag-v2 4.1).
Test seam: AUTOPILOT_READER with AUTOPILOT_TEST=1, pointing at a fake reader written per test.
"""

import importlib.util
import json
import os
import pathlib
import subprocess
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
ESTADO = HERE.parent.parent / "autopilot" / "bin" / "estado.py"
FAKE_LEITOR = r'''
import json, os, signal, sys, time
modo = os.environ.get("FAKE_MODO", "saida")
if modo == "saida":
    sys.stdout.write(os.environ["FAKE_JSON"])
    sys.exit(0)
if modo == "sinal":
    os.kill(os.getpid(), signal.SIGKILL)
if modo == "lento":
    time.sleep(30)
    sys.exit(0)
sys.exit(3)
'''
DORMINDO = {"status": "ACTIVE", "project_root": "/a/b", "efetivo": {"nivel": "on", "dormindo": True, "escopos": [], "irreversivel": []}}


def carrega_gate():
    spec = importlib.util.spec_from_file_location("estado_ap4e", ESTADO)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


gate = carrega_gate()


def com(**campos):
    base = json.loads(json.dumps(DORMINDO))
    for chave, valor in campos.items():
        if valor is _REMOVE:
            base.pop(chave, None)
        else:
            base[chave] = valor
    return base


_REMOVE = object()


def roda_cli(args, tmp_path, *, leitor_json=None, modo="saida", stdin=None, ambiente=None):
    fake = tmp_path / "fake_leitor.py"
    fake.write_text(FAKE_LEITOR, encoding="utf-8")
    env = dict(os.environ)
    env.pop("FAKE_JSON", None)
    if ambiente is None:
        env.update({"AUTOPILOT_TEST": "1", "AUTOPILOT_READER": str(fake)})
    else:
        env = dict(ambiente)
    env["FAKE_MODO"] = modo
    if leitor_json is not None:
        env["FAKE_JSON"] = json.dumps(leitor_json)
    proc = subprocess.run(
        [sys.executable, str(ESTADO), *args],
        input=stdin, capture_output=True, text=True, env=env, timeout=60, check=False,
    )
    return proc


# --- regra pura: classify e usable_root -------------------------------------------------------

@pytest.mark.parametrize("raiz", ["/a\x7f", "/a\x7f/b"])
def test_raiz_com_del_e_invalida(raiz):
    # M01: DEL (0x7f) e caractere de controle; contrato 4.1
    assert gate.usable_root(raiz) is False
    assert gate.classify(com(project_root=raiz)) == ("ERRO", "RAIZ_INVALIDA")


@pytest.mark.parametrize("raiz", ["//a", "/a//b", ""])
def test_raiz_com_componente_vazio_ou_vazia_e_invalida(raiz):
    # M04, M33: componente vazio e raiz vazia nao sao canonicos
    assert gate.usable_root(raiz) is False
    assert gate.classify(com(project_root=raiz)) == ("ERRO", "RAIZ_INVALIDA")


def test_raiz_canonica_e_dormindo():
    assert gate.classify(com(project_root="/a/b")) == ("DORMINDO", "/a/b")


def test_project_root_ausente_e_erro_de_schema():
    # M05
    saida = com(project_root=_REMOVE)
    assert gate.classify(saida) == ("ERRO", "SCHEMA_PROJECT_ROOT")


def test_project_root_nulo_dormindo_e_erro_de_schema_no_caminho_dormindo():
    # M12: a raiz nula com dormindo true e erro de schema, nao raiz invalida
    assert gate.classify(com(project_root=None)) == ("ERRO", "SCHEMA_PROJECT_ROOT")


@pytest.mark.parametrize("efetivo", ["on", ["on"], None])
def test_efetivo_que_nao_e_objeto_e_erro_de_schema(efetivo):
    # M07: efetivo tem de ser objeto
    assert gate.classify(com(efetivo=efetivo)) == ("ERRO", "SCHEMA_EFETIVO")


@pytest.mark.parametrize("dormindo", ["yes", 1, "true", None])
def test_dormindo_nao_booleano_e_erro_de_schema(dormindo):
    # M08: dormindo tem de ser booleano
    efetivo = {"nivel": "on", "dormindo": dormindo}
    assert gate.classify(com(efetivo=efetivo)) == ("ERRO", "SCHEMA_EFETIVO")


@pytest.mark.parametrize("nivel", ["on", "yolo"])
def test_janela_vencida_nao_dorme_nem_em_yolo(nivel):
    # M10: contrato 7 - dormindo false (janela de 8 h ou 10 h vencida) nao conta como sono,
    # nem no nivel yolo.
    efetivo = {"nivel": nivel, "dormindo": False, "escopos": [], "irreversivel": []}
    assert gate.classify(com(efetivo=efetivo)) == ("ACORDADO", "NAO_DORMINDO_OU_JANELA_VENCIDA")


def test_nivel_off_com_dormindo_nao_dorme():
    # nivel off e valido no schema, mas nao dorme mesmo com dormindo true (protocolo 10)
    efetivo = {"nivel": "off", "dormindo": True}
    assert gate.classify(com(efetivo=efetivo)) == ("ACORDADO", "NIVEL_SEM_DORMIR")


def test_status_dir_unsafe_e_acordado_sem_bandeira():
    # M15: DIR_UNSAFE e um dos seis status documentados (contrato 6.4 passo 0): sem bandeira valida
    saida = {"status": "DIR_UNSAFE", "project_root": None, "efetivo": None}
    assert gate.classify(saida) == ("ACORDADO", "SEM_BANDEIRA_VALIDA")


def test_status_fora_da_lista_e_erro_de_schema():
    assert gate.classify({"status": "INVENTADO", "project_root": None}) == ("ERRO", "SCHEMA_STATUS")


# --- caminho do leitor, via CLI -----------------------------------------------------------------

def test_timeout_do_leitor_e_motivo_fixo(tmp_path):
    # M18: TimeoutExpired vira LEITOR_NAO_EXECUTOU, sem excecao generica
    proc = roda_cli(["/var/tmp"], tmp_path, modo="lento")
    assert proc.stdout == "ERRO\tLEITOR_NAO_EXECUTOU:TimeoutExpired\n"
    assert proc.returncode == 0


def test_leitor_morto_por_sinal_e_rc_negativo(tmp_path):
    # M19: rc negativo (sinal) nao e sucesso
    proc = roda_cli(["/var/tmp"], tmp_path, modo="sinal")
    assert proc.stdout == "ERRO\tLEITOR_RC_-9\n"


@pytest.mark.parametrize("saida, motivo", [
    ("isto nao e json", "LEITOR_SAIDA_NAO_JSON"),
    ("[]", "LEITOR_SAIDA_NAO_OBJETO"),
    ("42", "LEITOR_SAIDA_NAO_OBJETO"),
])
def test_saida_do_leitor_fora_do_formato(tmp_path, saida, motivo):
    # M20, M21: JSON invalido ou nao-objeto tem motivo proprio
    fake = tmp_path / "fake_leitor.py"
    fake.write_text(FAKE_LEITOR, encoding="utf-8")
    env = dict(os.environ, AUTOPILOT_TEST="1", AUTOPILOT_READER=str(fake), FAKE_MODO="saida", FAKE_JSON=saida)
    proc = subprocess.run([sys.executable, str(ESTADO), "/var/tmp"], capture_output=True, text=True, env=env, timeout=60, check=False)
    assert proc.stdout == f"ERRO\t{motivo}\n"


def test_cwd_relativo_nao_chega_ao_leitor(tmp_path):
    # M22: cwd precisa ser absoluto; o leitor responderia DORMINDO se fosse chamado
    proc = roda_cli(["relativo/pasta"], tmp_path, leitor_json=DORMINDO)
    assert proc.stdout == "ERRO\tCWD_NAO_ABSOLUTO\n"


def test_evento_com_cwd_vazio_e_acordado_sem_cwd(tmp_path):
    # M23
    proc = roda_cli(["--evento"], tmp_path, leitor_json=DORMINDO, stdin='{"cwd": ""}')
    assert proc.stdout == "ACORDADO\tSEM_CWD\n"


def test_argumento_vazio_e_erro_de_uso(tmp_path):
    # M24
    proc = roda_cli([""], tmp_path, leitor_json=DORMINDO)
    assert proc.stdout == "ERRO\tUSO\n"


def test_varios_registra_o_erro_no_stderr(tmp_path):
    # M26: a falha de uma linha sai no stderr, mesmo no modo --varios
    proc = roda_cli(["--varios"], tmp_path, leitor_json=DORMINDO, stdin="relativo\n")
    assert proc.stdout == "ERRO\tCWD_NAO_ABSOLUTO\n"
    assert "eficacia: leitor de autopilot falhou (CWD_NAO_ABSOLUTO)" in proc.stderr


def test_leitor_ao_lado_e_usado_sem_o_seam(tmp_path):
    # M31: copia instalada pelo timer, com autopilot_flag.py na mesma pasta, sem AUTOPILOT_TEST
    copia = tmp_path / "instalada"
    copia.mkdir()
    (copia / "estado.py").write_text(ESTADO.read_text(encoding="utf-8"), encoding="utf-8")
    (copia / "autopilot_flag.py").write_text(
        "import json, sys\nprint(json.dumps(" + repr(DORMINDO) + "))\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ("AUTOPILOT_TEST", "AUTOPILOT_READER")}
    proc = subprocess.run([sys.executable, str(copia / "estado.py"), "/var/tmp"],
                          capture_output=True, text=True, env=env, timeout=60, check=False)
    assert proc.stdout == "DORMINDO\t/a/b\n"

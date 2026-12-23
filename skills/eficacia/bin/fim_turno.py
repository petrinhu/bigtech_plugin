#!/usr/bin/env python3
# fim_turno.py - decisao do Stop "fim de turno" (skill eficacia, ligado por chave em
# ${XDG_CONFIG_HOME:-~/.config}/bigtech/eficacia.json: "fim_de_turno": true; padrao DESLIGADO).
#
# Modos (chamados pelo hook_fim_turno.sh, ou pelo proprio modelo para declarar):
#   python3 -I fim_turno.py stop                      le o JSON do Stop no stdin; imprime bloqueio ou nada
#   python3 -I fim_turno.py declarar <sessao> <motivo>  grava bloqueio declarado (lider|pausa|sem_trabalho), 30 min
#
# O Stop bloqueia UMA vez, e so se TODAS as condicoes valem (ver decidir()). Qualquer erro: nao bloqueia.
# Stop input (doc oficial de hooks): background_tasks = lista de tarefas em voo, com type e status.
# Plataformas: Linux (/proc/meminfo) e macOS (vm_stat); carga por os.getloadavg(); nucleos por os.cpu_count().
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

# Prazo literal, com fuso explicito (BRT = UTC-3, sem horario de verao desde 2019).
PRAZO = datetime(2026, 12, 25, 4, 59, 0, tzinfo=timezone(timedelta(hours=-3)))
MOTIVOS = ("lider", "pausa", "sem_trabalho")
VALIDADE_S = 30 * 60
LIMPEZA_S = 60 * 60
MAX_AGENTES = 4                    # bloqueia so com menos de 4 agentes vivos
RAM_MINIMA_KIB = 4 * 1024 * 1024   # 4 GiB de RAM disponivel (MemAvailable/vm_stat), em KiB
TIPOS_AGENTE = ("subagent", "teammate")
TERMINAIS = ("completed", "failed", "killed", "stopped", "cancelled", "canceled", "done", "error", "succeeded")
SID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
TESTE = os.environ.get("FIM_TURNO_TEST") == "1"   # injecao de ambiente so com FIM_TURNO_TEST=1


def agentes_vivos(tarefas):
    """Conta agentes (subagent/teammate) nao terminais. Status ausente ou desconhecido conta como vivo."""
    n = 0
    for t in tarefas:
        if not isinstance(t, dict) or t.get("type") not in TIPOS_AGENTE:
            continue
        st = t.get("status")
        if isinstance(st, str) and st.lower() in TERMINAIS:
            continue
        n += 1
    return n


def decidir(entrada, amb):
    """Tabela de decisao pura. Devolve None (nao bloqueia) ou {"limpeza": bool}.
    amb: ativo, agora (datetime aware), carga, ram_livre_kib, nucleos, declaracao (dict|None),
    ultima_limpeza (epoch|None), agora_epoch."""
    if not isinstance(entrada, dict):
        return None
    if entrada.get("stop_hook_active", False) is True:
        return None
    if amb.get("ativo") is not True:
        return None
    if not amb["agora"] < PRAZO:
        return None
    tarefas = entrada.get("background_tasks")
    if not isinstance(tarefas, list):
        return None
    if agentes_vivos(tarefas) >= MAX_AGENTES:
        return None
    carga, nucleos, ram = amb.get("carga"), amb.get("nucleos"), amb.get("ram_livre_kib")
    if carga is None or nucleos is None or ram is None:
        return None
    if not carga < nucleos - 2:
        return None
    if not ram > RAM_MINIMA_KIB:
        return None
    sid = entrada.get("session_id")
    if not isinstance(sid, str) or not SID_RE.match(sid):
        return None
    decl = amb.get("declaracao")
    if isinstance(decl, dict) and decl.get("motivo") in MOTIVOS:
        ate = decl.get("ate")
        if isinstance(ate, (int, float)) and ate > amb["agora_epoch"]:
            return None
    ult = amb.get("ultima_limpeza")
    limpeza = ult is None or (amb["agora_epoch"] - ult) > LIMPEZA_S
    return {"limpeza": bool(limpeza)}


def estado_dir():
    xsh = os.environ.get("XDG_STATE_HOME", "")
    base = xsh if os.path.isabs(xsh) else os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "bigtech-eficacia", "fim_turno")


def ler_config():
    xdg = os.environ.get("XDG_CONFIG_HOME", "")
    base = xdg if os.path.isabs(xdg) else os.path.join(os.path.expanduser("~"), ".config")
    try:
        with open(os.path.join(base, "bigtech", "eficacia.json"), encoding="utf-8") as f:
            cfg = json.load(f)
        return cfg if isinstance(cfg, dict) else {}
    except (OSError, ValueError):
        return {}


def ram_livre_kib():
    try:
        if os.path.exists("/proc/meminfo"):
            with open("/proc/meminfo", encoding="ascii") as f:
                for linha in f:
                    if linha.startswith("MemAvailable:"):
                        return int(linha.split()[1])
            return None
        out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=2).stdout
        m = re.search(r"page size of (\d+) bytes", out)
        pag = int(m.group(1)) if m else 4096
        livre = 0
        for nome in ("Pages free", "Pages inactive"):
            m2 = re.search(nome + r":\s+(\d+)", out)
            livre += int(m2.group(1)) if m2 else 0
        return livre * pag // 1024
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def carga_1min():
    try:
        return os.getloadavg()[0]
    except (OSError, AttributeError):
        return None


def _ler_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _gravar_json(path, dado):
    pasta = os.path.dirname(path)
    os.makedirs(pasta, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=pasta, prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(dado, f)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def _agora():
    if TESTE and os.environ.get("FIM_TURNO_AGORA"):
        return datetime.fromisoformat(os.environ["FIM_TURNO_AGORA"])
    return datetime.now(timezone.utc)  # noqa: UP017 (py < 3.11 suportado)


def _num_teste(nome, real):
    if TESTE and os.environ.get(nome):
        try:
            return float(os.environ[nome])
        except ValueError:
            return real
    return real


def cmd_stop(stdin_txt):
    if ler_config().get("fim_de_turno") is not True:
        return None
    try:
        entrada = json.loads(stdin_txt)
    except ValueError:
        return None
    sid = entrada.get("session_id") if isinstance(entrada, dict) else None
    if not isinstance(sid, str) or not SID_RE.match(sid):
        return None
    sd = estado_dir()
    agora = _agora()
    decl = _ler_json(os.path.join(sd, sid + ".json"))
    arq_limpeza = os.path.join(sd, sid + ".limpeza.json")   # marca de limpeza por sessao
    lim = _ler_json(arq_limpeza)
    ult = lim.get("ultima") if lim else None
    nucleos = _num_teste("FIM_TURNO_NUCLEOS", None) or os.cpu_count()
    carga = _num_teste("FIM_TURNO_CARGA", None)
    if carga is None:
        carga = carga_1min()
    ram = _num_teste("FIM_TURNO_RAM_KIB", None)
    if ram is None:
        ram = ram_livre_kib()
    amb = {
        "ativo": True,
        "agora": agora,
        "agora_epoch": agora.timestamp(),
        "carga": carga,
        "ram_livre_kib": ram,
        "nucleos": int(nucleos) if nucleos else None,
        "declaracao": decl,
        "ultima_limpeza": ult if isinstance(ult, (int, float)) else None,
    }
    dec = decidir(entrada, amb)
    if dec is None:
        return None
    if dec["limpeza"]:
        _gravar_json(arq_limpeza, {"ultima": amb["agora_epoch"]})
    linha1 = ("Fim de turno com trabalho aberto: a sessao ainda tem o que fazer. Siga para o proximo item do "
              "TODO.md sem dependencia aberta."
              + (" Antes de parar, apague SO os builds e temporarios que ESTA sessao criou (no scratchpad desta sessao); na duvida, nao apague (passou 1 h desde a ultima limpeza)."
                 if dec["limpeza"] else ""))
    caminho = os.path.abspath(__file__)
    linha2 = (f'Para parar de verdade, declare o motivo antes: python3 -I "{caminho}" declarar {sid} '
              "<lider|pausa|sem_trabalho> (lider = decisao so do lider; pausa = parada combinada; "
              "sem_trabalho = nada aberto no TODO.md). Vale 30 min.")
    return json.dumps({"decision": "block", "reason": linha1 + "\n" + linha2}, ensure_ascii=False)


def cmd_declarar(sid, motivo):
    if not SID_RE.match(sid) or motivo not in MOTIVOS:
        sys.stderr.write("uso: declarar <sessao> <lider|pausa|sem_trabalho>\n")
        return 2
    ate = _agora().timestamp() + VALIDADE_S
    _gravar_json(os.path.join(estado_dir(), sid + ".json"), {"motivo": motivo, "ate": ate})
    print(f"bloqueio declarado: motivo {motivo}, vale 30 min")
    return 0


def main(argv):
    try:
        if len(argv) >= 2 and argv[1] == "stop":
            saida = cmd_stop(sys.stdin.read())
            if saida:
                sys.stdout.write(saida + "\n")
            return 0
        if len(argv) == 4 and argv[1] == "declarar":
            return cmd_declarar(argv[2], argv[3])
        return 2
    except Exception:  # qualquer erro: nao bloqueia
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

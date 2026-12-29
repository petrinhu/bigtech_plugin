#!/usr/bin/env python3
"""Minimo de agentes em voo, por sessao (/bigtech:eficacia --agents N, EFI-3). Desligado por padrao.

Um modulo, tres eventos (hook_event_name no stdin):
- UserPromptSubmit: grava a ordem do lider (gramatica estrita, so origem humana) e rearma a cobranca
  a cada pedido que ele digita; o pedido de timer ou agenda nao rearma. A ordem e a leitura sao respondidas aqui mesmo (decision block): nao
  chegam ao modelo. Nos demais pedidos dele, com minimo, poe um lembrete curto no contexto;
- Stop (chamado por skills/eficacia/bin/hook_fim_turno.sh): abaixo do minimo, bloqueia UMA vez e, no
  Stop seguinte, registra o desfecho em motivos.log para o lider. Se a resposta ja traz o motivo, so
  registra, sem bloquear. Um Stop no minimo ou acima rearma a cobranca para a proxima queda;
- PreToolUse: so nega (escrita na pasta de estado, escritor rodado por Bash, ordem levada adiante).

Fail-open: entrada invalida, estado ilegivel ou falha de escrita nunca bloqueiam. Saida 0 sempre.
"""
from __future__ import annotations

import datetime
import io
import json
import os
import re
import runpy
import sys
import time
from typing import Any

HOOKS_DIR = os.path.dirname(os.path.abspath(__file__))
BIN_DIR = os.path.join(os.path.dirname(HOOKS_DIR), "skills", "eficacia", "bin")
for _pasta_modulos in (HOOKS_DIR, BIN_DIR):
    if _pasta_modulos not in sys.path:
        sys.path.insert(0, _pasta_modulos)

import fim_turno
import limpa_texto

PASTA = "bigtech-minimo-agentes"
LOG = "motivos.log"
MAXIMO = 10
ESCREVE_FILA = os.path.join(BIN_DIR, "escreve_fila.py")
NOMES_MODULO = ("agentes_minimo.py", "agentes_minimo")
LEITURA_LOG_BYTES = 256 * 1024
LIMITE_ESTADO = 4096  # bytes; acima disso a leitura falha e a trava se cala

TENTATIVA = re.compile(r"/(?:bigtech:)?eficacia(?![\w-])")
# --agentes e sinonimo exato de --agents, na ordem, na leitura e na guarda
TEM_AGENTS = re.compile(r"(?<![\w-])--agente?s(?![\w-])")
GRAMATICA = re.compile(r"/(?:bigtech:)?eficacia --agente?s(?: (10|[0-9]))?\n?")
# o que chega como prompt sem o lider ter digitado, alem dos envelopes de autopilot_origem
REPASSE = re.compile(r"<\s*agent-message\b", re.IGNORECASE)
TICK = re.compile(r"/(?:bigtech:)?eficacia --sessao --tick")
MOTIVO = re.compile(r"^[ \t>*_`-]*MOTIVO-MINIMO:(.*)$", re.MULTILINE)

ORDEM = re.compile(r"(?<![\w/.:-])/(?:bigtech:)?eficacia(?![\w-])[^\n]{0,200}?(?<![\w-])--agente?s(?![\w-])")
IMPORTA = re.compile(r"(?:import|from)\s+agentes_minimo|run_(?:path|module)\([^)\n]{0,200}agentes_minimo")
FERRAMENTA_TERMINAL = re.compile(r"terminal|tmux|send_?keys", re.IGNORECASE)
MSG_ESTADO = "writing to the minimum-agents state folder is denied"
MSG_ESCRITOR = "running the minimum-agents writer by Bash is denied; only the leader types the order"
MSG_AGENDA = "carrying the /eficacia --agents order to another run is denied"


# --- estado ---------------------------------------------------------------------------------------

def _pasta() -> str:
    cfg = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.join(cfg, PASTA)


def _escreve_fila(dados: bytes = b"") -> dict[str, Any]:
    """Roda o escreve_fila.py no proprio processo: anexa `dados` a motivos.log (lock, sem seguir
    symlink) e devolve as funcoes dele. Recusa vira SystemExit."""
    argv, stdin = sys.argv, sys.stdin
    sys.argv = [ESCREVE_FILA, os.path.join(_pasta(), LOG)]
    sys.stdin = io.TextIOWrapper(io.BytesIO(dados))
    try:
        return runpy.run_path(ESCREVE_FILA)
    finally:
        sys.argv, sys.stdin = argv, stdin


def _existe_estado(sid: str) -> bool:
    return os.path.lexists(os.path.join(_pasta(), sid + ".json"))


def _le_arquivo(nome: str, ultimos: int) -> bytes:
    fila = _escreve_fila()
    dfd = fila["abre_diretorio"](_pasta())
    try:
        with os.fdopen(fila["abre_regular"](dfd, nome, os.O_RDONLY), "rb") as fh:
            fh.seek(max(0, os.fstat(fh.fileno()).st_size - ultimos))
            return fh.read(ultimos)
    finally:
        os.close(dfd)


def _le_estado(sid: str) -> dict[str, Any] | None:
    if not _existe_estado(sid):
        return None
    try:
        estado = json.loads(_le_arquivo(sid + ".json", LIMITE_ESTADO))
    except (OSError, ValueError, SystemExit):
        return None
    if not isinstance(estado, dict):
        return None
    minimo = estado.get("minimo")
    if isinstance(minimo, bool) or not isinstance(minimo, int) or not 0 <= minimo <= MAXIMO:
        return None
    return estado


def _grava_estado(sid: str, estado: dict[str, Any]) -> None:
    texto = json.dumps(estado)  # so ASCII: um caractere, um byte
    if len(texto) > LIMITE_ESTADO:  # fica so o que a cobranca usa
        texto = json.dumps({"minimo": estado["minimo"], "cobrado": bool(estado.get("cobrado")),
                            "pendente": estado.get("pendente") is True})
    pasta = _pasta()
    os.makedirs(os.path.dirname(pasta), exist_ok=True)
    try:
        os.mkdir(pasta, 0o700)
        os.chmod(pasta, 0o700)
    except FileExistsError:
        pass  # modo e dono sao conferidos por abre_diretorio, sem consertar
    dfd = _escreve_fila()["abre_diretorio"](pasta)
    temporario = f".tmp-{os.getpid()}-{sid}"
    try:
        fd = os.open(temporario, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600,
                     dir_fd=dfd)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(texto)
        os.replace(temporario, sid + ".json", src_dir_fd=dfd, dst_dir_fd=dfd)
    finally:
        os.close(dfd)


def _sessao(dados: dict[str, Any]) -> str | None:
    sid = dados.get("session_id")
    return sid if isinstance(sid, str) and fim_turno.SID_RE.fullmatch(sid) else None


def _registra(sid: str, dados: dict[str, Any], minimo: int, no_ar: int | None, desfecho: str,
              texto: str) -> str:
    """Uma linha JSON em motivos.log. Devolve a frase mostrada ao lider."""
    registro = {
        "quando": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "sessao": sid,
        "cwd": limpa_texto.limpa(str(dados.get("cwd") or "")),
        "minimo": minimo,
        "no_ar": no_ar,
        "desfecho": desfecho,
        "texto": limpa_texto.limpa(texto),
    }
    contagem = "" if no_ar is None else f", {no_ar} no ar"
    frase = f"Mínimo de agentes ({minimo}{contagem}): {desfecho}"
    if registro["texto"]:
        frase += f": {registro['texto']}"
    if not frase.endswith("."):
        frase += "."
    try:
        _escreve_fila((json.dumps(registro, ensure_ascii=False) + "\n").encode("utf-8", "replace"))
    except (OSError, SystemExit):
        return frase + " Falhou a gravação em motivos.log."
    return frase + " Registrado em motivos.log."


# --- pedidos agendados (timer, cron, /loop) --------------------------------------------------------
# O UserPromptSubmit nao diz a origem do prompt; o Stop traz os agendados em session_crons. O Stop guarda
# de cada um [resumo do texto, tamanho resumido, tamanho total, agenda, visto] e o prompt e comparado com
# isso. Texto igual so conta como agendado se a agenda venceu desde `visto`, e cada vencimento absorve um
# pedido so: o digitado igual fora de hora rearma; na hora, em geral troca de lugar com o do timer.

MAX_AGENDADOS = 30  # com o tamanho de AGENDA, mantem o estado abaixo de LIMITE_ESTADO
AGENDA = re.compile(r"[0-9*,/ -]{1,40}")
# A documentacao diz "capped at 1000 characters", sem dizer a unidade. Aqui, UTF-16, a do JavaScript; se o
# corte cair no meio de um caractere fora do BMP, sobram 999 e talvez a metade dele.
CORTE = 1000
METADE = re.compile("[\ud800-\udbff\ufffd]\\Z")
FOLGA_S = 90  # o agendado unico em :00 e :30 pode disparar ate 90 s antes
CORTADO = re.compile(r"(.*)… \[\+(\d{1,7}) chars\]", re.DOTALL)
CAMPO_CRON = re.compile(r"(?:\*|(\d{1,2})(?:-(\d{1,2}))?)(?:/(\d{1,2}))?")
FAIXAS_CRON = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))


def _utf16(texto: str) -> bytes:
    """O corte do campo prompt conta em unidades UTF-16."""
    return texto.encode("utf-16-le", "surrogatepass")


def _resumo(bruto: bytes) -> str:
    import hashlib

    return hashlib.sha256(bruto).hexdigest()[:16]


def _valores_cron(campo: str, menor: int, maior: int) -> set[int]:
    valores: set[int] = set()
    for parte in campo.split(","):
        achado = CAMPO_CRON.fullmatch(parte)
        if achado is None:
            raise ValueError("agenda fora do formato")
        inicio, fim, passo = (None if g is None else int(g) for g in achado.groups())
        if inicio is None:
            inicio, fim = menor, maior
        elif fim is None:
            fim = inicio if passo is None else maior
        valores.update(range(max(inicio, menor), min(fim, maior) + 1, 1 if passo is None else passo))
    return valores


def _venceu(agenda: str, desde: int, ate: int) -> bool:
    """A agenda (cron de 5 campos, hora local) tem um minuto depois de `desde` e ate `ate` mais a folga?"""
    try:
        minutos, horas, dias, meses, semana = (
            _valores_cron(campo, *faixa)
            for campo, faixa in zip(agenda.split(), FAIXAS_CRON, strict=True))
    except ValueError:
        return False
    _, _, campo_dia, _, campo_semana = agenda.split()
    basta_um = not campo_dia.startswith("*") and not campo_semana.startswith("*")  # vixie-cron
    ate += FOLGA_S
    desde = max(desde, ate - 7 * 86400)  # um vencimento que ainda vai disparar e recente
    for minuto in range((desde // 60 + 1) * 60, ate + 1, 60):
        t = time.localtime(minuto)
        if t.tm_min not in minutos or t.tm_hour not in horas or t.tm_mon not in meses:
            continue
        no_dia = t.tm_mday in dias
        na_semana = not semana.isdisjoint({(t.tm_wday + 1) % 7, t.tm_wday + 1})  # domingo: 0 ou 7
        if (no_dia and na_semana) or (basta_um and (no_dia or na_semana)):
            return True
    return False


def _agendados(estado: dict[str, Any]) -> list[list[Any]]:
    """Os agendados do estado; entrada fora do formato e descartada."""
    lista = estado.get("agendados")
    formato = [str, int, int, str, int]
    return [e for e in (lista if isinstance(lista, list) else ())
            if isinstance(e, list) and [type(c) for c in e] == formato and 0 <= e[4] < 1 << 40]


def _texto_agendado(prompt: str) -> tuple[bytes, int]:
    """O que se conhece do texto agendado e o tamanho total dele. A marca do corte so vale depois de um
    prefixo do tamanho do corte; antes disso ela e parte do proprio texto."""
    cortado = CORTADO.fullmatch(prompt)
    if cortado:
        prefixo = cortado.group(1)
        unidades = len(_utf16(prefixo)) // 2
        if unidades in (CORTE - 1, CORTE):
            return _utf16(METADE.sub("", prefixo)), unidades + int(cortado.group(2))
    bruto = _utf16(prompt)
    return bruto, len(bruto) // 2


def _guarda_agendados(estado: dict[str, Any], crons: Any) -> dict[str, Any]:
    """Estado com os agendados deste fim de turno. O que ja estava conserva o `visto`: o vencimento
    durante o turno espera o fim dele para disparar. Agendados identicos viram uma entrada so."""
    vistos = {tuple(e[:4]): e[4] for e in _agendados(estado)}
    novos: dict[tuple[str, int, int, str], int] = {}
    for item in crons if isinstance(crons, list) else ():
        prompt = item.get("prompt") if isinstance(item, dict) else None
        agenda = item.get("schedule") if isinstance(item, dict) else None
        if not isinstance(prompt, str) or not isinstance(agenda, str) or not AGENDA.fullmatch(agenda):
            continue
        bruto, total = _texto_agendado(prompt)
        chave = (_resumo(bruto), len(bruto) // 2, total, agenda)
        novos[chave] = vistos.get(chave, int(time.time()))
    resto = {k: v for k, v in estado.items() if k != "agendados"}
    lista = [[*chave, visto] for chave, visto in novos.items()][:MAX_AGENDADOS]
    return {**resto, "agendados": lista} if lista else resto


def _atende_agendado(estado: dict[str, Any], prompt: str) -> bool:
    """O prompt e um agendado vencido? Se for, da o vencimento por atendido em `estado`."""
    agendados = _agendados(estado)
    if not agendados:
        return False
    bruto, agora = _utf16(prompt), int(time.time())
    for entrada in agendados:
        resumo, tamanho, total, agenda, visto = entrada
        if (total == len(bruto) // 2 and 0 <= tamanho <= total and resumo == _resumo(bruto[:2 * tamanho])
                and _venceu(agenda, visto, agora)):
            entrada[4] = agora + FOLGA_S
            estado["agendados"] = agendados
            return True
    return False


# --- UserPromptSubmit -----------------------------------------------------------------------------

def _digitado_pelo_lider(prompt: str) -> bool:
    import autopilot_cmd
    import autopilot_origem

    if autopilot_origem.marcadores_envelope(prompt) or REPASSE.search(prompt):
        return False
    return not autopilot_cmd.sessao_nao_humana()


def _rearma(sid: str, prompt: str, dados: dict[str, Any]) -> int:
    """Devolve o minimo rearmado; 0 quando o prompt nao rearma."""
    estado = _le_estado(sid)
    if estado is None or TICK.match(prompt) or not _digitado_pelo_lider(prompt):
        return 0
    if _atende_agendado(estado, prompt):
        _grava_estado(sid, estado)
        return 0
    if estado.get("pendente") is True:
        _registra(sid, dados, estado["minimo"], None, "sem motivo",
                  "turno interrompido por um pedido novo")
    _grava_estado(sid, {**estado, "cobrado": False, "pendente": False})
    return estado["minimo"]


def _leitura(sid: str) -> str:
    estado = _le_estado(sid)
    minimo = estado["minimo"] if estado else 0
    desligado = "" if minimo else " (desligado)"
    linhas = [f"Mínimo de agentes nesta sessão: {minimo}{desligado}. Somente leitura."]
    motivos: list[str] = []
    if os.path.lexists(os.path.join(_pasta(), LOG)):
        try:
            bruto = _le_arquivo(LOG, LEITURA_LOG_BYTES).decode("utf-8", "replace")
        except (OSError, SystemExit):
            return linhas[0] + " Falhou a leitura de motivos.log."
        for linha in bruto.split("\n"):
            try:
                reg = json.loads(linha)
                if reg["sessao"] == sid:
                    motivos.append(limpa_texto.limpa(
                        f"- {reg['quando']} {reg['desfecho']}: {reg['texto']}").replace("\n", " "))
            except (ValueError, KeyError, TypeError):
                continue
    if motivos:
        linhas.append("Últimos motivos:")
        linhas.extend(motivos[-5:])
    return "\n".join(linhas)


def _ordem(prompt: str, sid: str) -> str:
    recusa = "Mínimo de agentes: ordem recusada ({}). Nada foi gravado."
    achado = GRAMATICA.fullmatch(prompt)
    if achado is None:
        return recusa.format(f"use só /bigtech:eficacia --agents N, com N de 0 a {MAXIMO}, sem outro "
                             "modo, texto ou envelope")
    if achado.group(1) is None:
        return _leitura(sid)
    if not _digitado_pelo_lider(prompt):
        return recusa.format("origem não humana: só o líder define o número")
    minimo = int(achado.group(1))
    try:
        _grava_estado(sid, {"minimo": minimo, "cobrado": False, "pendente": False})
    except (OSError, SystemExit) as erro:
        return f"Mínimo de agentes: falhou a gravação ({type(erro).__name__}); a ordem não vale."
    if not minimo:
        return "Mínimo de agentes: 0, desligado nesta sessão (gravado)."
    return (f"Mínimo de agentes nesta sessão: {minimo} (gravado). A cobrança vale a partir do próximo "
            "turno: uma vez por pedido do líder, e de novo se a frota atingir o mínimo e cair.")


def processa_prompt(dados: dict[str, Any]) -> dict[str, Any] | None:
    prompt, sid = dados.get("prompt"), _sessao(dados)
    if not isinstance(prompt, str) or sid is None:
        return None
    tentativa = bool(TENTATIVA.match(prompt) and TEM_AGENTS.search(prompt))
    achado = GRAMATICA.fullmatch(prompt) if tentativa else None
    minimo = 0
    # leitura e recusa nao geram turno do modelo, entao nao rearmam; a ordem com numero rearma
    if not tentativa or (achado and achado.group(1)):
        try:
            minimo = _rearma(sid, prompt, dados)
        except (OSError, SystemExit):
            pass  # fail-open: sem rearme, nenhuma cobranca nova
    if not tentativa:
        if not minimo:
            return None
        # lembrete antes da resposta: com o motivo ja nela, o Stop nao gasta um turno bloqueando
        lembrete = (f"Mínimo de agentes: {minimo}. Abaixo dele, inclua a linha `MOTIVO-MINIMO: "
                    "<motivo>`. Lance só para trabalho real; esperar CI ou fila não vale.")
        return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                       "additionalContext": lembrete}}
    saida: dict[str, Any] = {"decision": "block", "reason": _ordem(prompt, sid)}
    if achado:  # recusada, o texto volta ao lider junto da nota
        saida["hookSpecificOutput"] = {"hookEventName": "UserPromptSubmit",
                                       "suppressOriginalPrompt": True}
    return saida


# --- Stop -----------------------------------------------------------------------------------------

def _no_ar(tarefas: list[Any]) -> int:
    """Subagentes e teammates (regra do fim_turno) mais 1 por workflow nao terminal."""
    workflows = sum(1 for t in tarefas
                    if isinstance(t, dict) and t.get("type") == "workflow"
                    and str(t.get("status")).lower() not in fim_turno.TERMINAIS)
    return fim_turno.agentes_vivos(tarefas) + workflows


def _desfecho(resposta: str, atingido: bool) -> tuple[str, str]:
    if atingido:
        return "atingido", ""
    motivos = [m.strip(" \t*_`") for m in MOTIVO.findall(resposta)]
    motivos = [m for m in motivos if m]
    if motivos:
        return "motivo", motivos[-1][:500]
    return "sem motivo", resposta[:300]


def processa_stop(dados: dict[str, Any]) -> dict[str, Any] | None:
    sid = _sessao(dados)
    estado = _le_estado(sid) if sid else None
    tarefas = dados.get("background_tasks")
    if sid is None or estado is None or not isinstance(tarefas, list):
        return None
    minimo, no_ar = estado["minimo"], _no_ar(tarefas)
    atingido = no_ar >= minimo
    com_agendados = _guarda_agendados(estado, dados.get("session_crons") if minimo else None)
    if com_agendados != estado:
        estado = com_agendados
        try:
            _grava_estado(sid, estado)
        except (OSError, SystemExit):
            pass  # o agendado volta a contar como digitado; a cobranca segue

    if estado.get("pendente") is True:
        resposta = dados.get("last_assistant_message")
        desfecho, texto = _desfecho(resposta if isinstance(resposta, str) else "", atingido)
        frase = _registra(sid, dados, minimo, no_ar, desfecho, texto)
        _grava_estado(sid, {**estado, "pendente": False, "cobrado": not atingido})
        return {"systemMessage": frase}
    if not minimo:
        return None
    if atingido:
        if estado.get("cobrado"):
            _grava_estado(sid, {**estado, "cobrado": False})
        return None
    if estado.get("cobrado"):
        return None
    resposta = dados.get("last_assistant_message")
    desfecho, texto = _desfecho(resposta if isinstance(resposta, str) else "", atingido)
    if desfecho == "motivo":  # ja veio na resposta: registra e da a cobranca por gasta
        _grava_estado(sid, {**estado, "cobrado": True})  # a marca antes do registro
        return {"systemMessage": _registra(sid, dados, minimo, no_ar, desfecho, texto)}
    if dados.get("stop_hook_active") is not False:
        return None
    _grava_estado(sid, {**estado, "cobrado": True, "pendente": True})  # a marca antes do bloqueio
    return {"decision": "block", "reason": (
        f"Mínimo de agentes (líder): {minimo}; no ar: {no_ar}. Lance agentes só para trabalho real, "
        "ou termine com a linha `MOTIVO-MINIMO: <motivo>`. Parada ordenada pelo líder é motivo "
        "válido (não retome); esperar CI ou fila não é motivo aceito. Nova cobrança só com outro "
        "pedido do líder ou se a frota atingir o mínimo e cair.")}


# --- PreToolUse -----------------------------------------------------------------------------------

def _roda_escritor(nome: str, args: list[str], interpretador: re.Pattern[str]) -> bool:
    if nome in NOMES_MODULO:
        return True
    if not interpretador.match(nome):
        return False
    pula = False
    for i, arg in enumerate(args):
        if pula:
            pula = False
        elif arg in ("-X", "-W"):
            pula = True
        elif arg == "-m":
            return args[i + 1:i + 2] == ["agentes_minimo"]
        elif arg == "-c":
            return False
        elif not arg.startswith("-"):
            return os.path.basename(arg) in NOMES_MODULO
    return False


def _analisa(cmd: str, total: str, nivel: int = 0) -> str | None:
    """Execucao do escritor e ordem levada a agenda ou a outra rodada."""
    import autopilot_guarda_bash as bash

    if nivel > 3:
        return None
    cmd = cmd.replace("\\\n", "")
    falhou = len(cmd) > bash.LIMITE_TEXTO
    for linha in () if falhou else cmd.split("\n"):
        try:
            tokens = bash._lexa(linha)
        except ValueError:
            falhou = True
            continue
        for segmento in bash._segmentos(tokens):
            palavras, _destinos = bash._palavras_e_destinos(segmento)
            nome, args = bash._nome_e_args(palavras)
            codigo = bash._codigo_shell(nome, args)
            if codigo is not None:
                motivo = _analisa(codigo, total, nivel + 1)
                if motivo:
                    return motivo
            if _roda_escritor(nome, args, bash.INTERPRETADOR):
                return MSG_ESCRITOR
            imprime = nome == "claude" and any(
                a.startswith("--print") or re.fullmatch(r"-[a-zA-Z]*p[a-zA-Z]*", a) for a in args)
            if (imprime or nome in bash.TERMINAL or nome == "systemd-run"
                    or bash.agenda(nome, args)) and ORDEM.search(total):
                return MSG_AGENDA
    if bash.leva_ordem(cmd, ORDEM):
        return MSG_AGENDA
    if falhou:  # sem analise: so os sinais brutos decidem
        if ORDEM.search(cmd) and bash._agenda_textual(cmd):
            return MSG_AGENDA
        if bash.INTERPRETADOR_TEXTO.search(cmd) and "agentes_minimo.py" in cmd:
            return MSG_ESCRITOR
        if PASTA in cmd and bash.ESCRITA_BRUTA.search(cmd):
            return MSG_ESTADO
    return None


def _motivo_comando(cmd: str, cwd: str, pasta: str) -> str | None:
    import autopilot_guarda_bash as bash

    if bash.motivo_bash(cmd, cwd, pasta) == bash.MSG_BANDEIRA:
        return MSG_ESTADO
    if bash.INTERPRETADOR_TEXTO.search(cmd):
        if PASTA in cmd and bash.ESCRITA_CODIGO.search(cmd):
            return MSG_ESTADO
        if IMPORTA.search(cmd):
            return MSG_ESCRITOR
    return _analisa(cmd, cmd)


def _motivo_guarda(dados: dict[str, Any]) -> str | None:
    import autopilot_guarda as guarda

    nome = dados.get("tool_name")
    entrada = dados.get("tool_input")
    if not isinstance(nome, str) or not isinstance(entrada, dict):
        return None
    cwd = dados.get("cwd") if isinstance(dados.get("cwd"), str) and dados.get("cwd") else os.getcwd()
    pasta = os.path.realpath(guarda.abs_de(_pasta(), cwd))
    if nome in guarda.ARQUIVO:
        for campo in guarda.ARQUIVO[nome]:
            alvo = entrada.get(campo)
            if isinstance(alvo, str) and guarda.dentro(guarda.abs_de(alvo, cwd), pasta):
                return MSG_ESTADO
        return None
    leva_adiante = nome != "Bash" and (guarda.AGENDA_NOME.search(nome)
                                       or FERRAMENTA_TERMINAL.search(nome))
    if leva_adiante and any(ORDEM.search(t) for t in guarda._folhas(entrada)):
        return MSG_AGENDA
    for campo in ("command", "cmd", "script"):
        valor = entrada.get(campo)
        motivo = _motivo_comando(valor, cwd, pasta) if isinstance(valor, str) else None
        if motivo:
            return motivo
    return None


def processa_guarda(dados: dict[str, Any]) -> dict[str, Any] | None:
    motivo = _motivo_guarda(dados)
    if motivo is None:
        return None
    razao = (f"Minimum-agents guard: {motivo}. This guard denies; it never grants. Só contorne a "
             "trava a pedido do líder na conversa.")
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": razao}}


EVENTOS = {"UserPromptSubmit": processa_prompt, "Stop": processa_stop, "PreToolUse": processa_guarda}


def main() -> int:
    try:
        dados = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        evento = EVENTOS.get(dados.get("hook_event_name")) if isinstance(dados, dict) else None
        saida = evento(dados) if evento else None
        if saida:
            sys.stdout.write(json.dumps(saida, ensure_ascii=True) + "\n")
    except (Exception, SystemExit) as erro:  # nunca bloqueia nem poe traceback no contexto
        sys.stderr.write(f"agentes_minimo: erro interno {type(erro).__name__}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

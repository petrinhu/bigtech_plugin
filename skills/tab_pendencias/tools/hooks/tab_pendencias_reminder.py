#!/usr/bin/env python3
"""
tab_pendencias_reminder.py (tools/hooks) -- hook do produto tab_pendencias.

Emite os sinais do motor (CRIAR, STALENESS e os demais) como additionalContext
e deduplica por sessao no evento por-turno. Toda E/S passa pelo modulo
es_confinada (SEC-ES1): o estado vive na raiz `tab_pendencias_hook_state`
(XDG_RUNTIME_DIR ou ~/.cache, modo 0700, dono do usuario), e o repo e lido pelas
raizes do git_cru. Link, FIFO ou arquivo grande viram recusa com motivo: a nota
sai em additionalContext e o hook nunca bloqueia (exit 0 sempre).
"""

import hashlib
import json
import os
import sys
import time

# tools/ e o pai de tools/hooks/ -- garante import flat do monorepo.
# realpath: quando o hook e invocado via symlink (ex.: um link para o diretorio de hooks),
# abspath aponta para o link e o parent deixa de ser tools/ -- o import quebra.
_HOOKS_DIR = os.path.dirname(os.path.realpath(__file__))
_TOOLS_DIR = os.path.dirname(_HOOKS_DIR)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

import es_confinada as es  # noqa: E402
import session_signals as SS  # noqa: E402


def parse_hook_stdin(raw):
    """Parse do stdin do Claude Code. Fail-open.

    Devolve dict com pelo menos `cwd` (string). JSON invalido, vazio ou
    nao-dict -> cwd = os.getcwd(). Um cwd que nao existe falha depois, dentro
    do motor, que trata a ausencia como 'sem sinal'.
    """
    cwd_fallback = os.getcwd()
    if raw is None:
        return {"cwd": cwd_fallback}
    if isinstance(raw, (bytes, bytearray)):
        try:
            raw = raw.decode("utf-8")
        except Exception:
            return {"cwd": cwd_fallback}
    text = raw if isinstance(raw, str) else str(raw)
    text = text.strip()
    if not text:
        return {"cwd": cwd_fallback}
    try:
        data = json.loads(text)
    except (TypeError, ValueError, json.JSONDecodeError):
        return {"cwd": cwd_fallback}
    if not isinstance(data, dict):
        return {"cwd": cwd_fallback}
    cwd = (data.get("cwd") or cwd_fallback or "").strip()
    if not cwd:
        cwd = cwd_fallback
    data = dict(data)
    data["cwd"] = cwd
    return data


# --- Deduplicacao por sessao (TAB-HOOK-005) ---------------------------------
#
# `UserPromptSubmit` dispara a CADA turno. Sem memoria, um `inbox/x.md` nao
# drenado emitiria o mesmo aviso 20 vezes numa conversa de 20 turnos. O
# estado e um arquivo por sessao na raiz de estado privada do usuario
# (es.raiz_estado). Nunca o tempdir compartilhado nem o repositorio do usuario.
#
# `SessionStart` NAO passa por dedup de proposito: ele dispara poucas vezes
# por sessao e cada disparo (startup/resume/clear/compact) segue um reset de
# contexto -- suprimir ali apagaria a injecao justamente quando ela e mais
# necessaria.
_STATE_DIRNAME = "tab_pendencias_hook_state"
_STATE_TTL_SECONDS = 7 * 24 * 3600
_STATE_MAX_FILES = 200


def _raiz_estado(criar):
    """Raiz de estado (es.raiz_estado); None se ausente e criar=False."""
    return es.raiz_estado(_STATE_DIRNAME, criar=criar)


def session_state_path(session_id):
    """Nome do arquivo de estado de uma sessao (dentro da raiz de estado), ou None.

    O `session_id` vem do harness (texto arbitrario): vira digest hex, o que
    elimina travessia de caminho e caractere invalido em qualquer SO.
    """
    if session_id is None:
        return None
    # o harness manda texto, mas payload corrompido pode mandar qualquer
    # tipo JSON -- normaliza sem levantar.
    sid = session_id if isinstance(session_id, str) else str(session_id)
    sid = sid.strip()
    if not sid:
        return None
    digest = hashlib.sha256(sid.encode("utf-8")).hexdigest()[:32]
    return digest + ".json"


def prune_state_dir(now_ts=None):
    """Remove estado velho: por idade (TTL) e por teto de arquivos.

    Mantem o diretorio limitado sem crescer sem fim. Recusa atravessa para o
    chamador (que a trata como 'sem dedupe nesta vez').
    """
    if now_ts is None:
        now_ts = time.time()
    raiz = _raiz_estado(criar=False)
    if raiz is None:
        return
    try:
        vivos = []
        for entrada in es.listar(raiz, "") or []:
            if entrada.tipo != "arquivo" or not entrada.nome.endswith(".json"):
                continue
            info = es.info(raiz, entrada.nome)
            if info is None:
                continue
            if (now_ts - info.mtime) > _STATE_TTL_SECONDS:
                es.remover(raiz, entrada.nome)
                continue
            vivos.append((info.mtime, entrada.nome))
        if len(vivos) > _STATE_MAX_FILES:
            vivos.sort()
            for _, nome in vivos[: len(vivos) - _STATE_MAX_FILES]:
                es.remover(raiz, nome)
    finally:
        raiz.fechar()


def _signal_fingerprint(signal):
    """Identidade do FATO, nao so do sinal: id + reasons.

    Se as reasons mudarem (inbox_files=1 -> inbox_files=2), o sinal volta a
    ser emitido -- informacao nova nao pode ser silenciada pelo dedup.
    """
    return "{}|{}".format(signal.id, ",".join(signal.reasons))


def _load_emitted(nome):
    raiz = _raiz_estado(criar=False)
    if raiz is None:
        return set()
    try:
        texto = es.ler_texto(raiz, nome, teto=es.TETOS["estado"])
    finally:
        raiz.fechar()
    if texto is None:
        return set()
    try:
        data = json.loads(texto)
    except ValueError:
        return set()
    if isinstance(data, dict):
        vistos = data.get("emitted")
        if isinstance(vistos, list):
            return {v for v in vistos if isinstance(v, str)}
    return set()


def _save_emitted(nome, vistos, now_ts=None):
    """Substituicao conferida dentro da raiz de estado (sem seguir link). Recusa
    e erro de E/S atravessam para dedupe_for_session."""
    raiz = _raiz_estado(criar=True)
    if raiz is None:
        return
    payload = {"emitted": sorted(vistos), "updated_ts": now_ts or time.time()}
    try:
        es.substituir(raiz, nome, json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    finally:
        raiz.fechar()


def dedupe_for_session(report, event, session_id, now_ts=None):
    """Suprime sinal ja emitido nesta sessao, so no evento por-turno.

    Fail-open: Recusa ou erro de IO devolve o relatorio intacto (emitir de
    novo e melhor que engolir um sinal por causa de disco). A recusa vai para
    stderr, nunca exit != 0.
    """
    if SS.normalize_event(event) != SS.EVENT_USER_PROMPT_SUBMIT:
        return report
    nome = session_state_path(session_id)
    if not nome:
        return report
    try:
        vistos = _load_emitted(nome)
        ativos = [s for s in report.signals if s.active]
        novos = [s for s in ativos if _signal_fingerprint(s) not in vistos]
        if ativos:
            _save_emitted(nome, vistos | {_signal_fingerprint(s) for s in ativos},
                          now_ts=now_ts)
            prune_state_dir(now_ts=now_ts)
        # identidade (`is`), nao igualdade: dois Signal com mesmo conteudo
        # nao podem se confundir na filtragem.
        mantidos = [s for s in report.signals if any(s is n for n in novos)]
        return SS.SignalReport(
            signals=mantidos,
            metrics=dict(report.metrics),
            root=report.root,
            now=report.now,
        )
    except es.Recusa as exc:
        sys.stderr.write(f"tab_pendencias: estado de dedupe recusado: {exc.mensagem()}\n")
        return report
    except Exception:
        return report


def build_hook_output(report, event=None):
    """Monta o JSON de resposta. Sempre continue=true.

    Formato oficial de hooks (code.claude.com/docs/en/hooks): o contexto vai
    DENTRO de `hookSpecificOutput`, junto de `hookEventName` com o nome do
    evento. Nada de `additionalContext` no topo: la o campo nao e lido.

    Um sinal sai UMA vez (CONS-R3). A linha de prosa de `format_human` ja
    comeca pelo ID do sinal (`TAB_X: texto (motivos)`), entao ela carrega a
    mesma informacao da linha maquina de `format_machine`. Emitir as duas
    repetia o sinal na mesma mensagem. `format_machine` continua existindo
    para o CLI (`todo_health.py`), que nao passa por este adaptador.
    """
    out = {"continue": True}
    human = SS.format_human(report)
    if human:
        out["hookSpecificOutput"] = {
            "hookEventName": SS.normalize_event(event),
            "additionalContext": human,
        }
    return out


def _saida_recusa(exc, event):
    """Nota curta e factual para uma recusa do modulo (nunca o alvo do link)."""
    return {
        "continue": True,
        "hookSpecificOutput": {
            "hookEventName": SS.normalize_event(event),
            "additionalContext": (f"tab_pendencias: {exc.rel} recusado ({exc.motivo}); "
                                  "sinais deste repo suspensos nesta sessao."),
        },
    }


def run_hook(stdin_text=None, now=None, now_ts=None, cfg=None):
    """Nucleo testavel. Nunca levanta; devolve o dict de saida.

    Ordem: coleta (motor) -> roteia por `hook_event_name` (motor) ->
    dedup por sessao (so no evento por-turno) -> formata.
    """
    event = None
    try:
        data = parse_hook_stdin(stdin_text)
        root = data.get("cwd") or os.getcwd()
        event = data.get("hook_event_name")
        session_id = data.get("session_id")
        report = SS.collect_signals(root, now=now, cfg=cfg, now_ts=now_ts)
        report = SS.signals_for_event(report, event)
        report = dedupe_for_session(report, event, session_id, now_ts=now_ts)
        return build_hook_output(report, event)
    except es.Recusa as exc:
        return _saida_recusa(exc, event)
    except Exception:
        return {"continue": True}


def main(argv=None):
    try:
        raw = sys.stdin.read()
    except Exception:
        raw = ""
    try:
        out = run_hook(raw)
    except es.Recusa as exc:  # run_hook ja devolve a nota; ponto de entrada (6.1)
        out = _saida_recusa(exc, None)
    # ensure_ascii (padrao): a saida e ASCII, portanto cabe em qualquer code
    # page do pipe. Com ensure_ascii=False, o Windows (cp1252) levantava
    # UnicodeEncodeError com ⏳/🔍 e o fail-open deixava o hook mudo (CONS-R11).
    try:
        sys.stdout.write(json.dumps(out))
        sys.stdout.write("\n")
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

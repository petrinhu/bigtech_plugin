#!/usr/bin/env python3
"""
tab_pendencias_reminder.py

Hook do plugin para a tabela de pendencias (TODO.md). Depois da CONS-14 ele
tem so os dois gatilhos que o produto `tab_pendencias` nao cobre:

SessionStart:
  - carimba o inicio da sessao (por session_id, em diretorio privado do
    usuario, nunca no tempdir compartilhado), para o gatilho 4.

UserPromptSubmit:
  - TEMPO DE SESSAO: se a sessao atual passou de `horas_sessao` e o projeto e
    elegivel (.bigtech-porte + TODO.md), da um nudge de higiene (1x por sessao).

CRIAR (TODO.md ausente) e STALENESS (defasagem da tabela) sao do produto
standalone, que o plugin registra em hooks.json (skills/tab_pendencias/tools/
hooks/tab_pendencias_reminder.py). Ter os dois emissores aqui duplicaria a
mensagem, por isso este arquivo nao emite CRIAR nem STALENESS.

Config opcional `.tab-staleness.json` na raiz: {"off": true} desliga o
gatilho 4. Defaults: horas_sessao 2.

Toda E/S passa pelo modulo es_confinada (SEC-ES1): o estado vive na raiz
`bigtech_tab_sessao` (XDG_RUNTIME_DIR ou ~/.cache, modo 0700, dono do usuario) e
o repo e lido pela raiz worktree. Link, FIFO ou arquivo grande viram recusa:
nada e lido nem gravado nesse caminho, e o hook avisa em additionalContext.

A skill /bigtech:tab_pendencias so e iniciada pela THREAD PRINCIPAL (agents nao
tem a ferramenta Skill). Este hook apenas lembra; nunca reordena a tabela.

Saida: JSON com hookSpecificOutput.additionalContext quando dispara; nada caso
contrario. Fail-open: nunca bloqueia (exit 0 sempre). Modulo de E/S ausente:
hook inerte, com aviso em additionalContext.
"""
import json
import os
import re
import sys
import time

PORTE_MARKER = ".bigtech-porte"
TODO_FILE = "TODO.md"
CONFIG_FILE = ".tab-staleness.json"
STATE_DIRNAME = "bigtech_tab_sessao"  # diferente de tab_pendencias_hook_state (skill)
STATE_PREFIX = "claude-tab-sess-"
STATE_TTL_S = 24 * 3600  # limpeza de carimbos de sessao velhos

DEFAULTS = {"off": False, "horas_sessao": 2}

MODO_ENV = "BIGTECH_TAB_REMINDER"

# Modulo de E/S confinada (SEC-ES1). O hook fica em hooks/; o modulo, em
# skills/tab_pendencias/tools/ (caminho relativo a este arquivo, nunca ao cwd).
_TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "skills", "tab_pendencias", "tools")
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)
try:
    import es_confinada as es
    import git_cru
    _ES_OK = True
except ImportError:
    _ES_OK = False


def modo_operacao():
    """auto (default) | full | off (nao emite nada deste hook)."""
    v = (os.environ.get(MODO_ENV) or "auto").strip().lower()
    return v if v in ("auto", "full", "off") else "auto"


def _fechar(r):
    r.worktree.fechar()
    r.gitdir.fechar()
    r.commondir.fechar()


def _nota_recusa(exc):
    """additionalContext curto e factual para uma recusa (nunca o alvo do link)."""
    return (f"tab_pendencias: {exc.rel} recusado ({exc.motivo}); sinais deste repo "
            "suspensos nesta sessao.")


# ----------------------------- config ---------------------------------------

def carregar_config(raiz):
    """Defaults + merge raso do .tab-staleness.json (tolerante a lixo).

    Repo ausente ou nao verificavel: defaults (o hook nao tem repo para ler).
    Arquivo recusado (link, FIFO, grande, sem permissao): es.Recusa atravessa e
    avaliar_userprompt devolve a nota; o arquivo nunca e lido por fora da raiz."""
    cfg = dict(DEFAULTS)
    try:
        r = git_cru.raizes(raiz)
    except git_cru.GitCruErro:
        return cfg
    try:
        texto = es.ler_texto(r.worktree, CONFIG_FILE, teto=es.TETOS["config"])
    finally:
        _fechar(r)
    if texto is None:
        return cfg
    try:
        bruto = json.loads(texto)
    except ValueError:
        return cfg
    if isinstance(bruto, dict):
        for k in DEFAULTS:
            if k in bruto:
                cfg[k] = bruto[k]
    return cfg


# --------------------------- tempo de sessao --------------------------------

def _raiz_estado(criar):
    """Raiz de estado do carimbo (es.raiz_estado): None se ausente e criar=False."""
    return es.raiz_estado(STATE_DIRNAME, criar=criar)


def nome_sessao(session_id):
    """Nome do carimbo da sessao dentro da raiz de estado, ou None sem session_id."""
    sid = re.sub(r"[^A-Za-z0-9_-]", "", str(session_id or ""))[:128]
    if not sid:
        return None
    return f"{STATE_PREFIX}{sid}.json"


def caminho_sessao(session_id):
    """Nome do carimbo (antes era o caminho; o caminho agora e da raiz confinada)."""
    return nome_sessao(session_id)


def carimbar_sessao(session_id, agora):
    """Grava {start, avisado:false} 1x por sessao (nao sobrescreve start).
    Recusa da raiz de estado atravessa (o chamador decide o aviso)."""
    nome = nome_sessao(session_id)
    if not nome:
        return
    raiz = _raiz_estado(criar=True)
    if raiz is None:
        return
    try:
        es.criar_exclusivo(raiz, nome,
                           json.dumps({"start": agora, "avisado": False}).encode("utf-8"))
    finally:
        raiz.fechar()


def ler_sessao(session_id):
    nome = nome_sessao(session_id)
    if not nome:
        return None
    raiz = _raiz_estado(criar=False)
    if raiz is None:
        return None
    try:
        texto = es.ler_texto(raiz, nome, teto=es.TETOS["estado"])
    finally:
        raiz.fechar()
    if texto is None:
        return None
    try:
        d = json.loads(texto)
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def _marcar_avisado(session_id):
    nome = nome_sessao(session_id)
    d = ler_sessao(session_id)
    if not nome or d is None:
        return
    d["avisado"] = True
    raiz = _raiz_estado(criar=False)
    if raiz is None:
        return
    try:
        es.substituir(raiz, nome, json.dumps(d).encode("utf-8"))
    finally:
        raiz.fechar()


def limpar_sessoes_antigas(agora):
    """Remove carimbos velhos, so arquivos regulares da raiz de estado (link,
    FIFO e pasta sao ignorados pela classe do listar; nunca saem da raiz)."""
    raiz = _raiz_estado(criar=False)
    if raiz is None:
        return
    try:
        entradas = es.listar(raiz, "") or []
        for e in entradas:
            if e.tipo != "arquivo" or not e.nome.startswith(STATE_PREFIX):
                continue
            info = es.info(raiz, e.nome)
            if info is not None and agora - info.mtime > STATE_TTL_S:
                es.remover(raiz, e.nome)
    finally:
        raiz.fechar()


# ------------------------------ elegibilidade -------------------------------

def _cwd(data):
    cwd = (data.get("cwd") or os.getcwd() or "").strip()
    return cwd or None


def _tem(raiz, nome):
    """O arquivo `nome` existe como arquivo regular na worktree de `raiz`.
    Sem repo ou repo nao verificavel: False (o hook fica inerte)."""
    try:
        r = git_cru.raizes(raiz)
    except git_cru.SemRepositorio:
        return False
    # Repo que existe e nao se verifica (B-3) levanta GitCruErro: avaliar_userprompt
    # transforma em nota factual, nunca em silencio.
    try:
        return es.tipo(r.worktree, nome) == "arquivo"
    finally:
        _fechar(r)


# ------------------------------ avaliadores ---------------------------------

def avaliar_userprompt(data, agora):
    """Gatilho 4 (tempo de sessao). O produto nao tem essa nocao."""
    if modo_operacao() == "off":
        return None
    session_id = data.get("session_id")
    estado = ler_sessao(session_id)
    if estado is None or estado.get("avisado"):
        return None
    raiz = _cwd(data)
    if not raiz:
        return None
    try:
        if not _tem(raiz, PORTE_MARKER) or not _tem(raiz, TODO_FILE):
            return None
    except git_cru.GitCruErro as exc:
        return (f"tab_pendencias: repositorio nao verificavel ({exc}); sinais "
                "deste repo suspensos nesta sessao.")
    try:
        cfg = carregar_config(raiz)
    except es.Recusa as exc:
        return _nota_recusa(exc)
    if cfg.get("off"):
        return None
    try:
        start = float(estado.get("start"))
    except (TypeError, ValueError):
        return None
    horas = (agora - start) / 3600.0
    if horas <= float(cfg.get("horas_sessao", DEFAULTS["horas_sessao"])):
        return None
    _marcar_avisado(session_id)
    return (
        "[tab_pendencias] Table hygiene reminder (once per session, with TODO.md "
        "present): in the Status column, in the commit that closes the item and "
        "citing its ID, mark what has already been delivered as the pending "
        "verification value, never the done value directly. Reordering is the "
        "user's decision: use /bigtech:tab_pendencias --reorder when the priority "
        "changes (new dependency, non-empty INBOX, urgency). Single notice per session."
    )


# --------------------------------- main -------------------------------------

def _emitir(event, msg):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": event,
            "additionalContext": msg,
        }
    }))


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    if not isinstance(data, dict):
        return 0
    if not _ES_OK:
        # Sem o modulo de E/S nada e lido nem gravado: o hook fica inerte, e a
        # falha de instalacao chega ao modelo (stderr com exit 0 nao chega).
        _emitir(data.get("hook_event_name") or "SessionStart",
                "tab_pendencias: modulo de E/S ausente; hook inativo.")
        return 0

    agora = time.time()
    event = data.get("hook_event_name") or "SessionStart"

    msg = None
    try:
        if event == "UserPromptSubmit":
            msg = avaliar_userprompt(data, agora)
        else:
            carimbar_sessao(data.get("session_id"), agora)
            limpar_sessoes_antigas(agora)
    except es.Recusa as exc:
        if event == "UserPromptSubmit":
            # UserPromptSubmit: so stderr, para nao repetir a nota a cada prompt.
            print(f"tab_pendencias: {exc.mensagem()}", file=sys.stderr)
        else:
            msg = _nota_recusa(exc)
    except Exception:
        return 0

    if msg:
        _emitir(event, msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())

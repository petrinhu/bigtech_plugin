"""Gramatica do comando /autopilot e prova de origem por texto (flag-v2 11.2).

Autoridade: so o prompt BRUTO conta. A forma do comando precisa abrir o prompt
(ancora), o texto precisa ser ASCII e nao pode trazer envelope de harness
(relatorio de subagente, notificacao de tarefa, evento de canal, mensagem de
outra sessao, lembrete de sistema). Quem chama nao usa o texto limpo para
decidir: `sem_envelope` existe so para mostrar o texto na nota.

Stdlib pura, sem efeitos colaterais na importacao, roda em qualquer plataforma.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

import autopilot_flag as flag

FORMAS = ("/autopilot", "/bigtech:autopilot")

# Flag digitada -> acao canonica. `--awake` e alias de `--wake` (flag-v2 8).
FLAGS: dict[str, str] = {
    "--on": "on",
    "--off": "off",
    "--sleep": "sleep",
    "--wake": "wake",
    "--awake": "wake",
    "--yolo": "yolo",
    "--status": "status",
}

# Marcadores de envelope: tags que o harness usa para embrulhar texto que nao
# foi digitado pelo lider. Busca sem diferenciar maiuscula/minuscula.
ENVELOPES = (
    "system-reminder",
    "task-notification",
    "channel",
    "teammate-message",
    "cross-session-message",
    "command-message",
    "command-name",
    "command-args",
    "local-command-stdout",
    "subagent-report",
)

_ZERO_LARGURA = dict.fromkeys(map(ord, "\u200b‌‍⁠﻿­"), None)
_RE_FORMA_NORMALIZADA = re.compile(r"/\s*(?:bigtech\s*:\s*)?autopilot")
_RE_ENVELOPE = re.compile(
    r"<\s*/?\s*(" + "|".join(re.escape(e) for e in ENVELOPES) + r")\b[^>]*>",
    re.IGNORECASE,
)
_RE_BLOCO_ENVELOPE = re.compile(
    r"<\s*(" + "|".join(re.escape(e) for e in ENVELOPES) + r")\b[^>]*>.*?<\s*/\s*\1\s*>",
    re.IGNORECASE | re.DOTALL,
)


@dataclass(frozen=True)
class Comando:
    """Ordem digitada, ja validada. `acoes` e o conjunto canonico (sem alias)."""

    forma: str
    acoes: frozenset[str]
    sem_argumento: bool
    ordem_verbatim: str


@dataclass(frozen=True)
class Recusa:
    """Comando reconhecido, mas recusado. Nada e gravado. `codigo` e fechado."""

    codigo: str
    motivo: str


def _normaliza(texto: str) -> str:
    """NFKC, sem largura zero, minusculo: so para achar a forma, nunca para decidir."""
    return unicodedata.normalize("NFKC", texto).translate(_ZERO_LARGURA).casefold()


RE_TENTATIVA_NO_INICIO = re.compile(r"\s*[/\uff0f]\s*(?:bigtech\s*:\s*)?autopilot", re.IGNORECASE)


def forma_presente(bruto: str) -> bool:
    """Ha alguma forma do comando no texto, mesmo fora da ancora ou disfarçada?"""
    return _RE_FORMA_NORMALIZADA.search(_normaliza(bruto)) is not None


def marcadores_envelope(bruto: str) -> tuple[str, ...]:
    return tuple(sorted({m.group(1).lower() for m in _RE_ENVELOPE.finditer(bruto)}))


def sem_envelope(bruto: str) -> str:
    """Tira os blocos de envelope para exibir o texto. Nunca toca no comando nem nos argumentos."""
    return _RE_BLOCO_ENVELOPE.sub("", bruto).strip()


def _recusa(codigo: str, motivo: str) -> Recusa:
    return Recusa(codigo=codigo, motivo=motivo)


MOTIVOS_ESCRITOR = {
    "ORDEM_INVALIDA": "comando fora da gramatica estrita; confira a forma e as flags",
    "ENVELOPE": "prompt traz envelope do harness ou quebra de linha; so o comando digitado vale",
}


def interpreta(bruto: str) -> Comando | Recusa | None:
    """Devolve Comando (aceito), Recusa (forma presente, mas invalida) ou None (nao e comando).

    Uma so gramatica: a do escritor (`autopilot_flag._gramatica`). Aqui so se traduz o resultado
    para a nota. Quem aceita a ordem e o escritor; esta funcao nunca aceita mais que ele.
    """
    if not forma_presente(bruto):
        return None
    if marcadores_envelope(bruto):
        return _recusa("ENVELOPE", "prompt traz envelope do harness; so o comando digitado vale")
    comando = next((f for f in FORMAS if bruto.startswith(f)), None)
    if comando is None:
        # R3-10: forma exata apos espacos, ou forma no meio do texto, e silencio (sem nota, sem eco).
        # Tentativa malformada no inicio (caixa, sufixo, barra larga) e recusa visivel.
        if bruto.lstrip().startswith(FORMAS) or not RE_TENTATIVA_NO_INICIO.match(bruto):
            return None
        return _recusa("ANCORAGEM", "o comando precisa abrir o prompt, sem texto antes")
    try:
        _corpo, tokens = flag._gramatica(bruto, comando)
    except flag._Recusa as erro:
        return _recusa(erro.codigo, MOTIVOS_ESCRITOR.get(erro.codigo, "comando recusado pela gramatica"))
    acoes = frozenset(FLAGS[t] for t in tokens) if tokens else frozenset({"status"})
    return Comando(forma=comando, acoes=acoes, sem_argumento=not tokens,
                   ordem_verbatim=bruto.removesuffix("\n"))

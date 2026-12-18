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
_RE_ANCORA = re.compile(r"(/autopilot|/bigtech:autopilot)(?=[ \t\r\n]|$)")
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


def interpreta(bruto: str) -> Comando | Recusa | None:
    """Devolve Comando (aceito), Recusa (forma presente, mas invalida) ou None (nao e comando).

    A ordem dos testes importa: envelope antes de ASCII, ASCII antes da ancora.
    """
    if not forma_presente(bruto):
        return None
    if marcadores_envelope(bruto):
        return _recusa("ENVELOPE", "prompt traz envelope do harness; so o comando digitado vale")
    if not bruto.isascii():
        return _recusa("NAO_ASCII", "o comando tem caractere fora do ASCII; digite-o de novo")
    ancora = _RE_ANCORA.match(bruto)
    if ancora is None:
        return _recusa("ANCORAGEM", "o comando precisa abrir o prompt, sem texto antes")
    resto = bruto[ancora.end():]
    corpo = resto.rstrip(" \t\r\n")
    if "\r" in corpo or "\n" in corpo:
        return _recusa("LIXO", "ha linhas extras depois do comando")
    tokens = corpo.split()
    vistos: list[str] = []
    for token in tokens:
        if token not in FLAGS:
            if token.startswith("-"):
                return _recusa("FLAG_DESCONHECIDA", f"flag desconhecida: {token}")
            return _recusa("LIXO", f"texto depois do comando: {token}")
        acao = FLAGS[token]
        if acao in vistos:
            return _recusa("FLAG_REPETIDA", f"flag repetida: {token}")
        vistos.append(acao)
    acoes = frozenset(vistos)
    if "off" in acoes:
        return Comando(forma=ancora.group(1), acoes=acoes, sem_argumento=False,
                       ordem_verbatim=bruto.rstrip(" \t\r\n"))
    if "status" in acoes and len(acoes) > 1:
        return _recusa("COMBINACAO_PROIBIDA", "--status nao combina com outras flags")
    if "sleep" in acoes and "yolo" in acoes:
        return _recusa("COMBINACAO_PROIBIDA", "sono e yolo nao coexistem")
    if "sleep" in acoes and "wake" in acoes:
        return _recusa("COMBINACAO_PROIBIDA", "--sleep e --wake se contradizem")
    if not tokens:
        return Comando(forma=ancora.group(1), acoes=frozenset({"status"}), sem_argumento=True,
                       ordem_verbatim=bruto.rstrip(" \t\r\n"))
    return Comando(forma=ancora.group(1), acoes=acoes, sem_argumento=False,
                   ordem_verbatim=bruto.rstrip(" \t\r\n"))

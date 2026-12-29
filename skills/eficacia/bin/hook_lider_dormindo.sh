#!/usr/bin/env bash
# hook_lider_dormindo.sh - PreToolUse para AskUserQuestion enquanto o lider dorme.
# O lider dorme so com a bandeira v2 valida do autopilot para o projeto do cwd, lida por
# skills/autopilot/bin/estado.py (AP-4b; o marcador antigo lider_dormindo nao e mais lido).
# Nesse estado: nega a pergunta, grava a pergunta barrada em <estado>/fila.md com a raiz do
# projeto (flock, varias sessoes ao mesmo tempo) e manda o agente seguir sem o lider.
# Sem janela valida, ou com falha do leitor: silencio, saida 0 (fail-open).
# Le <config do Claude>/sessions/*.json (so nome e cwd da sessao) para identificar a sessao.
# fila.md fica em modo 600 (escreve_fila.py, sem seguir symlink, sob o flock do .fila.lock). Symlink
# ou falha de escrita: a entrada nao e gravada e ha aviso curto em stderr (fail-closed). Texto das
# perguntas e gravado como esta (fora do escopo de OT-B2).
set -euo pipefail

# XDG_STATE_HOME: so caminho absoluto; um relativo cai no padrao com aviso (AP4B-09).
XSH="${XDG_STATE_HOME:-}"
case "$XSH" in
  /*) ;;
  "") XSH="$HOME/.local/state" ;;
  *) printf 'eficacia: XDG_STATE_HOME nao e absoluto; uso %s/.local/state\n' "$HOME" >&2; XSH="$HOME/.local/state" ;;
esac
STATE_DIR="$XSH/bigtech-eficacia"
SESS_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/sessions"

# Le o JSON do evento uma vez (stdin).
IN="$(cat || true)"
LIMPA="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/limpa_texto.py"
ESTADO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../autopilot/bin/estado.py"

# Portao (AP-4b): DORMINDO<TAB><raiz> so com a bandeira v2 valida, on ou yolo, dormindo e janela
# aberta. Qualquer outro veredito, ou falha do leitor, sai calado (fail-open).
# Sem timeout(1): ele pode faltar (macOS mais antigo). O limite e o timeout do hooks.json (5 s).
GATE="$(printf '%s' "$IN" | python3 -I "$ESTADO" --evento || true)"
RAIZ=""
if [[ "$GATE" == DORMINDO$'\t'* ]]; then RAIZ="${GATE#DORMINDO$'\t'}"; fi
if [ -z "$RAIZ" ]; then
  exit 0
fi

# Bloco de texto da fila, montado por python3 -I (uma chamada). Nome da sessao:
# casa pelo session_id e, se nao achar, pelo cwd do JSON de entrada. A raiz do projeto vai
# na linha "- PROJETO:", que entregar --projeto usa para filtrar.
PY_FILA='
import glob, json, os, sys, time
sess_dir = sys.argv[1]
raiz = sys.argv[2]
try:
    data = json.loads(sys.stdin.read() or "{}")
except ValueError:
    data = {}
sid = str(data.get("session_id") or "")
cwd = str(data.get("cwd") or "")
sessoes = []
for p in sorted(glob.glob(os.path.join(sess_dir, "*.json"))):
    try:
        with open(p, encoding="utf-8") as f:
            sessoes.append(json.load(f))
    except (OSError, ValueError):
        continue
nome = "desconhecida"
achou = None
if sid:
    achou = next((d for d in sessoes if str(d.get("sessionId") or "") == sid), None)
if achou is None and cwd:
    achou = next((d for d in sessoes if str(d.get("cwd") or "") == cwd), None)
if achou is not None:
    nome = str(achou.get("name") or "desconhecida")
def lim(v):
    return " ".join(str(v).split())
ti = data.get("tool_input") or {}
perguntas = ti.get("questions") or []
out = ["## %s - sessao: %s" % (time.strftime("%Y-%m-%d %H:%M"), lim(nome)), "- PROJETO: " + raiz]
for q in perguntas:
    if not isinstance(q, dict):
        continue
    out.append("- PERGUNTA: " + lim(q.get("question") or "(sem texto)"))
    for op in q.get("options") or []:
        if isinstance(op, dict):
            linha = "  - opcao: " + lim(op.get("label") or "")
            if op.get("description"):
                linha += " - " + lim(op.get("description"))
            out.append(linha)
if not perguntas:
    out.append("- PERGUNTA: (tool_input sem perguntas)")
print("\n".join(out))
'

ESCREVE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/escreve_fila.py"
BLOCO="$(printf '%s' "$IN" | python3 -I -c "$PY_FILA" "$SESS_DIR" "$RAIZ" 2>/dev/null | python3 -I "$LIMPA" || true)"

falha() { printf 'eficacia: %s; entrada da pergunta nao gravada\n' "$1" >&2; }

if [ -n "$BLOCO" ]; then
  if ! (
    umask 077
    mkdir -p "$STATE_DIR" || { falha "nao consegui criar a pasta de estado"; exit 1; }
    printf '%s\n\n' "$BLOCO" | python3 -I "$ESCREVE" "$STATE_DIR/fila.md" || { falha "escrita em fila.md recusada"; exit 1; }
  ); then
    :
  fi
fi

printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"leader asleep: if it is a technical doubt, call the C-level of the domain through the Agent tool and record the decision in the decision log of the project (autopilot protocol, section 6); if it is a decision only the leader makes (blocked commit, permission, law, spending, irreversible, merge, tag, deploy), it is already in the queue: switch work"}}'
exit 0

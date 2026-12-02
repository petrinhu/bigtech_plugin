#!/usr/bin/env bash
# hook_lider_dormindo.sh - PreToolUse para AskUserQuestion enquanto o lider dorme.
# Com a bandeira lider_dormindo (criada por `vigia.sh dormir`): nega a pergunta, grava
# a pergunta barrada em <estado>/fila.md (flock, varias sessoes ao mesmo tempo) e manda
# o agente seguir sem o lider. Sem a bandeira: silencio, saida 0.
# Le <config do Claude>/sessions/*.json (so nome e cwd da sessao) para identificar a sessao.
# fila.md fica em modo 600 (umask 077 e chmod 600 sob o flock). Symlink ou chmod que falha:
# a entrada nao e gravada e ha aviso de uma linha em stderr (fail-closed). Texto das
# perguntas e gravado como esta (fora do escopo de OT-B2).
set -euo pipefail

STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia"
SESS_DIR="$HOME/.claude/sessions"

# Le o JSON do evento uma vez (stdin).
IN="$(cat || true)"
LIMPA="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/limpa_texto.py"

if [ ! -e "$STATE_DIR/lider_dormindo" ]; then
  exit 0
fi

# Bloco de texto da fila, montado por python3 -I (uma chamada). Nome da sessao:
# casa pelo session_id e, se nao achar, pelo cwd do JSON de entrada.
PY_FILA='
import glob, json, os, sys, time
sess_dir = sys.argv[1]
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
out = ["## %s - sessao: %s" % (time.strftime("%Y-%m-%d %H:%M"), lim(nome))]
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

BLOCO="$(printf '%s' "$IN" | python3 -I -c "$PY_FILA" "$SESS_DIR" 2>/dev/null | python3 -I "$LIMPA" || true)"

falha() { printf 'eficacia: %s; entrada da pergunta nao gravada\n' "$1" >&2; }

if [ -n "$BLOCO" ]; then
  if ! (
    umask 077
    mkdir -p "$STATE_DIR" || { falha "nao consegui criar a pasta de estado"; exit 1; }
    exec 9>"$STATE_DIR/.fila.lock" || { falha "nao consegui abrir o lock"; exit 1; }
    flock 9 || { falha "flock falhou"; exit 1; }
    if [ -L "$STATE_DIR/fila.md" ]; then falha "fila.md e um symlink"; exit 1; fi
    : >> "$STATE_DIR/fila.md" || { falha "nao consegui abrir fila.md"; exit 1; }
    chmod 600 "$STATE_DIR/fila.md" || { falha "chmod 600 em fila.md falhou"; exit 1; }
    printf '%s\n\n' "$BLOCO" >> "$STATE_DIR/fila.md" || { falha "escrita em fila.md falhou"; exit 1; }
  ); then
    :
  fi
fi

printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"leader asleep: if it is a technical doubt, call the C-level of the domain through the Agent tool and record the decision with vigia.sh registrar; if it is a decision only the leader makes (blocked commit, permission, law, spending, irreversible, merge, tag, deploy), it is already in the queue: switch work"}}'
exit 0

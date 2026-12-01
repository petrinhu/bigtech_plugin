#!/usr/bin/env bash
# hook_fim_turno.sh - Stop: com a bandeira lider_dormindo, a sessao nao para esperando o
# lider. Bloqueia UMA vez (stop_hook_active falso); com stop_hook_active verdadeiro sai 0
# para nao entrar em laco. Sem a bandeira: silencio, saida 0.
# Doc oficial (Stop): stop_hook_active e campo de entrada; saida {"decision":"block","reason":...}.
set -euo pipefail

STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia"
IN="$(cat || true)"

if [ ! -e "$STATE_DIR/lider_dormindo" ]; then
  exit 0
fi

ATIVO="$(printf '%s' "$IN" | python3 -I -c '
import json, sys
try:
    print("1" if json.load(sys.stdin).get("stop_hook_active") is True else "0")
except (ValueError, AttributeError):
    print("0")
' 2>/dev/null || echo 0)"

if [ "$ATIVO" = "1" ]; then
  exit 0
fi

printf '%s\n' '{"decision":"block","reason":"leader asleep: do not stop waiting for the leader. A technical doubt goes to the C-level through the Agent tool; a decision only the leader makes goes to the queue with vigia.sh registrar or is already there. Switch work: an item with no dependency in TODO.md; if it depends on the answer and is reversible, follow the recommendation on a branch without merge; if nothing is left, you may stop."}'
exit 0

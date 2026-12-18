#!/usr/bin/env bash
# hook_fim_turno.sh - Stop: com janela valida do autopilot para o projeto do cwd
# (skills/autopilot/bin/estado.py, AP-4b), a sessao nao para esperando o lider. Bloqueia UMA vez
# (stop_hook_active falso); com stop_hook_active verdadeiro sai 0 para nao entrar em laco.
# Sem janela valida, ou com falha do leitor: silencio, saida 0 (fail-open).
# Doc oficial (Stop): stop_hook_active e campo de entrada; saida {"decision":"block","reason":...}.
set -euo pipefail

IN="$(cat || true)"
ESTADO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../autopilot/bin/estado.py"

# Portao (AP-4b): so DORMINDO<TAB><raiz> bloqueia. Qualquer outro veredito, ou falha, sai calado.
GATE="$(printf '%s' "$IN" | timeout 9 python3 -I "$ESTADO" --evento || true)"
if [[ "$GATE" != DORMINDO$'\t'* ]]; then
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

printf '%s\n' '{"decision":"block","reason":"leader asleep: do not stop waiting for the leader. A technical doubt goes to the C-level through the Agent tool; a decision only the leader makes goes to the queue or is already there; a C-level decision goes to the decision log of the project (autopilot protocol, section 6). Switch work: an item with no dependency in TODO.md; if it depends on the answer and is reversible, follow the recommendation on a branch without merge; if nothing is left, you may stop."}'
exit 0

#!/usr/bin/env bash
# hook_fim_turno.sh - Stop. Duas regras, na ordem:
#  1) (AP-4b) com janela valida do autopilot para o projeto do cwd, a sessao nao para esperando o lider.
#     Bloqueia UMA vez; com stop_hook_active verdadeiro sai 0 para nao entrar em laco.
#  2) (fim de turno, DESLIGADO por padrao) skills/eficacia/bin/fim_turno.py decide se ha trabalho aberto
#     e bloqueia UMA vez. Ligado so por "fim_de_turno": true em ${XDG_CONFIG_HOME:-~/.config}/bigtech/eficacia.json.
# Junto das duas, hooks/agentes_minimo.py (minimo de agentes da sessao, so com /eficacia --agents N): a saida
# e sempre UM so JSON. Com o lider dormindo, os textos se somam; se o minimo bloquear, a regra 2 nao roda.
# Qualquer erro: silencio, saida 0 (fail-open). Doc oficial (Stop): stop_hook_active e campo de entrada;
# saida {"decision":"block","reason":...}.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IN="$(cat || true)"
ESTADO="$HERE/../../autopilot/bin/estado.py"
FIM="$HERE/fim_turno.py"
MINIMO="$HERE/../../../hooks/agentes_minimo.py"

# Minimo de agentes: bloqueio, registro (systemMessage) ou nada. Sem a ordem na sessao, nada.
MIN=""
if [ -f "$MINIMO" ]; then
  MIN="$(printf '%s' "$IN" | python3 -I "$MINIMO" 2>/dev/null || true)"
fi

# emite <decisao-ou-vazio>: soma a ela o que o minimo devolveu e imprime um so JSON.
emite() {
  if [ -z "$MIN" ]; then
    [ -z "$1" ] || printf '%s\n' "$1"
  elif [ -z "$1" ]; then
    printf '%s\n' "$MIN"
  else
    python3 -I -c '
import json, sys
base, extra = json.loads(sys.argv[1]), json.loads(sys.argv[2])
if extra.get("decision") == "block":
    base["reason"] = base["reason"] + "\n\n" + extra["reason"]
if "systemMessage" in extra:
    base["systemMessage"] = extra["systemMessage"]
print(json.dumps(base))
' "$1" "$MIN" 2>/dev/null || printf '%s\n' "$1"
  fi
}

# Portao (AP-4b): so DORMINDO<TAB><raiz> bloqueia aqui. Qualquer outro veredito, ou falha, segue para a regra 2.
# Sem timeout(1): ele pode faltar (macOS mais antigo). O limite e o timeout do hooks.json (5 s).
GATE="$(printf '%s' "$IN" | python3 -I "$ESTADO" --evento || true)"
if [[ "$GATE" == DORMINDO$'\t'* ]]; then
  ATIVO="$(printf '%s' "$IN" | python3 -I -c '
import json, sys
try:
    print("1" if json.load(sys.stdin).get("stop_hook_active") is True else "0")
except (ValueError, AttributeError):
    print("0")
' 2>/dev/null || echo 0)"

  if [ "$ATIVO" = "1" ]; then
    emite ""
    exit 0
  fi

  emite '{"decision":"block","reason":"leader asleep: do not stop waiting for the leader. A technical doubt goes to the C-level through the Agent tool; a decision only the leader makes goes to the queue or is already there; a C-level decision goes to the decision log of the project (autopilot protocol, section 6). Switch work: an item with no dependency in TODO.md; if it depends on the answer and is reversible, follow the recommendation on a branch without merge; if nothing is left, you may stop."}'
  exit 0
fi

# Regra 2 (fim de turno): fim_turno.py imprime o bloqueio ou nada; qualquer erro vira nada.
SAIDA=""
if [[ "$MIN" != *'"decision"'* ]] && [ -f "$FIM" ]; then
  # Sem timeout(1), como no portao: o limite e o do hooks.json e o do proprio script.
  SAIDA="$(printf '%s' "$IN" | python3 -I "$FIM" stop 2>/dev/null || true)"
fi
emite "$SAIDA"
exit 0

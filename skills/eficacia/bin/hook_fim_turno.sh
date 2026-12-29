#!/usr/bin/env bash
# hook_fim_turno.sh - Stop. Duas regras, na ordem:
#  1) (AP-4b) com janela valida do autopilot para o projeto do cwd, a sessao nao para esperando o lider.
#     Bloqueia UMA vez; com stop_hook_active verdadeiro sai 0 para nao entrar em laco.
#  2) (fim de turno, DESLIGADO por padrao) skills/eficacia/bin/fim_turno.py decide se ha trabalho aberto
#     e bloqueia UMA vez. Ligado so por "fim_de_turno": true em ${XDG_CONFIG_HOME:-~/.config}/bigtech/eficacia.json.
# Junto das duas, hooks/agentes_minimo.py (minimo de agentes da sessao, so com /eficacia --agents N): a saida
# e sempre UM so JSON. Com o lider dormindo, os textos se somam; se o minimo bloquear, a regra 2 nao roda.
# Por ultimo, com vigia armada nesta sessao, hooks/watchcode_entrega.py (achados do watchcode) entra no mesmo JSON.
# Qualquer erro: silencio, saida 0 (fail-open). Doc oficial (Stop): stop_hook_active e campo de entrada;
# saida {"decision":"block","reason":...}.
set -euo pipefail
SECONDS=0  # prazo ja gasto; zerado porque o bash herda o valor do ambiente

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IN="$(cat || true)"
ESTADO="$HERE/../../autopilot/bin/estado.py"
FIM="$HERE/fim_turno.py"
MINIMO="$HERE/../../../hooks/agentes_minimo.py"
ENTREGA="$HERE/../../../hooks/watchcode_entrega.py"

# Minimo de agentes: bloqueio, registro (systemMessage) ou nada. Sem a ordem na sessao, nada.
MIN=""
if [ -f "$MINIMO" ]; then
  MIN="$(printf '%s' "$IN" | python3 -I "$MINIMO" 2>/dev/null || true)"
fi

# vigia_armada: a sessao tem registro no watchcode? So comandos internos do bash: sem vigia, nenhum processo
# a mais. Raiz e formato do id iguais aos de hooks/watchcode_entrega.py.
RAIZ_VIGIA="${WATCHCODE_STATE_DIR:-${XDG_RUNTIME_DIR:-${HOME:-}/.cache}/watchcode}"
vigia_armada() {
  local LC_ALL=C sid="${CLAUDE_CODE_SESSION_ID:-}" formato='^[A-Za-z0-9_-]{1,128}$'
  [[ "$RAIZ_VIGIA" == /* && "$sid" =~ $formato && -e "$RAIZ_VIGIA/sessions/$sid" ]]
}

# achados: poe em ACHADO a resposta do hook de entrega, ou nada. Roda depois das travas: achado que nao sai se
# repete no evento seguinte, bloqueio perdido nao volta. So comeca com menos de 3 s gastos e morre em 1 s, para
# sobrar tempo de imprimir dentro dos 5 s do hooks.json. Sem timeout(1), nao entrega.
# Roda tambem com stop_hook_active verdadeiro: e quando ele confirma a entrega anterior.
ACHADO=""
achados() {
  local LC_ALL=C fim=0
  vigia_armada && [ "$SECONDS" -lt 3 ] && [ -f "$ENTREGA" ] || return 0
  # O prazo e o tamanho sao do read, em bytes: ele nao espera quem segura o cano. $(...) esperaria, e o timeout do
  # uutils (Ubuntu 26.04) so mata o filho direto. O timeout(1) fica para criar o grupo que o kill abaixo derruba,
  # e para o caso de a cadeia morrer antes; por isso 2 s. O exec faz de $! o pid dele.
  IFS= read -r -t 1 -N 8193 ACHADO < <(
    exec 2>/dev/null
    exec timeout -s KILL 2 python3 -I "$ENTREGA" stop < <(printf '%s' "$IN")
  ) || fim=$?
  # 1 e fim normal da saida; fora disso, prazo ou tamanho estourado, e ainda ha processo
  [ "$fim" -eq 1 ] || kill -KILL -- "-$!" "$!" 2>/dev/null || true
  [ "${#ACHADO}" -le 8192 ] || ACHADO=""  # o contrato e 1500 caracteres; o que foi cortado nao serve
}

# recibo: cria gancho/<sid>.emitido, vazio, sem processo. So depois de o texto do achado sair: o hook de entrega
# so confirma a emissao do Stop com ele. Link, FIFO ou pasta ausente: nao cria, calado, e o achado se repete.
recibo() {
  local pasta="$RAIZ_VIGIA/gancho" arquivo="$RAIZ_VIGIA/gancho/$CLAUDE_CODE_SESSION_ID.emitido"
  [ ! -L "$pasta" ] && [ ! -L "$arquivo" ] && { [ ! -e "$arquivo" ] || [ -f "$arquivo" ]; } || return 0
  umask 077
  { : > "$arquivo"; } 2>/dev/null || true
}

# emite <decisao-ou-vazio>: junta a ela o minimo e o achado, nessa ordem, e imprime um so JSON.
emite() {
  local trava="${1:-$MIN}" junto
  achados
  if [ -z "$ACHADO" ] && { [ -z "$1" ] || [ -z "$MIN" ]; }; then
    [ -z "$trava" ] || printf '%s\n' "$trava"
    return 0
  fi
  # Resposta fora do formato e pulada, sem levar as outras. O achado passa por aqui mesmo sozinho.
  # Na frente do JSON sai "+" se o texto do achado entrou, "-" se nao.
  junto="$(python3 -I -c '
import json, sys
motivos, avisos, com_achado = [], [], False
for posicao, texto in enumerate(sys.argv[1:], 1):
    try:
        resposta = json.loads(texto)
    except (ValueError, RecursionError):
        continue
    if not isinstance(resposta, dict):
        continue
    motivo, aviso = resposta.get("reason"), resposta.get("systemMessage")
    if resposta.get("decision") == "block" and isinstance(motivo, str) and motivo:
        motivos.append(motivo)
        com_achado = posicao == 3
    if isinstance(aviso, str) and aviso:
        avisos.append(aviso)
saida = {"decision": "block", "reason": "\n\n".join(motivos)} if motivos else {}
if avisos:
    saida["systemMessage"] = "\n".join(avisos)
if saida:
    print("+" if com_achado else "-", json.dumps(saida), sep="")
' "$1" "$MIN" "$ACHADO" 2>/dev/null)" || junto="${trava:+-$trava}"
  [ -n "$junto" ] || return 0
  if printf '%s\n' "${junto:1}" && [ "${junto:0:1}" = "+" ]; then recibo; fi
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

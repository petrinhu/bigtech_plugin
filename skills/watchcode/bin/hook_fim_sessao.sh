#!/usr/bin/env bash
# hook_fim_sessao.sh - SessionEnd, so Linux. Tira do watchcode a sessao que termina e, se era a ultima e
# nao ha pin, manda parar o daemon sem esperar. Apaga tambem a marca, o recibo e os achados que sobraram de
# um --off. Sem nada da sessao no disco: silencio, so comandos internos.
# Em /clear e em troca por /resume a sessao segue com outro identificador, sem vigia: sai com 2 e avisa
# no stderr, que neste evento vai so ao usuario. Prazo: o evento da 1,5 s a todos os hooks juntos.
# Morto no meio, sobra no maximo um daemon sem sessao, que o proximo --on adota.
set -u
[[ $OSTYPE == linux* ]] || exit 0

ENTRADA=""; IFS= read -r -d '' -t 0.3 ENTRADA || true
RAIZ="${WATCHCODE_STATE_DIR:-${XDG_RUNTIME_DIR:-${HOME:-}/.cache}/watchcode}"

# A sessao que termina e a do evento; a variavel pode ja ser a da sessao nova.
FORMATO='^[A-Za-z0-9_-]{1,128}$' SID="" DO_EVENTO=""
RE='"session_id"[[:space:]]*:[[:space:]]*"([A-Za-z0-9_-]+)"'
[[ $ENTRADA =~ $RE ]] && DO_EVENTO="${BASH_REMATCH[1]}"
for candidato in "$DO_EVENTO" "${CLAUDE_CODE_SESSION_ID:-}"; do
  [[ $RAIZ == /* && $candidato =~ $FORMATO ]] || continue
  if [[ -e "$RAIZ/sessions/$candidato" || -e "$RAIZ/gancho/$candidato" || -e "$RAIZ/entrega/$candidato.achados" \
      || -e "$RAIZ/entrega/$candidato.entregue" ]]; then SID="$candidato"; break; fi
done
[ -n "$SID" ] || exit 0
ARMADA=nao; [ ! -e "$RAIZ/sessions/$SID" ] || ARMADA=sim

# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh" || exit 0

# A mesma sessao aberta em dois processos: so sai o registro de quem armou.
if [ -n "${CLAUDE_PID:-}" ] && wc_registro_le "$RAIZ/sessions/$SID"; then
  read -r pid inicio <<<"$WC_REG_PROCESSO"
  if [ "$pid" != "$CLAUDE_PID" ] && wc_processo_inicio "$pid" && [ "$WC_INICIO" = "$inicio" ]; then exit 0; fi
fi

wc_gancho_apaga fim "$SID"
# Sem registro, a janela ja foi fechada pelo --off: saem so os achados que ela deixou.
if [ "$ARMADA" = sim ] || [ -e "$RAIZ/entrega/$SID.achados" ] || [ -e "$RAIZ/entrega/$SID.entregue" ]; then
  wc_janela_apaga "$SID" || exit 0
fi
[ "$ARMADA" = sim ] || exit 0

# O daemon so para com a trava do controlador: sem ela, um --on de outra sessao pode estar contando com ele.
# LC_ALL=C: com virgula decimal no locale, o flock recusa "0.3".
if { exec 9>"$RAIZ/controle.lock"; } 2>/dev/null && LC_ALL=C flock -w 0.3 9 2>/dev/null; then
  wc_reap
  if wc_should_stop_daemon "$(wc_count)"; then
    systemctl --user --no-block stop watchcode-daemon.service >/dev/null 2>&1 9>&-
  fi
fi

RE='"reason"[[:space:]]*:[[:space:]]*"(clear|resume)"'
[[ $ENTRADA =~ $RE ]] || exit 0
printf 'watchcode: vigia encerrada; rearme com --on\n' >&2
exit 2

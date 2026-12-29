#!/usr/bin/env bash
# Controlador da skill watchcode.
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=/dev/null
. "$DIR/lib.sh"

UNIT="watchcode-daemon"

wc_daemon_active() { systemctl --user is-active --quiet "$UNIT.service"; }

# _desde <arquivo> <epoch>: o arquivo foi gravado a partir desse instante?
_desde() { [ "$(stat -c %Y "$1" 2>/dev/null || echo 0)" -ge "$2" ]; }

# _segundos <valor> <padrao>: o valor, se for inteiro de 1 a 999; senao o padrao.
_segundos() { if [[ "$1" =~ ^[1-9][0-9]{0,2}$ ]]; then printf '%s\n' "$1"; else printf '%s\n' "$2"; fi; }

# _limpa <texto>: sem caractere de controle (C0, DEL e C1) e com ate 500 bytes, sem partir UTF-8.
_limpa() {
  local -x LC_ALL=C
  local s; s="$(printf '%s' "$1" | tr '\000-\037\177' ' ' | sed 's/\xc2[\x80-\x9f]/ /g')"
  if [ "${#s}" -gt 500 ]; then
    s="${s:0:500}"
    case "$s" in *[$'\x80'-$'\xff']) s="${s%[$'\xc0'-$'\xff']*}" ;; esac
    s="$s..."
  fi
  printf '%s' "$s"
}

# _trava <rotulo>: um comando que muda o estado por vez (protege registro, pin, flag e unidade de
# um on cruzando com off de outra sessao). Fica no descritor 9 ate o script sair. Espera com
# limite; sem a trava, diz "<rotulo>: <motivo>" e devolve 1, sem mudar nada.
_trava() {
  local motivo="" espera; espera="$(_segundos "${WATCHCODE_LOCK_WAIT:-}" 30)"
  if ! wc_init_state; then motivo="diretorio de estado recusado: $(wc_state_dir)"
  elif ! command -v flock >/dev/null 2>&1; then motivo="falta o programa flock (util-linux)"
  elif ! { exec 9>"$(wc_state_dir)/controle.lock"; } 2>/dev/null; then motivo="a trava nao pode ser criada"
  elif ! flock -w "$espera" 9; then motivo="outra sessao esta usando o comando ha mais de ${espera}s; tente de novo"
  fi
  [ -z "$motivo" ] && return 0
  printf '%s: %s\n' "$1" "$(_limpa "$motivo")"; return 1
}

# wc_daemon_start: so devolve 0 com o daemon vivo e armado: sobe um, ou confere o que ja esta
# ativo. Senao derruba o que esta partida subiu, deixa o motivo em WC_MOTIVO e devolve 1.
wc_daemon_start() {
  local saida="" rc=0 subiu=nao flag prazo t0=$EPOCHSECONDS espera
  espera="$(_segundos "${WATCHCODE_ARM_WAIT:-}" 10)"
  flag="$(wc_state_dir)/daemon.armed"
  if ! wc_daemon_active; then
    # 9>&-: o servico nao herda a trava
    saida="$(systemd-run --user --unit="$UNIT" --collect \
      --setenv=WATCHCODE_STATE_DIR="$(wc_state_dir)" \
      --setenv=WATCHCODE_BASELINE_FILE="$(wc_baseline_path)" \
      --setenv=WATCHCODE_INTERVAL="${WATCHCODE_INTERVAL:-120}" \
      "$DIR/watchcode_daemon.sh" 2>&1 9>&-)"; rc=$?
    [ "$rc" -ne 0 ] || subiu=sim
  fi
  WC_MOTIVO="o daemon encerrou logo depois de subir"
  prazo=$((EPOCHSECONDS + espera))
  while wc_daemon_active; do
    # unidade que esta partida nao subiu: vale a flag que ela ja tem
    if [ -f "$flag" ] && { [ "$subiu" = nao ] || _desde "$flag" "$t0"; }; then
      sleep 0.5   # quem morre ao abrir o laco ja gravou a flag: confere de novo
      wc_daemon_active || break
      [ -z "$saida" ] || printf '%s\n' "$saida" >&2
      return 0
    fi
    if (( EPOCHSECONDS >= prazo )); then WC_MOTIVO="o daemon nao confirmou a partida em ${espera}s"; break; fi
    sleep 0.1
  done
  if [ "$rc" -ne 0 ]; then
    WC_MOTIVO="systemd-run falhou (codigo $rc): $saida"
  elif [ "$subiu" = sim ]; then
    wc_daemon_stop
    local detalhe=""
    _desde "$(wc_state_dir)/spin_guard" "$t0" && detalhe="$(cat "$(wc_state_dir)/spin_guard")"
    [ -n "$detalhe" ] || detalhe="$(journalctl --user "_SYSTEMD_USER_UNIT=$UNIT.service" --since "@$t0" -o cat --no-pager -n 3 2>/dev/null)"
    [ -z "$detalhe" ] || WC_MOTIVO="$WC_MOTIVO: $detalhe"
  fi
  return 1
}

wc_daemon_stop() {
  wc_daemon_active && systemctl --user stop "$UNIT.service" >/dev/null 2>&1 || true
  rm -f "$(wc_state_dir)/daemon.armed"
}

_sid() { printf '%s\n' "${CLAUDE_CODE_SESSION_ID:-desconhecida}"; }
_scope() { printf '%s\n' "${WATCHCODE_SCOPE:-$PWD}"; }

# _nao_armou <motivo>: resposta unica de partida que falhou (stdout, codigo 1).
_nao_armou() { printf 'NÃO ARMOU: %s\n' "$(_limpa "$1")"; return 1; }

cmd_on() {
  wc_reap
  local adotou=nao
  wc_daemon_active && [ "$(wc_count)" = "0" ] && ! wc_is_pinned && adotou=sim
  wc_register_session "$(_sid)" "$(_scope)" || { _nao_armou "a sessao nao pode ser registrada"; return 1; }
  wc_daemon_start || { wc_unregister_session "$(_sid)"; _nao_armou "$WC_MOTIVO"; return 1; }
  if [ "$adotou" = "sim" ]; then
    printf 'vigiando (ADOTOU daemon orfao; scope=%s; sessoes: %s)\n' "$(_scope)" "$(wc_count)"
  else
    printf 'vigiando (scope=%s; sessoes: %s)\n' "$(_scope)" "$(wc_count)"
  fi
}

cmd_off() {
  wc_unregister_session "$(_sid)"; wc_reap
  if wc_should_stop_daemon "$(wc_count)"; then
    wc_daemon_stop
    printf 'encerrado (daemon derrubado)\n'
  elif [ "$(wc_count)" = "0" ]; then
    printf 'saiu; daemon PINADO segue vigiando\n'
  else
    printf 'saiu; ainda vigiando por %s sessao(oes)\n' "$(wc_count)"
  fi
}

cmd_pin() {
  wc_daemon_start || { rm -f "$(wc_pin_file)"; _nao_armou "$WC_MOTIVO"; return 1; }
  : > "$(wc_pin_file)" || { _nao_armou "o pin nao pode ser gravado"; return 1; }
  printf 'PINADO (daemon segue vivo mesmo sem sessoes; /bigtech:watchcode unpin para liberar)\n'
}

cmd_unpin() {
  rm -f "$(wc_pin_file)"; wc_reap
  if [ "$(wc_count)" = "0" ]; then
    wc_daemon_stop
    printf 'liberado (unpin); daemon derrubado (ninguem usando)\n'
  else
    printf 'liberado (unpin); ainda vigiando por %s sessao(oes)\n' "$(wc_count)"
  fi
}

cmd_status() {
  wc_reap
  local nf=0; [ -f "$(wc_findings_file)" ] && nf="$(wc -l < "$(wc_findings_file)" | tr -d ' ')"
  local pin=""; wc_is_pinned && pin=" [PINADO]"
  if wc_daemon_active; then
    printf 'VIGIANDO por %s sessao(oes); %s achado(s) acumulado(s)%s\n' "$(wc_count)" "$nf" "$pin"
  else
    printf 'parado%s\n' "$pin"
  fi
}

case "${1:-status}" in
  on) _trava 'NÃO ARMOU' && cmd_on ;;
  off) _trava 'NADA MUDOU' && cmd_off ;;
  pin) _trava 'NÃO ARMOU' && cmd_pin ;;
  unpin) _trava 'NADA MUDOU' && cmd_unpin ;;
  status) cmd_status ;;
  *) printf 'uso: watchcode.sh {on|off|status|pin|unpin}\n' >&2; exit 2 ;;
esac

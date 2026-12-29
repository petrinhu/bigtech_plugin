#!/usr/bin/env bash
# Controlador fino da skill manter_ligado.
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=/dev/null
. "$DIR/lib.sh"
ml_require_linux_systemd || exit $?

UNIT="manter-ligado-guardian"

ml_guardian_active() { systemctl --user is-active --quiet "$UNIT.service"; }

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
  local motivo="" espera; espera="$(_segundos "${MANTER_LOCK_WAIT:-}" 30)"
  if ! ml_init_state; then motivo="diretorio de estado recusado: $(ml_state_dir)"
  elif ! command -v flock >/dev/null 2>&1; then motivo="falta o programa flock (util-linux)"
  elif ! { exec 9>"$(ml_state_dir)/controle.lock"; } 2>/dev/null; then motivo="a trava nao pode ser criada"
  elif ! flock -w "$espera" 9; then motivo="outra sessao esta usando o comando ha mais de ${espera}s; tente de novo"
  fi
  [ -z "$motivo" ] && return 0
  printf '%s: %s\n' "$1" "$(_limpa "$motivo")"; return 1
}

# ml_guardian_start: so devolve 0 com o guardiao vivo e armado: sobe um, ou confere o que ja esta
# ativo. Senao derruba o que esta partida subiu, deixa o motivo em ML_MOTIVO e devolve 1.
ml_guardian_start() {
  local saida="" rc=0 subiu=nao flag prazo t0=$EPOCHSECONDS espera
  espera="$(_segundos "${MANTER_ARM_WAIT:-}" 10)"
  flag="$(ml_state_dir)/guardian.armed"
  if ! ml_guardian_active; then
    # o guardiao usa o mesmo estado e as mesmas fontes que este script
    local v fontes=()
    for v in MANTER_BAT_CAPACITY_FILE MANTER_AC_ONLINE_FILE CLAUDE_CONFIG_DIR; do
      [ -z "${!v:-}" ] || fontes+=("--setenv=$v=${!v}")
    done
    # 9>&-: o servico nao herda a trava
    saida="$(systemd-run --user --unit="$UNIT" --collect \
      --setenv=MANTER_STATE_DIR="$(ml_state_dir)" \
      --setenv=MANTER_WARN_PCT="${MANTER_WARN_PCT:-20}" \
      --setenv=MANTER_SAVE_PCT="${MANTER_SAVE_PCT:-5}" \
      --setenv=MANTER_INTERVAL="${MANTER_INTERVAL:-60}" \
      --setenv=MEMO_HEADLESS="${MEMO_HEADLESS:-0}" "${fontes[@]}" \
      systemd-inhibit --what=sleep:handle-lid-switch \
        --who="manter_ligado" --why="transito com tampa fechada" --mode=block \
        "$DIR/guardiao.sh" 2>&1 9>&-)"; rc=$?
    [ "$rc" -ne 0 ] || subiu=sim
  fi
  ML_MOTIVO="o guardiao encerrou logo depois de subir"
  prazo=$((EPOCHSECONDS + espera))
  while ml_guardian_active; do
    # unidade que esta partida nao subiu: vale a flag que ela ja tem
    if [ -f "$flag" ] && { [ "$subiu" = nao ] || _desde "$flag" "$t0"; }; then
      sleep 0.5   # quem morre ao abrir o laco ja gravou a flag: confere de novo
      ml_guardian_active || break
      [ -z "$saida" ] || printf '%s\n' "$saida" >&2
      return 0
    fi
    if (( EPOCHSECONDS >= prazo )); then ML_MOTIVO="o guardiao nao confirmou a partida em ${espera}s"; break; fi
    sleep 0.1
  done
  if [ "$rc" -ne 0 ]; then
    ML_MOTIVO="systemd-run falhou (codigo $rc): $saida"
  elif [ "$subiu" = sim ]; then
    ml_guardian_stop
    local detalhe
    detalhe="$(journalctl --user "_SYSTEMD_USER_UNIT=$UNIT.service" --since "@$t0" -o cat --no-pager -n 3 2>/dev/null)"
    [ -z "$detalhe" ] || ML_MOTIVO="$ML_MOTIVO: $detalhe"
  fi
  return 1
}

ml_guardian_stop() {
  ml_guardian_active && systemctl --user stop "$UNIT.service" >/dev/null 2>&1 || true
  rm -f "$(ml_state_dir)/guardian.armed"
}

_sid() { printf '%s\n' "${CLAUDE_CODE_SESSION_ID:-desconhecida}"; }
_slug() { printf '%s\n' "$PWD" | sed 's#/#-#g; s#_#-#g'; }

# _nao_armou <motivo>: resposta unica de partida que falhou (stdout, codigo 1).
_nao_armou() { printf 'NÃO ARMOU: %s\n' "$(_limpa "$1")"; return 1; }

_avisa_bateria() {
  ml_battery_readable && return 0
  printf 'aviso: bateria ilegivel (%s): o alerta de %s%% e o salvamento de %s%% nao vao disparar\n' \
    "$(ml_battery_file)" "${MANTER_WARN_PCT:-20}" "${MANTER_SAVE_PCT:-5}"
}

cmd_on() {
  ml_reap
  local sid; sid="$(_sid)"
  ml_register_session "$sid" "$(_slug)" "$(ml_resolve_transcript "$sid" || true)" \
    || { _nao_armou "a sessao nao pode ser registrada"; return 1; }
  ml_guardian_start || { ml_unregister_session "$sid"; _nao_armou "$ML_MOTIVO"; return 1; }
  printf 'armado (sessoes: %s)\n' "$(ml_count)"
  _avisa_bateria
}

cmd_off() {
  ml_unregister_session "$(_sid)"; ml_reap
  if [ "$(ml_count)" = "0" ]; then ml_guardian_stop; printf 'desarmado (guardiao derrubado)\n';
  else printf 'saiu; ainda armado por %s sessao(oes)\n' "$(ml_count)"; fi
}

cmd_status() {
  ml_reap
  if ml_guardian_active; then printf 'ARMADO por %s sessao(oes)\n' "$(ml_count)"; _avisa_bateria;
  else printf 'desarmado\n'; fi
}

cmd_limpar() {
  ml_guardian_stop
  rm -rf "$(ml_snap_dir)" "$(ml_sessions_dir)"
  printf 'faxina concluida: snapshots e registro zerados\n'
}

case "${1:-status}" in
  on) _trava 'NÃO ARMOU' && cmd_on ;;
  off) _trava 'NADA MUDOU' && cmd_off ;;
  limpar) _trava 'NADA MUDOU' && cmd_limpar ;;
  status) cmd_status ;;
  *) printf 'uso: manter_ligado.sh {on|off|status|limpar}\n' >&2; exit 2 ;;
esac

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

_sid() { printf '%s\n' "${CLAUDE_CODE_SESSION_ID:-}"; }
# caminho real: o exe de um coredump nunca traz link simbolico
_scope() { realpath -m -- "${WATCHCODE_SCOPE:-$PWD}"; }
_projetos() {
  local e; e="$(_scope)"; e="${e%/*}"
  realpath -m -- "${WATCHCODE_PROJECTS_ROOT:-${e:-/}}"
}

# _nao_armou <motivo>: resposta unica de partida que falhou (stdout, codigo 1).
_nao_armou() { printf 'NÃO ARMOU: %s\n' "$(_limpa "$1")"; return 1; }

# _recusa_raiz: motivo para nao armar com esta pasta de estado, ou nada. Dono e link simbolico ja foram
# recusados por wc_init_state, na trava. O hook de entrega so le pasta em modo 700.
_recusa_raiz() {
  local r; r="$(wc_state_dir)"
  if [[ $r != /* ]]; then printf 'a pasta de estado tem de ser um caminho absoluto: %s' "$r"
  elif [ "$(stat -c %a "$r" 2>/dev/null)" != 700 ]; then printf 'a pasta de estado precisa estar em modo 700: %s' "$r"
  fi
}

# _recusa_sessao <sid>: motivo para nao armar esta sessao, ou nada. O pedido que trouxe ate aqui ja
# passou pelo hook de entrega, que deixou em gancho/<sid> o PID do Claude que o carregou.
_recusa_sessao() {
  local marca pid=""; marca="$(wc_state_dir)/gancho/$1"
  if ! wc_sid_valido "$1"; then printf 'sem identificador de sessao (CLAUDE_CODE_SESSION_ID)'; return; fi
  [ -f "$marca" ] && [ ! -L "$marca" ] && read -r pid < "$marca"
  [ -n "$pid" ] && [ "$pid" = "${CLAUDE_PID:-}" ] \
    || printf 'esta sessao nao carregou o hook de entrega; reinicie-a ou digite /reload-plugins'
}

# _arma_daemon: devolve 0 so com o daemon vivo, com identidade e batimento. O que armou mas nao os tem
# (versao antiga) ou travou e trocado; o cursor do journal retoma de onde parou. Senao, WC_MOTIVO e 1.
_arma_daemon() {
  wc_vigia_estado
  if [ "$WC_VIGIA" != viva ] && wc_daemon_active && [ -f "$(wc_state_dir)/daemon.armed" ]; then wc_daemon_stop; fi
  wc_daemon_start || return 1
  wc_vigia_estado
  [ "$WC_VIGIA" = viva ] && return 0
  wc_daemon_stop
  WC_MOTIVO="o daemon subiu sem gravar a identidade da vigia"; return 1
}

# _vigia: WC_VIGIA com a regra do hook de entrega, e a unidade do systemd tem de estar ativa.
_vigia() { wc_vigia_estado; wc_daemon_active || WC_VIGIA=parada; }

# _resumo <sid> <codigo de wc_registro_le>: resumo da janela desta sessao. Registro da versao antiga nao
# tem janela: o arquivo que houver e de uma anterior.
_resumo() {
  if [ "$2" = 0 ]; then wc_resumo "$1" "$WC_VIGIA"
  else printf 'SEM COR: sem registro da janela (armada pela versao antiga; rearme com --on)\n'
  fi
}

# _sensor: uma linha se o sensor de processos nao esta medindo; sem ela o verde esconderia a lacuna. Com a
# vigia parada nada e vigiado, e isso ja foi dito.
_sensor() {
  local estado="" motivo=""
  [ "$WC_VIGIA" != parada ] || return 0
  { read -r estado motivo < "$(wc_state_dir)/pids_sensor"; } 2>/dev/null
  [ "$estado" != active ] || return 0
  printf 'SENSOR DE PROCESSOS INATIVO: %s; esgotamento de processos nao e vigiado\n' "${motivo:-estado do sensor nao gravado}"
}

cmd_on() {
  local sid motivo adotou=nao; sid="$(_sid)"
  motivo="$(_recusa_raiz)"; [ -n "$motivo" ] || motivo="$(_recusa_sessao "$sid")"
  [ -z "$motivo" ] || { _nao_armou "$motivo"; return 1; }
  wc_reap
  wc_gancho_apaga on "$sid"   # depois da faxina, que usa a marca para reconhecer sessao retomada
  wc_daemon_active && [ "$(wc_count)" = "0" ] && ! wc_is_pinned && adotou=sim
  wc_janela_abre "$sid" "$(_scope)" "$(_projetos)" "$CLAUDE_PID" || { _nao_armou "a sessao nao pode ser registrada"; return 1; }
  if ! _arma_daemon; then
    [ "$WC_JANELA_ANTIGA" = nao ] || wc_janela_herda "$sid" "$(_scope)" "$(_projetos)" "$WC_HERDADAS" \
      || printf 'aviso: pode faltar achado da versao antiga abaixo\n'
    wc_unregister_session "$sid"
    _nao_armou "$WC_MOTIVO"
    # janela que ja estava aberta: o proximo --on a zera, entao o que ela tinha sai agora
    [ ! -s "$(wc_state_dir)/entrega/$sid.achados" ] || wc_resumo "$sid" parada
    return 1
  fi
  # de novo, agora com o daemon antigo parado: o que ele gravou enquanto era trocado
  if [ "$WC_JANELA_ANTIGA" = sim ] && ! wc_janela_herda "$sid" "$(_scope)" "$(_projetos)" "$WC_HERDADAS"; then
    wc_register_session "$sid" "$(_scope)"   # volta ao registro antigo: nunca verde, e o proximo --on refaz
    _nao_armou "o que a versao antiga gravou nao pode ser lido; repita o --on"; return 1
  fi
  wc_janela_completa "$sid" || printf 'aviso: o que o daemon viu antes desta janela nao pode ser lido\n'
  if [ "$adotou" = "sim" ]; then
    printf 'vigiando (ADOTOU daemon orfao; scope=%s; sessoes: %s)\n' "$(_scope)" "$(wc_count)"
  else
    printf 'vigiando (scope=%s; sessoes: %s)\n' "$(_scope)" "$(wc_count)"
  fi
}

cmd_off() {
  local sid novo; sid="$(_sid)"
  wc_sid_valido "$sid" || { printf 'NADA MUDOU: sem identificador de sessao (CLAUDE_CODE_SESSION_ID)\n'; return 1; }
  _vigia   # antes de parar: depois, toda vigia pareceria parada
  if [ -e "$(wc_sessions_dir)/$sid" ]; then
    wc_registro_le "$(wc_sessions_dir)/$sid"; novo=$?
    wc_unregister_session "$sid"   # antes do resumo: o daemon para de anexar, e o resumo e o final
    _resumo "$sid" "$novo"
    _sensor
  else
    printf 'esta sessao nao estava armada\n'
  fi
  wc_reap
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
  local motivo; motivo="$(_recusa_raiz)"
  [ -z "$motivo" ] || { _nao_armou "$motivo"; return 1; }
  _arma_daemon || { rm -f "$(wc_pin_file)"; _nao_armou "$WC_MOTIVO"; return 1; }
  wc_pin_grava "$(_scope)" "$(_projetos)" || { _nao_armou "o pin nao pode ser gravado"; return 1; }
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
  [ ! -s "$(wc_state_dir)/entrega/pin.lacuna" ] || printf 'ha achado do periodo pinado, sem sessao: sai no proximo --on\n'
}

cmd_status() {
  local sid nf=0 n pin="" trava; sid="$(_sid)"; trava="$(wc_state_dir)/controle.lock"
  # a faxina so roda com a trava livre: no meio de um --on, apagaria o registro que ele esta trocando
  [ ! -f "$trava" ] || ( flock -n 9 && wc_reap ) 9>>"$trava"
  [ -f "$(wc_findings_file)" ] && nf="$(wc -l < "$(wc_findings_file)" | tr -d ' ')"
  wc_is_pinned && pin=" [PINADO]"
  n="$(wc_count)"
  _vigia
  case "$WC_VIGIA" in
    viva) printf 'VIGIANDO por %s sessao(oes); %s achado(s) acumulado(s)%s\n' "$n" "$nf" "$pin" ;;
    atrasada) printf 'VIGIA ATRASADA (batimento velho); %s sessao(oes) registrada(s)%s; --on troca o daemon\n' "$n" "$pin" ;;
    *) if [ "$n" = 0 ] && [ -z "$pin" ]; then printf 'parado\n'
       else printf 'VIGIA PARADA; %s sessao(oes) registrada(s)%s; rearme com --on\n' "$n" "$pin"
       fi ;;
  esac
  _sensor
  if wc_sid_valido "$sid" && [ -e "$(wc_sessions_dir)/$sid" ]; then
    wc_registro_le "$(wc_sessions_dir)/$sid"; _resumo "$sid" "$?"
  elif [ "$WC_VIGIA" != parada ] || [ "$n" != 0 ] || [ -n "$pin" ]; then
    printf 'ESTA SESSAO NAO ESTA ARMADA: nada e vigiado para ela; arme com --on\n'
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

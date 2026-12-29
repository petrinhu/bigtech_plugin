#!/usr/bin/env bash
# shellcheck disable=SC2034,SC2153  # variaveis partilhadas entre lib.sh, daemon e controlador
# Funcoes da skill watchcode. Sourced pelo controlador, daemon e testes.

# Estado PRIVADO (CONS-09S): nunca /tmp, que e compartilhado entre usuarios.
# Padrao: $XDG_RUNTIME_DIR (tmpfs do usuario) ou $HOME/.cache.
wc_state_dir() {
  if [ -n "${WATCHCODE_STATE_DIR:-}" ]; then printf '%s\n' "$WATCHCODE_STATE_DIR"; return; fi
  printf '%s\n' "${XDG_RUNTIME_DIR:-$HOME/.cache}/watchcode"
}
wc_sessions_dir() { printf '%s\n' "$(wc_state_dir)/sessions"; }

# _wc_secure_dir <dir>: cria com umask 077 (modo 700) e recusa o que nao for
# diretorio real do usuario atual (symlink ou dono diferente). Fail-secure: rc!=0.
_wc_secure_dir() {
  local p="$1"
  if [ -L "$p" ]; then printf 'watchcode: estado recusado: %s e symlink\n' "$p" >&2; return 1; fi
  if [ -e "$p" ]; then
    if [ ! -d "$p" ] || [ ! -O "$p" ]; then
      printf 'watchcode: estado recusado: %s nao e diretorio do usuario atual\n' "$p" >&2
      return 1
    fi
    return 0
  fi
  ( umask 077; mkdir -p "$p" ) || return 1
  chmod 700 "$p" || return 1
}

wc_init_state() {
  _wc_secure_dir "$(wc_state_dir)" || return 1
  _wc_secure_dir "$(wc_sessions_dir)" || return 1
  _wc_secure_dir "$(wc_state_dir)/entrega"
}

# wc_register_session <sid> <escopo> [<projetos> <armou> <pid> <inicio>]: com 2 argumentos grava o
# formato antigo, de uma linha, que nao recebe entrega; com 6, o novo. Troca atomica.
wc_register_session() {
  local tmp
  wc_init_state
  tmp="$(wc_state_dir)/.registro.$$"
  if [ "$#" -ge 6 ]; then printf '%s\n%s\n%s\n%s %s\n' "$2" "$3" "$4" "$5" "$6" > "$tmp"
  else printf '%s\n' "$2" > "$tmp"
  fi && mv -f "$tmp" "$(wc_sessions_dir)/$1"
}

wc_sid_valido() { local LC_ALL=C; [[ "$1" =~ ^[A-Za-z0-9_-]{1,128}$ ]]; }

# wc_registro_le <arquivo>: linhas do registro em WC_REG_ESCOPO, WC_REG_PROJETOS, WC_REG_ARMOU e
# WC_REG_PROCESSO ("pid inicio"). Devolve 1 se nao for legivel ou for o formato antigo. So builtins.
wc_registro_le() {
  WC_REG_ESCOPO=""; WC_REG_PROJETOS=""; WC_REG_ARMOU=""; WC_REG_PROCESSO=""
  [ -f "$1" ] && [ ! -L "$1" ] && [ -O "$1" ] || return 1
  { IFS= read -r WC_REG_ESCOPO && IFS= read -r WC_REG_PROJETOS && IFS= read -r WC_REG_ARMOU \
      && { IFS= read -r WC_REG_PROCESSO || true; }; } 2>/dev/null < "$1" || return 1
  [[ $WC_REG_ARMOU =~ ^[0-9]{1,18}$ ]] || WC_REG_ARMOU=0
  return 0
}

# wc_processo_inicio <pid>: campo 22 de /proc/<pid>/stat em WC_INICIO; 1 se nao existe ou e zumbi.
wc_processo_inicio() {
  local s="" campos
  WC_INICIO=""
  [[ "$1" =~ ^[1-9][0-9]{0,9}$ ]] || return 1
  { IFS= read -r -d '' s < "/proc/$1/stat"; } 2>/dev/null
  read -r -a campos <<<"${s##*) }"   # o nome do processo pode ter espaco e parentese
  [ "${#campos[@]}" -ge 20 ] && [ "${campos[0]}" != Z ] && [ "${campos[0]}" != X ] || return 1
  WC_INICIO="${campos[19]}"
}

wc_unregister_session() { rm -f "$(wc_sessions_dir)/$1"; }

wc_count() {
  local d; d="$(wc_sessions_dir)"
  [ -d "$d" ] || { printf '0\n'; return; }
  find "$d" -maxdepth 1 -type f | wc -l | tr -d ' '
}

# wc_janela_apaga <sid>: apaga os tres arquivos da janela, o registro primeiro (o daemon para de
# anexar). Devolve 1 sem apagar nada com sid fora do padrao, ou com a raiz de estado que nao seja pasta
# real do usuario em modo 700.
wc_janela_apaga() {
  local raiz sid="${1:-}" pasta
  wc_sid_valido "$sid" || return 1
  raiz="$(wc_state_dir)"
  [[ $raiz == /?* ]] || return 1
  for pasta in "$raiz" "$raiz/sessions" "$raiz/entrega"; do
    [ -d "$pasta" ] && [ ! -L "$pasta" ] && [ -O "$pasta" ] || return 1
  done
  [ "$(stat -c %a "$raiz")" = 700 ] || return 1
  rm -f -- "${raiz:?}/sessions/${sid:?}" "${raiz:?}/entrega/${sid:?}.achados" "${raiz:?}/entrega/${sid:?}.entregue"
}

# wc_gancho_apaga <fim|on> <sid atual>: apaga o que o hook de entrega deixa por sessao, a marca
# gancho/<sid>, o recibo .emitido e a sobra .tmp-<pid>-<sid>[.entregue] de um hook morto no meio.
#   fim: so o da sessao dada, que esta terminando; marca de outro processo vivo fica.
#   on:  marca e recibo de sessao com o processo morto, nunca os da atual; sobra de qualquer sessao.
# Sobra so sai com o processo que a escreveu morto. O que nao prova isso fica: marca ilegivel, link, outro
# dono, nome fora do padrao. Devolve 1 sem apagar nada nas mesmas recusas de wc_janela_apaga.
wc_gancho_apaga() {
  local LC_ALL=C raiz modo="${1:-}" atual="${2:-}" pasta arq nome sid pid
  local re='^\.tmp-([1-9][0-9]{0,9})-([A-Za-z0-9_-]{1,128})(\.entregue)?$'
  wc_sid_valido "$atual" && [ -r /proc/self/stat ] || return 1
  raiz="$(wc_state_dir)"
  [[ $raiz == /?* ]] || return 1
  for pasta in "$raiz" "$raiz/gancho"; do
    [ -d "$pasta" ] && [ ! -L "$pasta" ] && [ -O "$pasta" ] || return 1
  done
  [ "$(stat -c %a "$raiz")" = 700 ] || return 1
  case "$modo" in
    fim) set -- "$atual" ;;
    on) set -- "$raiz/gancho"/* ;;
    *) return 1 ;;
  esac
  for arq in "$@"; do
    sid="${arq##*/}"; pid=""
    wc_sid_valido "$sid" || continue
    [ "$modo" = fim ] || [ "$sid" != "$atual" ] || continue
    arq="$raiz/gancho/$sid"
    if [ -e "$arq" ] || [ -L "$arq" ]; then
      [ -f "$arq" ] && [ ! -L "$arq" ] && [ -O "$arq" ] || continue
      { read -r pid < "$arq"; } 2>/dev/null
    fi
    if [[ $pid =~ ^[1-9][0-9]{0,9}$ ]]; then
      if [ "$modo" = on ] || [ "$pid" != "${CLAUDE_PID:-}" ]; then wc_processo_inicio "$pid" && continue; fi
    elif [ "$modo" = on ]; then continue
    fi
    rm -f -- "${raiz:?}/gancho/${sid:?}" "${raiz:?}/gancho/${sid:?}.emitido"
  done
  for pasta in gancho entrega; do
    [ -d "$raiz/$pasta" ] && [ ! -L "$raiz/$pasta" ] && [ -O "$raiz/$pasta" ] || continue
    for arq in "$raiz/$pasta"/.tmp-*; do
      nome="${arq##*/}"
      [[ $nome =~ $re ]] || continue
      pid="${BASH_REMATCH[1]}"; sid="${BASH_REMATCH[2]}"
      [ "$modo" = on ] || [ "$sid" = "$atual" ] || continue
      [ -f "$arq" ] && [ ! -L "$arq" ] && [ -O "$arq" ] || continue
      wc_processo_inicio "$pid" && continue
      rm -f -- "${raiz:?}/${pasta:?}/${nome:?}"
    done
  done
  return 0
}

# wc_reap: tira so a sessao cujo processo morreu ou cujo PID ja e de outro (linha 4 do registro).
# Sessao ociosa viva fica; registro sem linha 4 fica, porque nao ha como provar que morreu. Sessao
# retomada depois de uma queda tambem fica, com os achados por entregar: o registro ainda traz o processo
# morto, mas o hook ja pos em gancho/<sid> o PID do novo.
wc_reap() {
  local d f pid inicio marca novo; d="$(wc_sessions_dir)"
  [ -d "$d" ] && [ -r /proc/self/stat ] || return 0
  [ ! -e "$d/desconhecida" ] || wc_janela_apaga desconhecida   # versao antiga: sessao sem identificador
  for f in "$d"/*; do
    wc_registro_le "$f" || continue
    read -r pid inicio <<<"$WC_REG_PROCESSO"
    [[ "$pid $inicio" =~ ^[1-9][0-9]{0,9}\ [0-9]{1,20}$ ]] || continue
    wc_processo_inicio "$pid" && [ "$WC_INICIO" = "$inicio" ] && continue
    marca="${d%/sessions}/gancho/${f##*/}"; novo=""
    [ -f "$marca" ] && [ ! -L "$marca" ] && read -r novo < "$marca"
    [ "$novo" != "$pid" ] && wc_processo_inicio "$novo" && continue
    wc_janela_apaga "${f##*/}"
  done
  return 0
}

# --- Transporte: fluxo continuo do journal (redesenho 01/09/2026) ---
# journalctl -f -o json vira UM processo filho de vida longa; o resto do
# roteamento/extracao/gravacao e 100% builtin do bash (regex/case/printf).
# Ver SPEC-transporte-watchcode.md secao 0-9. As 5 funcoes wc_detect_* que
# existiam aqui morreram com o transporte de janela ($(comando)|grep|sed);
# a INTELIGENCIA delas (os padroes) migrou intacta para os wc_parse_* abaixo.

WC_COREDUMP_MSGID="fc2e22bc6ee647b6b90729ab34a250b1"

# wc_json_str <line> <campo>: extrai de UMA linha do `journalctl -o json` o
# valor do campo <campo>, na forma JA-ESCAPADA que o journalctl emitiu (NUNCA
# des-escapa -- contrato da secao 5 da spec: quem des-escapa e o consumidor
# humano, nunca este parser). So builtin (BASH_REMATCH). Regex ERE de string
# JSON com escape: um valor e zero ou mais (qualquer-coisa-que-nao-seja-aspa-
# ou-barra OU barra-seguida-de-um-caractere) -- e o que impede truncar no
# primeiro \" escapado dentro do valor (achado C2 da revisao, nao coberto
# pela spec original).
#
# Contrato de retorno (as formas do man journalctl NUNCA somem em
# silencio -- achado C1 da revisao):
#   0 = achou como string; WC_JSON_VALUE tem o valor
#   1 = campo ausente na linha
#   2 = campo presente mas em forma de ARRAY: valor nao-UTF8 vira array de
#       bytes, OU campo repetido na mesma entrada vira array com todos os
#       valores (man journalctl, -o json). WC_JSON_VALUE fica vazio; o
#       CHAMADOR decide como tornar isso visivel (nunca descarta a entrada).
wc_json_str() {
  local line="$1" campo="$2"
  WC_JSON_VALUE=""
  if [[ $line =~ \"$campo\":\"(([^\"\\]|\\.)*)\" ]]; then
    WC_JSON_VALUE="${BASH_REMATCH[1]}"
    return 0
  fi
  if [[ $line =~ \"$campo\":\[ ]]; then
    return 2
  fi
  return 1
}

# wc_stream_matches: imprime, um argumento por linha, os termos de match do
# journalctl que definem O QUE o fluxo cobre (disjuncao dos 3 sensores de
# journal com formato de entrada distinto). Sensor de journal novo soma um
# termo aqui, nao no laco do daemon.
wc_stream_matches() {
  printf '%s\n' \
    '_TRANSPORT=kernel' \
    '+' \
    '_SYSTEMD_UNIT=systemd-oomd.service' \
    '+' \
    "MESSAGE_ID=$WC_COREDUMP_MSGID"
}

# wc_cursor_load: le cursor+ts persistidos do estado para WC_STREAM_CURSOR/
# WC_STREAM_TS (vazios se nao houver). So builtin. 0=achou, 1=nao achou.
# So chamada em open/restart (nao no caminho quente); usa a variavel
# cacheada quando o daemon ja resolveu (evita $() mesmo aqui).
wc_cursor_load() {
  local f="${WC_STREAM_CURSOR_FILE:-$(wc_state_dir)/stream_cursor}"
  WC_STREAM_CURSOR=""
  WC_STREAM_TS=""
  [ -r "$f" ] || return 1
  read -r WC_STREAM_CURSOR WC_STREAM_TS < "$f" 2>/dev/null || true
  [ -n "$WC_STREAM_CURSOR" ]
}

# wc_cursor_flush: grava a posicao vigente (cursor+ts) do fluxo em disco. So
# builtin (printf). Chamado a cada tick, a cada linha processada (que cobre
# "a cada achado"), antes de reiniciar o stream, e no trap de saida --
# CAMINHO QUENTE de verdade (uma vez por linha do journal). Usa
# WC_STREAM_CURSOR_FILE cacheada pelo daemon no arranque (sem $()); so cai
# no fallback (forka) se chamada fora do daemon.
wc_cursor_flush() {
  [ -n "${WC_STREAM_CURSOR:-}" ] || return 0
  # 1<> escreve por cima, sem truncar: com o disco cheio, a posicao anterior fica. Quem le usa so a
  # primeira linha, entao a sobra de um cursor mais longo nao atrapalha.
  printf '%s %s\n' "$WC_STREAM_CURSOR" "${WC_STREAM_TS:-0}" 1<> "${WC_STREAM_CURSOR_FILE:-$(wc_state_dir)/stream_cursor}"
}

# wc_stream_processa <line>: despacha a linha e so DEPOIS avanca o cursor. Daemon que sai no meio (a busca
# de um OOM dura ate 3 s) rele a linha ao voltar: o achado pode repetir, nunca sumir. Devolve 1, sem
# avancar, se um achado nao coube na janela de alguem. So builtins, fora o que o despacho abrir.
wc_stream_processa() {
  local cursor="" ts=""
  wc_json_str "$1" __CURSOR && cursor="$WC_JSON_VALUE"
  wc_json_str "$1" __REALTIME_TIMESTAMP && ts="$WC_JSON_VALUE"
  wc_stream_dispatch "$1"
  [ "${WC_ENTREGA_FALHOU:-0}" = 0 ] || return 1
  [ -z "$cursor" ] || WC_STREAM_CURSOR="$cursor"
  [ -z "$ts" ] || WC_STREAM_TS="$ts"
  wc_cursor_flush
}

# wc_stream_position: decide a POSICAO de arranque/reinicio do fluxo, na
# ordem cursor > last_scan (ponte de migracao do daemon velho) > janela de
# 130s (secao 2.2 da spec). Imprime o argumento --after-cursor=.../--since=...
# em stdout. So builtin (le arquivos de estado); chamada so em open/restart.
wc_stream_position() {
  local last_scan_file last_scan
  if wc_cursor_load; then
    printf -- '--after-cursor=%s\n' "$WC_STREAM_CURSOR"
    return 0
  fi
  last_scan_file="${WC_LAST_SCAN_FILE:-$(wc_state_dir)/last_scan}"
  if [ -r "$last_scan_file" ]; then
    read -r last_scan < "$last_scan_file" 2>/dev/null || last_scan=""
    if [[ "$last_scan" =~ ^[0-9]+$ ]]; then
      printf -- '--since=@%s\n' "$((last_scan - 130))"
      return 0
    fi
  fi
  printf -- '--since=-130s\n'
}

# wc_stream_open [posarg]: abre o coproc do fluxo (journalctl -f -o json, ou
# $WATCHCODE_STREAM_CMD em teste, mesmo padrao dos WATCHCODE_*_CMD antigos)
# na posicao dada, ou a calculada por wc_stream_position se nenhuma vier.
# `exec` dentro do coproc faz $WCJ_PID ser o proprio processo do fluxo (kill
# builtin direto, sem subshell intermediario -- secao 2.2). E o UNICO ponto
# do regime permanente que forka (1 processo).
#
# Achado da revisao adversarial (nao coberto pela spec, medido na maquina de
# desenvolvimento, com bash 5.3.9): `coproc` fecha os PROPRIOS fds (WCJ[0]/WCJ[1]) assim
# que o bash percebe que o processo filho morreu (reap por SIGCHLD), mesmo
# que ainda haja bytes bufferizados e nao lidos no pipe -- perde linhas em
# corrida, medido repetidas vezes com um filho de vida curta (`cat` de 3
# linhas: 1 ou 2 das 3 chegavam, nunca as 3, nao deterministico). Contra
# journalctl -f (vida longa) isso nunca aparece em operacao normal, mas
# reaparece exatamente no cenario que a spec pede para cobrir (issue
# systemd/systemd#36247, filho que morre) e em QUALQUER teste com fixture
# curta. Correcao: mover o fd de leitura para fora do rastreamento interno
# do coproc logo apos abrir (`exec {WC_STREAM_FD}<&${WCJ[0]}-` -- aloca um
# fd novo, copia e FECHA o original), o que o desanexa do coproc e elimina a
# corrida (reproduzido 100/100 sem a correcao e 0/100 com ela, na maquina de
# desenvolvimento).
# O laco do daemon le de $WC_STREAM_FD, nunca de ${WCJ[0]} diretamente.
wc_stream_open() {
  local pos="${1:-}"
  [ -n "$pos" ] || pos="$(wc_stream_position)"
  WC_STREAM_LAST_POS="$pos"
  if [ -n "${WATCHCODE_STREAM_CMD:-}" ]; then
    # shellcheck disable=SC2086,SC2086
    coproc WCJ { exec $WATCHCODE_STREAM_CMD "$pos"; }
  else
    # shellcheck disable=SC2046
    coproc WCJ { exec journalctl -f --lines=0 -o json \
      --output-fields=MESSAGE,_TRANSPORT,_SYSTEMD_UNIT,MESSAGE_ID,COREDUMP_EXE,COREDUMP_SIGNAL,COREDUMP_TIMESTAMP \
      --no-pager \
      $(wc_stream_matches) \
      "$pos"; }
  fi
  WC_STREAM_PID="$WCJ_PID"
  # shellcheck disable=SC2086  # numero de descritor
  exec {WC_STREAM_FD}<&${WCJ[0]}-
  WC_STREAM_OPENED_AT=$EPOCHSECONDS
}

# wc_stream_close: mata e colhe o filho do fluxo (kill builtin + wait), e
# fecha o fd de leitura desanexado (WC_STREAM_FD, ver nota acima). So forka
# se o filho ainda estiver vivo (kill/wait/exec de fechamento sao builtins;
# nao ha fork aqui, so sinal + espera + fechar fd).
wc_stream_close() {
  local pid="${WC_STREAM_PID:-}"
  if [ -n "$pid" ]; then
    kill "$pid" 2>/dev/null
    wait "$pid" 2>/dev/null
  fi
  if [ -n "${WC_STREAM_FD:-}" ]; then
    eval "exec ${WC_STREAM_FD}<&-" 2>/dev/null
  fi
  WC_STREAM_PID=""
  WC_STREAM_FD=""
}

# wc_stream_restart: chamado quando o read do fluxo devolve EOF/erro (o
# filho morreu). Fecha o que sobrou; sob crit (WC_PIDS_SKIP_FORKS=1) ADIA o
# reinicio sem forkar (WC_STREAM_DEFERRED=1, retorna 0 sem abrir nada -- a
# unica acao que forka no regime fica pausada, igual ao D2 do sensor pids);
# senao aplica a guarda de rotacao reusada (wc_spin_guard_tick) e reabre.
# Se o filho morreu RAPIDO (< intervalo/2) por cima de uma abertura que
# usava cursor, o cursor e descartado e o proximo open cai para --since
# (cobre E6: cursor rejeitado pelo journalctl). Retorna 1 se a guarda
# mandou parar (chamador encerra o daemon).
wc_stream_restart() {
  local uptime interval pos=""
  interval="${WATCHCODE_INTERVAL:-120}"
  (( uptime = EPOCHSECONDS - ${WC_STREAM_OPENED_AT:-EPOCHSECONDS} ))
  wc_stream_close
  wc_cursor_flush

  if [ "${WC_PIDS_SKIP_FORKS:-0}" = "1" ]; then
    WC_STREAM_DEFERRED=1
    return 0
  fi
  WC_STREAM_DEFERRED=0

  wc_spin_guard_tick "$uptime" "$interval" || return 1

  if [ "$uptime" -lt "$((interval / 2))" ] \
     && [ "${WC_STREAM_LAST_KIND:-}" = "cursor" ] \
     && [ -n "${WC_STREAM_CURSOR:-}" ]; then
    pos="--since=@$((${WC_STREAM_TS:-0} / 1000000))"
    rm -f "${WC_STREAM_CURSOR_FILE:-$(wc_state_dir)/stream_cursor}"
    WC_STREAM_CURSOR=""
  fi

  wc_stream_open "$pos"
  case "$WC_STREAM_LAST_POS" in
    --after-cursor=*) WC_STREAM_LAST_KIND=cursor ;;
    *) WC_STREAM_LAST_KIND=since ;;
  esac
  return 0
}

# wc_stream_dispatch <line>: roteia UMA linha JSON do fluxo ao parser do
# sensor dono dela, por conteudo (coredump > oomd > kernel generico -- nesta
# ordem porque MESSAGE_ID/_SYSTEMD_UNIT sao mais especificos que
# _TRANSPORT=kernel puro). Sensor novo soma um ramo do case. C1 (achado da
# revisao): quando o MESSAGE de uma linha kernel generica (nao-coredump,
# nao-oomd) vem em forma de array, NENHUM dos 3 parsers (oom/vram/disk) sabe
# a qual pertenceria -- em vez de chama-los as cegas (o que duplicaria o
# achado 3x, tao ruim quanto sumir) ou de descartar em silencio, a entrada
# vira um achado "unparseable" explicito, unico, visivel.
wc_stream_dispatch() {
  local line="$1" rc_msg
  WC_EVENTO_TS=""
  wc_json_str "$line" __REALTIME_TIMESTAMP
  [[ $WC_JSON_VALUE =~ ^[1-9][0-9]{6,17}$ ]] && WC_EVENTO_TS=$((WC_JSON_VALUE / 1000000))
  case "$line" in
    *'"MESSAGE_ID":"'"$WC_COREDUMP_MSGID"'"'*)
      wc_parse_coredump "$line" ;;
    *'"_SYSTEMD_UNIT":"systemd-oomd.service"'*)
      wc_parse_oomd "$line" ;;
    *'"_TRANSPORT":"kernel"'*)
      wc_json_str "$line" MESSAGE; rc_msg=$?
      if [ "$rc_msg" -eq 0 ]; then
        wc_parse_oom "$line"
        wc_parse_vram "$line"
        wc_parse_disk "$line"
      elif [ "$rc_msg" -eq 2 ]; then
        wc_append_unparseable 'linha kernel com MESSAGE em array (nao-UTF8 ou campo repetido, journalctl -o json); nao foi possivel identificar o sensor'
      fi
      ;;
  esac
}

# wc_parse_coredump <line>: extrai coredump de uma linha do fluxo e grava o
# achado (baseline antes). C1 (revisao, nao coberto pela spec original):
# COREDUMP_EXE as vezes chega em forma de ARRAY de bytes (path com byte
# nao-UTF8) em vez de string -- a entrada NUNCA e descartada em silencio
# nesse caso: vira achado coredump normal (ts/sig continuam legiveis) com
# exe marcado como texto ilegivel, visivel, que o baseline (so casa string
# legivel) nunca filtra por engano.
wc_parse_coredump() {
  local line="$1" ts sig exe rc_ts rc_sig rc_exe
  wc_json_str "$line" COREDUMP_TIMESTAMP; rc_ts=$?; ts="$WC_JSON_VALUE"
  wc_json_str "$line" COREDUMP_SIGNAL;   rc_sig=$?; sig="$WC_JSON_VALUE"
  wc_json_str "$line" COREDUMP_EXE;      rc_exe=$?; exe="$WC_JSON_VALUE"

  [ "$rc_ts"  -eq 0 ] && [[ $ts  =~ ^[0-9]{1,18}$ ]] || return 0
  [ "$rc_sig" -eq 0 ] && [[ $sig =~ ^[0-9]{1,9}$ ]] || return 0

  if [ "$rc_exe" -eq 2 ]; then
    exe='<COREDUMP_EXE em array: nao-UTF8 ou campo repetido, journalctl entregou bytes brutos>'
  elif [ "$rc_exe" -ne 0 ]; then
    return 0
  fi

  wc_baseline_match "$exe" && return 0
  wc_append_coredump "$((10#$ts / 1000000))" "$((10#$sig))" "$exe"
}

# wc_parse_oom <line>: extrai "Killed process N (comm)" do MESSAGE de uma
# linha de kernel (o dispatch ja confirmou MESSAGE legivel, rc=0).
wc_parse_oom() {
  local line="$1" msg pid comm re='Killed[[:space:]]process[[:space:]]([0-9]+)[[:space:]]\(([^)]*)\)'
  wc_json_str "$line" MESSAGE || return 0
  msg="$WC_JSON_VALUE"
  [[ $msg =~ $re ]] || return 0
  pid="${BASH_REMATCH[1]}"; comm="${BASH_REMATCH[2]}"
  wc_baseline_match "$comm" && return 0
  wc_append_oom "$pid" "$comm"
}

# Deriva um "comm" plausivel a partir do path de cgroup que o oomd reporta.
# Best-effort: so reconhece o padrao comum unit/scope do systemd
# (app-<nome>.scope, run-<nome>.service); sem isso, devolve o ultimo
# segmento do path como esta. Preservada intacta (transporte novo, mesma
# funcao). Resultado tambem em WC_COMM, para o daemon nao abrir subshell.
_wc_comm_from_cgroup() {
  local cg="$1" base
  base="${cg##*/}"
  base="${base%.scope}"; base="${base%.service}"; base="${base%.slice}"
  case "$base" in
    app-*) base="${base#app-}" ;;
    run-*) base="${base#run-}" ;;
  esac
  WC_COMM="$base"
  printf '%s\n' "$base"
}

# wc_parse_oomd <line>: extrai "Killed /caminho/cgroup" do MESSAGE de uma
# linha do systemd-oomd.service. Formato distinto do OOM de kernel, sensor
# dedicado (comentario original, preservado). C1: MESSAGE em array vira
# achado oomd marcado, nunca descartado em silencio.
wc_parse_oomd() {
  local line="$1" msg rc cgroup comm key re='Killed[[:space:]](/[^[:space:]]+)'
  wc_json_str "$line" MESSAGE; rc=$?
  if [ "$rc" -eq 2 ]; then
    wc_append_oomd '<MESSAGE em array: nao-UTF8 ou campo repetido, journalctl entregou bytes brutos>' ''
    return 0
  fi
  [ "$rc" -eq 0 ] || return 0
  msg="$WC_JSON_VALUE"
  [[ $msg =~ $re ]] || return 0
  cgroup="${BASH_REMATCH[1]}"
  _wc_comm_from_cgroup "$cgroup" >/dev/null; comm="$WC_COMM"
  key="$comm"; [ -z "$key" ] && key="$cgroup"
  wc_baseline_match "$key" && return 0
  wc_append_oomd "$cgroup" "$comm"
}

# wc_parse_vram <line>: Xid da NVIDIA associados a falha de app/MMU (nao
# ruido generico de driver) -- 13 (graphics engine exception), 31 (MMU fault
# / GPU memory access invalido), 43 (GPU stopped processing), 69 (VM_L2
# fault, canal invalido) -- e os 3 padroes AMD. Mesmo parser de hoje (nao
# confunde o codigo do Xid com os digitos do endereco PCI dentro do
# parenteses), agora em `[[ =~ ]]` sobre uma linha por vez em vez de
# `sed -nE` sobre um bloco de texto.
wc_parse_vram() {
  local line="$1" msg code="" xid pid="" comm="" \
        re_xid='Xid[^()]*\([^)]*\)[[:space:]]*:[[:space:]]*([0-9]+)' \
        re_pid='pid=([0-9]+)' re_name='name=([^,]+)'
  wc_json_str "$line" MESSAGE || return 0
  msg="$WC_JSON_VALUE"
  case "$msg" in
    *NV_ERR_NO_MEMORY*) code="NV_ERR_NO_MEMORY" ;;
    *Xid*)
      if [[ $msg =~ $re_xid ]]; then
        xid="${BASH_REMATCH[1]}"
        case "$xid" in
          13|31|43|69) code="Xid:$xid" ;;
        esac
      fi
      ;;
  esac
  if [ -z "$code" ]; then
    case "$msg" in
      *amdgpu*"GPU reset"*) code="amdgpu:GPU reset" ;;
      *"ring "*"timeout"*) code="amdgpu:ring timeout" ;;
      *VM_L2_PROTECTION_FAULT*) code="amdgpu:VM_L2_PROTECTION_FAULT" ;;
    esac
  fi
  [ -z "$code" ] && return 0
  [[ $msg =~ $re_pid ]] && pid="${BASH_REMATCH[1]}"
  [[ $msg =~ $re_name ]] && comm="${BASH_REMATCH[1]}"
  local key="$comm"; [ -z "$key" ] && key="$msg"
  wc_baseline_match "$key" && return 0
  wc_append_vram "$code" "$pid" "$comm" "$msg"
}

# wc_parse_disk <line>: falhas de disco/IO que chegam ao journal do kernel.
# Limitacao conhecida (preservada): o caso mais comum de disco cheio
# quebrando build (ld morrendo com "No space left on device") sai em stderr
# do proprio linker, nao no kernel log -- este sensor NAO cobre esse caso,
# so o que o kernel reporta.
wc_parse_disk() {
  local line="$1" msg re='(no space left on device|btrfs.*(enospc|no space left)|csum failed|buffer i/o error|ext4-fs error|remounting filesystem read-only)'
  wc_json_str "$line" MESSAGE || return 0
  msg="$WC_JSON_VALUE"
  shopt -s nocasematch
  if [[ $msg =~ $re ]]; then
    shopt -u nocasematch
  else
    shopt -u nocasematch
    return 0
  fi
  wc_baseline_match "$msg" && return 0
  wc_append_disk "$msg"
}

# Resolvedor unico da baseline: WATCHCODE_BASELINE_FILE (env); senao a baseline
# LOCAL nao versionada do usuario; senao o exemplo generico desta skill.
wc_baseline_path() {
  if [ -n "${WATCHCODE_BASELINE_FILE:-}" ]; then printf '%s\n' "$WATCHCODE_BASELINE_FILE"; return 0; fi
  local local_f="$HOME/.config/bigtech/watchcode_baseline.txt"
  if [ -r "$local_f" ]; then printf '%s\n' "$local_f"; return 0; fi
  printf '%s\n' "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/baseline.txt"
}

wc_baseline_match() {
  local s="$1" f pat
  f="${WC_BASELINE_CACHE:-$(wc_baseline_path)}"   # o daemon resolve uma vez, no arranque
  [ -r "$f" ] || return 1
  while IFS= read -r pat; do
    [ -z "$pat" ] && continue
    case "$pat" in \#*) continue ;; esac
    # shellcheck disable=SC2254  # glob intencional vindo do baseline
    case "$s" in $pat) return 0 ;; esac
  done < "$f"
  return 1
}

# _wc_classe_exe <exe> <escopo> <projetos>: this, other:<projeto> ou system em WC_CLASSE; suspect sem
# escopo conhecido. Os tres passam pelo mesmo _wc_safe do exe gravado: sem isso, pasta com espaco ou
# acento nunca casaria. So builtins.
_wc_classe_exe() {
  local exe scope proot
  _wc_safe "$1"; exe="$WC_SAFE"
  _wc_safe "${2%/}"; scope="$WC_SAFE"
  _wc_safe "${3%/}"; proot="$WC_SAFE"
  WC_CLASSE=system
  if [ -z "$2" ]; then WC_CLASSE=suspect; return; fi
  if [[ $exe == "$scope"/* ]]; then WC_CLASSE=this; return; fi
  [ -n "$proot" ] && [[ $exe == "$proot"/* ]] || return 0
  exe="${exe#"$proot"/}"; WC_CLASSE="other:${exe%%/*}"
}
wc_classify_exe() { _wc_classe_exe "$@"; printf '%s\n' "$WC_CLASSE"; }

# Processos de toolchain de build (compilador/linker/build system/bundler JS)
# cujo comm NUNCA aparece na arvore do projeto -- ver wc_classify_oom.
# Compiladores versionados (gcc-13, clang-17, g++-14, clang++-15) usam padrao
# de sufixo numerico em vez de lista nome-a-nome (senao vira manutencao
# infinita); o padrao exige "-" seguido de digito, entao NAO casa nomes como
# "clang-tidy-14" (letra logo apos o "-") nem strings soltas como "systemd",
# "world" ou "gold" (substring "ld" sozinha nunca casa, so o comm exato).
_wc_is_build_toolchain() {
  case "$1" in
    cc1plus|cc1|cc1obj|gcc|g++|cc|c++|clang|clang++|ld|ld.lld|lld|ld.gold|mold|collect2|\
rustc|cargo|ninja|make|cmake|moc|uic|rcc|tsc|node|javac|go|link|lto1|\
webpack|webpack-cli|vite|esbuild|rollup|babel|swc|parcel|turbo|\
npm|yarn|pnpm|bun|deno|next-server|\
gcc-[0-9]*|g++-[0-9]*|clang-[0-9]*|clang++-[0-9]*)
      return 0 ;;
    *) return 1 ;;
  esac
}

# _wc_pode_buscar: ha folga para os 2 processos da busca? Le a ocupacao na hora, porque OOM e falta de
# processo andam juntos. Sensor ligado sem leitura conta como sem folga. So builtins.
_wc_pode_buscar() {
  [ "${WC_PIDS_SKIP_FORKS:-0}" != "1" ] || return 1
  [ "${WC_PIDS_ENABLED:-0}" = "1" ] || return 0
  wc_pids_read && (( WC_PIDS_CUR * 100 < WC_PIDS_LIMIT * WC_PIDS_CRIT_ON ))
}

# _wc_busca_comm <comm> <escopo>: ha arquivo com esse nome no escopo? WC_BUSCA=sim|nao|incerto.
# Unico ponto da entrega que cria processo (timeout e find). O resultado vale 60 s: um OOM em serie
# mata dezenas de processos com o mesmo nome, na hora em que a maquina tem menos folga.
# "?" em <comm> marca caractere trocado por _wc_nome e casa com qualquer um. O nucleo corta o nome em 15
# letras: com 15 ou mais, vale o comeco. A barra depois do escopo entra nele mesmo se for link simbolico.
declare -gA WC_BUSCAS=()
_wc_busca_comm() {
  local chave="$2//$1" nome="$1" visto achou rc
  [ "${#nome}" -lt 15 ] || nome="$nome*"
  visto="${WC_BUSCAS[$chave]:-}"
  if [ -n "$visto" ] && (( EPOCHSECONDS - ${visto% *} < 60 )); then WC_BUSCA="${visto#* }"; return; fi
  WC_BUSCA=incerto
  if [[ $2 != /* ]] || ! _wc_pode_buscar; then return; fi
  achou="$(LC_ALL=C timeout -k 1 3 find "$2/" -maxdepth 8 -type f -name "$nome" -print -quit 2>/dev/null)"; rc=$?
  if [ -n "$achou" ]; then WC_BUSCA=sim
  elif [ "$rc" -le 1 ]; then WC_BUSCA=nao   # 1: pasta ilegivel no caminho, como sempre foi tratado
  fi
  [ "${#WC_BUSCAS[@]}" -lt 64 ] || WC_BUSCAS=()
  WC_BUSCAS[$chave]="$EPOCHSECONDS $WC_BUSCA"
}

# _wc_classe_comm <comm> <escopo>: this, build, system ou suspect (sem nome, nome alterado que a busca nao
# achou, ou busca sem resposta) em WC_CLASSE.
_wc_classe_comm() {
  WC_CLASSE=suspect
  [ -n "$1" ] || return 0
  _wc_busca_comm "$1" "$2"
  if [ "$WC_BUSCA" = sim ]; then WC_CLASSE=this
  elif _wc_is_build_toolchain "$1"; then WC_CLASSE=build
  elif [ "$WC_BUSCA" = nao ] && [[ $1 != *\?* ]]; then WC_CLASSE=system
  fi
}
wc_classify_oom() { _wc_classe_comm "$1" "$2"; printf '%s\n' "$WC_CLASSE"; }

# wc_cor <kind> <classe> [<nivel>]: a tabela de cor, num lugar so. WC_COR=vermelho|amarelo e
# WC_PRESUMIDO=true|false (atribuicao a sessao nao provada). Fora da tabela, vermelho. So builtins.
wc_cor() {
  WC_COR=vermelho
  WC_PRESUMIDO=false
  case "$1:$2:${3:-}" in
    coredump:other*|coredump:system:*|oom:system:*|vram:system:*|pids:*:err) WC_COR=amarelo ;;
  esac
  case "$1:$2" in
    *:build|*:suspect|pids:*|unparseable:*) WC_PRESUMIDO=true ;;
  esac
}

# --- Entrega por sessao: entrega/<sid>.achados (formato lido por hooks/watchcode_entrega.py) ---

# wc_entrega_init: roda 1 vez no arranque do daemon, antes do daemon.armed. Resolve os caminhos do
# caminho quente e grava batimento e identidade. Se falhar, o daemon nao arma. Fora do daemon
# (WC_ENTREGA_DIR vazia), nada e entregue.
wc_entrega_init() {
  local e; e="$(wc_state_dir)/entrega"
  WC_ENTREGA_DIR=""
  WC_ENTREGA_FALHOU=0
  _wc_secure_dir "$e" && wc_processo_inicio "$$" || return 1
  WC_SESSOES_DIR="$(wc_sessions_dir)"
  WC_PIN_FILE="$(wc_pin_file)"
  WC_ENTREGA_DIR="$e"
  wc_pids_nivel_grava inativo 0 0   # o nivel do daemon anterior nao vale
  wc_batimento
  printf '2 %s %s %s\n' "$$" "$WC_INICIO" "${WATCHCODE_INTERVAL:-120}" > "$e/.daemon.tmp" && mv -f "$e/.daemon.tmp" "$e/daemon"
}

# wc_batimento: vale a data do arquivo. So builtins.
wc_batimento() {
  [ -z "${WC_ENTREGA_DIR:-}" ] || : > "$WC_ENTREGA_DIR/batimento"
}

# _wc_anexa <arquivo> <kind> <ts> <alvo> <campos> <escopo> <projetos>: classifica para esse escopo e
# grava uma linha, numa escrita so.
_wc_anexa() {
  local nivel=""
  WC_CLASSE=""
  case "$2" in
    coredump) _wc_classe_exe "$4" "$6" "$7" ;;
    oom|vram) if [ -n "$6" ]; then _wc_classe_comm "$4" "$6"; else WC_CLASSE=suspect; fi ;;
    pids) nivel="$4" ;;
  esac
  wc_cor "$2" "$WC_CLASSE" "$nivel"
  printf '{"v":1,"ts":%d,"kind":"%s","classe":"%s","cor":"%s","presumido":%s%s}\n' \
    "$3" "$2" "$WC_CLASSE" "$WC_COR" "$WC_PRESUMIDO" "$5" >> "$1"
}

# wc_publica <kind> <ts> <alvo> <campos>: entrega o achado a cada sessao que armou ate esse instante.
# <alvo> e o exe, o comm ou o nivel; <campos>, o fim do JSON, so com valor ja limpo (o texto livre do
# journal nunca passa por aqui). Sem sessao que receba e com pin, vai para pin.lacuna. Processo novo,
# so a busca de _wc_busca_comm. Escrita que falha (disco cheio) liga WC_ENTREGA_FALHOU: o daemon sai, e
# "vigia parada" e a verdade; seguir vivo deixaria a janela verde sem o achado.
wc_publica() {
  local LC_ALL=C reg arq entregues=0
  [ -n "${WC_ENTREGA_DIR:-}" ] || return 0
  for reg in "$WC_SESSOES_DIR"/*; do
    if ! wc_sid_valido "${reg##*/}" || ! wc_registro_le "$reg"; then continue; fi
    [ "$2" -ge "$WC_REG_ARMOU" ] || continue
    arq="$WC_ENTREGA_DIR/${reg##*/}.achados"
    # ausente nao e recriado: a janela pareceria completa sem os achados que sumiram
    [ -f "$arq" ] && [ ! -L "$arq" ] || continue
    _wc_anexa "$arq" "$1" "$2" "$3" "$4" "$WC_REG_ESCOPO" "$WC_REG_PROJETOS" || WC_ENTREGA_FALHOU=1
    entregues=1
  done
  [ "$entregues" = 0 ] && [ -f "$WC_PIN_FILE" ] && [ ! -L "$WC_ENTREGA_DIR/pin.lacuna" ] || return 0
  wc_registro_le "$WC_PIN_FILE" || WC_REG_ARMOU=0   # pin da versao antiga, vazio: escopo desconhecido
  [ "$2" -ge "$WC_REG_ARMOU" ] || return 0
  _wc_anexa "$WC_ENTREGA_DIR/pin.lacuna" "$1" "$2" "$3" "$4" "$WC_REG_ESCOPO" "$WC_REG_PROJETOS" || WC_ENTREGA_FALHOU=1
}

# --- Entrega, lado do controlador (pode criar processo) ---

# wc_pin_grava <escopo> <projetos>: pin com o escopo de quem pinou, no formato do registro.
wc_pin_grava() {
  case "$1$2" in *$'\n'*) return 1 ;; esac
  printf '%s\n%s\n%s\n' "$1" "$2" "$EPOCHSECONDS" > "$(wc_pin_file)"
}

# wc_janela_abre <sid> <escopo> <projetos> <pid do Claude>: arquivo de achados antes do registro.
# Repetir com a janela aberta mantem o instante e os achados; aberta depois de um off, zera os achados
# e grava instante novo, mesmo no mesmo segundo: ele e a identidade da janela para o hook de entrega.
# Registro desta sessao na versao antiga (uma linha): a janela comeca em quando ela armou, ja com o que o
# tique dela nao leu, e so entao o registro e trocado; se falhar, o antigo fica. Liga WC_JANELA_ANTIGA, e
# quem chama repete wc_janela_herda depois de trocar o daemon.
wc_janela_abre() {
  local e reg armou="$EPOCHSECONDS" desde
  WC_JANELA_ANTIGA=nao
  case "$2$3" in *$'\n'*) return 1 ;; esac
  wc_sid_valido "$1" && wc_processo_inicio "$4" && wc_init_state || return 1
  e="$(wc_state_dir)/entrega"; reg="$(wc_sessions_dir)/$1"
  if wc_registro_le "$reg" && [ -f "$e/$1.achados" ] && [ ! -L "$e/$1.achados" ]; then
    armou="$WC_REG_ARMOU"
  elif [ -f "$reg" ] && [ ! -L "$reg" ] && [ -O "$reg" ] && ! wc_registro_le "$reg"; then
    [ ! -L "$e/$1.achados" ] && : > "$e/$1.achados" && wc_janela_herda "$1" "$2" "$3" || return 1
    desde="$(stat -c %Y "$reg")" && [ "$desde" -lt "$armou" ] && armou="$desde"
    WC_JANELA_ANTIGA=sim
  else
    if [ -e "$e/$1.achados" ] || [ -e "$e/$1.entregue" ]; then
      # sobra de janela anterior, aberta neste segundo ou antes: espera virar
      while [ "$EPOCHSECONDS" = "$armou" ]; do sleep 0.05; done
      armou="$EPOCHSECONDS"
    fi
    wc_janela_apaga "$1" && : > "$e/$1.achados" || return 1
  fi
  wc_register_session "$1" "$2" "$3" "$armou" "$4" "$WC_INICIO"
}

# wc_janela_herda <sid> <escopo> <projetos> [<linhas ja lidas>]: poe na janela as linhas do findings.jsonl
# que o tique da versao antiga nao leu, pelo cursor dela; cursor ausente, ilegivel ou alem do fim vale zero,
# porque repetir e melhor que perder. WC_HERDADAS = linhas vistas, para continuar dali. Tipo sem instante
# gravado sai com o de agora; linha desconhecida entra como ilegivel, vermelha. Devolve 1 se nao leu ou
# nao gravou tudo.
wc_janela_herda() {
  local ff arq de="${4:-}" total linha comm linhas=()
  local n='(0|[1-9][0-9]{0,11})' txt='([^"\\]*)'
  local re_core='^\{"kind":"coredump","ts":'"$n"',"sig":'"$n"',"exe":"'"$txt"'"\}$'
  local re_oom='^\{"kind":"oom","src":"(kernel|oomd)",.*\}$' re_vram='^\{"kind":"vram","code":"'"$txt"'".*\}$'
  local re_solto='^\{"kind":"(disk|unparseable)",.*\}$' re_comm='"comm":"'"$txt"'"'
  local re_pids='^\{"kind":"pids","ts":'"$n"',"cur":'"$n"',"max":'"$n"',"level":"(warn|crit)"\}$'
  local re_err='^\{"kind":"pids","ts":'"$n"',"level":"err"\}$'
  ff="$(wc_findings_file)"; arq="$(wc_state_dir)/entrega/$1.achados"
  [ -n "$de" ] || { read -r de < "$(wc_state_dir)/cursor/$1"; } 2>/dev/null
  [[ $de =~ ^[0-9]{1,9}$ ]] && de=$((10#$de)) || de=0
  WC_HERDADAS="$de"
  [ -e "$ff" ] || return 0
  [ -f "$ff" ] && [ ! -L "$ff" ] && total="$(wc -l < "$ff")" || return 1
  [ "$de" -le "$total" ] || de=0
  mapfile -s "$de" -t linhas < "$ff" || return 1
  for linha in "${linhas[@]}"; do
    # a versao antiga ja trocou por "_" o que nao podia gravar: na busca em disco, "_" casa com qualquer um
    comm=""; [[ $linha =~ $re_comm ]] && { _wc_safe "${BASH_REMATCH[1]}"; comm="$WC_SAFE"; }
    if [[ $linha =~ $re_core ]]; then
      _wc_safe "${BASH_REMATCH[3]}"
      _wc_anexa "$arq" coredump "${BASH_REMATCH[1]}" "$WC_SAFE" ",\"sig\":${BASH_REMATCH[2]},\"exe\":\"$WC_SAFE\"" "$2" "$3"
    elif [[ $linha =~ $re_oom ]]; then
      _wc_anexa "$arq" oom "$EPOCHSECONDS" "${comm//_/?}" ",\"src\":\"${BASH_REMATCH[1]}\",\"comm\":\"$comm\"" "$2" "$3"
    elif [[ $linha =~ $re_vram ]]; then
      _wc_anexa "$arq" vram "$EPOCHSECONDS" "${comm//_/?}" ",\"code\":\"${BASH_REMATCH[1]}\",\"comm\":\"$comm\"" "$2" "$3"
    elif [[ $linha =~ $re_pids ]]; then
      _wc_anexa "$arq" pids "${BASH_REMATCH[1]}" "${BASH_REMATCH[4]}" \
        ",\"nivel\":\"${BASH_REMATCH[4]}\",\"cur\":${BASH_REMATCH[2]},\"max\":${BASH_REMATCH[3]}" "" ""
    elif [[ $linha =~ $re_err ]]; then _wc_anexa "$arq" pids "${BASH_REMATCH[1]}" err ',"nivel":"err"' "" ""
    elif [[ $linha =~ $re_solto ]]; then _wc_anexa "$arq" "${BASH_REMATCH[1]}" "$EPOCHSECONDS" "" "" "" ""
    else printf 'linha do findings.jsonl em formato desconhecido\n' >> "$arq"
    fi || return 1
  done
  WC_HERDADAS="$total"
}

# wc_janela_completa <sid>: poe na janela o que o daemon viu antes dela, isto e, a lacuna do pin e o
# alerta de processos em vigor (o sensor so avisa na subida). Chamar com a janela aberta E o daemon ja
# confirmado; repetir nao duplica.
wc_janela_completa() {
  local e arq nivel="" cur="" max="" campos; e="$(wc_state_dir)/entrega"; arq="$e/$1.achados"
  [ -f "$arq" ] && [ ! -L "$arq" ] || return 1
  # renomeia antes de ler: o que o daemon gravar no meio abre outra lacuna, da proxima janela
  if [ -f "$e/pin.lacuna" ] && mv -f "$e/pin.lacuna" "$e/pin.lacuna.lida"; then
    cat "$e/pin.lacuna.lida" >> "$arq" || return 1
  fi
  { read -r nivel cur max _ < "$e/pids_nivel"; } 2>/dev/null
  case "$nivel" in
    warn|crit) campos=",\"nivel\":\"$nivel\",\"cur\":$cur,\"max\":$max" ;;
    err) campos=',"nivel":"err"' ;;
    *) return 0 ;;
  esac
  grep -q "\"nivel\":\"$nivel\"" "$arq" || _wc_anexa "$arq" pids "$EPOCHSECONDS" "$nivel" "$campos" "" ""
}

# wc_vigia_estado: WC_VIGIA=viva|atrasada|parada, com a regra do hook de entrega. So "viva" permite
# verde.
wc_vigia_estado() {
  local e v="" pid="" inicio="" intervalo="" atraso; e="$(wc_state_dir)/entrega"
  WC_VIGIA=parada
  { read -r v pid inicio intervalo < "$e/daemon"; } 2>/dev/null
  [[ "$v $pid $inicio $intervalo" =~ ^2\ [0-9]{1,10}\ [0-9]{1,20}\ [1-9][0-9]{0,4}$ ]] || return 0
  wc_processo_inicio "$pid" && [ "$WC_INICIO" = "$inicio" ] || return 0
  atraso=$((EPOCHSECONDS - $(stat -c %Y "$e/batimento" 2>/dev/null || echo 0)))
  if (( ${atraso#-} > 3 * intervalo )); then WC_VIGIA=atrasada; else WC_VIGIA=viva; fi
}

# wc_resumo <sid> <viva|atrasada|parada>: resumo da janela inteira. A primeira linha comeca por
# VERMELHO, AMARELO, VERDE ou SEM COR. A cor e a pior gravada; verde exige arquivo presente e vazio e
# vigia viva. Sem exe, comm nem nome de projeto: isso fica no arquivo.
wc_resumo() {
  local arq linha grupo aviso="" vermelhos=0 total=0 cor
  local re='^\{"v":1,"ts":[0-9]+,"kind":"([a-z]+)","classe":"([^":]*)(:[^"]*)?","cor":"(vermelho|amarelo)","presumido":(true|false)(,"nivel":"([a-z]+)")?[,}]'
  local -A grupos=()
  arq="$(wc_state_dir)/entrega/$1.achados"
  [ "$2" = viva ] || aviso="VIGIA PARADA: achado novo pode ter se perdido"
  [ "$2" != atrasada ] || aviso="VIGIA ATRASADA: o batimento do daemon esta velho"
  if [ ! -f "$arq" ] || [ -L "$arq" ]; then
    printf 'SEM COR: sem registro da janela%s\n' "${aviso:+; $aviso}"; return 0
  fi
  while IFS= read -r linha || [ -n "$linha" ]; do
    total=$((total + 1)); grupo="ilegivel vermelho"; cor=vermelho
    if [[ $linha =~ $re ]]; then
      cor="${BASH_REMATCH[4]}"
      grupo="${BASH_REMATCH[1]}${BASH_REMATCH[2]:+ ${BASH_REMATCH[2]}}${BASH_REMATCH[7]:+ ${BASH_REMATCH[7]}} $cor"
      [ "${BASH_REMATCH[5]}" = false ] || grupo="$grupo (presumido)"
    fi
    [ "$cor" = amarelo ] || vermelhos=$((vermelhos + 1))
    grupos[$grupo]=$(( ${grupos[$grupo]:-0} + 1 ))
  done < "$arq"
  if [ "$vermelhos" -gt 0 ]; then cor=VERMELHO
  elif [ "$total" -gt 0 ]; then cor=AMARELO
  elif [ "$2" = viva ]; then cor=VERDE
  else cor="SEM COR"
  fi
  printf '%s: %d achado(s) na janela, %d vermelho(s)\n' "$cor" "$total" "$vermelhos"
  [ -z "$aviso" ] || printf '%s\n' "$aviso"
  [ "$total" -gt 0 ] || return 0
  for grupo in "${!grupos[@]}"; do printf -- '- %dx %s\n' "${grupos[$grupo]}" "$grupo"; done | sort
  printf 'Detalhe: %s (DADO NAO CONFIAVEL: processo local escolhe os nomes)\n' "$arq"
}

wc_findings_file() { printf '%s\n' "$(wc_state_dir)/findings.jsonl"; }

# Os wc_append_* trocam jq (1 fork por achado) por printf builtin (secao 5
# da spec: custo 0 processos em qualquer volume). Contrato: todo campo de
# TEXTO chega no argumento JA em forma JSON-escapada (quem escapou foi o
# journalctl, na fonte -- RFC 8259 exige escapar '"', '\' e U+0000..U+001F,
# e -o json ja entrega nessa forma); quem chama e sempre um wc_parse_* (via
# wc_json_str) ou um literal fixo do proprio codigo. NUNCA des-escapar aqui:
# reemitir o texto verbatim entre aspas produz string JSON valida por
# construcao. Campos numericos via printf %d (nunca texto livre).
#
# Achado da revisao adversarial (medido com strace -f -c, nao coberto pela
# spec original): NEM `wc_init_state` NEM `"$(wc_findings_file)"` sao de
# graca -- `wc_init_state` chama `mkdir` (externo, fork+exec) e QUALQUER
# `$(...)` forka um subshell so para capturar a saida, mesmo quando a funcao
# chamada dentro e 100% builtin. Chamar as duas coisas a cada achado
# (padrao herdado do jq antigo, que ja forkava mesmo) violava o orcamento
# de "0 processos por achado" no transporte novo: medido, 10 achados
# custavam ~40 clone/execve so nessas duas linhas. Correcao: NENHUM
# wc_append_* chama wc_init_state (quem cria o diretorio de estado e o
# ARRANQUE do daemon/teste, uma vez so -- mesmo padrao que wc_pids_init ja
# usa para WC_PIDS_FILE/WC_PIDS_FINDINGS); e todos escrevem em
# "${WC_FINDINGS_FILE:-$(wc_findings_file)}" -- o daemon resolve
# WC_FINDINGS_FILE UMA VEZ no arranque (variavel simples, sem $()), e so o
# fallback (chamada direta fora do daemon, ex. em teste) ainda forka.
# CONS-09S: exe, comm, cgroup e linhas vindos do journal sao DADO NAO CONFIAVEL.
# _wc_safe: charset estrito [A-Za-z0-9._/+-]; cada caractere fora dele vira '_'
# (fail-closed). Resultado em WC_SAFE (sem fork). Nunca chega cru ao finding.
_wc_safe() {
  local LC_ALL=C v="$1"
  v="${v//[^A-Za-z0-9._+\/-]/_}"
  WC_SAFE="${v:0:255}"
}

# _wc_nome <nome do journal>: o nome limpo em WC_SAFE e, em WC_NOME, o mesmo com "?" em cada caractere que
# _wc_safe trocou, se trocou algum: e o que a busca em disco usa. So builtins.
_wc_nome() {
  _wc_safe "$1"; WC_NOME="$WC_SAFE"
  [ "$1" = "$WC_SAFE" ] || WC_NOME="${WC_SAFE//_/?}"
}

# _wc_safe_text: linha de texto livre do kernel. O parser (wc_json_str) ja entrega
# o valor com os escapes JSON do journal (passthrough, teste 2); aqui so se limita
# o tamanho. Resultado em WC_SAFE. Nunca vai para comando.
# O corte e FEITO POR TOKEN JSON (escape-aware): o valor ja esta escapado, entao
# cortar por caractere pode partir um escape (barra pendente, \uXXXX incompleto)
# e quebrar o JSON da linha gravada. Token = \uXXXX (6 chars), \X (2 chars) ou um
# caractere. Um token que nao cabe inteiro nos 300 e descartado por inteiro.
_wc_safe_text() {
  local rest="$1" out="" tok re_tok='^(\\u[0-9a-fA-F]{4}|\\.|.)'
  while [[ $rest =~ $re_tok ]]; do
    tok="${BASH_REMATCH[1]}"
    [ $(( ${#out} + ${#tok} )) -gt 300 ] && break
    out+="$tok"
    rest="${rest:${#tok}}"
  done
  WC_SAFE="$out"
}

wc_append_coredump() {
  _wc_safe "$3"
  printf '{"kind":"coredump","ts":%d,"sig":%d,"exe":"%s"}\n' "$1" "$2" "$WC_SAFE" >> "${WC_FINDINGS_FILE:-$(wc_findings_file)}"
  wc_publica coredump "$1" "$WC_SAFE" ",\"sig\":$2,\"exe\":\"$WC_SAFE\""
}

wc_append_oom() {
  _wc_nome "$2"
  printf '{"kind":"oom","src":"kernel","pid":"%s","comm":"%s"}\n' "$1" "$WC_SAFE" >> "${WC_FINDINGS_FILE:-$(wc_findings_file)}"
  wc_publica oom "${WC_EVENTO_TS:-$EPOCHSECONDS}" "$WC_NOME" ",\"src\":\"kernel\",\"comm\":\"$WC_SAFE\""
}

wc_append_oomd() {
  # <cgroup> <comm>
  local cg comm
  _wc_safe "$1"; cg="$WC_SAFE"
  _wc_nome "$2"; comm="$WC_SAFE"
  if [ -n "$2" ]; then
    printf '{"kind":"oom","src":"oomd","cgroup":"%s","comm":"%s"}\n' "$cg" "$comm" >> "${WC_FINDINGS_FILE:-$(wc_findings_file)}"
  else
    printf '{"kind":"oom","src":"oomd","cgroup":"%s"}\n' "$cg" >> "${WC_FINDINGS_FILE:-$(wc_findings_file)}"
  fi
  wc_publica oom "${WC_EVENTO_TS:-$EPOCHSECONDS}" "$WC_NOME" ",\"src\":\"oomd\",\"cgroup\":\"$cg\",\"comm\":\"$comm\""
}

wc_append_vram() {
  # <code> <pid> <comm> <line>
  local extra="" pid comm line
  _wc_safe "$2"; pid="$WC_SAFE"
  _wc_nome "$3"; comm="$WC_SAFE"
  _wc_safe_text "$4"; line="$WC_SAFE"
  [ -n "$2" ] && extra="$extra,\"pid\":\"$pid\""
  [ -n "$3" ] && extra="$extra,\"comm\":\"$comm\""
  [ -n "$4" ] && extra="$extra,\"line\":\"$line\""
  printf '{"kind":"vram","code":"%s"%s}\n' "$1" "$extra" >> "${WC_FINDINGS_FILE:-$(wc_findings_file)}"
  wc_publica vram "${WC_EVENTO_TS:-$EPOCHSECONDS}" "$WC_NOME" ",\"code\":\"$1\",\"comm\":\"$comm\""
}

wc_append_disk() {
  # <line>
  _wc_safe_text "$1"
  printf '{"kind":"disk","line":"%s"}\n' "$WC_SAFE" >> "${WC_FINDINGS_FILE:-$(wc_findings_file)}"
  wc_publica disk "${WC_EVENTO_TS:-$EPOCHSECONDS}" "" ""
}

wc_append_unparseable() {
  # <marca> -- entrada cujo campo relevante veio em forma nao-texto (array
  # de bytes/campo repetido) e nao pode ser atribuida a um sensor especifico.
  printf '{"kind":"unparseable","line":"%s"}\n' "$1" >> "${WC_FINDINGS_FILE:-$(wc_findings_file)}"
  wc_publica unparseable "${WC_EVENTO_TS:-$EPOCHSECONDS}" "" ""
}

wc_read_new() {
  local sid="$1" cur cf ff total
  ff="$(wc_findings_file)"; cf="$(wc_state_dir)/cursor/$sid"
  [ -f "$ff" ] || return 0
  cur=0; [ -f "$cf" ] && cur="$(cat "$cf")"
  total="$(wc -l < "$ff" | tr -d ' ')"
  if [ "$total" -gt "$cur" ]; then
    sed -n "$((cur+1)),${total}p" "$ff"
    mkdir -p "$(dirname "$cf")"; printf '%s\n' "$total" > "$cf"
  fi
}

wc_sig_name() {
  case "$1" in
    4) printf 'SIGILL\n' ;; 6) printf 'SIGABRT\n' ;; 7) printf 'SIGBUS\n' ;;
    8) printf 'SIGFPE\n' ;; 11) printf 'SIGSEGV\n' ;; *) printf 'SIG%s\n' "$1" ;;
  esac
}

wc_report_other() {
  # <proj> <corpo>
  printf 'De: WatchCode\nPara: sessão de %s\n\n%s\n' "$1" "$2"
}

wc_report_user() {
  # <corpo>
  printf 'De: WatchCode\nPara: Usuário\n\n%s\n' "$1"
}

# --- Sensor pids (preventivo, fork-free) ---
# Mede a ocupacao de tasks (processos+threads) do usuario contra o teto de
# RLIMIT_NPROC e emite achado ANTES do estouro, sem forkar.
# Portao que forka por item varrido e exatamente o que
# derrubou a area de trabalho do usuario num incidente de 01/09/2026.
# Nao "readonly": D4 (revisao adversarial) -- readonly aqui era o unico uso
# no arquivo inteiro e quebra sourcing duplo (". lib.sh; . lib.sh" emite
# "variavel permite somente leitura" 4x). Simples atribuicao e idempotente
# por natureza, como o resto da lib.
WC_PIDS_WARN_ON=60
WC_PIDS_WARN_OFF=55
WC_PIDS_CRIT_ON=80
WC_PIDS_CRIT_OFF=75

# wc_pids_init: roda 1 vez no arranque do daemon; PODE forkar (ainda ha
# folga). Resolve e cacheia fonte, limite e paths de estado/findings nos
# globais WC_PIDS_*; decide ativo/inativo; escreve o arquivo de estado.
wc_pids_init() {
  WC_PIDS_FILE="${WATCHCODE_PIDS_CURRENT_FILE:-/sys/fs/cgroup/user.slice/user-${UID}.slice/pids.current}"
  local state ulim_file max_file lim max invalid_override=0
  state="$(wc_state_dir)"
  wc_init_state
  WC_PIDS_STATE_FILE="$state/pids_sensor"
  WC_PIDS_FINDINGS="$state/findings.jsonl"
  WC_PIDS_LEVEL=0
  WC_PIDS_PRE_ERR_LEVEL=0
  WC_PIDS_SKIP_FORKS=0
  # D5: limite tem de ser inteiro MAIOR QUE ZERO nas tres origens (override,
  # ulimit, pids.max) -- "^[0-9]+$" antigo aceitava "0", que com cur>0
  # classificava tudo como crit permanente (cur*100 >= 0*80 e sempre
  # verdade) sem o sensor nunca se declarar disabled/error: silencio
  # disfarcado de alerta.
  if [ -n "${WATCHCODE_PIDS_LIMIT:-}" ]; then
    if [[ "${WATCHCODE_PIDS_LIMIT}" =~ ^[1-9][0-9]*$ ]]; then
      WC_PIDS_LIMIT="$WATCHCODE_PIDS_LIMIT"
    else
      WC_PIDS_LIMIT=""
      invalid_override=1
    fi
  else
    ulim_file="$state/pids_ulimit"
    ulimit -u > "$ulim_file"
    read -r lim < "$ulim_file"
    max_file="${WC_PIDS_FILE%/*}/pids.max"
    max=""
    if [ -r "$max_file" ]; then
      read -r max < "$max_file" 2>/dev/null || max=""
    fi
    if [[ "$lim" =~ ^[1-9][0-9]*$ ]] && [[ "$max" =~ ^[1-9][0-9]*$ ]]; then
      if [ "$lim" -le "$max" ]; then WC_PIDS_LIMIT="$lim"; else WC_PIDS_LIMIT="$max"; fi
    elif [[ "$lim" =~ ^[1-9][0-9]*$ ]]; then
      WC_PIDS_LIMIT="$lim"
    elif [[ "$max" =~ ^[1-9][0-9]*$ ]]; then
      WC_PIDS_LIMIT="$max"
    else
      WC_PIDS_LIMIT=""
    fi
  fi
  if [ -r "$WC_PIDS_FILE" ] && [ -n "${WC_PIDS_LIMIT:-}" ]; then
    WC_PIDS_ENABLED=1
    printf 'active file=%s limit=%s\n' "$WC_PIDS_FILE" "$WC_PIDS_LIMIT" > "$WC_PIDS_STATE_FILE"
  else
    WC_PIDS_ENABLED=0
    if [ ! -r "$WC_PIDS_FILE" ]; then
      printf 'disabled fonte ausente ou ilegivel: %s\n' "$WC_PIDS_FILE" > "$WC_PIDS_STATE_FILE"
    elif [ "$invalid_override" = "1" ]; then
      printf 'disabled limite invalido (WATCHCODE_PIDS_LIMIT=%s precisa ser inteiro > 0)\n' "$WATCHCODE_PIDS_LIMIT" > "$WC_PIDS_STATE_FILE"
    else
      printf 'disabled limite indeterminavel (ulimit e pids.max nao numericos ou <= 0)\n' > "$WC_PIDS_STATE_FILE"
    fi
  fi
}

# wc_pids_read: caminho quente, SO builtins. Le a ocupacao atual para
# WC_PIDS_CUR. 0=ok; 2=fonte ilegivel ou valor nao numerico.
wc_pids_read() {
  [[ -r $WC_PIDS_FILE ]] || return 2
  read -r WC_PIDS_CUR < "$WC_PIDS_FILE" || return 2
  [[ $WC_PIDS_CUR =~ ^[0-9]+$ ]] || return 2
}

# wc_pids_level_calc: PURA, sem I/O, SO aritmetica builtin. A partir de
# WC_PIDS_CUR/WC_PIDS_LIMIT/WC_PIDS_LEVEL (nivel vigente) calcula
# WC_PIDS_NEWLEVEL aplicando degraus + histerese (secao 4 da spec).
wc_pids_level_calc() {
  local cur="$WC_PIDS_CUR" lim="$WC_PIDS_LIMIT" cand="$WC_PIDS_LEVEL" vigente="$WC_PIDS_LEVEL" off
  if (( cur*100 >= lim*WC_PIDS_CRIT_ON )); then
    cand=2
  elif (( cur*100 >= lim*WC_PIDS_WARN_ON )); then
    cand=1
  else
    cand=0
  fi
  if (( cand >= vigente )); then
    WC_PIDS_NEWLEVEL=$cand
    return
  fi
  case "$vigente" in
    2) off=$WC_PIDS_CRIT_OFF ;;
    1) off=$WC_PIDS_WARN_OFF ;;
    *) off=0 ;;
  esac
  if (( cur*100 < lim*off )); then
    WC_PIDS_NEWLEVEL=$cand
  else
    WC_PIDS_NEWLEVEL=$vigente
  fi
}

# wc_pids_append <cur> <max> <level_str>: caminho quente, SO builtins.
# Serializa UMA linha JSONL do achado. Nao decide nada, recebe valores ja
# validados. level_str=err grava a forma curta (sem cur/max) -- prova de
# escape na secao 2 da spec: todo campo vem de printf %d ou de um literal
# fixo, nenhum campo de texto livre, jq desnecessario neste caminho.
wc_pids_append() {
  case "$3" in
    err)
      printf '{"kind":"pids","ts":%d,"level":"err"}\n' "${EPOCHSECONDS:-0}" >> "$WC_PIDS_FINDINGS"
      wc_publica pids "${EPOCHSECONDS:-0}" err ',"nivel":"err"'
      ;;
    *)
      printf '{"kind":"pids","ts":%d,"cur":%d,"max":%d,"level":"%s"}\n' \
        "${EPOCHSECONDS:-0}" "$1" "$2" "$3" >> "$WC_PIDS_FINDINGS"
      wc_publica pids "${EPOCHSECONDS:-0}" "$3" ",\"nivel\":\"$3\",\"cur\":$1,\"max\":$2"
      ;;
  esac
}

# wc_pids_nivel_grava <ok|warn|crit|err|inativo> <cur> <max>: nivel em vigor, para quem armar depois
# da subida. Gravado ANTES de publicar o achado: quem se registra no meio ve o nivel novo. So builtins.
wc_pids_nivel_grava() {
  [ -z "${WC_ENTREGA_DIR:-}" ] || printf '%s %d %d %d\n' "$1" "$2" "$3" "$EPOCHSECONDS" 1<> "$WC_ENTREGA_DIR/pids_nivel"
}

# wc_pids_sense: caminho quente, SO builtins, chamada unica no ciclo.
# Protocolo do tick: read -> em falha, transicao para err (uma linha, uma
# vez) -> senao level_calc -> achado SO em transicao de subida -> atualiza
# o nivel vigente (subida E descida) -> seta SKIP_FORKS sse crit.
wc_pids_sense() {
  [ "${WC_PIDS_ENABLED:-0}" = "1" ] || return 0
  if ! wc_pids_read; then
    if [ "$WC_PIDS_LEVEL" != "3" ]; then
      WC_PIDS_PRE_ERR_LEVEL=$WC_PIDS_LEVEL
      wc_pids_nivel_grava err 0 0
      wc_pids_append 0 0 err
      printf 'error nao foi possivel ler %s\n' "$WC_PIDS_FILE" > "$WC_PIDS_STATE_FILE"
      WC_PIDS_LEVEL=3
    fi
    # D2 (fail-closed, decisao de produto): NAO zera WC_PIDS_SKIP_FORKS aqui.
    # Sem saber quanta folga existe, o daemon PRESERVA o valor vigente --
    # se estava pausando os sensores que forkam (crit), continua pausando;
    # nao assume folga so porque parou de medir.
    return 0
  fi
  if [ "$WC_PIDS_LEVEL" = "3" ]; then
    # D6: recupera para o nivel que estava vigente ANTES do erro, nao para 0
    # -- forcar 0 faz o proximo calculo comparar contra "ok" e reanunciar o
    # mesmo degrau que ja tinha sido avisado antes da fonte sumir.
    WC_PIDS_LEVEL=$WC_PIDS_PRE_ERR_LEVEL
    printf 'active file=%s limit=%s\n' "$WC_PIDS_FILE" "$WC_PIDS_LIMIT" > "$WC_PIDS_STATE_FILE"
  fi
  wc_pids_level_calc
  case "$WC_PIDS_NEWLEVEL" in
    1) wc_pids_nivel_grava warn "$WC_PIDS_CUR" "$WC_PIDS_LIMIT" ;;
    2) wc_pids_nivel_grava crit "$WC_PIDS_CUR" "$WC_PIDS_LIMIT" ;;
    *) wc_pids_nivel_grava ok "$WC_PIDS_CUR" "$WC_PIDS_LIMIT" ;;
  esac
  if [ "$WC_PIDS_NEWLEVEL" -gt "$WC_PIDS_LEVEL" ]; then
    case "$WC_PIDS_NEWLEVEL" in
      1) wc_pids_append "$WC_PIDS_CUR" "$WC_PIDS_LIMIT" warn ;;
      2) wc_pids_append "$WC_PIDS_CUR" "$WC_PIDS_LIMIT" crit ;;
    esac
  fi
  WC_PIDS_LEVEL=$WC_PIDS_NEWLEVEL
  if [ "$WC_PIDS_LEVEL" = "2" ]; then WC_PIDS_SKIP_FORKS=1; else WC_PIDS_SKIP_FORKS=0; fi
}

# wc_daemon_sleep_init (arranque; pode forkar uma vez: mkfifo) e
# wc_daemon_sleep <segundos> (caminho quente; SO builtin `read -t`) --
# dormem sem fork, substituindo o `sleep` externo do laco do daemon (que
# no incidente teria matado o proprio daemon no degrau em que ele mais e
# preciso).
wc_daemon_sleep_init() {
  local state fifo
  state="$(wc_state_dir)"
  wc_init_state
  fifo="$state/sleep.fifo"
  WC_SLEEP_FIFO_OK=1
  WC_SLEEP_STATE_FILE="$state/sleep_sensor"
  # D1 (CRITICO): mkfifo/exec sem checar erro faziam o read -u 9 seguinte
  # falhar toda vez sem abrir fd nenhum -- "return 0" escondia o erro e o
  # laco girava livre (1039 voltas em ~2s medidas pelo revisor, reproduzindo
  # a tempestade de forks que o sensor existe para prevenir). Agora: se o
  # fifo nao existir/nao puder ser criado, ou o exec falhar, cai para
  # sleep externo (1 fork por ciclo, seguro) em vez de rotacao livre.
  if [ ! -p "$fifo" ] && ! mkfifo "$fifo" 2>/dev/null; then
    WC_SLEEP_FIFO_OK=0
  fi
  # chaves: num exec sem comando, o 2>/dev/null valeria para o resto da vida do daemon
  if [ "$WC_SLEEP_FIFO_OK" = "1" ] && ! { exec 9<>"$fifo"; } 2>/dev/null; then
    WC_SLEEP_FIFO_OK=0
  fi
  if [ "$WC_SLEEP_FIFO_OK" = "1" ]; then
    printf 'fifo ok file=%s\n' "$fifo" > "$WC_SLEEP_STATE_FILE"
  else
    printf 'fallback sleep externo (fifo indisponivel: %s)\n' "$fifo" > "$WC_SLEEP_STATE_FILE"
  fi
}

wc_daemon_sleep() {
  if [ "${WC_SLEEP_FIFO_OK:-0}" = "1" ]; then
    read -r -t "$1" -u 9 _ 2>/dev/null
  else
    sleep "$1"
  fi
  return 0
}

# --- Guarda de rotacao (D0-a): a propria skill nao pode matar a maquina. O fallback de wc_daemon_sleep (sleep externo,
# D1) resolve o caso "fifo indisponivel por permissao", mas se a maquina ja
# estiver SEM fork nenhum sobrando, o `sleep` externo TAMBEM falha ao forkar
# e o laco volta a girar livre pelo MESMO caminho -- e exatamente o defeito
# que o fallback deveria consertar, um degrau adiante. Este guarda mede o
# tempo decorrido de cada volta com $EPOCHSECONDS (builtin, sem `date`) e,
# se voltas sucessivas terminarem bem mais rapido que o intervalo pedido,
# encerra o daemon: parar de vigiar (o `off` ja e um custo aceito) e seguro;
# continuar girando sem dormir derruba a maquina do usuario, que e o cenario
# que este sensor inteiro existe para evitar.
WC_SPIN_THRESHOLD=3

# wc_spin_guard_init: roda 1 vez no arranque do daemon.
wc_spin_guard_init() {
  WC_SPIN_COUNT=0
  WC_SPIN_STATE_FILE="$(wc_state_dir)/spin_guard"
}

# wc_spin_guard_tick <elapsed> <expected>: caminho quente, SO builtins
# (nenhuma parte deste guarda pode forkar -- e o guarda que roda quando a
# maquina pode ja estar sem fork nenhum sobrando). Atualiza o contador de
# voltas rapidas consecutivas; retorna 1 (e grava o motivo no estado) quando
# o limiar e alcancado -- o chamador (o laco do daemon) tem de parar nesse
# caso. Limiar de 3 voltas consecutivas, nao 1: absorve jitter legitimo
# (ajuste de relogio, EINTR pontual em `read -t`) sem falso positivo, e
# ainda assim para quase instantaneamente quando o problema e sistematico
# (uma rotacao livre de verdade produz voltas de poucos milissegundos, 3
# delas se acumulam bem abaixo de 1 segundo).
wc_spin_guard_tick() {
  local elapsed="$1" expected="$2" min_ok
  (( min_ok = expected / 2 ))
  (( min_ok >= 1 )) || min_ok=1   # com intervalo de 1 s, 0 desligaria a guarda
  if (( elapsed < min_ok )); then
    (( WC_SPIN_COUNT += 1 ))
  else
    WC_SPIN_COUNT=0
  fi
  if (( WC_SPIN_COUNT >= WC_SPIN_THRESHOLD )); then
    printf 'stopped rotacao livre detectada: %d voltas consecutivas com intervalo decorrido menor que %ds (pedido %ds) -- daemon encerrado (parar de vigiar e seguro, girar sem dormir nao e)\n' \
      "$WC_SPIN_COUNT" "$min_ok" "$expected" > "$WC_SPIN_STATE_FILE"
    return 1
  fi
  return 0
}

wc_pin_file() { printf '%s\n' "$(wc_state_dir)/pinned"; }
wc_is_pinned() { [ -f "$(wc_pin_file)" ]; }
wc_should_stop_daemon() {
  # <count> -> exit 0 se deve parar (ninguem usando E nao pinado)
  [ "$1" = "0" ] && ! wc_is_pinned
}

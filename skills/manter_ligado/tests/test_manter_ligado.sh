#!/usr/bin/env bash
# Harness de teste em shell puro para a skill manter_ligado.
set -u
DIR="$(cd "$(dirname "$0")/.." && pwd)"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }

# Sandbox isolado por rodada.
SANDBOX="$(mktemp -d)"
export MANTER_STATE_DIR="$SANDBOX/state"
export MANTER_SNAP_DIR="$SANDBOX/snaps"
export MANTER_PROJECTS_DIR="$SANDBOX/projects"
trap 'rm -rf "$SANDBOX"' EXIT

# shellcheck source=/dev/null
. "$DIR/bin/lib.sh"

# --- Task 1: registro ---
ml_init_state
ml_register_session "sid-A" "slug-a" "/tmp/a.jsonl"
ml_register_session "sid-B" "slug-b" "/tmp/b.jsonl"
assert_eq "$(ml_count)" "2" "registra duas sessoes"

ml_unregister_session "sid-A"
assert_eq "$(ml_count)" "1" "desregistra uma sessao"

# reap: só sid-B está vivo -> entrada morta some, viva fica
ml_register_session "sid-morta" "slug-x" "/tmp/x.jsonl"
export MANTER_LIVE_SIDS="sid-B"
ml_reap
assert_eq "$(ml_count)" "1" "reap remove sid morto"
assert_eq "$(ls "$(ml_sessions_dir)")" "sid-B" "reap preserva sid vivo"

# --- Task 2: bateria / transcript / decisao ---
printf '42\n' > "$SANDBOX/cap"; export MANTER_BAT_CAPACITY_FILE="$SANDBOX/cap"
assert_eq "$(ml_battery_capacity)" "42" "le capacidade da bateria"
printf '1\n' > "$SANDBOX/ac"; export MANTER_AC_ONLINE_FILE="$SANDBOX/ac"
assert_eq "$(ml_on_ac)" "1" "le status de AC"

mkdir -p "$MANTER_PROJECTS_DIR/slug-x"
: > "$MANTER_PROJECTS_DIR/slug-x/sid-T.jsonl"
assert_eq "$(ml_resolve_transcript sid-T)" "$MANTER_PROJECTS_DIR/slug-x/sid-T.jsonl" "resolve transcript por sid"

# Decisao (limiares default 20/5), sem latch acionado:
assert_eq "$(ml_decide 21 0 0 0)" "none" "acima de 20 = none"
assert_eq "$(ml_decide 20 0 0 0)" "warn" "20 = warn"
assert_eq "$(ml_decide 6  0 0 0)" "warn" "6 = warn"
assert_eq "$(ml_decide 5  0 0 0)" "save" "5 = save"
assert_eq "$(ml_decide 4  0 0 0)" "save" "abaixo de 5 = save"
assert_eq "$(ml_decide 5  1 0 0)" "none" "em AC = none"
assert_eq "$(ml_decide 20 0 1 0)" "none" "warn ja dado = none"
assert_eq "$(ml_decide 5  0 0 1)" "none" "save ja feito = none"

# --- Task 3: push e save ---
export MANTER_NOTIFY_CMD="printf %s\n"   # stub: só ecoa a msg
assert_eq "$(ml_push 'oi')" "oi" "push usa o comando injetado"

# Prepara duas sessoes com transcript real no sandbox.
# Registra com transcript "" para exercitar o resolve on-the-fly (R-1: nao apontar p/ sid-T vazio).
printf 'conteudo-1\n' > "$MANTER_PROJECTS_DIR/slug-x/sid-S1.jsonl"
ml_register_session "sid-S1" "slug-x" ""
ml_register_session "sid-S2" "slug-x" ""   # transcript vazio -> resolve na hora
printf 'conteudo-2\n' > "$MANTER_PROJECTS_DIR/slug-x/sid-S2.jsonl"
export MANTER_LIVE_SIDS="sid-S1 sid-S2 sid-B"

ml_save "20260713-100000"
assert_eq "$(cat "$(ml_snap_dir)/20260713-100000/sid-S1.jsonl")" "conteudo-1" "save copia transcript S1"

# Retencao=1: um segundo save poda o anterior
ml_save "20260713-100500"
assert_eq "$(ls "$(ml_snap_dir)" | wc -l | tr -d ' ')" "1" "retencao=1 mantem so o mais novo"
assert_eq "$(ls "$(ml_snap_dir)")" "20260713-100500" "mantem o snapshot mais recente"

# --- Task 4: guardiao (1 passo) ---
export MANTER_INTERVAL=0            # loop roda 1 passo e sai quando MANTER_ONESHOT=1
export MANTER_ONESHOT=1
printf '4\n' > "$SANDBOX/cap"       # 4% -> deve salvar
printf '0\n' > "$SANDBOX/ac"
rm -rf "$(ml_snap_dir)"
bash "$DIR/bin/guardiao.sh"
assert_eq "$(ls "$(ml_snap_dir)" | wc -l | tr -d ' ')" "1" "guardiao salva a 4% num passo"
[ -f "$(ml_state_dir)/guardian.armed" ] && armed=nao_removeu || armed=ok
assert_eq "$armed" "ok" "guardiao remove o flag armed ao sair"

# --- Fix: leitura vazia de sysfs cai no default ---
: > "$SANDBOX/cap_vazio"; export MANTER_BAT_CAPACITY_FILE="$SANDBOX/cap_vazio"
assert_eq "$(ml_battery_capacity)" "100" "capacidade vazia -> default 100"
: > "$SANDBOX/ac_vazio"; export MANTER_AC_ONLINE_FILE="$SANDBOX/ac_vazio"
assert_eq "$(ml_on_ac)" "0" "ac vazio -> default 0"
# restaura para nao afetar blocos seguintes (se houver)
printf '42\n' > "$SANDBOX/cap"; export MANTER_BAT_CAPACITY_FILE="$SANDBOX/cap"
printf '1\n' > "$SANDBOX/ac"; export MANTER_AC_ONLINE_FILE="$SANDBOX/ac"

# --- Guarda de plataforma (CONS-09W): so Linux com systemd --user ---
g_os="$(OSTYPE=darwin23 bash -c '. "'"$DIR"'/bin/lib.sh"; ml_require_linux_systemd 2>/dev/null; echo $?')"
assert_eq "$g_os" "3" "fora de Linux: sai com 3"
g_path="$(PATH=/nonexistent /bin/bash -c '. "'"$DIR"'/bin/lib.sh"; ml_require_linux_systemd 2>/dev/null; echo $?')"
assert_eq "$g_path" "3" "sem systemd-run/systemd-inhibit no PATH: sai com 3"

# --- CONS-09S (item 1): estado privado, sem /tmp compartilhado ---
ml_home="$SANDBOX/ml_home"; mkdir -p "$ml_home"
r="$(env -u MANTER_STATE_DIR -u XDG_RUNTIME_DIR HOME="$ml_home" bash -c '. "'"$DIR"'/bin/lib.sh"; ml_state_dir')"
assert_eq "$r" "$ml_home/.cache/manter_ligado" "CONS-09S 1: sem env, estado vai para \$HOME/.cache e nao para /tmp"
r="$(env -u MANTER_STATE_DIR XDG_RUNTIME_DIR="$SANDBOX/ml_xdg" bash -c '. "'"$DIR"'/bin/lib.sh"; ml_state_dir')"
assert_eq "$r" "$SANDBOX/ml_xdg/manter_ligado" "CONS-09S 1: com XDG_RUNTIME_DIR, usa o XDG"
r="$(env MANTER_STATE_DIR="$SANDBOX/ml_perm/st" bash -c '. "'"$DIR"'/bin/lib.sh"; ml_init_state && stat -c %a "$(ml_state_dir)"' 2>/dev/null)"
assert_eq "$r" "700" "CONS-09S 1: diretorio de estado criado com modo 700"
mkdir -p "$SANDBOX/ml_target"; ln -s "$SANDBOX/ml_target" "$SANDBOX/ml_link"
rc_link="$(MANTER_STATE_DIR="$SANDBOX/ml_link" bash -c '. "'"$DIR"'/bin/lib.sh"; if ml_init_state 2>/dev/null; then echo 0; else echo 1; fi')"
assert_eq "$rc_link" "1" "CONS-09S 1: estado que e symlink e recusado (rc!=0)"

# --- CONS-09S (item 3): $sid e transcript antes do claude -p ---
BIN_STUB="$SANDBOX/stubbin"; mkdir -p "$BIN_STUB"
CALLS="$SANDBOX/claude_calls.log"
printf '#!/usr/bin/env bash\nprintf "%%s\\n" "$*" >> "%s"\n' "$CALLS" > "$BIN_STUB/claude"; chmod +x "$BIN_STUB/claude"
PROJ="$SANDBOX/projects/p1"; mkdir -p "$PROJ"
echo '{}' > "$PROJ/sid-ok-1.jsonl"
rm -f "$CALLS"
rm -rf "$(ml_sessions_dir)"; mkdir -p "$(ml_sessions_dir)"
printf '%s\n%s\n%s\n' "slug" "slug" "$PROJ/sid-ok-1.jsonl" > "$(ml_sessions_dir)/sid;touch-x"
assert_eq "$(ml_register_session 'sid;touch-x' slug x >/dev/null 2>&1; echo $?)" "1" "CONS-09S 3: ml_register_session recusa \$sid fora do padrao"
PATH="$BIN_STUB:$PATH" MEMO_HEADLESS=1 bash -c '. "'"$DIR"'/bin/lib.sh"; ml_save s1' >/dev/null 2>&1
assert_eq "$([ -e "$CALLS" ] && echo chamou || echo nao_chamou)" "nao_chamou" "CONS-09S 3: \$sid fora de ^[A-Za-z0-9-]+\$ nao chega ao claude -p"
rm -rf "$(ml_sessions_dir)"; mkdir -p "$(ml_sessions_dir)"
ml_register_session 'sid-ok-1' "slug" "$PROJ/sid-ok-1.jsonl"
PATH="$BIN_STUB:$PATH" MEMO_HEADLESS=1 bash -c '. "'"$DIR"'/bin/lib.sh"; ml_save s2' >/dev/null 2>&1
assert_eq "$([ -e "$CALLS" ] && echo chamou || echo nao_chamou)" "chamou" "CONS-09S 3: \$sid valido (sid-ok-1) chega ao claude -p"
rm -rf "$(ml_sessions_dir)"; mkdir -p "$(ml_sessions_dir)"
ml_register_session 'sid-tr-1' "slug" "/etc/hostname"
ml_save s3 >/dev/null 2>&1
assert_eq "$(find "$(ml_snap_dir)" -name 'sid-tr-1.jsonl' 2>/dev/null | wc -l | tr -d ' ')" "0" "CONS-09S 3: transcript fora do diretorio de projetos nao e copiado"
rm -rf "$(ml_sessions_dir)"; mkdir -p "$(ml_sessions_dir)"
ml_register_session 'sid-ok-1' "slug" "$PROJ/sid-ok-1.jsonl"
ml_save s4 >/dev/null 2>&1
assert_eq "$(find "$(ml_snap_dir)" -name 'sid-ok-1.jsonl' 2>/dev/null | wc -l | tr -d ' ')" "1" "CONS-09S 3: transcript sob o diretorio de projetos e copiado"

# --- CONS-09S (item 4): guardas do laco do guardiao ---
FAKE_SLEEP_DIR="$SANDBOX/fake_sleep"; mkdir -p "$FAKE_SLEEP_DIR"
printf '#!/usr/bin/env bash\nexit 1\n' > "$FAKE_SLEEP_DIR/sleep"; chmod +x "$FAKE_SLEEP_DIR/sleep"
rot_err="$SANDBOX/rot.err"
env -u MANTER_ONESHOT MANTER_INTERVAL=5 MANTER_BAT_CAPACITY_FILE=/nonexistent MANTER_AC_ONLINE_FILE=/nonexistent \
  PATH="$FAKE_SLEEP_DIR:$PATH" timeout 20 bash "$DIR/bin/guardiao.sh" >/dev/null 2>"$rot_err"; rot_rc=$?
assert_eq "$([ "$rot_rc" = "124" ] && echo girou || echo encerrou)" "encerrou" "CONS-09S 4a: sleep que falha em loop -> o guardiao encerra sozinho (nao gira ate o timeout)"
assert_eq "$(/usr/bin/grep -c 'rotacao' "$rot_err")" "1" "CONS-09S 4a: encerra com aviso de guarda de rotacao"

printf '3900\n' > "$SANDBOX/pids_hi"
env -u MANTER_ONESHOT MANTER_INTERVAL=5 MANTER_PIDS_CURRENT_FILE="$SANDBOX/pids_hi" MANTER_PIDS_LIMIT=4000 \
  MANTER_BAT_CAPACITY_FILE=/nonexistent timeout 10 bash "$DIR/bin/guardiao.sh" >/dev/null 2>&1; hi_rc=$?
assert_eq "$([ "$hi_rc" != "0" ] && [ "$hi_rc" != "124" ] && echo recusou || echo subiu)" "recusou" "CONS-09S 4b: sob escassez de processos (97%) o guardiao recusa o arranque"
assert_eq "$([ -e "$(ml_state_dir)/guardian.armed" ] && echo armado || echo nao_armado)" "nao_armado" "CONS-09S 4b: recusado nao grava o flag armed"

# pai morto: o guardiao reparentado (ppid muda) encerra em um ciclo
# o pai vive ~3 s (o guardiao registra o pai certo) e morre; o guardiao deve sair no ciclo seguinte
PAI_OUT="$SANDBOX/pai.out"
env -u MANTER_ONESHOT MANTER_INTERVAL=1 MANTER_BAT_CAPACITY_FILE=/nonexistent \
  bash -c 'bash "'"$DIR"'/bin/guardiao.sh" >/dev/null 2>&1 & echo $!; sleep 3' > "$PAI_OUT" 2>/dev/null &
sleep 1
pai_pid="$(head -n1 "$PAI_OUT")"
meio="$(kill -0 "$pai_pid" 2>/dev/null && echo vivo || echo morto)"
sleep 4.5
fim="$(kill -0 "$pai_pid" 2>/dev/null && ! /usr/bin/grep -q '^State:.*Z' "/proc/$pai_pid/status" 2>/dev/null && echo vivo || echo morto)"
assert_eq "$meio" "vivo" "CONS-09S 4c: com o pai vivo o guardiao segue rodando"
assert_eq "$fim" "morto" "CONS-09S 4c: pai morto -> guardiao encerra sozinho no ciclo seguinte"

# teto declarado: processos externos por ciclo (medido com strace, nao estimado)
ST_OUT="$SANDBOX/st.out"
env -u MANTER_ONESHOT MANTER_INTERVAL=1 MANTER_BAT_CAPACITY_FILE=/nonexistent MANTER_AC_ONLINE_FILE=/nonexistent \
  timeout 8 strace -f -e trace=execve -o "$ST_OUT" bash "$DIR/bin/guardiao.sh" >/dev/null 2>&1 &
ST_PID=$!; sleep 4.5; kill -TERM "$ST_PID" 2>/dev/null; wait "$ST_PID" 2>/dev/null
ciclos_exec="$(/usr/bin/grep -c 'execve("[^"]*sleep"' "$ST_OUT" 2>/dev/null || true)"
total_exec="$(/usr/bin/grep -c 'execve(' "$ST_OUT" 2>/dev/null || true)"
fora_sleep=$(( ${total_exec:-0} - ${ciclos_exec:-0} ))
printf '  [4-teto] execve total=%s, sleep (1 por ciclo)=%s, fora do sleep=%s (arranque/saida, fixo)\n' "$total_exec" "$ciclos_exec" "$fora_sleep"
assert_eq "$([ "${ciclos_exec:-0}" -ge 1 ] && [ "$fora_sleep" -le 5 ] && echo limitado || echo estourou)" "limitado" "CONS-09S 4d: laco cria so o sleep externo por ciclo; o resto e arranque/saida fixos (teto declarado)"

# --- Partida conferida: "on" so diz que armou com o guardiao vivo ---
# systemd-run, systemctl e journalctl FALSOS, no comeco do PATH: o servico real desta
# maquina nunca e consultado, iniciado nem parado. O systemd-run falso roda o script real
# do guardiao num grupo de processos proprio, com o estado no sandbox.
FK="$SANDBOX/fk"; mkdir -p "$FK/bin"
cat > "$FK/bin/systemd-run" <<'FAKE'
#!/usr/bin/env bash
if [ "${FK_MODO:-ok}" = falha ]; then printf '%s\n' "${FK_ERRO:-Failed to connect to user scope bus: teste}" >&2; exit 1; fi
unset CLAUDE_CONFIG_DIR   # o servico so recebe o que vier por --setenv
while [ $# -gt 0 ]; do
  case "$1" in --setenv=*) export "${1#--setenv=}"; shift ;; --*) shift ;; *) break ;; esac
done
[ "${FK_MODO:-ok}" = mudo ] && set -- sleep 60
printf 'Running as unit: falsa.service\n' >&2
# o bash externo segue vivo como pai do servico (o guardiao encerra se o pai mudar)
setsid bash -c '"$@"; exit $?' _ "$@" >"$FK/journal" 2>&1 </dev/null &
printf '%s\n' "$!" > "$FK/pid"
FAKE
cat > "$FK/bin/systemctl" <<'FAKE'
#!/usr/bin/env bash
[ -s "$FK/pid" ] || exit 3
read -r pid < "$FK/pid"
case "$*" in
  *is-active*) kill -0 "$pid" 2>/dev/null || exit 3 ;;
  *stop*) : > "$FK/parando"; sleep "${FK_STOP_ATRASO:-0}"; kill -TERM -- "-$pid" 2>/dev/null; rm -f "$FK/pid" ;;
esac
FAKE
printf '#!/usr/bin/env bash\ncat "$FK/journal" 2>/dev/null\n' > "$FK/bin/journalctl"
printf '#!/usr/bin/env bash\nwhile [ "${1#--}" != "$1" ]; do shift; done\nexec "$@"\n' > "$FK/bin/systemd-inhibit"
chmod +x "$FK/bin/"*
export FK
fk_derruba() { PATH="$FK/bin:$PATH" systemctl --user stop falsa; }
fk_vivo() { PATH="$FK/bin:$PATH" systemctl --user is-active falsa && echo vivo || echo morto; }
trap 'fk_derruba; rm -rf "$SANDBOX"' EXIT
# fk_ctl <verbo> [VAR=valor...]: roda o controlador real com os falsos -> FK_OUT, FK_RC
fk_ctl() {
  local verbo="$1"; shift
  FK_OUT="$(env -u MANTER_ONESHOT CLAUDE_CODE_SESSION_ID=sid-fk MANTER_LIVE_SIDS="sid-fk sid-outra" \
    MANTER_INTERVAL=60 MANTER_ARM_WAIT=3 PATH="$FK/bin:$PATH" "$@" \
    bash "$DIR/bin/manter_ligado.sh" "$verbo" 2>"$FK/err")"; FK_RC=$?
}
fk_zera() { fk_derruba; rm -rf "$MANTER_STATE_DIR"; ml_init_state; }
fk_tem() { case "$1" in *"$2"*) echo sim ;; *) echo nao ;; esac; }
assert_eq "$(PATH="$FK/bin:$PATH" command -v systemctl)" "$FK/bin/systemctl" "partida: os testes usam o systemctl falso"

fk_zera; ml_register_session sid-outra slug ""
fk_ctl on FK_MODO=falha
assert_eq "$([ "$FK_RC" != 0 ] && echo erro || echo zero)" "erro" "on com systemd-run falhando: codigo de erro"
assert_eq "$(fk_tem "$FK_OUT" 'NÃO ARMOU')" "sim" "on com systemd-run falhando: diz NÃO ARMOU"
assert_eq "$(fk_tem "$FK_OUT" 'Failed to connect to user scope bus')" "sim" "on com systemd-run falhando: da o motivo"
assert_eq "$(ls "$(ml_sessions_dir)")" "sid-outra" "on com systemd-run falhando: nao registra esta sessao nem mexe em outra"

# systemd-run devolve 0, mas o guardiao real recusa o arranque (processos em degrau critico)
fk_zera
fk_ctl on MANTER_PIDS_CURRENT_FILE="$SANDBOX/pids_hi" MANTER_PIDS_LIMIT=4000
assert_eq "$([ "$FK_RC" != 0 ] && echo erro || echo zero)/$(fk_tem "$FK_OUT" 'NÃO ARMOU')/$(ml_count)" "erro/sim/0" "on com guardiao que recusa o arranque: NÃO ARMOU, codigo de erro e sem registro"
assert_eq "$(fk_tem "$FK_OUT" 'degrau critico')" "sim" "on com guardiao que recusa o arranque: da o motivo dito pelo guardiao"

# registro e marca de partida que sobraram de uma vida anterior nao contam como armado
fk_zera; ml_register_session sid-fk slug ""; touch -d '1 hour ago' "$(ml_state_dir)/guardian.armed"
fk_ctl on FK_MODO=mudo
assert_eq "$([ "$FK_RC" != 0 ] && echo erro || echo zero)/$(ml_count)/$(fk_vivo)" "erro/0/morto" "on com processo que nunca arma: erro, registro antigo sai e a partida pela metade e derrubada"

fk_zera
fk_ctl on
assert_eq "$FK_RC/$FK_OUT" "0/armado (sessoes: 1)" "on com partida boa e bateria legivel: mesma mensagem e codigo 0"
assert_eq "$(fk_vivo)/$(ls "$(ml_sessions_dir)")" "vivo/sid-fk" "on com partida boa: guardiao vivo e sessao registrada"
fk_ctl on FK_MODO=falha
assert_eq "$FK_RC/$FK_OUT" "0/armado (sessoes: 1)" "on com guardiao ja vivo: segue armado, sem nova partida"

# bateria ilegivel (arquivo ausente ou sem numero): arma, mas a saida avisa
fk_zera
for fk_bat in /nonexistent "$SANDBOX/cap_vazio"; do
  fk_ctl on MANTER_BAT_CAPACITY_FILE="$fk_bat"
  assert_eq "$FK_RC/$(fk_tem "$FK_OUT" 'armado (sessoes: 1)')/$(fk_tem "$FK_OUT" "bateria ilegivel ($fk_bat)")" "0/sim/sim" "on com bateria ilegivel ($(basename "$fk_bat")): arma e avisa na saida"
done
fk_ctl status MANTER_BAT_CAPACITY_FILE=/nonexistent
assert_eq "$FK_RC/$(fk_tem "$FK_OUT" 'ARMADO por 1')/$(fk_tem "$FK_OUT" 'bateria ilegivel')" "0/sim/sim" "status armado com bateria ilegivel: avisa na saida"
fk_ctl off MANTER_BAT_CAPACITY_FILE=/nonexistent
assert_eq "$FK_OUT/$(fk_vivo)" "desarmado (guardiao derrubado)/morto" "off depois da partida boa: derruba o guardiao"


# --- Revisao independente da onda 1 (F1 a F5) ---
fk_erro() { [ "$FK_RC" != 0 ] && echo erro || echo zero; }
fk_trava="$MANTER_STATE_DIR/controle.lock"
fk_espera_arq() { local i; for i in $(seq 100); do [ -e "$1" ] && return 0; sleep 0.05; done; return 1; }

# F1: unidade ativa que nunca armou nao vale como armada, e quem nao a subiu nao a derruba
for fk_verbo in on; do
  fk_zera; PATH="$FK/bin:$PATH" FK_MODO=mudo systemd-run falso 2>/dev/null
  fk_ctl "$fk_verbo" MANTER_ARM_WAIT=1
  assert_eq "$(fk_erro)/$(fk_tem "$FK_OUT" 'NÃO ARMOU')/$(ml_count)/$(fk_vivo)" "erro/sim/0/vivo" "F1: $fk_verbo com unidade ativa sem confirmar: NÃO ARMOU, sem registro"
done
# F1: B chega enquanto a partida de A nao confirma; o que B responde tem de ser verdade no fim
fk_zera; rm -f "$FK/pid"
( fk_ctl on FK_MODO=mudo CLAUDE_CODE_SESSION_ID=sid-outra ) & fk_a=$!
fk_espera_arq "$FK/pid"; fk_ctl on; wait "$fk_a"
assert_eq "$FK_RC/$(fk_vivo)/$(ls "$(ml_sessions_dir)")" "0/vivo/sid-fk" "F1: on durante a partida que falha de outra sessao: espera, sobe o seu e fica vivo"

# F2: A derruba enquanto B arma
for fk_verbo in off limpar; do
  fk_zera; fk_ctl on CLAUDE_CODE_SESSION_ID=sid-outra; [ "$fk_verbo" = unpin ] && rm -f "$(ml_sessions_dir)/sid-outra"
  rm -f "$FK/parando"
  ( fk_ctl "$fk_verbo" CLAUDE_CODE_SESSION_ID=sid-outra FK_STOP_ATRASO=1 ) & fk_a=$!
  fk_espera_arq "$FK/parando"; fk_ctl on; wait "$fk_a"
  assert_eq "$FK_RC/$(fk_vivo)/$(ls "$(ml_sessions_dir)")" "0/vivo/sid-fk" "F2: on cruzando com $fk_verbo de outra sessao: guardiao vivo e sessao registrada"
done

# Trava: espera com limite, nada muda, e o guardiao nao herda o descritor
fk_zera; fk_ctl on
assert_eq "$(fk_vivo)/$([ -e "$fk_trava" ] && flock -n "$fk_trava" true && echo livre || echo presa)" "vivo/livre" "trava: solta depois do on, com o guardiao vivo"
exec 8>"$fk_trava"; flock -w 5 8
for fk_verbo in on off limpar; do
  fk_t0=$EPOCHSECONDS; fk_ctl "$fk_verbo" MANTER_LOCK_WAIT=1
  case "$fk_verbo" in on|pin) fk_rot='NÃO ARMOU' ;; *) fk_rot='NADA MUDOU' ;; esac
  assert_eq "$(fk_erro)/$(fk_tem "$FK_OUT" "$fk_rot")/$(fk_vivo)/$(ml_count)/$(( EPOCHSECONDS - fk_t0 < 10 ))" "erro/sim/vivo/1/1" "trava presa: $fk_verbo desiste no limite, diz $fk_rot e nao muda nada"
done
exec 8>&-
mkdir -p "$FK/sem_flock"
for fk_p in env bash dirname basename stat sleep find wc tr grep sed rm mkdir chmod cat id pgrep head ls setsid; do ln -sf "$(command -v "$fk_p")" "$FK/sem_flock/$fk_p"; done
fk_zera; fk_ctl on PATH="$FK/bin:$FK/sem_flock"
assert_eq "$(fk_erro)/$(fk_tem "$FK_OUT" 'NÃO ARMOU')/$(fk_tem "$FK_OUT" flock)/$(ml_count)" "erro/sim/sim/0" "trava: sem flock no PATH, on diz NÃO ARMOU e o motivo"

# F3: motivo sem caractere de controle e com teto (o corte nao parte um caractere ao meio)
fk_zera
for fk_n in 0 1; do
  fk_ctl on FK_MODO=falha FK_ERRO="$(printf '\033]0;x\007\r\b\302\233')$(printf 'a%.0s' $(seq "$fk_n"))$(printf 'é%.0s' $(seq 5000))"
  r="$(printf '%s' "$FK_OUT" | LC_ALL=C tr -d '\n' | LC_ALL=C grep -qP '[\x00-\x1f\x7f]|\xc2[\x80-\x9f]' && echo sujo || echo limpo)"
  printf '%s' "$FK_OUT" | iconv -f UTF-8 -t UTF-8 >/dev/null 2>&1 && r="$r/utf8" || r="$r/quebrado"
  assert_eq "$r/$(( $(printf '%s' "$FK_OUT" | wc -c) <= 600 ))/$(fk_tem "$FK_OUT" 'NÃO ARMOU')" "limpo/utf8/1/sim" "F3: motivo sem controle, UTF-8 valido e curto (deslocamento $fk_n)"
done

# F4: espera invalida cai no padrao, sem abortar com o guardiao de pe
for fk_e in abc 10s 08 0 -1; do
  fk_zera; fk_ctl on MANTER_ARM_WAIT="$fk_e"
  assert_eq "$FK_RC/$FK_OUT/$(fk_vivo)" "0/armado (sessoes: 1)/vivo" "F4: MANTER_ARM_WAIT=$fk_e usa o padrao e arma"
done

# F5: o guardiao recebe CLAUDE_CONFIG_DIR e salva o transcript de config fora do padrao
fk_zera; fk_cfg="$SANDBOX/cfg"; mkdir -p "$fk_cfg/projects/p" "$SANDBOX/casa"
printf 'conversa\n' > "$fk_cfg/projects/p/sid-fk.jsonl"; printf '3\n' > "$FK/cap3"; printf '0\n' > "$FK/ac0"
fk_ctl on HOME="$SANDBOX/casa" CLAUDE_CONFIG_DIR="$fk_cfg" MANTER_PROJECTS_DIR= MANTER_SNAP_DIR= \
  MANTER_BAT_CAPACITY_FILE="$FK/cap3" MANTER_AC_ONLINE_FILE="$FK/ac0"
r=nao; for _ in $(seq 40); do [ -n "$(find "$fk_cfg/manter_ligado_snapshots" -name sid-fk.meta 2>/dev/null)" ] && { r=sim; break; }; sleep 0.05; done
assert_eq "$FK_RC/$r" "0/sim" "F5: com CLAUDE_CONFIG_DIR fora do padrao, a bateria critica salva o transcript"
fk_derruba

echo "---"
[ "$FAILS" -eq 0 ] && echo "TODOS OS TESTES PASSARAM" || { echo "$FAILS FALHA(S)"; exit 1; }

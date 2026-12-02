#!/usr/bin/env bash
# Testes do vigia.sh (skill eficacia). Tudo num HOME temporario: nunca toca o HOME real.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
VIGIA="$DIR/bin/vigia.sh"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }
assert_not() { if printf '%s' "$1" | grep -qF -- "$2"; then fail "$3 (nao devia ter '$2')"; else pass "$3"; fi; }

SANDBOX="$(mktemp -d)"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export XDG_CONFIG_HOME="$SANDBOX/conf"
ST="$XDG_STATE_HOME/bigtech-eficacia"
SESS="$HOME/.claude/sessions"
PROJ="$HOME/.claude/projects"
mkdir -p "$SESS" "$PROJ"

# Stub do aviso: grava a mensagem num arquivo em vez de tocar o celular.
cat > "$SANDBOX/notify.sh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$1" >> "$SANDBOX/avisos.txt"
STUB
chmod +x "$SANDBOX/notify.sh"
export EFICACIA_NOTIFY_CMD="$SANDBOX/notify.sh"

NOW_MS=$(( EPOCHSECONDS * 1000 ))
# mk_sess <arquivo> <pid> <nome> <status> <statusUpdatedAt_ms> <cwd>
mk_sess() {
  printf '{"pid":%s,"name":"%s","cwd":"%s","status":"%s","statusUpdatedAt":%s,"updatedAt":%s}\n' \
    "$2" "$3" "$6" "$4" "$5" "$NOW_MS" > "$SESS/$1.json"
}

PID_VIVO=$$          # o proprio teste: existe durante toda a rodada
PID_MORTO=99999999   # acima do pid_max (4194304): nunca existe

# Fixtures:
#  alfa : waiting ha 20 min (ESPERANDO), updatedAt fresco (nao pode contar como batimento)
#  beta : busy agora, sem transcript, statusUpdatedAt recente (OCUPADA: evidencia de busy)
#  gama : esperada, pid morto (MORTA, so com config)
#  delta: busy, arquivo de parada (PARADA, nunca desvio)
#  eps  : busy, transcript velho de 40 min (TRAVADA)
mk_sess alfa  "$PID_VIVO" alfa  waiting $(( NOW_MS - 20*60*1000 )) "$SANDBOX/work/alfa"
mk_sess beta  "$PID_VIVO" beta  busy    "$NOW_MS" "$SANDBOX/work/beta"
mk_sess gama  "$PID_MORTO" gama busy    "$NOW_MS" "$SANDBOX/work/gama"
mk_sess delta "$PID_VIVO" delta busy    "$NOW_MS" "$SANDBOX/work/delta"
mk_sess eps   "$PID_VIVO" eps   busy    "$NOW_MS" "$SANDBOX/work/eps"

mkdir -p "$ST/parada"; : > "$ST/parada/delta"
slug_eps="$(printf '%s' "$SANDBOX/work/eps" | sed 's/[^A-Za-z0-9]/-/g')"
mkdir -p "$PROJ/$slug_eps"; : > "$PROJ/$slug_eps/eps-antigo.jsonl"
touch -d '40 minutes ago' "$PROJ/$slug_eps/eps-antigo.jsonl"

echo "== dry-run sem config (gama nao e esperada)"
out="$(bash "$VIGIA" check --dry-run 2>&1)"; rc=$?
assert_eq "$rc" "0" "dry-run sai 0"
assert_has "$out" "ESPERANDO" "a: detecta ESPERANDO"
assert_has "$out" "TRAVADA" "d: detecta TRAVADA"
assert_not "$out" "MORTA" "b: sem config, gama nao vira MORTA"
assert_not "$(printf "%s" "$out" | grep "^desvio")" "delta" "c: parada nao vira desvio"
if [ ! -e "$ST/log.tsv" ] && [ ! -e "$ST/desvios.txt" ]; then pass "dry-run nao grava estado"; else fail "dry-run gravou estado"; fi
if [ ! -e "$SANDBOX/avisos.txt" ]; then pass "dry-run nao avisa"; else fail "dry-run avisou"; fi

echo "== config com esperada gama"
mkdir -p "$XDG_CONFIG_HOME/bigtech"
printf '{"esperadas":["gama"]}\n' > "$XDG_CONFIG_HOME/bigtech/eficacia.json"
out="$(bash "$VIGIA" check --dry-run 2>&1)"
assert_has "$out" "MORTA" "b: com config, gama vira MORTA"

echo "== passada real: so avisa desvio novo"
bash "$VIGIA" check >/dev/null 2>&1
assert_eq "$(wc -l < "$SANDBOX/avisos.txt" | tr -d ' ')" "3" "primeira passada avisa 3 desvios"
assert_not "$(cat "$SANDBOX/avisos.txt")" "delta" "parada nunca avisa"
bash "$VIGIA" check >/dev/null 2>&1
assert_eq "$(wc -l < "$SANDBOX/avisos.txt" | tr -d ' ')" "3" "segunda passada igual nao avisa de novo"

echo "== log.tsv"
st_de() { awk -F'\t' -v s="$1" '$2==s{v=$3} END{print v}' "$ST/log.tsv"; }
assert_eq "$(st_de alfa)" "esperando" "log: alfa esperando"
assert_eq "$(st_de beta)" "ocupada" "log: beta busy recente sem transcript segue ocupada"
assert_eq "$(st_de gama)" "morta" "log: gama morta"
assert_eq "$(st_de delta)" "parada" "log: delta parada"
assert_eq "$(st_de eps)" "travada" "log: eps travada"

echo "== desvio some e volta"
mk_sess alfa "$PID_VIVO" alfa busy "$NOW_MS" "$SANDBOX/work/alfa"
bash "$VIGIA" check >/dev/null 2>&1
assert_eq "$(wc -l < "$SANDBOX/avisos.txt" | tr -d ' ')" "3" "desvio que some nao avisa"
mk_sess alfa "$PID_VIVO" alfa waiting $(( NOW_MS - 20*60*1000 )) "$SANDBOX/work/alfa"
bash "$VIGIA" check >/dev/null 2>&1
assert_eq "$(wc -l < "$SANDBOX/avisos.txt" | tr -d ' ')" "4" "desvio que volta e novo: avisa de novo"

echo "== status"
out="$(bash "$VIGIA" status 2>&1)"; rc=$?
assert_eq "$rc" "0" "status sai 0"
assert_has "$out" "TOTAL" "status imprime total"
assert_has "$out" "beta" "status lista sessao"

echo "== instalar e remover (systemctl stub, nunca o real)"
mkdir -p "$SANDBOX/bin"
printf '#!/usr/bin/env bash\necho "$*" >> "%s/systemctl.log"\n' "$SANDBOX" > "$SANDBOX/bin/systemctl"
chmod +x "$SANDBOX/bin/systemctl"
PATH="$SANDBOX/bin:$PATH" bash "$VIGIA" instalar --intervalo 7 >/dev/null 2>&1
U="$XDG_CONFIG_HOME/systemd/user"
assert_has "$(cat "$U/bigtech-eficacia.timer" 2>/dev/null)" "OnUnitActiveSec=7min" "instalar grava timer com intervalo"
assert_has "$(cat "$U/bigtech-eficacia.service" 2>/dev/null)" "check" "instalar grava service que roda check"
PATH="$SANDBOX/bin:$PATH" bash "$VIGIA" remover >/dev/null 2>&1
if [ ! -e "$U/bigtech-eficacia.timer" ]; then pass "remover apaga o timer"; else fail "remover nao apagou o timer"; fi

echo "== idle: ociosa acima do limiar vira desvio OCIOSA; recente nao"
# Sandbox proprio: as contagens de desvio dos blocos acima nao mudam.
ISO="$SANDBOX/idle"
mkdir -p "$ISO/home/.claude/sessions" "$ISO/home/.claude/projects"
IDLE_ENV="HOME=$ISO/home XDG_STATE_HOME=$ISO/state XDG_CONFIG_HOME=$ISO/conf"
# kappa: idle ha 20 min (acima do padrao de 10). lambda: idle agora (recente).
printf '{"pid":%s,"name":"kappa","cwd":"%s","status":"idle","statusUpdatedAt":%s}\n' \
  "$PID_VIVO" "$ISO/work/kappa" $(( NOW_MS - 20*60*1000 )) > "$ISO/home/.claude/sessions/kappa.json"
printf '{"pid":%s,"name":"lambda","cwd":"%s","status":"idle","statusUpdatedAt":%s}\n' \
  "$PID_VIVO" "$ISO/work/lambda" "$NOW_MS" > "$ISO/home/.claude/sessions/lambda.json"

out="$(env $IDLE_ENV bash "$VIGIA" check --dry-run 2>&1)"
assert_has "$out" "OCIOSA: kappa (pid $PID_VIVO) ociosa ha 20 min" "a: idle acima do limiar vira OCIOSA"
assert_not "$out" "ocupada" "b: idle nunca cai em ocupada"
assert_not "$out" "OCIOSA: lambda" "c: idle recente nao vira desvio"
assert_has "$out" "lambda" "d: idle recente aparece como linha"
env $IDLE_ENV bash "$VIGIA" check >/dev/null 2>&1
st_idle() { awk -F'\t' -v s="$1" '$2==s{v=$3} END{print v}' "$ISO/state/bigtech-eficacia/log.tsv"; }
assert_eq "$(st_idle kappa)" "ociosa_longa" "e: log: kappa acima do limiar (ociosa_longa)"
assert_eq "$(st_idle lambda)" "ociosa" "f: log: lambda recente (ociosa)"
assert_has "$(cat "$SANDBOX/avisos.txt")" "OCIOSA: kappa" "g: passada real avisa OCIOSA"
assert_not "$(cat "$SANDBOX/avisos.txt")" "OCIOSA: lambda" "h: passada real nao avisa idle recente"
st_out="$(env $IDLE_ENV bash "$VIGIA" status 2>&1)"
# status imprime a tabela de disponibilidade e depois a de tokens: so a primeira linha da sessao.
pct_de() { printf '%s\n' "$st_out" | awk -v s="$1" '$1==s{print $2; exit}'; }
assert_eq "$(pct_de lambda)" "100.0%" "j: status: ociosa recente conta como disponivel"
assert_eq "$(pct_de kappa)" "0.0%" "k: status: OCIOSA acima do limiar sai da disponibilidade"

mkdir -p "$ISO/conf/bigtech"; printf '{"limiar_ociosa_min":25}\n' > "$ISO/conf/bigtech/eficacia.json"
out="$(env $IDLE_ENV bash "$VIGIA" check --dry-run 2>&1)"
assert_not "$out" "OCIOSA: kappa" "i: limiar_ociosa_min na config e respeitado"

echo "== shell (EFI-1): comando em execucao e estado proprio, sem TRAVADA no limiar de ocupada"
# Sandbox proprio, fixtures com JSON escrito a mao (sem statusUpdatedAt de proposito nos casos de mtime).
ESH="$SANDBOX/shell"
mkdir -p "$ESH/home/.claude/sessions" "$ESH/home/.claude/projects"
ESH_ENV="HOME=$ESH/home XDG_STATE_HOME=$ESH/state XDG_CONFIG_HOME=$ESH/conf"
# mk_sh <nome> <idade_transcript_min|-> [idade_statusUpdatedAt_min] : status shell; "-" = sem transcript
mk_sh() {
  local dir="$ESH/work/$1" slug sua="$NOW_MS"
  [ -n "${3:-}" ] && sua=$(( NOW_MS - $3 * 60 * 1000 ))
  slug="$(printf '%s' "$dir" | sed 's/[^A-Za-z0-9]/-/g')"
  printf '{"pid":%s,"name":"%s","cwd":"%s","status":"shell","statusUpdatedAt":%s}\n' \
    "$PID_VIVO" "$1" "$dir" "$sua" > "$ESH/home/.claude/sessions/$1.json"
  if [ "$2" != - ]; then
    mkdir -p "$ESH/home/.claude/projects/$slug"
    : > "$ESH/home/.claude/projects/$slug/$1.jsonl"
    touch -d "$2 minutes ago" "$ESH/home/.claude/projects/$slug/$1.jsonl"
  fi
}
mk_sh shcurto 40   # shell, transcript parado ha 40 min: comando normal, nao e travada
mk_sh shlongo 90   # shell, transcript parado ha 90 min: acima do limiar proprio (60)
mk_sh shsemtr -    # shell sem transcript e statusUpdatedAt recente: executando, nao alarma
mk_sh shsemdata - 90 # shell sem transcript e statusUpdatedAt de 90 min: alarma (F1, nunca silenciar)

out="$(env $ESH_ENV bash "$VIGIA" check --dry-run 2>&1)"
assert_not "$out" "TRAVADA: shcurto" "a: shell com 40 min de transcript nao vira TRAVADA"
assert_has "$out" "TRAVADA: shlongo" "b: shell com 90 min de transcript (acima de 60) ainda alarma TRAVADA"
assert_not "$out" "TRAVADA: shsemtr" "c: shell sem transcript e status recente nao alarma"
assert_has "$out" "TRAVADA: shsemdata" "c2: shell sem transcript com statusUpdatedAt de 90 min alarma"
env $ESH_ENV bash "$VIGIA" check >/dev/null 2>&1
env $ESH_ENV bash "$VIGIA" check >/dev/null 2>&1
st_sh() { awk -F'\t' -v s="$1" '$2==s{v=$3} END{print v}' "$ESH/state/bigtech-eficacia/log.tsv"; }
assert_eq "$(st_sh shcurto)" "executando" "d: log: shell recente registra executando"
assert_eq "$(st_sh shsemtr)" "executando" "e: log: shell sem transcript registra executando"
assert_eq "$(st_sh shlongo)" "travada" "f: log: shell acima do limiar registra travada"
assert_eq "$(st_sh shsemdata)" "travada" "f2: log: shell sem transcript e status velho registra travada"
st_sh_out="$(env $ESH_ENV bash "$VIGIA" status 2>&1)"
pct_sh() { printf '%s\n' "$st_sh_out" | awk -v s="$1" '$1==s{print $2; exit}'; }
assert_eq "$(pct_sh shcurto)" "100.0%" "g: status: executando conta como disponivel"

mkdir -p "$ESH/conf/bigtech"; printf '{"limiar_shell_min":120}\n' > "$ESH/conf/bigtech/eficacia.json"
out="$(env $ESH_ENV bash "$VIGIA" check --dry-run 2>&1)"
assert_not "$out" "TRAVADA: shlongo" "h: limiar_shell_min na config e respeitado (90 min < 120)"
assert_not "$out" "TRAVADA: shsemdata" "h2: limiar_shell_min vale tambem sem transcript (90 min < 120)"

echo "== mtime (EFI-2): sem statusUpdatedAt, a idade vem do mtime do arquivo de sessao"
ETM="$SANDBOX/mtime"
mkdir -p "$ETM/home/.claude/sessions" "$ETM/home/.claude/projects"
ETM_ENV="HOME=$ETM/home XDG_STATE_HOME=$ETM/state XDG_CONFIG_HOME=$ETM/conf"
# mk_ses <nome> <status> <campo_json|-> <idade_arquivo_min> : campo_json e o trecho extra (ou vazio)
# idade negativa = mtime no futuro (relogio desajustado)
mk_ses() {
  local f="$ETM/home/.claude/sessions/$1.json" extra=""
  [ "$3" = - ] || extra=",\"statusUpdatedAt\":$3"
  printf '{"pid":%s,"name":"%s","cwd":"%s","status":"%s"%s}\n' \
    "$PID_VIVO" "$1" "$ETM/work/$1" "$2" "$extra" > "$f"
  touch -d "@$(( EPOCHSECONDS - $4 * 60 ))" "$f"
}
mk_ses zeta  waiting -  20   # waiting sem statusUpdatedAt, arquivo de 20 min: ESPERANDO
mk_ses eta   idle    0  20   # idle com statusUpdatedAt zero, arquivo de 20 min: OCIOSA
mk_ses theta idle    -  0    # idle sem campo, arquivo agora: recente, sem desvio
mk_ses iota  waiting "$NOW_MS" 60  # campo recente vence o mtime antigo: nao alarma

out="$(env $ETM_ENV bash "$VIGIA" check --dry-run 2>&1)"
assert_has "$out" "ESPERANDO: zeta" "i: waiting sem statusUpdatedAt usa mtime e alarma ESPERANDO"
assert_has "$out" "OCIOSA: eta" "j: idle com statusUpdatedAt 0 usa mtime e alarma OCIOSA"
assert_not "$out" "OCIOSA: theta" "k: idle com mtime recente nao alarma"
assert_not "$out" "ESPERANDO: iota" "l: statusUpdatedAt recente vence o mtime antigo"
assert_not "$out" "OCIOSA: iota" "m: statusUpdatedAt recente vence o mtime antigo (idle)"
# F4: data no futuro nao pode silenciar. statusUpdatedAt futuro com mtime antigo: usa o mtime.
mk_ses fut1 idle "$(( NOW_MS + 3600 * 1000 ))" 20
# So mtime futuro, sem outra fonte: nao alarma por idade, mas o relogio desajustado vira desvio.
mk_ses fut2 waiting - -60
out="$(env $ETM_ENV bash "$VIGIA" check --dry-run 2>&1)"
assert_has "$out" "OCIOSA: fut1" "n: statusUpdatedAt futuro cai no mtime antigo e alarma OCIOSA"
assert_has "$out" "RELOGIO: fut2" "o: mtime futuro vira desvio RELOGIO (relogio desajustado)"
assert_not "$out" "ESPERANDO: fut2" "p: mtime futuro nao produz idade negativa nem alarme falso"

echo "== busy sem transcript (F3): envelhece pelo statusUpdatedAt, depois mtime, com guarda de relogio"
EBU="$SANDBOX/busy"
mkdir -p "$EBU/home/.claude/sessions" "$EBU/home/.claude/projects"
EBU_ENV="HOME=$EBU/home XDG_STATE_HOME=$EBU/state XDG_CONFIG_HOME=$EBU/conf"
# busy sem transcript e statusUpdatedAt de 40 min: passa do limiar de travada (15) -> TRAVADA
printf '{"pid":%s,"name":"bfora","cwd":"%s","status":"busy","statusUpdatedAt":%s}\n' \
  "$PID_VIVO" "$EBU/work/bfora" $(( NOW_MS - 40*60*1000 )) > "$EBU/home/.claude/sessions/bfora.json"
# busy sem transcript e statusUpdatedAt recente: ocupada, sem alarme
printf '{"pid":%s,"name":"bdentro","cwd":"%s","status":"busy","statusUpdatedAt":%s}\n' \
  "$PID_VIVO" "$EBU/work/bdentro" "$NOW_MS" > "$EBU/home/.claude/sessions/bdentro.json"
# busy sem transcript e sem statusUpdatedAt, arquivo de 40 min: envelhece pelo mtime -> TRAVADA
printf '{"pid":%s,"name":"bmtime","cwd":"%s","status":"busy"}\n' \
  "$PID_VIVO" "$EBU/work/bmtime" > "$EBU/home/.claude/sessions/bmtime.json"
touch -d "40 minutes ago" "$EBU/home/.claude/sessions/bmtime.json"
# waiting recente: so para conferir o rotulo pt-br (sem alarme)
printf '{"pid":%s,"name":"wrec","cwd":"%s","status":"waiting","statusUpdatedAt":%s}\n' \
  "$PID_VIVO" "$EBU/work/wrec" "$NOW_MS" > "$EBU/home/.claude/sessions/wrec.json"
out="$(env $EBU_ENV bash "$VIGIA" check --dry-run 2>&1)"
assert_not "$out" "TRAVADA: bfora" "q: busy sem transcript na primeira vez vista e desconhecida, nao TRAVADA (A2)"
assert_not "$out" "TRAVADA: bmtime" "r: busy sem transcript e sem status, primeira vez vista, nao alarma (A2)"
assert_not "$out" "TRAVADA: bdentro" "s: busy sem transcript e status recente nao alarma"
env $EBU_ENV bash "$VIGIA" check >/dev/null 2>&1
st_bu() { awk -F'\t' -v s="$1" '$2==s{v=$3} END{print v}' "$EBU/state/bigtech-eficacia/log.tsv"; }
assert_eq "$(st_bu bfora)" "desconhecida" "t: log: busy sem transcript na primeira vez registra desconhecida"
assert_eq "$(st_bu bdentro)" "ocupada" "u: log: busy com statusUpdatedAt recente sem transcript segue ocupada"

echo "== rotulo pt-br: espera recente (DA-89)"
assert_has "$out" "aguardando recente" "v: rotulo de waiting recente em pt-br"
assert_not "$out" "waiting recente" "w: sem o rotulo em ingles"

echo "== futuro nos dois relogios (A1): waiting/idle nunca silenciam; conta da primeira vez vista"
EFU="$SANDBOX/futuro"
mkdir -p "$EFU/home/.claude/sessions" "$EFU/home/.claude/projects" "$EFU/conf/bigtech"
EFU_ENV="HOME=$EFU/home XDG_STATE_HOME=$EFU/state XDG_CONFIG_HOME=$EFU/conf"
printf '{"limiar_espera_min":0,"limiar_ociosa_min":0}\n' > "$EFU/conf/bigtech/eficacia.json"
# statusUpdatedAt e mtime da sessao, ambos 1 h no futuro (relogio adiantado ao gravar)
for s in fwait:waiting fidle:idle; do
  printf '{"pid":%s,"name":"%s","cwd":"%s","status":"%s","statusUpdatedAt":%s}\n' \
    "$PID_VIVO" "${s%%:*}" "$EFU/work/${s%%:*}" "${s##*:}" $(( NOW_MS + 3600*1000 )) > "$EFU/home/.claude/sessions/${s%%:*}.json"
  touch -d "@$(( EPOCHSECONDS + 3600 ))" "$EFU/home/.claude/sessions/${s%%:*}.json"
done
env $EFU_ENV bash "$VIGIA" check >/dev/null 2>&1   # primeira passada: registra a primeira vez vista
sleep 1
out="$(env $EFU_ENV bash "$VIGIA" check --dry-run 2>&1)"
assert_has "$out" "ESPERANDO: fwait" "A1a: waiting com datas no futuro alarma ESPERANDO (idade da primeira vez vista)"
assert_has "$out" "OCIOSA: fidle" "A1b: idle com datas no futuro alarma OCIOSA (idade da primeira vez vista)"

echo "== busy sem transcript (A2): desconhecida, sem TRAVADA falso na primeira vez vista"
EBT="$SANDBOX/busyt"
mkdir -p "$EBT/home/.claude/sessions" "$EBT/home/.claude/projects" "$EBT/conf/bigtech"
EBT_ENV="HOME=$EBT/home XDG_STATE_HOME=$EBT/state XDG_CONFIG_HOME=$EBT/conf"
printf '{"limiar_travada_min":0}\n' > "$EBT/conf/bigtech/eficacia.json"
# busy vivo, sem transcript, statusUpdatedAt de 40 min (turno longo sem trocar de status)
printf '{"pid":%s,"name":"bvivo","cwd":"%s","status":"busy","statusUpdatedAt":%s}\n' \
  "$PID_VIVO" "$EBT/work/bvivo" $(( NOW_MS - 40*60*1000 )) > "$EBT/home/.claude/sessions/bvivo.json"
out="$(env $EBT_ENV bash "$VIGIA" check --dry-run 2>&1)"
assert_not "$out" "TRAVADA: bvivo" "A2a: busy sem transcript na primeira vez vista nao alarma TRAVADA"
env $EBT_ENV bash "$VIGIA" check >/dev/null 2>&1
sleep 1
out="$(env $EBT_ENV bash "$VIGIA" check --dry-run 2>&1)"
assert_not "$out" "TRAVADA: bvivo" "F3: turno longo sem transcript com status inalterado nao alarma TRAVADA"
assert_eq "$(printf "%s\n" "$out" | awk -F"\t" '$2=="bvivo"{print $1}')" "desconhecida" "F3: turno longo sem transcript fica desconhecida"

echo "== shell com datas no futuro (A4): conta da primeira vez vista"
ESF="$SANDBOX/shellfut"
mkdir -p "$ESF/home/.claude/sessions" "$ESF/home/.claude/projects" "$ESF/conf/bigtech"
ESF_ENV="HOME=$ESF/home XDG_STATE_HOME=$ESF/state XDG_CONFIG_HOME=$ESF/conf"
printf '{"limiar_shell_min":0}\n' > "$ESF/conf/bigtech/eficacia.json"
printf '{"pid":%s,"name":"shfut","cwd":"%s","status":"shell","statusUpdatedAt":%s}\n' \
  "$PID_VIVO" "$ESF/work/shfut" $(( NOW_MS + 3600*1000 )) > "$ESF/home/.claude/sessions/shfut.json"
touch -d "@$(( EPOCHSECONDS + 3600 ))" "$ESF/home/.claude/sessions/shfut.json"
env $ESF_ENV bash "$VIGIA" check >/dev/null 2>&1
sleep 1
out="$(env $ESF_ENV bash "$VIGIA" check --dry-run 2>&1)"
assert_has "$out" "TRAVADA: shfut" "A4a: shell com datas no futuro e sem transcript alarma TRAVADA apos a primeira vez vista"

echo "== estado adulterado (A5): valor nao numerico no vistos nao executa nada"
EINJ="$SANDBOX/inj"
mkdir -p "$EINJ/home/.claude/sessions" "$EINJ/home/.claude/projects" "$EINJ/state/bigtech-eficacia/vistos" "$EINJ/conf"
EINJ_ENV="HOME=$EINJ/home XDG_STATE_HOME=$EINJ/state XDG_CONFIG_HOME=$EINJ/conf"
MARCA="$EINJ/pwned"
SUA_INJ=$(( NOW_MS - 40*60*1000 ))
printf '{"pid":%s,"name":"pwn","cwd":"%s","status":"busy","statusUpdatedAt":%s}\n' \
  "$PID_VIVO" "$EINJ/work/pwn" "$SUA_INJ" > "$EINJ/home/.claude/sessions/pwn.json"
printf 'busy:%s\ta[$(touch %s)]\n' "$(( SUA_INJ / 1000 ))" "$MARCA" > "$EINJ/state/bigtech-eficacia/vistos/s_pwn"
env $EINJ_ENV bash "$VIGIA" check >/dev/null 2>&1
env $EINJ_ENV bash "$VIGIA" check --dry-run >/dev/null 2>&1
if [ -e "$MARCA" ]; then fail "A5: valor adulterado executou comando (marca criada)"; else pass "A5: valor adulterado nao executa comando"; fi

echo "== vistos como link simbolico (A6): nao le nem escreve fora do estado"
ESY="$SANDBOX/sym"
mkdir -p "$ESY/home/.claude/sessions" "$ESY/home/.claude/projects" "$ESY/state/bigtech-eficacia/vistos" "$ESY/conf" "$ESY/alvo"
ESY_ENV="HOME=$ESY/home XDG_STATE_HOME=$ESY/state XDG_CONFIG_HOME=$ESY/conf"
printf 'alvo intacto\n' > "$ESY/alvo/arquivo"
ln -s "$ESY/alvo/arquivo" "$ESY/state/bigtech-eficacia/vistos/s_lnk"
printf '{"pid":%s,"name":"lnk","cwd":"%s","status":"busy","statusUpdatedAt":%s}\n' \
  "$PID_VIVO" "$ESY/work/lnk" $(( NOW_MS - 40*60*1000 )) > "$ESY/home/.claude/sessions/lnk.json"
env $ESY_ENV bash "$VIGIA" check >/dev/null 2>&1
assert_eq "$(cat "$ESY/alvo/arquivo")" "alvo intacto" "A6: link simbolico em vistos nao e escrito"

echo "== estado sem escrita (F1): vistos nao gravavel alarma ESTADO, nunca silencio"
EWR="$SANDBOX/semescrita"
mkdir -p "$EWR/home/.claude/sessions" "$EWR/home/.claude/projects" "$EWR/state/bigtech-eficacia" "$EWR/conf/bigtech"
EWR_ENV="HOME=$EWR/home XDG_STATE_HOME=$EWR/state XDG_CONFIG_HOME=$EWR/conf"
printf '{"limiar_espera_min":0}\n' > "$EWR/conf/bigtech/eficacia.json"
: > "$EWR/state/bigtech-eficacia/vistos"   # arquivo comum no lugar do diretorio: nada pode ser gravado
printf '{"pid":%s,"name":"fwr","cwd":"%s","status":"waiting","statusUpdatedAt":%s}\n' \
  "$PID_VIVO" "$EWR/work/fwr" $(( NOW_MS + 3600*1000 )) > "$EWR/home/.claude/sessions/fwr.json"
touch -d "@$(( EPOCHSECONDS + 3600 ))" "$EWR/home/.claude/sessions/fwr.json"
: > "$SANDBOX/avisos.txt"
env $EWR_ENV bash "$VIGIA" check >/dev/null 2>&1; rc=$?
assert_eq "$rc" "0" "F1: passada com estado sem escrita nao aborta"
assert_has "$(cat "$SANDBOX/avisos.txt")" "ESTADO" "F1: sem escrita no vistos alarma ESTADO (nao silencia)"

echo "== link simbolico no vistos (F2): recusa e alarma ESTADO, nunca silencio"
EL2="$SANDBOX/linkalarm"
mkdir -p "$EL2/home/.claude/sessions" "$EL2/home/.claude/projects" "$EL2/state/bigtech-eficacia/vistos" "$EL2/conf/bigtech" "$EL2/alvo"
EL2_ENV="HOME=$EL2/home XDG_STATE_HOME=$EL2/state XDG_CONFIG_HOME=$EL2/conf"
printf '{"limiar_espera_min":0}\n' > "$EL2/conf/bigtech/eficacia.json"
printf 'alvo intacto\n' > "$EL2/alvo/arquivo"
ln -s "$EL2/alvo/arquivo" "$EL2/state/bigtech-eficacia/vistos/s_flk"
printf '{"pid":%s,"name":"flk","cwd":"%s","status":"waiting","statusUpdatedAt":%s}\n' \
  "$PID_VIVO" "$EL2/work/flk" $(( NOW_MS + 3600*1000 )) > "$EL2/home/.claude/sessions/flk.json"
touch -d "@$(( EPOCHSECONDS + 3600 ))" "$EL2/home/.claude/sessions/flk.json"
: > "$SANDBOX/avisos.txt"
env $EL2_ENV bash "$VIGIA" check >/dev/null 2>&1
assert_has "$(cat "$SANDBOX/avisos.txt")" "ESTADO" "F2: link no vistos alarma ESTADO (recusado, nao silencia)"
assert_eq "$(cat "$EL2/alvo/arquivo")" "alvo intacto" "F2: alvo do link intacto"

echo "== config invalida sai 2"
printf 'nao e json' > "$XDG_CONFIG_HOME/bigtech/eficacia.json"
bash "$VIGIA" check --dry-run >/dev/null 2>&1; rc=$?
assert_eq "$rc" "2" "config invalida: exit 2"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

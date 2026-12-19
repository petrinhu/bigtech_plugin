#!/usr/bin/env bash
# AP-4e (mutacao independente AP-4c): instalar e remover o timer em pasta fixa (V44, V45, V47, V49, V53).
# HOME, XDG e systemctl sao falsos: o timer real nunca e tocado; o stub grava os argumentos.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
VIGIA="$DIR/bin/vigia.sh"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }

SANDBOX="$(realpath "$(mktemp -d)")"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_DATA_HOME="$SANDBOX/data"
export XDG_CONFIG_HOME="$SANDBOX/conf"
export XDG_STATE_HOME="$SANDBOX/state"
mkdir -p "$HOME" "$SANDBOX/bin"
DATA="$XDG_DATA_HOME/bigtech-eficacia"
UNIT="$XDG_CONFIG_HOME/systemd/user"
printf '#!/usr/bin/env bash\necho "$*" >> "%s/systemctl.log"\n' "$SANDBOX" > "$SANDBOX/bin/systemctl"
chmod +x "$SANDBOX/bin/systemctl"
export PATH="$SANDBOX/bin:$PATH"

echo "== 1. instalar a partir da propria pasta fixa e um no-op seguro (V44)"
bash "$VIGIA" instalar --intervalo 5 >/dev/null 2>&1
bash "$DATA/vigia.sh" instalar --intervalo 5 >/dev/null 2>&1; rc=$?
assert_eq "$rc" "0" "instalar rodado da copia fixa sai com rc 0 (origem igual ao destino)"
assert_eq "$([ -x "$DATA/vigia.sh" ] && echo ok || echo falta)" "ok" "a copia fixa continua no lugar"

echo "== 2. copias do timer com modo 700 (V45)"
assert_eq "$(stat -c %a "$DATA/vigia.sh" 2>/dev/null)" "700" "vigia.sh da pasta fixa tem modo 700"
assert_eq "$(stat -c %a "$DATA/escreve_fila.py" 2>/dev/null)" "700" "escreve_fila.py da pasta fixa tem modo 700"

echo "== 3. intervalo 0 e recusado (V47)"
rm -f "$SANDBOX/systemctl.log"
bash "$VIGIA" instalar --intervalo 0 >/dev/null 2>&1; rc=$?
assert_eq "$rc" "2" "instalar --intervalo 0 sai com rc 2"

echo "== 4. o timer dispara 2 min depois do boot (V49)"
bash "$VIGIA" instalar --intervalo 5 >/dev/null 2>&1
assert_has "$(cat "$UNIT/bigtech-eficacia.timer" 2>/dev/null)" "OnBootSec=2min" "OnBootSec de 2 min na unit do timer"

echo "== 5. remover desliga o timer no systemd antes de apagar (V53)"
rm -f "$SANDBOX/systemctl.log"
bash "$VIGIA" remover >/dev/null 2>&1
assert_has "$(cat "$SANDBOX/systemctl.log" 2>/dev/null)" "--user disable --now bigtech-eficacia.timer" "remover pede systemctl --user disable --now do timer"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OK"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

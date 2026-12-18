#!/usr/bin/env bash
# vigia.sh check: um desvio novo vai para a fila sem raiz SO quando a sessao que desviou esta num
# projeto dorminte (AP4B-08, decisao do lider de 18/12/2026). Desvio de projeto acordado avisa o
# celular, como antes. Desvio sem sessao viva (MORTA) nao tem projeto para atribuir: avisa o celular.
# Leitor = stub seletivo (STUB_DORME lista os cwds que dormem); HOME, configuracao e estado em mktemp.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
VIGIA="$DIR/bin/vigia.sh"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }
assert_not_has() { if printf '%s' "$1" | grep -qF -- "$2"; then fail "$3 (contem '$2')"; else pass "$3"; fi; }

SANDBOX="$(mktemp -d)"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export XDG_CONFIG_HOME="$SANDBOX/conf"
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
export AUTOPILOT_READER="$DIR/tests/stub_leitor.py"
export AUTOPILOT_TEST=1
export STUB_LEITOR_MODO=seletivo
STATE="$XDG_STATE_HOME/bigtech-eficacia"
FILA="$STATE/fila.md"
AVISOS="$SANDBOX/avisos.txt"
SESS="$CLAUDE_CONFIG_DIR/sessions"
ALFA="$SANDBOX/work/alfa"; BETA="$SANDBOX/work/beta"
mkdir -p "$HOME" "$SESS" "$ALFA" "$BETA" "$XDG_CONFIG_HOME/bigtech"
export STUB_DORME="$BETA"

# Notificacao de teste: anexa a mensagem ao arquivo de avisos.
printf '#!/usr/bin/env bash\nprintf "%%s\\n" "$1" >> "%s"\n' "$AVISOS" > "$SANDBOX/notifica.sh"
chmod +x "$SANDBOX/notifica.sh"
export EFICACIA_NOTIFY_CMD="$SANDBOX/notifica.sh"

# Duas sessoes vivas, ambas paradas esperando desde a epoca (ESPERANDO em cada passada):
# alfa num projeto acordado, beta num projeto dorminte. Gama esta esperada e nao tem sessao (MORTA).
printf '{"pid":%s,"sessionId":"sid-alfa","name":"alfa","cwd":"%s","status":"waiting","statusUpdatedAt":1000}\n' "$$" "$ALFA" > "$SESS/alfa.json"
printf '{"pid":%s,"sessionId":"sid-beta","name":"beta","cwd":"%s","status":"waiting","statusUpdatedAt":1000}\n' "$PPID" "$BETA" > "$SESS/beta.json"
printf '{"esperadas":["gama"]}\n' > "$XDG_CONFIG_HOME/bigtech/eficacia.json"

echo "== 1. desvio de sessao em projeto dorminte vai para a fila, sem raiz"
bash "$VIGIA" check >/dev/null 2>&1
fila="$(cat "$FILA" 2>/dev/null)"
assert_has "$fila" "ESPERANDO: beta" "desvio de beta (projeto dorminte) entrou na fila"
bloco_beta="$(printf '%s\n' "$fila" | sed -n '/sessao: vigia/,$p')"
assert_not_has "$bloco_beta" "- PROJETO:" "item de desvio na fila nao tem raiz de projeto"

echo "== 2. desvio de sessao em projeto acordado avisa o celular, nao entra na fila"
avisos="$(cat "$AVISOS" 2>/dev/null)"
assert_has "$avisos" "ESPERANDO: alfa" "desvio de alfa (projeto acordado) avisou o celular"
assert_not_has "$fila" "ESPERANDO: alfa" "desvio de alfa nao entrou na fila"
assert_not_has "$avisos" "ESPERANDO: beta" "desvio de beta (dorminte) nao avisou o celular"

echo "== 3. desvio sem sessao viva (MORTA) avisa o celular mesmo com um projeto dorminte"
assert_has "$avisos" "MORTA: gama" "MORTA sem sessao avisa o celular"
assert_not_has "$fila" "MORTA: gama" "MORTA sem sessao nao entrou na fila"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

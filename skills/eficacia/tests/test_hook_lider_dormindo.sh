#!/usr/bin/env bash
# Testes do hook lider_dormindo (AP-4b: o portao e o veredito de skills/autopilot/bin/estado.py,
# trocado aqui pelo stub tests/stub_leitor.py). HOME temporario.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
HOOK="$DIR/bin/hook_lider_dormindo.sh"
VIGIA="$DIR/bin/vigia.sh"
export AUTOPILOT_READER="$DIR/tests/stub_leitor.py"
export AUTOPILOT_TEST=1
export STUB_LEITOR_MODO=acordado
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }

SANDBOX="$(mktemp -d)"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
mkdir -p "$SANDBOX/proj"

# Entrada de exemplo no formato de evento PreToolUse (cwd e a raiz do projeto para o portao).
EVT="{\"hook_event_name\":\"PreToolUse\",\"tool_name\":\"AskUserQuestion\",\"cwd\":\"$SANDBOX/proj\",\"tool_input\":{\"questions\":[]}}"

echo "== hook sem janela valida: silencio e saida 0"
out="$(printf '%s' "$EVT" | bash "$HOOK")"; rc=$?
assert_eq "$rc" "0" "sem janela valida: exit 0"
assert_eq "$out" "" "sem janela valida: nenhuma saida"

echo "== janela valida (stub dormindo); hook nega"
export STUB_LEITOR_MODO=dormindo STUB_LEITOR_RAIZ="$SANDBOX/proj"
out="$(printf '%s' "$EVT" | bash "$HOOK")"; rc=$?
assert_eq "$rc" "0" "com bandeira: exit 0 (a negacao vai no JSON)"
assert_has "$out" '"permissionDecision":"deny"' "com bandeira: nega"
assert_has "$out" '"hookEventName":"PreToolUse"' "com bandeira: evento PreToolUse"
assert_has "$out" "leader asleep" "com bandeira: motivo presente"
# AP-4c: a decisao do C-level vai ao log unico do projeto (protocolo, secao 6), nunca a vigia.sh registrar.
assert_has "$out" "decision log of the project (autopilot protocol, section 6)" "com bandeira: motivo manda a decisao ao log do projeto"
if printf '%s' "$out" | grep -qF "registrar"; then fail "com bandeira: motivo ainda cita vigia.sh registrar"; else pass "com bandeira: motivo sem vigia.sh registrar"; fi
if printf '%s' "$out" | python3 -c 'import json,sys; json.load(sys.stdin)' 2>/dev/null; then
  pass "saida com bandeira e JSON valido"
else
  fail "saida com bandeira nao e JSON valido"
fi

echo "== entregar nao mexe no flag do autopilot; sem janela valida o hook fica calado"
FLAGDIR="$CLAUDE_CONFIG_DIR/autonomo"; mkdir -p "$FLAGDIR" && chmod 700 "$FLAGDIR"
printf 'flag-de-teste\n' > "$FLAGDIR/proj-0000.json"; chmod 600 "$FLAGDIR/proj-0000.json"
bash "$VIGIA" entregar --projeto "$SANDBOX" < /dev/null >/dev/null
assert_eq "$(cat "$FLAGDIR/proj-0000.json")" "flag-de-teste" "entregar nao toca o flag do autopilot"
export STUB_LEITOR_MODO=acordado
out="$(printf '%s' "$EVT" | bash "$HOOK")"; rc=$?
assert_eq "$rc" "0" "sem janela valida de novo: exit 0"
assert_eq "$out" "" "sem janela valida de novo: silencio"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

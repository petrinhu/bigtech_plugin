#!/usr/bin/env bash
# Testes do fim de turno (skills/eficacia): tabela de decisao em Python (unittest) e o hook ponta a ponta.
# HOME, XDG_STATE_HOME, XDG_CONFIG_HOME e CLAUDE_CONFIG_DIR em diretorio temporario: nunca le a config real.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
HOOK="$DIR/bin/hook_fim_turno.sh"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }

SANDBOX="$(mktemp -d)"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export XDG_CONFIG_HOME="$SANDBOX/conf"
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
export FIM_TURNO_TEST=1
export FIM_TURNO_AGORA="2026-12-23T10:00:00-03:00"
export FIM_TURNO_CARGA=1.0
export FIM_TURNO_RAM_KIB=$((8 * 1024 * 1024))
export FIM_TURNO_NUCLEOS=16
mkdir -p "$HOME" "$XDG_CONFIG_HOME/bigtech" "$CLAUDE_CONFIG_DIR"

echo "== 1. tabela de decisao (unittest)"
if python3 -I "$DIR/tests/test_fim_turno_decisao.py" >"$SANDBOX/unit.txt" 2>&1; then
  pass "test_fim_turno_decisao.py: todos os casos"
else
  fail "test_fim_turno_decisao.py falhou"; sed -n '1,40p' "$SANDBOX/unit.txt"
fi

ENTRADA='{"session_id":"sess-hook","stop_hook_active":false,"background_tasks":[],"hook_event_name":"Stop"}'

echo "== 2. hook sem config: silencio"
out="$(printf '%s' "$ENTRADA" | bash "$HOOK")"; rc=$?
assert_eq "$rc" "0" "sem config: exit 0"
assert_eq "$out" "" "sem config: nenhuma saida"

echo "== 3. config ligada: bloqueio de uma vez, depois declarado, depois silencio"
printf '{"fim_de_turno": true}\n' > "$XDG_CONFIG_HOME/bigtech/eficacia.json"
out="$(printf '%s' "$ENTRADA" | bash "$HOOK")"; rc=$?
assert_eq "$rc" "0" "ligada: exit 0"
assert_has "$out" '"decision": "block"' "ligada: bloqueia"
assert_has "$out" "declarar sess-hook" "ligada: motivo ensina a declarar com o id da sessao"
python3 -I "$DIR/bin/fim_turno.py" declarar sess-hook pausa >/dev/null
out="$(printf '%s' "$ENTRADA" | bash "$HOOK")"
assert_eq "$out" "" "declarado: para"

echo "== 4. stop_hook_active verdadeiro: silencio (sem laco)"
out="$(printf '%s' '{"session_id":"sess-x","stop_hook_active":true,"background_tasks":[]}' | bash "$HOOK")"
assert_eq "$out" "" "stop_hook_active: nao bloqueia de novo"

echo "== 5. entrada invalida: fail-open, exit 0"
out="$(printf '%s' 'nao e json' | bash "$HOOK")"; rc=$?
assert_eq "$rc" "0" "entrada invalida: exit 0"
assert_eq "$out" "" "entrada invalida: silencio"

echo "== 6. agentes vivos demais: silencio"
printf '{"fim_de_turno": true}\n' > "$XDG_CONFIG_HOME/bigtech/eficacia.json"
out="$(printf '%s' '{"session_id":"sess-ag","stop_hook_active":false,"background_tasks":[{"type":"subagent","status":"running"},{"type":"subagent","status":"running"},{"type":"subagent","status":"running"},{"type":"subagent","status":"running"}]}' | bash "$HOOK")"
assert_eq "$out" "" "quatro agentes vivos: nao bloqueia"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

#!/usr/bin/env bash
# Desvios do vigia com o portao do autopilot (AP-4b, decisao do lider). While any project sleeps,
# a new deviation becomes a queue item WITHOUT a project root: only the plain entregar delivers it.
# Awake, or reader error (fail-open = alert): the phone is notified, as before, and no item is queued.
# HOME, XDG_STATE_HOME and XDG_CONFIG_HOME live in mktemp; the reader is the stub (AUTOPILOT_TEST=1).
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
VIGIA="$DIR/bin/vigia.sh"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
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
export AUTOPILOT_TEST=1
export STUB_LEITOR_RAIZ="$SANDBOX/work/alfa"
STATE="$XDG_STATE_HOME/bigtech-eficacia"
FILA="$STATE/fila.md"
AVISOS="$SANDBOX/avisos.txt"
SESS="$CLAUDE_CONFIG_DIR/sessions"
mkdir -p "$SESS" "$SANDBOX/work/alfa" "$SANDBOX/cfg"

# Notifier stub: appends each message to avisos.txt instead of calling the phone.
cat > "$SANDBOX/notify.sh" <<'EOF'
#!/bin/sh
printf '%s\n' "$1" >> "$SANDBOX_AVISOS"
EOF
chmod +x "$SANDBOX/notify.sh"
export SANDBOX_AVISOS="$AVISOS"
export EFICACIA_NOTIFY_CMD="$SANDBOX/notify.sh"

# One live session, waiting since the epoch: the detector raises ESPERANDO on every pass.
printf '{"pid":%s,"sessionId":"sid-alfa","name":"alfa","cwd":"%s","status":"waiting","statusUpdatedAt":1000,"updatedAt":0}\n' \
  "$$" "$SANDBOX/work/alfa" > "$SESS/alfa.json"

# reset: clears the queue, the notifications and the "already notified" memory of the detector.
reset() { rm -rf "$STATE" "$AVISOS"; mkdir -p "$STATE"; }

echo "== dormindo: desvio novo vira item da fila sem raiz, e nao avisa o celular"
reset
export STUB_LEITOR_MODO=dormindo
out="$(bash "$VIGIA" check 2>&1)"; rc=$?
assert_eq "$rc" "0" "check com projeto dormindo: rc 0"
if [ ! -e "$AVISOS" ]; then pass "dormindo: nenhuma notificacao ao celular"; else fail "dormindo: avisou o celular ($(cat "$AVISOS"))"; fi
fila="$(cat "$FILA" 2>/dev/null || true)"
assert_has "$fila" "- DESVIO: " "dormindo: a fila recebe o desvio"
assert_has "$fila" "ESPERANDO" "dormindo: o item traz o motivo do desvio"
assert_has "$fila" "- sessao: vigia" "dormindo: o item tem o cabecalho da sessao vigia"
assert_not_has "$fila" "- PROJETO:" "dormindo: o item do desvio nao tem raiz de projeto"

echo "== a raiz nao tira o desvio da entrega simples; o --projeto nao o entrega"
out="$(bash "$VIGIA" entregar --projeto "$SANDBOX/work/alfa" < /dev/null 2>&1)"
if [ -e "$FILA" ] && grep -qF -- "- DESVIO: " "$FILA"; then pass "--projeto deixa o desvio na fila"; else fail "--projeto entregou ou perdeu o desvio"; fi
out="$(bash "$VIGIA" entregar < /dev/null 2>&1)"
assert_has "$out" "ESPERANDO" "entregar simples imprime o desvio"
if [ ! -e "$FILA" ]; then pass "entregar simples tirou a fila da raiz"; else fail "entregar simples deixou a fila"; fi

echo "== acordado (sem janela valida): notifica o celular, sem item na fila"
reset
export STUB_LEITOR_MODO=acordado
bash "$VIGIA" check >/dev/null 2>&1
assert_has "$(cat "$AVISOS" 2>/dev/null)" "ESPERANDO" "acordado: notifica o desvio"
if [ ! -e "$FILA" ]; then pass "acordado: nada entra na fila"; else fail "acordado: enfileirou o desvio"; fi

echo "== falha do leitor: fail-open, o celular e avisado"
reset
export STUB_LEITOR_MODO=erro
bash "$VIGIA" check >/dev/null 2>"$SANDBOX/err_erro"
assert_has "$(cat "$AVISOS" 2>/dev/null)" "ESPERANDO" "leitor com erro: notifica o desvio"
if [ ! -e "$FILA" ]; then pass "leitor com erro: nada entra na fila"; else fail "leitor com erro: enfileirou o desvio"; fi

echo "== check --dry-run nao grava nem avisa, mesmo dormindo"
reset
export STUB_LEITOR_MODO=dormindo
bash "$VIGIA" check --dry-run >/dev/null 2>&1
if [ ! -e "$FILA" ] && [ ! -e "$AVISOS" ]; then pass "dry-run: sem fila e sem aviso"; else fail "dry-run gravou ou avisou"; fi

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

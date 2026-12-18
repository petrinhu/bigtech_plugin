#!/usr/bin/env bash
# Testes dos follow-ups da revisao SEC-EF1b: rc do acordar quando a pasta arquivo/ falha,
# lock da fila mantido pelo filho (SIGTERM so no helper), e pasta de estado ancorada por fd (TOCTOU).
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
VIGIA="$DIR/bin/vigia.sh"
ESCREVE="$DIR/bin/escreve_fila.py"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }

SANDBOX="$(mktemp -d)"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export XDG_CONFIG_HOME="$SANDBOX/conf"
ST="$XDG_STATE_HOME/bigtech-eficacia"
mkdir -p "$HOME" "$XDG_STATE_HOME"
mkdir -m 700 "$ST"

echo "== 1. acordar: falha ao criar arquivo/ sai com rc != 0 e nao diz 'movido'"
printf '## 2026-12-18 10:00 - sessao: alfa\n- PROJETO: %s\n- PERGUNTA: fila teste\n\n' "$SANDBOX" > "$ST/fila.md"
: > "$ST/arquivo"   # arquivo regular no lugar da pasta arquivo/ (so e tocada quando ha item a arquivar)
out1="$(bash "$VIGIA" entregar --projeto "$SANDBOX" < /dev/null 2>&1)"; rc1=$?
if [ "$rc1" -ne 0 ]; then pass "acordar com arquivo/ invalido: rc nao zero"; else fail "acordar com arquivo/ invalido: rc 0"; fi
if printf '%s' "$out1" | grep -q "movido para"; then fail "acordar com arquivo/ invalido: diz 'movido para' falso"; else pass "acordar com arquivo/ invalido: sem 'movido para'"; fi
rm -f "$ST/arquivo" "$ST/fila.md"

echo "== 2. escreve_fila --com-lock: SIGTERM so no helper nao solta o lock enquanto o filho roda"
python3 -I "$ESCREVE" --com-lock "$ST/.fila.lock" -- sleep 3 < /dev/null &
hp=$!
sleep 0.3
kill -TERM "$hp" 2>/dev/null; wait "$hp" 2>/dev/null
sonda="$(python3 -I -c '
import fcntl, sys
f = open(sys.argv[1], "rb")
try:
    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    print("livre")
except BlockingIOError:
    print("preso")
' "$ST/.fila.lock")"
if [ "$sonda" = "preso" ]; then pass "lock segue preso com o filho vivo apos SIGTERM no helper"; else fail "lock solto com o filho vivo (sonda: $sonda)"; fi
wait 2>/dev/null

echo "== 3. pasta de estado trocada por symlink entre a checagem e a abertura do lock (TOCTOU)"
DECOY="$SANDBOX/decoy"; mkdir -m 700 "$DECOY"; printf 'DECOY\n' > "$DECOY/fila.md"
printf 'ENTRADA-EF1b\n' | python3 -I "$DIR/tests/troca_pasta.py" "$ST" "$DECOY" "$ESCREVE" "$ST/fila.md" >/dev/null 2>&1
if [ "$(cat "$DECOY/fila.md")" = "DECOY" ]; then pass "pasta trocada por symlink: decoy nao recebe a entrada"; else fail "pasta trocada por symlink: decoy recebeu escrita"; fi

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

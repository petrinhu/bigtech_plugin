#!/usr/bin/env bash
# AP-4f (vazamento): a prova de que a comparacao antes/depois pega um vazamento num repo descartavel.
# A rodada real das suites (foto antes e depois, no laco do CI) usa lib_instantanea.sh no passo de CI da
# eficacia; aqui so se prova a comparacao, sem rodar as suites de novo.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE

SANDBOX="$(realpath "$(mktemp -d)")"
trap 'rm -rf "$SANDBOX"' EXIT

. "$DIR/tests/lib_instantanea.sh"

echo "== 1. a comparacao pega um vazamento (prova em repo descartavel, antes de usar no repo real)"
FALSO="$SANDBOX/falso"; mkdir -p "$FALSO/docs"; git init -q "$FALSO"
instantanea "$FALSO" > "$SANDBOX/f0"
printf 'vazou\n' >> "$FALSO/docs/decisoes_autopilot.md"
instantanea "$FALSO" > "$SANDBOX/f1"
if cmp -s "$SANDBOX/f0" "$SANDBOX/f1"; then fail "a comparacao nao viu o vazamento de prova"; else pass "a comparacao pega log de decisao gravado no repo de prova"; fi
printf 'x\n' > "$FALSO/novo.txt"
instantanea "$FALSO" > "$SANDBOX/f2"
if cmp -s "$SANDBOX/f1" "$SANDBOX/f2"; then fail "a comparacao nao viu arquivo novo nao rastreado"; else pass "a comparacao pega arquivo novo nao rastreado"; fi

echo
echo "resultado: $FAILS falha(s)"
[ "$FAILS" -eq 0 ]

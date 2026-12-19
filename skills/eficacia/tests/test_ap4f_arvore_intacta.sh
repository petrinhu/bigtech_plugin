#!/usr/bin/env bash
# AP-4f (vazamento): as suites da eficacia nao gravam nada no repositorio do plugin. Cada suite roda a
# partir da raiz do repo; antes e depois, comparam-se os logs de decisao (nome decis*, ate 2 niveis, com
# hash do conteudo) e os arquivos novos nao rastreados. Red: a comparacao e provada capaz de pegar um
# vazamento num repo descartavel antes de ser usada. Limite: um repo compartilhado com outro agente pode
# dar falso positivo se esse agente gravar um log ou criar arquivo durante a execucao.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(cd "$DIR/../.." && pwd)"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE

SANDBOX="$(realpath "$(mktemp -d)")"
trap 'rm -rf "$SANDBOX"' EXIT

# instantanea <raiz>: uma linha por log de decisao (com hash) e uma por arquivo novo nao rastreado
instantanea() {
  (
    cd "$1" || exit 1
    find . -maxdepth 2 -path ./.git -prune -o -iname 'decis*' -type f -print | sort | while IFS= read -r f; do
      printf 'LOG %s %s\n' "$f" "$(sha256sum < "$f" | cut -c1-64)"
    done
    git --no-pager status --porcelain --untracked-files=all 2>/dev/null | sed -n 's/^?? /NOVO /p' | sort
  )
}

echo "== 1. a comparacao pega um vazamento (prova em repo descartavel, antes de usar no repo real)"
FALSO="$SANDBOX/falso"; mkdir -p "$FALSO/docs"; git init -q "$FALSO"
instantanea "$FALSO" > "$SANDBOX/f0"
printf 'vazou\n' >> "$FALSO/docs/decisoes_autopilot.md"
instantanea "$FALSO" > "$SANDBOX/f1"
if cmp -s "$SANDBOX/f0" "$SANDBOX/f1"; then fail "a comparacao nao viu o vazamento de prova"; else pass "a comparacao pega log de decisao gravado no repo de prova"; fi
printf 'x\n' > "$FALSO/novo.txt"
instantanea "$FALSO" > "$SANDBOX/f2"
if cmp -s "$SANDBOX/f1" "$SANDBOX/f2"; then fail "a comparacao nao viu arquivo novo nao rastreado"; else pass "a comparacao pega arquivo novo nao rastreado"; fi

echo "== 2. as suites da eficacia, a partir da raiz do repo, nao gravam nada no repo"
instantanea "$REPO" > "$SANDBOX/antes"
n=0
for t in "$DIR"/tests/test_*.sh; do
  [ "$(basename "$t")" = test_ap4f_arvore_intacta.sh ] && continue
  n=$((n+1))
  ( cd "$REPO" && timeout 600 bash "$t" ) >/dev/null 2>&1
done
instantanea "$REPO" > "$SANDBOX/depois"
if cmp -s "$SANDBOX/antes" "$SANDBOX/depois"; then
  pass "$n suites rodadas a partir da raiz do repo: nenhum log de decisao nem arquivo novo no repo"
else
  fail "uma suite gravou no repo (diferencas abaixo)"
  diff "$SANDBOX/antes" "$SANDBOX/depois" | sed 's/^/      /'
fi

echo
echo "resultado: $FAILS falha(s)"
[ "$FAILS" -eq 0 ]

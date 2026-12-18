#!/usr/bin/env bash
# Gate de skills/autopilot/bin/estado.py: schema da saida do leitor (AP4B-02), raiz canonica
# (AP4B-10), cwd absoluto (AP4B-15), linha de --varios sem cortar espacos (AP4B-11), timeout do
# leitor (AP4B-16) e os mutantes 2 a 6 da revisao AP-4b, que viram testes. Leitor = stub (AUTOPILOT_TEST=1).
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
ESTADO="$DIR/../autopilot/bin/estado.py"
STUB="$DIR/tests/stub_leitor.py"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }
assert_not_has() { if printf '%s' "$1" | grep -qF -- "$2"; then fail "$3 (contem '$2')"; else pass "$3"; fi; }

SANDBOX="$(mktemp -d)"
trap 'rm -rf "$SANDBOX"' EXIT
export AUTOPILOT_READER="$STUB" AUTOPILOT_TEST=1
EVT_ASK='{"hook_event_name":"PreToolUse","tool_name":"AskUserQuestion","cwd":"/raiz/alfa","tool_input":{}}'

echo "== AP4B-02: saida do leitor fora do schema vira ERRO logado (fail-open)"
for m in status_novo sem_efetivo efetivo_renomeado sem_raiz_chave sem_raiz; do
  out="$(STUB_LEITOR_MODO=$m STUB_LEITOR_RAIZ=/raiz/alfa python3 -I "$ESTADO" /raiz/alfa 2>"$SANDBOX/err_$m")"; rc=$?
  assert_eq "$rc" "0" "$m: rc 0 (fail-open)"
  assert_has "$out" "ERRO" "$m: veredito ERRO, nunca DORMINDO"
  assert_not_has "$out" "DORMINDO" "$m: nunca DORMINDO"
  assert_has "$(cat "$SANDBOX/err_$m")" "eficacia: leitor de autopilot falhou" "$m: linha de log em stderr"
done

echo "== AP4B-02: status e efetivo fora da regra ACTIVE deixam de dormir (mutantes 2 e 3)"
out="$(STUB_LEITOR_MODO=nao_ativo_dormindo python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_has "$out" "ACORDADO" "status NONE_VALID com dormindo verdadeiro: ACORDADO"
assert_not_has "$out" "DORMINDO" "status NONE_VALID: nunca DORMINDO"
out="$(STUB_LEITOR_MODO=nivel_off STUB_LEITOR_RAIZ=/raiz/alfa python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_has "$out" "ACORDADO" "nivel off com dormindo verdadeiro: ACORDADO"
assert_not_has "$out" "DORMINDO" "nivel off: nunca DORMINDO"

echo "== AP4B-10: raiz canonica como na secao 4.1 (tab, U+000B e ponto: ERRO)"
for m in raiz_tab raiz_vt raiz_ponto; do
  out="$(STUB_LEITOR_MODO=$m python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
  assert_has "$out" "ERRO" "$m: raiz fora da secao 4.1 vira ERRO"
  assert_not_has "$out" "DORMINDO" "$m: nunca DORMINDO"
done

echo "== AP4B-15: cwd relativo e recusado no evento e no --varios"
out="$(printf '%s' '{"cwd":"relativo/pasta"}' | STUB_LEITOR_MODO=dormindo python3 -I "$ESTADO" --evento 2>/dev/null)"
assert_has "$out" "ERRO" "--evento com cwd relativo: ERRO"
assert_not_has "$out" "DORMINDO" "--evento com cwd relativo: nunca DORMINDO"
out="$(printf 'relativo/pasta\n' | STUB_LEITOR_MODO=dormindo python3 -I "$ESTADO" --varios 2>/dev/null)"
assert_has "$out" "ERRO" "--varios com cwd relativo: ERRO na linha"

echo "== AP4B-11: --varios so tira o fim de linha; espaco final do cwd e preservado"
out="$(printf '/x/a \n' | STUB_LEITOR_MODO=eco python3 -I "$ESTADO" --varios 2>/dev/null)"
assert_eq "$out" "$(printf 'DORMINDO\t/x/a ')" "cwd com espaco final: DORMINDO com a raiz exata"

echo "== mutante 5: consulta sem -I deixa um json.py do ambiente sombrear o leitor"
mkdir -p "$SANDBOX/sombra"
printf 'raise SystemExit("json sombreado")\n' > "$SANDBOX/sombra/json.py"
out="$(PYTHONPATH="$SANDBOX/sombra" STUB_LEITOR_MODO=dormindo STUB_LEITOR_RAIZ=/raiz/alfa python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_has "$out" "DORMINDO" "json sombreado no PYTHONPATH: o leitor roda com -I e responde DORMINDO"

echo "== mutante 6: leitor lento e cortado pelo timeout, nunca esperado"
out="$(STUB_LEITOR_MODO=lento STUB_LEITOR_RAIZ=/raiz/alfa python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_has "$out" "ERRO" "leitor que dorme alem do timeout: ERRO"
assert_not_has "$out" "DORMINDO" "leitor lento: nunca DORMINDO depois da espera"

echo "== DORMINDO com raiz valida continua funcionando (controle)"
out="$(STUB_LEITOR_MODO=dormindo STUB_LEITOR_RAIZ=/raiz/alfa python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_eq "$out" "$(printf 'DORMINDO\t/raiz/alfa')" "controle: DORMINDO com a raiz"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

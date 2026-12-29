#!/usr/bin/env bash
# Ponta a ponta do minimo de agentes (EFI-3) no hook de Stop: uma unica decisao JSON.
# Lider dormindo + minimo, fim_de_turno + minimo, e sessao sem a ordem. HOME e configuracao em mktemp.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
HOOK_FIM="$DIR/bin/hook_fim_turno.sh"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }
assert_not_has() { if printf '%s' "$1" | grep -qF -- "$2"; then fail "$3 (contem '$2')"; else pass "$3"; fi; }

SANDBOX="$(mktemp -d)"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home" XDG_STATE_HOME="$SANDBOX/state" XDG_CONFIG_HOME="$SANDBOX/config"
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
export AUTOPILOT_READER="$DIR/tests/stub_leitor.py" STUB_LEITOR_RAIZ=/tmp AUTOPILOT_TEST=1
export FIM_TURNO_TEST=1 FIM_TURNO_AGORA="2026-12-20T12:00:00-03:00" FIM_TURNO_CARGA=0 \
       FIM_TURNO_NUCLEOS=8 FIM_TURNO_RAM_KIB=8388608
PASTA="$CLAUDE_CONFIG_DIR/bigtech-minimo-agentes"
mkdir -p "$HOME" "$XDG_CONFIG_HOME/bigtech" "$CLAUDE_CONFIG_DIR"

# Estado armado direto (a gramatica e a origem da ordem sao cobertas no pytest).
arma() {
  mkdir -p "$PASTA"
  printf '{"minimo": 2, "cobrado": false, "pendente": false}\n' > "$PASTA/$1.json"
}
# stop <sessao> <stop_hook_active true|false> [resposta]
stop() {
  printf '{"hook_event_name":"Stop","session_id":"%s","cwd":"/tmp","stop_hook_active":%s,"background_tasks":[],"last_assistant_message":"%s"}' "$1" "$2" "${3-MOTIVO-MINIMO: sem trabalho}" \
    | bash "$HOOK_FIM"
}
campo() { printf '%s' "$1" | python3 -I -c 'import json,sys; print(json.load(sys.stdin).get(sys.argv[1],""))' "$2"; }

echo "== lider dormindo + minimo: um so JSON com os dois textos"
export STUB_LEITOR_MODO=dormindo
arma s1
out="$(stop s1 false feito)"
assert_eq "$(campo "$out" decision)" "block" "bloqueia"
assert_has "$(campo "$out" reason)" "leader asleep" "texto do sono"
assert_has "$(campo "$out" reason)" "MOTIVO-MINIMO:" "texto do minimo"
out="$(stop s1 true)"
assert_has "$(campo "$out" systemMessage)" "sem trabalho" "registro mostrado no Stop seguinte"
assert_eq "$(campo "$out" decision)" "" "sem segundo bloqueio"

echo "== lider dormindo, registro pendente sem stop_hook_active: registro junto do bloqueio do sono"
arma s2
stop s2 false feito >/dev/null
out="$(stop s2 false)"
assert_eq "$(campo "$out" decision)" "block" "sono continua bloqueando"
assert_has "$(campo "$out" systemMessage)" "sem trabalho" "com o registro no mesmo JSON"

echo "== fim_de_turno + minimo: o minimo bloqueia e a regra 2 nao roda"
export STUB_LEITOR_MODO=acordado
printf '{"fim_de_turno": true}\n' > "$XDG_CONFIG_HOME/bigtech/eficacia.json"
arma s3
out="$(stop s3 false feito)"
assert_has "$(campo "$out" reason)" "MOTIVO-MINIMO:" "bloqueio do minimo"
assert_not_has "$out" "Fim de turno" "sem o texto de fim de turno"
arma s4
printf '{"minimo": 0}\n' > "$PASTA/s4.json"
assert_has "$(campo "$(stop s4 false feito)" reason)" "Fim de turno" "sem minimo, regra 2 inalterada"

echo "== motivo ja na resposta: o minimo so registra; o resto segue"
arma s5
out="$(stop s5 false)"
assert_has "$(campo "$out" systemMessage)" "sem trabalho" "registro no primeiro Stop"
assert_has "$(campo "$out" reason)" "Fim de turno" "regra 2 roda, o minimo nao bloqueia"
assert_not_has "$(campo "$out" reason)" "MOTIVO-MINIMO:" "sem o texto do minimo"

echo "== agendados da sessao: a cadeia do Stop entrega o campo, e o estado guarda so o resumo"
arma s6
printf '{"hook_event_name":"Stop","session_id":"s6","cwd":"/tmp","stop_hook_active":false,"background_tasks":[],"session_crons":[{"id":"c","schedule":"*/5 * * * *","recurring":true,"prompt":"confira a fila"}],"last_assistant_message":"feito"}' | bash "$HOOK_FIM" >/dev/null
assert_has "$(cat "$PASTA/s6.json")" '*/5 * * * *' "agenda guardada"
assert_not_has "$(cat "$PASTA/s6.json")" "confira" "texto do pedido fora do estado"

echo "== sessao sem a ordem: silencio"
rm -f "$XDG_CONFIG_HOME/bigtech/eficacia.json"
assert_eq "$(stop s9 false)" "" "nada na saida"

echo
if [ "$FAILS" -eq 0 ]; then echo "PASS"; else echo "FALHAS: $FAILS"; exit 1; fi

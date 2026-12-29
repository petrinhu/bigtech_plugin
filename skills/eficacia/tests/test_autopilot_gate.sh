#!/usr/bin/env bash
# Gate of the eficacia hooks on the autopilot flag v2 (AP-4b). Covers the wrapper
# skills/autopilot/bin/estado.py, the three hooks (question, stop, permission) and the
# removal of the old sleep marker. The reader is replaced by tests/stub_leitor.py through
# the test seam AUTOPILOT_READER; one case runs the real reader with an empty config dir.
# HOME, XDG_STATE_HOME and CLAUDE_CONFIG_DIR live in mktemp. Never touches the real flag.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
ESTADO="$DIR/../autopilot/bin/estado.py"
HOOK_DORM="$DIR/bin/hook_lider_dormindo.sh"
HOOK_PERM="$DIR/bin/hook_permissao.sh"
HOOK_FIM="$DIR/bin/hook_fim_turno.sh"
STUB="$DIR/tests/stub_leitor.py"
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
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
STATE="$XDG_STATE_HOME/bigtech-eficacia"
FILA="$STATE/fila.md"
PROJ="$SANDBOX/projeto-um"
mkdir -p "$HOME/.claude/sessions" "$PROJ"
export AUTOPILOT_READER="$STUB"
export AUTOPILOT_TEST=1
unset STUB_LEITOR_RAIZ || true

# Events in the shape of the hooks' stdin.
EVT_ASK="$(python3 -I -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"AskUserQuestion","session_id":"s1","cwd":sys.argv[1],"tool_input":{"questions":[{"question":"Seguir?","options":[{"label":"Sim"}]}]}}))' "$PROJ")"
EVT_PERM="$(python3 -I -c 'import json,sys; print(json.dumps({"hook_event_name":"PermissionRequest","tool_name":"Bash","session_id":"s1","cwd":sys.argv[1],"tool_input":{"command":"git push origin main"}}))' "$PROJ")"
EVT_STOP="$(python3 -I -c 'import json,sys; print(json.dumps({"hook_event_name":"Stop","session_id":"s1","cwd":sys.argv[1],"stop_hook_active":False}))' "$PROJ")"
EVT_STOP_ATIVO="$(python3 -I -c 'import json,sys; print(json.dumps({"hook_event_name":"Stop","session_id":"s1","cwd":sys.argv[1],"stop_hook_active":True}))' "$PROJ")"

echo "== estado.py: veredito por modo do leitor (um TSV por chamada, rc 0)"
out="$(STUB_LEITOR_MODO=dormindo STUB_LEITOR_RAIZ=/raiz/alfa python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "dormindo: rc 0"
assert_eq "$out" "$(printf 'DORMINDO\t/raiz/alfa')" "dormindo on com janela aberta: DORMINDO e a raiz"
out="$(STUB_LEITOR_MODO=yolo STUB_LEITOR_RAIZ=/raiz/alfa python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_eq "$out" "$(printf 'DORMINDO\t/raiz/alfa')" "yolo com dormindo verdadeiro: DORMINDO"
out="$(STUB_LEITOR_MODO=janela_vencida STUB_LEITOR_RAIZ=/raiz/alfa python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_has "$out" "ACORDADO" "janela de 10 h vencida (dormindo falso no efetivo): ACORDADO"
case "$out" in DORMINDO*) fail "janela vencida: nunca DORMINDO (veredito '$out')" ;; *) pass "janela vencida: nunca DORMINDO" ;; esac
out="$(STUB_LEITOR_MODO=acordado python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_has "$out" "ACORDADO" "sem bandeira: ACORDADO"
out="$(STUB_LEITOR_MODO=ambiguo STUB_LEITOR_RAIZ=/raiz/alfa python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_has "$out" "ACORDADO" "bandeira ambigua: ACORDADO"
out="$(STUB_LEITOR_MODO=sem_raiz python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_has "$out" "ERRO" "ACTIVE com raiz nula: ERRO de schema (AP4B-02), fail-open"
assert_not_has "$out" "DORMINDO" "ACTIVE com raiz nula: nunca DORMINDO"

echo "== estado.py: falha do leitor e fail-open (ERRO, rc 0, uma linha em stderr)"
out="$(STUB_LEITOR_MODO=erro python3 -I "$ESTADO" /raiz/alfa 2>"$SANDBOX/err_erro")"; rc=$?
assert_eq "$rc" "0" "leitor com rc 3: estado.py sai 0"
assert_has "$out" "ERRO" "leitor com rc 3: veredito ERRO"
assert_has "$(cat "$SANDBOX/err_erro")" "eficacia: leitor de autopilot falhou" "leitor com rc 3: uma linha de log em stderr"
out="$(STUB_LEITOR_MODO=lixo python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "leitor com saida que nao e JSON: rc 0"
assert_has "$out" "ERRO" "leitor com saida que nao e JSON: veredito ERRO"
out="$(AUTOPILOT_READER=/caminho/que/nao/existe python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "leitor ausente: rc 0"
assert_has "$out" "ERRO" "leitor ausente: veredito ERRO (nunca DORMINDO)"

echo "== seam AUTOPILOT_READER so vale com AUTOPILOT_TEST=1 (producao ignora o ambiente)"
out="$(env -u AUTOPILOT_TEST STUB_LEITOR_MODO=dormindo STUB_LEITOR_RAIZ=/raiz/alfa AUTOPILOT_READER="$STUB" python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_has "$out" "ACORDADO" "sem AUTOPILOT_TEST: o seam e ignorado (leitor real, sem bandeira: ACORDADO)"
case "$out" in DORMINDO*) fail "sem AUTOPILOT_TEST: o stub foi usado (veredito '$out')" ;; *) pass "sem AUTOPILOT_TEST: stub nao usado" ;; esac
out="$(env AUTOPILOT_TEST=0 STUB_LEITOR_MODO=dormindo STUB_LEITOR_RAIZ=/raiz/alfa AUTOPILOT_READER="$STUB" python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
case "$out" in DORMINDO*) fail "AUTOPILOT_TEST=0: o stub foi usado" ;; *) pass "AUTOPILOT_TEST=0: stub nao usado" ;; esac
out="$(STUB_LEITOR_MODO=dormindo STUB_LEITOR_RAIZ=/raiz/alfa python3 -I "$ESTADO" /raiz/alfa 2>/dev/null)"
assert_eq "$out" "$(printf 'DORMINDO\t/raiz/alfa')" "com AUTOPILOT_TEST=1: o stub e usado"

echo "== estado.py --varios: uma linha por cwd lido do stdin, rc 0"
out="$(printf '%s\n%s\n' /raiz/a /raiz/b | STUB_LEITOR_MODO=dormindo python3 -I "$ESTADO" --varios 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "--varios: rc 0"
assert_eq "$out" "$(printf 'DORMINDO\t/raiz/a\nDORMINDO\t/raiz/b')" "--varios: um veredito por cwd"
out="$(printf '/raiz/a\n' | STUB_LEITOR_MODO=erro python3 -I "$ESTADO" --varios 2>/dev/null)"
assert_has "$out" "ERRO" "--varios: falha do leitor vira ERRO na linha"

echo "== estado.py --evento: cwd vem do JSON do hook"
out="$(printf '%s' "$EVT_ASK" | STUB_LEITOR_MODO=dormindo python3 -I "$ESTADO" --evento 2>/dev/null)"
assert_eq "$out" "$(printf 'DORMINDO\t%s' "$PROJ")" "--evento: a raiz e o cwd do evento"
out="$(printf '%s' '{"hook_event_name":"Stop"}' | STUB_LEITOR_MODO=dormindo python3 -I "$ESTADO" --evento 2>/dev/null)"
assert_has "$out" "ACORDADO" "--evento sem cwd: ACORDADO, sem chamar o leitor"
out="$(printf '%s' 'nao e json' | STUB_LEITOR_MODO=dormindo python3 -I "$ESTADO" --evento 2>/dev/null)"
assert_has "$out" "ACORDADO" "--evento com entrada invalida: ACORDADO"

echo "== estado.py com o leitor real (CLAUDE_CONFIG_DIR vazio): fail-open e so leitura"
mkdir -p "$SANDBOX/cfg"
before="$(find "$SANDBOX" -type f | sort | md5sum)"
out="$(env -u AUTOPILOT_READER python3 -I "$ESTADO" "$PROJ" 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "leitor real sem bandeira: rc 0"
assert_has "$out" "ACORDADO" "leitor real sem bandeira: ACORDADO"
after="$(find "$SANDBOX" -type f | sort | md5sum)"
assert_eq "$after" "$before" "leitor real: nenhum arquivo criado ou alterado"
mkdir -p "$SANDBOX/cfg/autonomo" && chmod 700 "$SANDBOX/cfg/autonomo"
printf 'nao e um flag\n' > "$SANDBOX/cfg/autonomo/lixo.json"; chmod 600 "$SANDBOX/cfg/autonomo/lixo.json"
out="$(env -u AUTOPILOT_READER python3 -I "$ESTADO" "$PROJ" 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "leitor real com flag invalido: rc 0"
assert_has "$out" "ACORDADO" "leitor real com flag invalido: ACORDADO (fail-open, sem DORMINDO)"
rm -rf "$SANDBOX/cfg/autonomo"

echo "== lider_dormindo: dormindo nega, enfileira com a raiz do projeto"
rm -rf "$STATE"; mkdir -p "$STATE"
out="$(printf '%s' "$EVT_ASK" | STUB_LEITOR_MODO=dormindo bash "$HOOK_DORM" 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "dormindo: exit 0"
assert_has "$out" '"permissionDecision":"deny"' "dormindo: nega a pergunta"
assert_has "$(cat "$FILA" 2>/dev/null)" "- PROJETO: $PROJ" "dormindo: item da fila traz a raiz do projeto"
assert_has "$(cat "$FILA" 2>/dev/null)" "- PERGUNTA: Seguir?" "dormindo: item da fila traz a pergunta"

echo "== lider_dormindo: sem janela valida nao faz nada novo (fail-open)"
rm -rf "$STATE"; mkdir -p "$STATE"
out="$(printf '%s' "$EVT_ASK" | STUB_LEITOR_MODO=acordado bash "$HOOK_DORM" 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "acordado: exit 0"
assert_eq "$out" "" "acordado: silencio"
if [ ! -e "$FILA" ]; then pass "acordado: nada enfileirado"; else fail "acordado: enfileirou"; fi
out="$(printf '%s' "$EVT_ASK" | STUB_LEITOR_MODO=janela_vencida bash "$HOOK_DORM" 2>/dev/null)"
assert_eq "$out" "" "janela vencida: silencio"
out="$(printf '%s' "$EVT_ASK" | STUB_LEITOR_MODO=erro bash "$HOOK_DORM" 2>"$SANDBOX/err_d")"; rc=$?
assert_eq "$rc" "0" "leitor com erro: exit 0 (nunca falha fechada)"
assert_eq "$out" "" "leitor com erro: silencio, o comportamento normal da pergunta segue"
assert_has "$(cat "$SANDBOX/err_d")" "eficacia: leitor de autopilot falhou" "leitor com erro: uma linha de log"
if [ ! -e "$FILA" ]; then pass "leitor com erro: nada enfileirado"; else fail "leitor com erro: enfileirou"; fi

echo "== portao sem nenhuma saida (python3 falso devolve 124 so no estado.py): fail-open nos tres hooks"
FAKEBIN="$SANDBOX/fakebin"; mkdir -p "$FAKEBIN"
printf '#!/bin/sh\ncase "$*" in *estado.py*) echo x >> "%s"; exit 124 ;; esac\nexec "%s" "$@"\n' \
  "$SANDBOX/portao_chamado" "$(command -v python3)" > "$FAKEBIN/python3"; chmod +x "$FAKEBIN/python3"
rm -rf "$STATE"; mkdir -p "$STATE"
out="$(printf '%s' "$EVT_ASK" | STUB_LEITOR_MODO=dormindo PATH="$FAKEBIN:$PATH" bash "$HOOK_DORM" 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "pergunta sem saida do portao: exit 0"
assert_eq "$out" "" "pergunta sem saida do portao: silencio (fail-open)"
if [ ! -e "$FILA" ]; then pass "pergunta sem saida do portao: nada enfileirado"; else fail "pergunta sem saida do portao: enfileirou"; fi
out="$(printf '%s' "$EVT_PERM" | STUB_LEITOR_MODO=dormindo PATH="$FAKEBIN:$PATH" bash "$HOOK_PERM" 2>/dev/null)"
assert_eq "$out" "" "permissao sem saida do portao: silencio (fail-open)"
out="$(printf '%s' "$EVT_STOP" | STUB_LEITOR_MODO=dormindo PATH="$FAKEBIN:$PATH" bash "$HOOK_FIM" 2>/dev/null)"
assert_eq "$out" "" "parada sem saida do portao: silencio (fail-open)"
assert_eq "$(grep -c x "$SANDBOX/portao_chamado" 2>/dev/null)" "3" "controle: o portao falso foi chamado pelos tres hooks"

echo "== sem o programa timeout no PATH (macOS de fabrica): as tres travas valem"
SEMTO="$SANDBOX/sem_timeout"; mkdir -p "$SEMTO"
for p in bash cat dirname mkdir python3; do ln -s "$(command -v "$p")" "$SEMTO/$p"; done
assert_eq "$(PATH="$SEMTO"; command -v timeout)" "" "controle: timeout ausente do PATH"
rm -rf "$STATE"; mkdir -p "$STATE"
out="$(printf '%s' "$EVT_ASK" | STUB_LEITOR_MODO=dormindo PATH="$SEMTO" bash "$HOOK_DORM" 2>/dev/null)"
assert_has "$out" '"permissionDecision":"deny"' "sem timeout: pergunta negada"
out="$(printf '%s' "$EVT_PERM" | STUB_LEITOR_MODO=dormindo PATH="$SEMTO" bash "$HOOK_PERM" 2>/dev/null)"
assert_has "$out" '"behavior":"deny"' "sem timeout: permissao negada"
out="$(printf '%s' "$EVT_STOP" | STUB_LEITOR_MODO=dormindo PATH="$SEMTO" bash "$HOOK_FIM" 2>/dev/null)"
assert_has "$out" '"decision":"block"' "sem timeout: fim de turno bloqueado"
for h in "$HOOK_DORM" "$HOOK_PERM" "$HOOK_FIM"; do
  out="$(printf '%s' "$EVT_STOP" | STUB_LEITOR_MODO=erro PATH="$SEMTO" bash "$h" 2>/dev/null)"; rc=$?
  assert_eq "$rc:$out" "0:" "sem timeout e leitor em erro: silencio, rc 0 ($(basename "$h"))"
done

echo "== o limite de tempo dos tres hooks e o do registro (hooks.json)"
out="$(python3 -I -c '
import json, os, sys
for grupos in json.load(open(sys.argv[1], encoding="utf-8"))["hooks"].values():
    for h in (h for g in grupos for h in g["hooks"]):
        nome = os.path.basename(h["args"][-1])
        if nome in ("hook_lider_dormindo.sh", "hook_permissao.sh", "hook_fim_turno.sh"):
            print(nome, h.get("timeout"))
' "$DIR/../../hooks/hooks.json" | sort)"
assert_eq "$out" "$(printf 'hook_fim_turno.sh 5\nhook_lider_dormindo.sh 5\nhook_permissao.sh 5')" "os tres registrados com limite de 5 s"

echo "== a bandeira antiga nao e mais lida"
rm -rf "$STATE"; mkdir -p "$STATE"; : > "$STATE/lider_dormindo"
out="$(printf '%s' "$EVT_ASK" | STUB_LEITOR_MODO=acordado bash "$HOOK_DORM" 2>/dev/null)"
assert_eq "$out" "" "marcador antigo sem janela valida: silencio"
out="$(printf '%s' "$EVT_PERM" | STUB_LEITOR_MODO=acordado bash "$HOOK_PERM" 2>/dev/null)"
assert_eq "$out" "" "marcador antigo: permissao nao negada sem janela valida"
out="$(printf '%s' "$EVT_STOP" | STUB_LEITOR_MODO=acordado bash "$HOOK_FIM" 2>/dev/null)"
assert_eq "$out" "" "marcador antigo: parada nao bloqueada sem janela valida"
rm -rf "$STATE"

echo "== permissao: dormindo nega e enfileira com a raiz"
rm -rf "$STATE"; mkdir -p "$STATE"
out="$(printf '%s' "$EVT_PERM" | STUB_LEITOR_MODO=dormindo bash "$HOOK_PERM" 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "permissao dormindo: exit 0"
assert_has "$out" '"behavior":"deny"' "permissao dormindo: nega"
assert_has "$(cat "$FILA" 2>/dev/null)" "- PROJETO: $PROJ" "permissao dormindo: item com a raiz do projeto"
assert_has "$(cat "$FILA" 2>/dev/null)" "- PERMISSAO: Bash: git push (+2 args)" "permissao dormindo: item de permissao"
out="$(printf '%s' "$EVT_PERM" | STUB_LEITOR_MODO=acordado bash "$HOOK_PERM" 2>/dev/null)"
assert_eq "$out" "" "permissao acordado: silencio"

echo "== parada: dormindo bloqueia uma vez, nunca em laco"
rm -rf "$STATE"; mkdir -p "$STATE"
out="$(printf '%s' "$EVT_STOP" | STUB_LEITOR_MODO=dormindo bash "$HOOK_FIM" 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "parada dormindo: exit 0"
assert_has "$out" '"decision":"block"' "parada dormindo: bloqueia"
out="$(printf '%s' "$EVT_STOP_ATIVO" | STUB_LEITOR_MODO=dormindo bash "$HOOK_FIM" 2>/dev/null)"
assert_eq "$out" "" "parada com stop_hook_active: nao bloqueia de novo"
out="$(printf '%s' "$EVT_STOP" | STUB_LEITOR_MODO=acordado bash "$HOOK_FIM" 2>/dev/null)"
assert_eq "$out" "" "parada acordado: silencio"
out="$(printf '%s' "$EVT_STOP" | STUB_LEITOR_MODO=erro bash "$HOOK_FIM" 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "parada com leitor em erro: exit 0"
assert_eq "$out" "" "parada com leitor em erro: silencio (fail-open)"

echo "== marcador antigo: ninguem o le nem o cria"
# Path uses only: "/lider_dormindo" (bigtech-eficacia/lider_dormindo) or "$...lider_dormindo".
# A bare mention in a comment or in the hook's own file name is not a read or a write.
grep_hits="$(grep -rlE '[/$]lider_dormindo' "$DIR/bin" "$DIR/../autopilot/bin" 2>/dev/null || true)"
assert_eq "$grep_hits" "" "nenhum arquivo em bin/ (eficacia e autopilot) le ou grava o caminho do marcador"
scan="$(find "$DIR/bin" "$DIR/../autopilot/bin" -type f | wc -l)"
if [ "${scan:-0}" -gt 0 ]; then pass "varredura nao vazia ($scan arquivos)"; else fail "varredura vazia: a checagem acima nao provou nada"; fi

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

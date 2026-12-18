#!/usr/bin/env bash
# Raiz do projeto na fila e na entrega (AP-4c, revisao AP-4b):
#   AP4B-05  a raiz e gravada crua na linha "- PROJETO:" (espacos repetidos e finais preservados);
#   AP4B-06  entregar --projeto resolve o argumento (realpath e git common-dir): worktree vinculado
#            e link simbolico casam com a raiz principal;
#   AP4B-07  a raiz da fila e a do leitor, nunca o cwd do evento (cwd em subpasta);
#            entregar sem item da raiz nao cria a pasta arquivo/ (mutante 7);
#   AP4B-09  XDG_STATE_HOME relativo e recusado (cai no padrao com aviso);
#   AP4B-12  o nome da sessao sai de CLAUDE_CONFIG_DIR/sessions;
#   AP4B-14  falha do mv final nao duplica item (a fila fica como estava, o arquivo nao fica).
# Tudo em HOME temporario; o leitor e o stub (AUTOPILOT_TEST=1).
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
HOOK_DORM="$DIR/bin/hook_lider_dormindo.sh"
HOOK_PERM="$DIR/bin/hook_permissao.sh"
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
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
export AUTOPILOT_READER="$DIR/tests/stub_leitor.py"
export AUTOPILOT_TEST=1
export STUB_LEITOR_MODO=dormindo
STATE="$XDG_STATE_HOME/bigtech-eficacia"
FILA="$STATE/fila.md"
mkdir -p "$HOME" "$CLAUDE_CONFIG_DIR/sessions"

# Pasta com dois espacos e espaco final: o caminho que o leitor entrega (canonico, com espacos).
RAW="$SANDBOX/work/meu  projeto "
mkdir -p "$RAW/src"
RAW_CANON="$(realpath "$RAW")"
printf '{"pid":%s,"sessionId":"sid-meu","name":"meu-nome","cwd":"%s","status":"busy"}\n' "$$" "$RAW" \
  > "$CLAUDE_CONFIG_DIR/sessions/meu.json"
EVT_ASK="{\"hook_event_name\":\"PreToolUse\",\"tool_name\":\"AskUserQuestion\",\"session_id\":\"sid-meu\",\"cwd\":\"$RAW/src\",\"tool_input\":{\"questions\":[{\"question\":\"Seguir?\",\"options\":[{\"label\":\"Sim\"}]}]}}"
EVT_PERM="{\"hook_event_name\":\"PermissionRequest\",\"tool_name\":\"Bash\",\"session_id\":\"sid-meu\",\"cwd\":\"$RAW/src\",\"tool_input\":{\"command\":\"git status\"}}"

echo "== AP4B-05: a linha - PROJETO: sai crua (dois espacos e espaco final)"
rm -rf "$STATE"
printf '%s' "$EVT_ASK" | STUB_LEITOR_RAIZ="$RAW_CANON" bash "$HOOK_DORM" >/dev/null 2>&1
if grep -qxF -- "- PROJETO: $RAW_CANON" "$FILA" 2>/dev/null; then pass "hook de pergunta grava a raiz crua"; else fail "hook de pergunta nao gravou a raiz crua"; fi
rm -rf "$STATE"
printf '%s' "$EVT_PERM" | STUB_LEITOR_RAIZ="$RAW_CANON" bash "$HOOK_PERM" >/dev/null 2>&1
if grep -qxF -- "- PROJETO: $RAW_CANON" "$FILA" 2>/dev/null; then pass "hook de permissao grava a raiz crua"; else fail "hook de permissao nao gravou a raiz crua"; fi
out="$(bash "$VIGIA" entregar --projeto "$RAW_CANON" < /dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "entregar com raiz de espacos: rc 0"
assert_has "$out" "movido para" "entregar com raiz de espacos: entrega o item"
if [ -e "$FILA" ]; then fail "entregar com raiz de espacos: item ficou na fila"; else pass "entregar com raiz de espacos: a fila saiu"; fi

echo "== AP4B-07: a raiz gravada e a do leitor, nao o cwd do evento (cwd em subpasta)"
rm -rf "$STATE"
printf '%s' "$EVT_ASK" | STUB_LEITOR_RAIZ="$RAW_CANON" bash "$HOOK_DORM" >/dev/null 2>&1
assert_has "$(cat "$FILA" 2>/dev/null)" "- PROJETO: $RAW_CANON" "raiz e a do leitor"
assert_not_has "$(cat "$FILA" 2>/dev/null)" "- PROJETO: $RAW_CANON/src" "cwd em subpasta nao vira raiz"

echo "== AP4B-06: --projeto resolve worktree vinculado e link simbolico para a raiz principal"
MAIN="$SANDBOX/work/repo-main"; WT="$SANDBOX/work/repo-wt"; LNK="$SANDBOX/work/repo-link"
mkdir -p "$MAIN"
git -C "$MAIN" init -q -b main
git -C "$MAIN" -c user.name=teste -c user.email=teste@exemplo.invalid commit -q --allow-empty -m base
git -C "$MAIN" worktree add -q "$WT" -b feat-wt 2>/dev/null
ln -s "$MAIN" "$LNK"
MAIN_CANON="$(realpath "$MAIN")"
rm -rf "$STATE"
printf '%s' "{\"hook_event_name\":\"PreToolUse\",\"tool_name\":\"AskUserQuestion\",\"cwd\":\"$WT\",\"tool_input\":{\"questions\":[{\"question\":\"Do worktree?\",\"options\":[{\"label\":\"Sim\"}]}]}}" \
  | STUB_LEITOR_RAIZ="$MAIN_CANON" bash "$HOOK_DORM" >/dev/null 2>&1
out="$(bash "$VIGIA" entregar --projeto "$WT" < /dev/null 2>&1)"
assert_has "$out" "movido para" "--projeto <worktree vinculado>: entrega o item da raiz principal"
rm -rf "$STATE"
printf '%s' "{\"hook_event_name\":\"PreToolUse\",\"tool_name\":\"AskUserQuestion\",\"cwd\":\"$MAIN\",\"tool_input\":{\"questions\":[{\"question\":\"Pelo link?\",\"options\":[{\"label\":\"Sim\"}]}]}}" \
  | STUB_LEITOR_RAIZ="$MAIN_CANON" bash "$HOOK_DORM" >/dev/null 2>&1
out="$(bash "$VIGIA" entregar --projeto "$LNK" < /dev/null 2>&1)"
assert_has "$out" "movido para" "--projeto <link simbolico>: entrega o item da raiz principal"

echo "== AP4B-07 (mutante 7): entregar sem item da raiz nao cria a pasta arquivo/"
rm -rf "$STATE"; mkdir -p "$STATE"
printf '## 2026-12-18 10:00 - sessao: outra\n- PROJETO: %s\n- PERGUNTA: de-outro-projeto\n\n' "$MAIN_CANON" > "$FILA"
out="$(bash "$VIGIA" entregar --projeto "$RAW_CANON" < /dev/null 2>&1)"
assert_has "$out" "nenhum item deste projeto" "sem item da raiz: diz que nao ha item"
if [ -e "$STATE/arquivo" ]; then fail "sem item da raiz: criou a pasta arquivo/"; else pass "sem item da raiz: nenhuma pasta arquivo/"; fi
assert_has "$(cat "$FILA")" "de-outro-projeto" "sem item da raiz: fila intacta"

echo "== AP4B-09: XDG_STATE_HOME relativo e recusado (fila no padrao, com aviso)"
rm -rf "$STATE"; CWDT="$SANDBOX/cwdteste"; mkdir -p "$CWDT"
( cd "$CWDT" && printf '%s' "$EVT_ASK" | XDG_STATE_HOME="relativo/estado" STUB_LEITOR_RAIZ="$RAW_CANON" bash "$HOOK_DORM" >/dev/null 2>"$SANDBOX/err_rel" )
if [ -e "$CWDT/relativo" ]; then fail "XDG_STATE_HOME relativo: gravou na pasta corrente"; else pass "XDG_STATE_HOME relativo: nada gravado na pasta corrente"; fi
if [ -f "$HOME/.local/state/bigtech-eficacia/fila.md" ]; then pass "XDG_STATE_HOME relativo: fila no padrao HOME/.local/state"; else fail "XDG_STATE_HOME relativo: fila nao foi ao padrao"; fi
assert_has "$(cat "$SANDBOX/err_rel")" "XDG_STATE_HOME" "XDG_STATE_HOME relativo: aviso em stderr"
rm -rf "$HOME/.local/state"

echo "== AP4B-12: o nome da sessao sai de CLAUDE_CONFIG_DIR/sessions"
rm -rf "$STATE"
printf '%s' "$EVT_ASK" | STUB_LEITOR_RAIZ="$RAW_CANON" bash "$HOOK_DORM" >/dev/null 2>&1
assert_has "$(cat "$FILA")" "sessao: meu-nome" "cabecalho traz o nome da sessao lida em CLAUDE_CONFIG_DIR"

echo "== AP4B-14: falha do mv final nao duplica item (fila e arquivo nao repetem)"
rm -rf "$STATE"; mkdir -p "$STATE"
# Dois projetos: o item a arquivar e o de RAW; o de MAIN fica, e por isso a fila e trocada com mv (o caso testado).
printf '## 2026-12-18 10:00 - sessao: alfa\n- PROJETO: %s\n- PERGUNTA: item-que-nao-pode-duplicar\n\n## 2026-12-18 10:01 - sessao: beta\n- PROJETO: %s\n- PERGUNTA: item-do-outro-projeto\n\n' "$RAW_CANON" "$MAIN_CANON" > "$FILA"
chmod 600 "$FILA"
mkdir -p "$SANDBOX/shim"
cat > "$SANDBOX/shim/mv" <<SHIM
#!/usr/bin/env bash
for a; do last="\$a"; done
if [ "\$last" = "$FILA" ]; then echo "mv: falha injetada" >&2; exit 1; fi
exec /bin/mv "\$@"
SHIM
chmod +x "$SANDBOX/shim/mv"
out="$(PATH="$SANDBOX/shim:$PATH" bash "$VIGIA" entregar --projeto "$RAW_CANON" < /dev/null 2>&1)"; rc=$?
if [ "$rc" -ne 0 ]; then pass "mv injetado falha: rc nao zero"; else fail "mv injetado falha: rc 0"; fi
copias="$(find "$STATE/arquivo" -name fila.md -exec grep -l "item-que-nao-pode-duplicar" {} + 2>/dev/null | wc -l | tr -d ' ')"
fila_n="$(grep -c "item-que-nao-pode-duplicar" "$FILA" 2>/dev/null || echo 0)"
assert_eq "$((copias + fila_n))" "1" "mv falhou: o item existe em um lugar so (fila ou arquivo)"
assert_has "$(cat "$FILA")" "item-do-outro-projeto" "mv falhou: a fila mantem o item do outro projeto"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

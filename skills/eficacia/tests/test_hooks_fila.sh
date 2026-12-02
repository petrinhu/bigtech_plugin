#!/usr/bin/env bash
# Testes da fila (F7): redacao de segredos, truncamento do resumo e modo 600 do fila.md
# gravado pelos hooks de permissao e de lider_dormindo. HOME e XDG_STATE_HOME temporarios.
set -u
DIR="$(cd "$(dirname "$0")/.." && pwd)"
HOOK_PERM="$DIR/bin/hook_permissao.sh"
HOOK_DORM="$DIR/bin/hook_lider_dormindo.sh"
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
STATE="$XDG_STATE_HOME/bigtech-eficacia"
FILA="$STATE/fila.md"
mkdir -p "$HOME/.claude/sessions"

# Comando longo com segredos em varias formas (o token e o usuario:senha nao podem sobreviver).
CMD='curl -H "Authorization: Bearer abc123" https://u:p@h/x --token tok987 --password pw555 token=tk777 api_key=ak888 ghp_ABCDEF0123456789XYZ sk-LONGKEY0123456789 '
CMD="$CMD$(printf 'x%.0s' $(seq 1 420))"
EVT="$(python3 -I -c 'import json,sys; print(json.dumps({"hook_event_name":"PermissionRequest","tool_name":"Bash","tool_input":{"command":sys.argv[1]},"cwd":"/tmp"}))' "$CMD")"

echo "== permissao: resumo redigido, truncado e fila em modo 600"
mkdir -p "$STATE" && : > "$STATE/lider_dormindo"
out="$(printf '%s' "$EVT" | bash "$HOOK_PERM")"; rc=$?
assert_eq "$rc" "0" "permissao com bandeira: exit 0"
assert_has "$out" '"behavior":"deny"' "permissao: decisao deny inalterada"
assert_has "$out" "leader asleep" "permissao: mensagem inalterada"
if [ -e "$FILA" ]; then pass "permissao: fila.md criada"; else fail "permissao: fila.md nao criada"; fi
fila="$(cat "$FILA" 2>/dev/null || true)"
assert_not_has "$fila" "abc123" "fila sem o token do Bearer"
assert_not_has "$fila" "u:p@" "fila sem user:senha da URL"
assert_not_has "$fila" "tok987" "fila sem valor de --token"
assert_not_has "$fila" "pw555" "fila sem valor de --password"
assert_not_has "$fila" "tk777" "fila sem valor de token="
assert_not_has "$fila" "ak888" "fila sem valor de api_key="
assert_not_has "$fila" "ghp_ABCDEF0123456789XYZ" "fila sem token ghp_"
assert_not_has "$fila" "sk-LONGKEY0123456789" "fila sem chave sk-"
assert_has "$fila" "[REDACTED]" "fila marca os segredos com [REDACTED]"
assert_has "$fila" "- PERMISSAO: Bash " "formato '- PERMISSAO: ' preservado"
linha="$(grep '^- PERMISSAO: ' "$FILA" | head -n1)"
resumo="${linha#- PERMISSAO: Bash }"
if [ "${#resumo}" -le 200 ]; then pass "resumo do comando com no maximo 200 caracteres (${#resumo})"; else fail "resumo com ${#resumo} caracteres (> 200)"; fi
case "$resumo" in *...) pass "resumo truncado termina com '...'";; *) fail "resumo truncado sem '...'";; esac
modo="$(stat -c %a "$FILA")"
assert_eq "$modo" "600" "fila.md em modo 600"

echo "== permissao: -p generico nao e redigido"
rm -f "$FILA"
EVT2='{"hook_event_name":"PermissionRequest","tool_name":"Bash","tool_input":{"command":"mkdir -p /tmp/ok && ssh -p 2222 host && cp -p a b"},"cwd":"/tmp"}'
printf '%s' "$EVT2" | bash "$HOOK_PERM" >/dev/null
assert_has "$(cat "$FILA")" "mkdir -p /tmp/ok" "mkdir -p preservado"
assert_has "$(cat "$FILA")" "ssh -p 2222" "ssh -p preservado"

echo "== lider_dormindo: fila nova em modo 600"
rm -rf "$STATE/fila.md"
EVQ='{"hook_event_name":"PreToolUse","tool_name":"AskUserQuestion","tool_input":{"questions":[{"question":"Seguir?","options":[{"label":"Sim"}]}]},"cwd":"/tmp"}'
out="$(printf '%s' "$EVQ" | bash "$HOOK_DORM")"; rc=$?
assert_eq "$rc" "0" "lider_dormindo com bandeira: exit 0"
assert_has "$out" '"permissionDecision":"deny"' "lider_dormindo: decisao deny inalterada"
modo="$(stat -c %a "$FILA")"
assert_eq "$modo" "600" "lider_dormindo: fila.md em modo 600"

echo "== permissao: segredos com nome composto, aspas, URL, headers, JSON e modo pre-existente"
# Cada comando e montado por python3 -I (JSON valido); a fila e zerada antes de cada caso.
run_evt() { # $1 = tool_name, $2 = tool_input JSON
  rm -f "$FILA"
  EVT="$(python3 -I -c 'import json,sys; print(json.dumps({"hook_event_name":"PermissionRequest","tool_name":sys.argv[1],"tool_input":json.loads(sys.argv[2]),"cwd":"/tmp"}))' "$1" "$2")"
  printf '%s' "$EVT" | bash "$HOOK_PERM" >/dev/null
  cat "$FILA" 2>/dev/null || true
}
run_cmd() { run_evt Bash "$(python3 -I -c 'import json,sys; print(json.dumps({"command":sys.argv[1]}))' "$1")"; }

f="$(run_cmd 'MY_TOKEN=vA1 GITHUB_TOKEN=vA2 DB_PASSWORD=vA3 AWS_SECRET_ACCESS_KEY=vA4 access_key=vA5 client_secret=vA6 export access_token=vA7 make')"
for v in vA1 vA2 vA3 vA4 vA5 vA6 vA7; do assert_not_has "$f" "$v" "nome composto redigido ($v)"; done

f="$(run_cmd "mycli --password 'x y zz' --token \"a b cc\" password='p q rr' end")"
assert_not_has "$f" "x y zz" "valor entre aspas simples com espaco (--password)"
assert_not_has "$f" "a b cc" "valor entre aspas duplas com espaco (--token)"
assert_not_has "$f" "p q rr" "valor entre aspas com espaco (password=)"

f="$(run_cmd 'git clone https://user@host:pa55@github.com/x && curl https://u:pa/ss@h/y')"
assert_not_has "$f" "pa55" "URL user@host:senha@ redigida"
assert_not_has "$f" "pa/ss" "URL com / na senha redigida"

f="$(run_cmd 'curl -H "X-Api-Key: hK1" -H "api-key: hK2" -H "Authorization: Bearer hK9x" secret: hK3 password: hK4 --api-key hK5 --secret hK6')"
for v in hK1 hK2 hK3 hK4 hK5 hK6 hK9x; do assert_not_has "$f" "$v" "header/chave:valor redigido ($v)"; done

f="$(run_cmd 'echo x_ghp_ZZ9 y_sk-LK9 z')"
assert_not_has "$f" "ZZ9" "token ghp_ com prefixo redigido"
assert_not_has "$f" "LK9" "chave sk- com prefixo redigida"

f="$(run_evt Write '{"password":"jW77","nota":"ok"}')"
assert_not_has "$f" "jW77" "ramo sem command: JSON com password redigido"

echo "== permissao: fila.md pre-existente em 644 vira 600"
printf 'antigo\n' > "$FILA"; chmod 644 "$FILA"
printf '%s' "$EVT" | bash "$HOOK_PERM" >/dev/null
modo="$(stat -c %a "$FILA")"
assert_eq "$modo" "600" "permissao: fila pre-existente 644 vira 600"

echo "== lider_dormindo: fila.md pre-existente em 644 vira 600"
printf 'antigo\n' > "$FILA"; chmod 644 "$FILA"
printf '%s' "$EVQ" | bash "$HOOK_DORM" >/dev/null
modo="$(stat -c %a "$FILA")"
assert_eq "$modo" "600" "lider_dormindo: fila pre-existente 644 vira 600"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

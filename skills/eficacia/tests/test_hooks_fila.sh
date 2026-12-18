#!/usr/bin/env bash
# Testes da fila (F7, OT-B2): fila.md por allowlist estrutural. A entrada de permissao
# so grava programa, subcomando (letras minusculas), numero de argumentos e "composto";
# nenhum texto livre de argumento. Modo 600 garantido; symlink e chmod que falha nao gravam.
# HOME e XDG_STATE_HOME em mktemp. Nunca cria a bandeira real.
set -u
umask 077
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
mkdir -p "$HOME/.claude/sessions" "$STATE"
export AUTOPILOT_READER="$DIR/tests/stub_leitor.py" STUB_LEITOR_MODO=dormindo STUB_LEITOR_RAIZ=/tmp
export AUTOPILOT_TEST=1

DENY_PERM='{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"deny","message":"leader asleep: the permission request is already in the queue: switch work"}}}'
DENY_DORM='{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"leader asleep: if it is a technical doubt, call the C-level of the domain through the Agent tool and record the decision in the decision log of the project (autopilot protocol, section 6); if it is a decision only the leader makes (blocked commit, permission, law, spending, irreversible, merge, tag, deploy), it is already in the queue: switch work"}}'
# Entrada fixa do hook de permissao, usada fora de run_evt (que roda em subshell e nao exporta EVT).
EVT_SEG='{"hook_event_name":"PermissionRequest","tool_name":"Bash","tool_input":{"command":"git status"},"cwd":"/tmp"}'

# run_evt <tool_name> <tool_input-json>: zera a fila, roda o hook de permissao, devolve a fila.
run_evt() {
  rm -f "$FILA"
  EVT="$(python3 -I -c 'import json,sys; print(json.dumps({"hook_event_name":"PermissionRequest","tool_name":sys.argv[1],"tool_input":json.loads(sys.argv[2]),"cwd":"/tmp"}))' "$1" "$2")"
  printf '%s' "$EVT" | bash "$HOOK_PERM" >/dev/null 2>&1
  cat "$FILA" 2>/dev/null || true
}
run_cmd() { run_evt Bash "$(python3 -I -c 'import json,sys; print(json.dumps({"command":sys.argv[1]}))' "$1")"; }

echo "== permissao: resumo estrutural (positivos)"
f="$(run_cmd 'git push origin main')"
assert_has "$f" "- PERMISSAO: Bash: git push (+2 args)" "git push origin main grava programa, subcomando e contagem"
f="$(run_cmd 'sudo dnf install x')"
assert_has "$f" "- PERMISSAO: Bash: sudo dnf install (+1 args)" "sudo dnf install x grava o wrapper"
f="$(run_cmd 'a && b')"
assert_has "$f" "composto" "comando com && marca composto"
f="$(run_evt Write '{"file_path":"/tmp/arq.txt","content":"segredoconteudo"}')"
assert_has "$f" "/tmp/arq.txt" "Write com file_path grava o caminho"
assert_not_has "$f" "segredoconteudo" "Write: conteudo nao entra na fila"
f="$(run_evt WebFetch '{"url":"https://h/x","prompt":"resuma"}')"
assert_has "$f" "WebFetch: chaves: prompt, url" "ferramenta nao-Bash grava so os nomes das chaves"
assert_not_has "$f" "resuma" "ferramenta nao-Bash: valor da chave nao entra na fila"

echo "== permissao: vazamentos das revisoes (nenhum texto de argumento na fila)"
# Par falso de teste montado em runtime (dado sintetico, nunca credencial): o texto-fonte
# nao traz o par literal, e o comando que chega ao hook e o mesmo de antes.
fake_usr="alice"
fake_sec="s3cret"
fake_par="${fake_usr}:${fake_sec}"
f="$(run_cmd "curl -u ${fake_par} https://h/x")"
assert_not_has "$f" "$fake_sec" "opcao de usuario do curl nao vaza a senha"
assert_not_has "$f" "$fake_par" "opcao de usuario do curl nao vaza o par"
f="$(run_cmd "curl --user ${fake_par} h")"
assert_not_has "$f" "$fake_sec" "opcao long de usuario do curl nao vaza a senha"
f="$(run_cmd 'password=ab&cd')"
assert_not_has "$f" "ab&cd" "password=ab&cd nao vaza o sufixo depois do &"
f="$(run_cmd 'token=ab,cd')"
assert_not_has "$f" "ab,cd" "token=ab,cd nao vaza o sufixo depois da virgula"
f="$(run_cmd 'AKIAIOSFODNN7EXAMPLE')"
assert_not_has "$f" "AKIAIOSFODNN7EXAMPLE" "chave AWS AKIA como comando nao vaza"
f="$(run_cmd 'glpat-xxxxxxxxxxxxxxxxxxxx')"
assert_not_has "$f" "xxxxxxxxxxxxxxxxxxxx" "token glpat- como comando nao vaza"
f="$(run_cmd 'xoxb-123-abc')"
assert_not_has "$f" "xoxb-123-abc" "token xoxb- como comando nao vaza"
f="$(run_cmd 'mysql -psecretPW')"
assert_not_has "$f" "secretPW" "mysql -psenha nao vaza a senha colada na flag"
f="$(run_cmd 'MY_TOKEN=abc123 git push')"
assert_not_has "$f" "abc123" "atribuicao inicial NOME=valor nao vaza"
f="$(run_evt WebFetch '{"password":"pw777","url":"https://u:p@h"}')"
assert_not_has "$f" "pw777" "ferramenta nao-Bash: password nao vaza"
assert_not_has "$f" "u:p@h" "ferramenta nao-Bash: URL com userinfo nao vaza"

echo "== permissao: comando longo com segredos em varias formas"
CMD='curl -H "Authorization: Bearer abc123" https://u:p@h/x --token tok987 --password pw555 token=tk777 api_key=ak888 ghp_ABCDEF0123456789XYZ sk-LONGKEY0123456789 '
CMD="$CMD$(printf 'x%.0s' $(seq 1 420))"
f="$(run_cmd "$CMD")"
for v in abc123 "u:p@" tok987 pw555 tk777 ak888 ghp_ABCDEF0123456789XYZ sk-LONGKEY0123456789; do
  assert_not_has "$f" "$v" "comando longo: '$v' fora da fila"
done
linha="$(grep '^- PERMISSAO: ' "$FILA" | head -n1)"
if [ "${#linha}" -le 200 ]; then pass "linha PERMISSAO com no maximo 200 caracteres (${#linha})"; else fail "linha PERMISSAO com ${#linha} caracteres"; fi

echo "== permissao: deny JSON e identico ao de origin/main"
out="$(printf '%s' "$EVT_SEG" | bash "$HOOK_PERM" 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "permissao: exit 0"
assert_eq "$out" "$DENY_PERM" "permissao: saida deny exata"

echo "== permissao: modo 600 e fila pre-existente"
run_cmd 'git status' >/dev/null
assert_eq "$(stat -c %a "$FILA")" "600" "permissao: fila nova em modo 600"
printf 'antigo\n' > "$FILA"; chmod 644 "$FILA"
printf '%s' "$EVT" | bash "$HOOK_PERM" >/dev/null 2>&1
assert_eq "$(stat -c %a "$FILA")" "600" "permissao: fila pre-existente 644 vira 600"

echo "== permissao: symlink nao e seguido nem gravado"
rm -f "$FILA"; : > "$SANDBOX/alvo"; ln -s "$SANDBOX/alvo" "$FILA"
printf '%s' "$EVT" | bash "$HOOK_PERM" >/dev/null 2>"$SANDBOX/err"
if [ ! -s "$SANDBOX/alvo" ]; then pass "permissao: alvo do symlink continua vazio"; else fail "permissao: gravou pelo symlink"; fi
if [ -L "$FILA" ]; then pass "permissao: symlink da fila nao foi trocado"; else fail "permissao: fila deixou de ser symlink"; fi
assert_has "$(cat "$SANDBOX/err")" "symlink" "permissao: aviso de symlink em stderr"
rm -f "$FILA"


echo "== permissao: fila que nao e arquivo regular (diretorio) nao grava e avisa em stderr"
rm -f "$FILA"; mkdir "$FILA"
out="$(printf '%s' "$EVT_SEG" | bash "$HOOK_PERM" 2>"$SANDBOX/err")"; rc=$?
assert_eq "$rc" "0" "fila nao regular: exit 0"
assert_eq "$out" "$DENY_PERM" "fila nao regular: saida deny identica"
assert_has "$(cat "$SANDBOX/err")" "fila.md" "fila nao regular: aviso em stderr"
rmdir "$FILA"

echo "== permissao: symlink para alvo NAO vazio nao e alterado (nem anexado)"
rm -f "$FILA"; printf 'ALVO-ORIGINAL\n' > "$SANDBOX/alvo_nv"; chmod 640 "$SANDBOX/alvo_nv"; ln -s "$SANDBOX/alvo_nv" "$FILA"
printf '%s' "$EVT_SEG" | bash "$HOOK_PERM" >/dev/null 2>"$SANDBOX/err"
assert_has "$(cat "$SANDBOX/err")" "symlink" "symlink nao vazio: caminho exercitado (aviso emitido)"
assert_eq "$(cat "$SANDBOX/alvo_nv")" "ALVO-ORIGINAL" "symlink nao vazio: alvo intacto"
assert_eq "$(stat -c %a "$SANDBOX/alvo_nv")" "640" "symlink nao vazio: modo do alvo intacto"
rm -f "$FILA"

echo "== permissao: symlink pendurado (alvo inexistente) nao cria o alvo"
rm -f "$FILA"; ln -s "$SANDBOX/novo_alvo" "$FILA"
printf '%s' "$EVT_SEG" | bash "$HOOK_PERM" >/dev/null 2>"$SANDBOX/err"
assert_has "$(cat "$SANDBOX/err")" "symlink" "symlink pendurado: caminho exercitado (aviso emitido)"
if [ ! -e "$SANDBOX/novo_alvo" ]; then pass "symlink pendurado: alvo nao criado"; else fail "symlink pendurado: criou o alvo"; fi
rm -f "$FILA"

echo "== permissao: .fila.lock symlink nao e seguido nem truncado"
rm -f "$FILA"; printf 'ALVO-LOCK\n' > "$SANDBOX/alvo_lock"; rm -f "$STATE/.fila.lock"; ln -s "$SANDBOX/alvo_lock" "$STATE/.fila.lock"
printf '%s' "$EVT_SEG" | bash "$HOOK_PERM" >/dev/null 2>"$SANDBOX/err"
assert_eq "$(cat "$SANDBOX/alvo_lock")" "ALVO-LOCK" "lock symlink: alvo nao truncado nem alterado"
assert_has "$(cat "$SANDBOX/err")" "eficacia: .fila.lock" "lock symlink: recusado pelo helper (aviso do helper emitido)"
if [ ! -e "$FILA" ]; then pass "lock symlink: fila nao gravada"; else fail "lock symlink: gravou fila"; fi
rm -f "$STATE/.fila.lock" "$FILA"

echo "== permissao: pasta de estado fora do modo 700 falha fechado"
chmod 755 "$STATE"
printf '%s' "$EVT_SEG" | bash "$HOOK_PERM" >/dev/null 2>"$SANDBOX/err"
assert_has "$(cat "$SANDBOX/err")" "700" "pasta 755: aviso de modo em stderr"
if [ ! -e "$FILA" ]; then pass "pasta 755: nada gravado na fila"; else fail "pasta 755: gravou na fila"; fi
chmod 700 "$STATE"

echo "== OT-B2 rev2: programa legivel e formatos de token rejeitados"
f="$(run_cmd 'python3 -m pytest')"
assert_has "$f" "- PERMISSAO: Bash: python3 (+2 args)" "python3 -m pytest grava python3 (legivel)"
f="$(run_cmd 'g++ -O2 main.cpp')"
assert_has "$f" "g++ (+2 args)" "g++ -O2 main.cpp grava g++ (legivel)"
f="$(run_cmd './script.sh --flag')"
assert_has "$f" "script.sh (+1 args)" "./script.sh --flag grava script.sh (legivel)"
f="$(run_cmd 'xoxb-abc git status')"
assert_not_has "$f" "xoxb-abc" "xoxb-abc como programa nao e gravado"
assert_has "$f" "? git (+1 args)" "xoxb-abc como programa vira ?"
f="$(run_cmd 'sk-proj-abcdefgh git status')"
assert_not_has "$f" "sk-proj-abcdefgh" "sk-proj-... como programa nao e gravado"
assert_has "$f" "? git (+1 args)" "sk-proj-... como programa vira ?"
f="$(run_cmd 'glpat-xxxxxxxxxxxx status')"
assert_not_has "$f" "glpat-xxxx" "glpat- como programa nao e gravado"
f="$(run_cmd 'ghp_xxxxxxxxxxxxxxxxxxxx status')"
assert_not_has "$f" "ghp_xxxx" "ghp_ como programa nao e gravado"
f="$(run_cmd 'github_pat_11aaaa status')"
assert_not_has "$f" "github_pat_11aaaa" "github_pat_ como programa nao e gravado"
f="$(run_cmd 'AKIAIOSFODNN7EXAMPLE status')"
assert_not_has "$f" "AKIAIOSFODNN7EXAMPLE" "AKIA como programa nao e gravado"
f="$(run_cmd 'akiaiosfodnn7example status')"
assert_not_has "$f" "akiaiosfodnn7example" "akia minusculo como programa nao e gravado"
f="$(run_cmd 'abc123def456ghi status')"
assert_not_has "$f" "abc123def456ghi" "programa longo com digitos (>12) vira ?"

echo "== OT-B2 rev2: valor de flag de wrapper nunca gravado"
f="$(run_cmd 'sudo -p secretpass cmd')"
assert_not_has "$f" "secretpass" "sudo -p secretpass cmd: valor da flag -p nao vaza"
assert_has "$f" "sudo cmd (+0 args)" "sudo -p secretpass cmd grava sudo cmd"
f="$(run_cmd 'sudo -u alice cmd')"
assert_not_has "$f" "alice" "sudo -u alice: valor da flag -u nao vaza"
f="$(run_cmd 'sudo -psecretpass cmd')"
assert_not_has "$f" "secretpass" "sudo -psecretpass (anexado) nao vaza"
f="$(run_cmd 'env -u HOME mycli run')"
assert_has "$f" "env mycli run (+0 args)" "env -u HOME mycli run: -u consome HOME, grava env mycli run"

echo "== lider_dormindo: modo, symlink e chmod"
EVQ='{"hook_event_name":"PreToolUse","tool_name":"AskUserQuestion","tool_input":{"questions":[{"question":"Seguir?","options":[{"label":"Sim"}]}]},"cwd":"/tmp"}'
rm -f "$FILA"
out="$(printf '%s' "$EVQ" | bash "$HOOK_DORM" 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "lider_dormindo com bandeira: exit 0"
assert_eq "$out" "$DENY_DORM" "lider_dormindo: saida deny exata"
assert_eq "$(stat -c %a "$FILA")" "600" "lider_dormindo: fila nova em modo 600"
printf 'antigo\n' > "$FILA"; chmod 644 "$FILA"
printf '%s' "$EVQ" | bash "$HOOK_DORM" >/dev/null 2>&1
assert_eq "$(stat -c %a "$FILA")" "600" "lider_dormindo: fila pre-existente 644 vira 600"
rm -f "$FILA"; : > "$SANDBOX/alvo2"; ln -s "$SANDBOX/alvo2" "$FILA"
printf '%s' "$EVQ" | bash "$HOOK_DORM" >/dev/null 2>"$SANDBOX/err2"
if [ ! -s "$SANDBOX/alvo2" ]; then pass "lider_dormindo: alvo do symlink continua vazio"; else fail "lider_dormindo: gravou pelo symlink"; fi
rm -f "$FILA"
rm -f "$FILA"; printf 'ALVO-ORIGINAL\n' > "$SANDBOX/alvo3"; ln -s "$SANDBOX/alvo3" "$FILA"
printf '%s' "$EVQ" | bash "$HOOK_DORM" >/dev/null 2>"$SANDBOX/err4"
assert_has "$(cat "$SANDBOX/err4")" "symlink" "lider_dormindo symlink nao vazio: caminho exercitado (aviso emitido)"
assert_eq "$(cat "$SANDBOX/alvo3")" "ALVO-ORIGINAL" "lider_dormindo symlink nao vazio: alvo intacto"
rm -f "$FILA" "$STATE/.fila.lock"; printf 'ALVO-LOCK2\n' > "$SANDBOX/alvo_lock2"; rm -f "$STATE/.fila.lock"; ln -s "$SANDBOX/alvo_lock2" "$STATE/.fila.lock"
printf '%s' "$EVQ" | bash "$HOOK_DORM" >/dev/null 2>"$SANDBOX/err5"
assert_eq "$(cat "$SANDBOX/alvo_lock2")" "ALVO-LOCK2" "lider lock symlink: alvo nao truncado"
assert_has "$(cat "$SANDBOX/err5")" "eficacia: .fila.lock" "lider lock symlink: recusado pelo helper (aviso do helper emitido)"
if [ ! -e "$FILA" ]; then pass "lider lock symlink: fila nao gravada"; else fail "lider lock symlink: gravou fila"; fi
rm -f "$STATE/.fila.lock" "$FILA"
rm -f "$FILA"; ln -s "$SANDBOX/novo_alvo2" "$FILA"
printf '%s' "$EVQ" | bash "$HOOK_DORM" >/dev/null 2>/dev/null
if [ ! -e "$SANDBOX/novo_alvo2" ]; then pass "lider_dormindo symlink pendurado: alvo nao criado"; else fail "lider_dormindo symlink pendurado: criou o alvo"; fi
rm -f "$FILA"
printf 'antigo\n' > "$FILA"; chmod 644 "$FILA"
rm -f "$FILA"; mkdir "$FILA"
out="$(printf '%s' "$EVQ" | bash "$HOOK_DORM" 2>"$SANDBOX/err3")"; rc=$?
assert_eq "$rc" "0" "lider_dormindo com fila nao regular: exit 0"
assert_eq "$out" "$DENY_DORM" "lider_dormindo com fila nao regular: saida deny identica"
assert_has "$(cat "$SANDBOX/err3")" "fila.md" "lider_dormindo com fila nao regular: aviso em stderr"
rmdir "$FILA"

echo "== SEC-EF1 follow-up: FIFO nao trava o hook (falha fechada, sem leitor)"
# Sem leitor, abrir um FIFO para escrita bloqueia. timeout 5 mede o travamento (rc 124).
# Ao fim, um leitor curto destrava o processo pendurado, que recusa o FIFO e sai.
rm -f "$FILA" "$STATE/.fila.lock"; mkfifo "$STATE/.fila.lock"
out="$(printf '%s' "$EVT_SEG" | timeout 5 bash "$HOOK_PERM" 2>"$SANDBOX/err_ff1")"; rc=$?
timeout 2 cat "$STATE/.fila.lock" >/dev/null 2>&1 || true
assert_eq "$rc" "0" "FIFO em .fila.lock: hook nao trava (rc 0)"
assert_eq "$out" "$DENY_PERM" "FIFO em .fila.lock: saida deny identica"
assert_has "$(cat "$SANDBOX/err_ff1")" "eficacia: .fila.lock" "FIFO em .fila.lock: aviso do helper emitido"
if [ -p "$STATE/.fila.lock" ]; then pass "FIFO em .fila.lock: FIFO nao foi trocado"; else fail "FIFO em .fila.lock: alterou o FIFO"; fi
rm -f "$STATE/.fila.lock" "$FILA"

echo "== SEC-EF1 follow-up: FIFO em fila.md nao trava o hook segurando o flock"
rm -f "$STATE/.fila.lock" "$FILA"; mkfifo "$FILA"
out="$(printf '%s' "$EVT_SEG" | timeout 5 bash "$HOOK_PERM" 2>"$SANDBOX/err_ff2")"; rc=$?
timeout 2 cat "$FILA" >/dev/null 2>&1 || true
assert_eq "$rc" "0" "FIFO em fila.md: hook nao trava (rc 0)"
assert_eq "$out" "$DENY_PERM" "FIFO em fila.md: saida deny identica"
assert_has "$(cat "$SANDBOX/err_ff2")" "eficacia: fila.md" "FIFO em fila.md: aviso do helper emitido"
if [ -p "$FILA" ]; then pass "FIFO em fila.md: FIFO nao foi trocado"; else fail "FIFO em fila.md: alterou o FIFO"; fi
rm -f "$FILA"

echo "== SEC-EF1 follow-up: pasta de estado symlink e recusada (nada gravado no alvo)"
REAL2="$SANDBOX/real_state"; XDG2="$SANDBOX/state2"
mkdir -m 700 "$REAL2"; mkdir -p "$XDG2"
ln -s "$REAL2" "$XDG2/bigtech-eficacia"
printf '%s' "$EVT_SEG" | XDG_STATE_HOME="$XDG2" bash "$HOOK_PERM" >/dev/null 2>"$SANDBOX/err_sd"
if [ ! -e "$REAL2/fila.md" ]; then pass "pasta symlink: fila.md nao gravado no alvo"; else fail "pasta symlink: gravou fila.md pelo symlink"; fi
if [ ! -e "$REAL2/.fila.lock" ]; then pass "pasta symlink: .fila.lock nao criado no alvo"; else fail "pasta symlink: criou .fila.lock pelo symlink"; fi
assert_has "$(cat "$SANDBOX/err_sd")" "symlink" "pasta symlink: aviso de pasta symlink em stderr"
rm -rf "$XDG2" "$REAL2"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

#!/usr/bin/env bash
# AP-4e (mutacao independente AP-4c): aviso ao celular sem stub (V20, V22, V23) e GIT_* herdado
# do ambiente em git chamado por vigia.sh (V63; status conta entregas, entregar resolve a raiz).
# O caminho real de telefone roda com kdeconnect-cli e notify-send falsos no PATH, que gravam os
# argumentos num arquivo. Tudo em HOME temporario; nenhum celular real e tocado.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
VIGIA="$DIR/bin/vigia.sh"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }
assert_not() { if printf '%s' "$1" | grep -qF -- "$2"; then fail "$3 (nao devia ter '$2')"; else pass "$3"; fi; }

SANDBOX="$(mktemp -d)"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export XDG_CONFIG_HOME="$SANDBOX/conf"
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
export AUTOPILOT_READER="$DIR/tests/stub_leitor.py"
export AUTOPILOT_TEST=1
export STUB_LEITOR_MODO=seletivo
ALFA="$SANDBOX/work/alfa"; BETA="$SANDBOX/work/beta"
export STUB_DORME="$BETA"
unset EFICACIA_NOTIFY_CMD GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
STATE="$XDG_STATE_HOME/bigtech-eficacia"
FILA="$STATE/fila.md"
SESS="$CLAUDE_CONFIG_DIR/sessions"
FAKE="$SANDBOX/fake"
CHAMADAS="$SANDBOX/chamadas.txt"
mkdir -p "$HOME" "$SESS" "$ALFA" "$BETA" "$XDG_CONFIG_HOME/bigtech" "$FAKE"

# Comandos falsos do celular. Gravam cada argumento entre colchetes, uma chamada por linha.
cat > "$FAKE/kdeconnect-cli" <<'FAKE_KDE'
#!/usr/bin/env bash
{ printf 'kdeconnect-cli'; printf ' [%s]' "$@"; printf '\n'; } >> "$LOG_CHAMADAS"
case "$*" in
  *--id-only*) [ -n "${FAKE_DEVICE:-}" ] && printf '%s\n' "$FAKE_DEVICE" ;;
  *--ping-msg*) exit "${FAKE_PING_RC:-0}" ;;
esac
exit 0
FAKE_KDE
cat > "$FAKE/notify-send" <<'FAKE_NOTIFY'
#!/usr/bin/env bash
{ printf 'notify-send'; printf ' [%s]' "$@"; printf '\n'; } >> "$LOG_CHAMADAS"
exit 0
FAKE_NOTIFY
chmod +x "$FAKE/kdeconnect-cli" "$FAKE/notify-send"
export LOG_CHAMADAS="$CHAMADAS"
export PATH="$FAKE:$PATH"

# Sessao viva (pid do shell) e esperando desde a epoca: desvio em cada passada.
printf '{"pid":%s,"sessionId":"sid-alfa","name":"alfa","cwd":"%s","status":"waiting","statusUpdatedAt":1000}\n' "$$" "$ALFA" > "$SESS/alfa.json"

reinicia() { rm -rf "$STATE"; : > "$CHAMADAS"; }

echo "== 1. telefone real: kdeconnect responde ao ping, notify-send nao e chamado (V22, V23)"
assert_eq "$(command -v kdeconnect-cli)" "$FAKE/kdeconnect-cli" "PATH usa o kdeconnect-cli falso"
reinicia
FAKE_DEVICE=dev-teste FAKE_PING_RC=0 bash "$VIGIA" check >/dev/null 2>&1
chamadas="$(cat "$CHAMADAS")"
assert_has "$chamadas" "kdeconnect-cli [--ping-msg] [ESPERANDO: alfa (pid" "ping ao aparelho com a mensagem do desvio"; assert_has "$chamadas" "[-d] [dev-teste]" "ping dirigido ao aparelho encontrado"
assert_not "$chamadas" "notify-send" "ping ok nao cai no notify-send"

echo "== 2. ping falha: cai no notify-send com o titulo e a mensagem (V22, V23)"
reinicia
FAKE_DEVICE=dev-teste FAKE_PING_RC=1 bash "$VIGIA" check >/dev/null 2>&1
chamadas="$(cat "$CHAMADAS")"
assert_has "$chamadas" "ping" "ping foi tentado antes da queda"
assert_has "$chamadas" "notify-send [bigtech-eficacia] [ESPERANDO: alfa (pid" "notify-send recebe titulo bigtech-eficacia e a mensagem"

echo "== 3. nenhum aparelho: sem ping, notify-send com a mensagem"
reinicia
FAKE_DEVICE="" FAKE_PING_RC=0 bash "$VIGIA" check >/dev/null 2>&1
chamadas="$(cat "$CHAMADAS")"
assert_not "$chamadas" "ping-msg" "sem aparelho nao tenta ping"
assert_has "$chamadas" "notify-send [bigtech-eficacia] [ESPERANDO: alfa (pid" "sem aparelho o aviso sai pelo notify-send"

echo "== 4. fila recusada (fila.md e symlink) com desvio de projeto dorminte: o aviso vai ao celular (V20)"
reinicia
mkdir -p "$STATE"
printf 'alvo\n' > "$SANDBOX/alvo-fila"
ln -s "$SANDBOX/alvo-fila" "$FILA"
printf '{"pid":%s,"sessionId":"sid-beta","name":"beta","cwd":"%s","status":"waiting","statusUpdatedAt":1000}\n' "$PPID" "$BETA" > "$SESS/beta.json"
FAKE_DEVICE="" FAKE_PING_RC=0 bash "$VIGIA" check >/dev/null 2>&1
chamadas="$(cat "$CHAMADAS")"
assert_has "$chamadas" "ESPERANDO: beta" "desvio de projeto dorminte, com a fila recusada, avisa o celular"
rm -f "$SESS/beta.json"

echo "== 5. GIT_DIR herdado nao muda a contagem de entregas do status (V63)"
REPO_A="$SANDBOX/repo-a"; REPO_B="$SANDBOX/repo-b"
git init -q "$REPO_A" && git -C "$REPO_A" -c user.name=teste -c user.email=teste@exemplo.invalido commit -q --allow-empty -m "feat: entrega de teste"
git init -q "$REPO_B"
rm -f "$SESS"/*.json
printf '{"pid":%s,"sessionId":"sid-gama","name":"gama","cwd":"%s","status":"idle","statusUpdatedAt":1000}\n' "$$" "$REPO_A" > "$SESS/gama.json"
saida="$(GIT_DIR="$REPO_B/.git" bash "$VIGIA" status 2>&1)"
entregas="$(printf '%s\n' "$saida" | awk '$1=="gama"{print $6}')"
assert_eq "$entregas" "1" "status conta a entrega do repo do cwd, nao do GIT_DIR herdado"

echo "== 6. GIT_DIR herdado nao troca a raiz de entregar --projeto (V63, resolve_raiz)"
rm -f "$SESS"/*.json
reinicia
mkdir -p "$STATE"
printf '## 2026-01-01 00:00 - sessao: gama\n- PROJETO: %s\n- PERGUNTA: pergunta-de-teste-git\n\n' "$REPO_A" > "$FILA"
saida="$(GIT_DIR="$REPO_B/.git" bash "$VIGIA" entregar --projeto "$REPO_A" </dev/null 2>&1)"
assert_has "$saida" "pergunta-de-teste-git" "entregar --projeto entrega o item da raiz real com GIT_DIR herdado"
assert_not "$(cat "$FILA" 2>/dev/null)" "pergunta-de-teste-git" "o item saiu da fila"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OK"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

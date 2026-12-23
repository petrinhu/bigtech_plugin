#!/usr/bin/env bash
# Testes da chave "vigia_so_log" (eficacia.json): o aviso vai so para o log, sem celular nem notify-send.
# HOME e XDG em diretorio temporario. O stub de aviso grava num arquivo; sem a chave ele e chamado,
# com a chave ele nao e chamado e a mensagem cai em avisos.log.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
VIGIA="$DIR/bin/vigia.sh"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }

SANDBOX="$(mktemp -d)"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export XDG_CONFIG_HOME="$SANDBOX/conf"
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
ST="$XDG_STATE_HOME/bigtech-eficacia"
SESS="$CLAUDE_CONFIG_DIR/sessions"
PROJ="$CLAUDE_CONFIG_DIR/projects"
mkdir -p "$SESS" "$PROJ" "$XDG_CONFIG_HOME/bigtech"

# Stub: se for chamado, grava a mensagem (o teste afirma que nao e chamado com a chave).
cat > "$SANDBOX/notify.sh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$1" >> "$SANDBOX/avisos.txt"
STUB
chmod +x "$SANDBOX/notify.sh"
export EFICACIA_NOTIFY_CMD="$SANDBOX/notify.sh"

AGORA=$(date +%s)
# Uma sessao esperando 630 s (acima do padrao de 10 min): gera um desvio ESPERANDO.
cenario() {
  rm -rf "$ST" "$SESS"/*.json "$SANDBOX/avisos.txt"; mkdir -p "$SESS"
  local d="$SANDBOX/proj"; mkdir -p "$d"
  printf '{"pid":%s,"sessionId":"sid-espera","name":"espera","cwd":"%s","status":"waiting","statusUpdatedAt":%s}\n' \
    "$$" "$d" "$(( (AGORA - 630) * 1000 ))" > "$SESS/espera-$$.json"
}

echo "== 1. sem a chave: o aviso sai pelo stub (controle)"
cenario
bash "$VIGIA" check >/dev/null 2>&1
assert_eq "$([ -s "$SANDBOX/avisos.txt" ] && echo chamado || echo nao)" "chamado" "sem chave: stub de aviso chamado"

echo "== 2. chave vigia_so_log true: stub nao e chamado; aviso vai para avisos.log"
printf '{"vigia_so_log": true}\n' > "$XDG_CONFIG_HOME/bigtech/eficacia.json"
cenario
bash "$VIGIA" check >/dev/null 2>&1
assert_eq "$([ -s "$SANDBOX/avisos.txt" ] && echo chamado || echo nao)" "nao" "com chave: stub de aviso NAO chamado"
assert_has "$(cat "$ST/avisos.log" 2>/dev/null)" "espera" "com chave: mensagem gravada em avisos.log"

echo "== 3. chave com tipo errado: volta ao comportamento padrao"
printf '{"vigia_so_log": "sim"}\n' > "$XDG_CONFIG_HOME/bigtech/eficacia.json"
cenario
bash "$VIGIA" check >/dev/null 2>&1
assert_eq "$([ -s "$SANDBOX/avisos.txt" ] && echo chamado || echo nao)" "chamado" "tipo errado: stub chamado (padrao)"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

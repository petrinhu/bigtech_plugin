#!/usr/bin/env bash
# Testes do AP-4: remocao dos caminhos fragis da eficacia.
#   - vigia.sh dormir sai com erro e aponta /autopilot --sleep;
#   - bandeira_auto (30 min com tela travada) nunca liga a janela de sono do autopilot;
#   - vigia.sh acordar vira entregar --projeto <raiz>: entrega e arquiva, nunca toca a bandeira;
#   - a descricao do SKILL.md nao tem mais os gatilhos de sono em linguagem natural.
# Tudo num HOME temporario: nunca toca o HOME real nem a bandeira real.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
VIGIA="$DIR/bin/vigia.sh"
SKILL="$DIR/SKILL.md"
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
export USER=tester
unset XDG_SESSION_ID
ST="$XDG_STATE_HOME/bigtech-eficacia"
FLAG="$HOME/.claude/autonomo/proj-0000.json"   # the autopilot flag; the old marker is gone (AP-4b)
mkdir -p "$(dirname "$FLAG")"
mkdir -p "$HOME/.claude/sessions" "$HOME/.claude/projects" "$SANDBOX/bin"

# loginctl stub: tela travada (LOCKED=yes) ou livre, vinda do ambiente.
cat > "$SANDBOX/bin/loginctl" <<'STUB'
#!/usr/bin/env bash
case "$1" in
  show-session) echo "LockedHint=${LOCKED:-no}" ;;
  list-sessions) echo "c1 1000 tester seat0" ;;
esac
STUB
chmod +x "$SANDBOX/bin/loginctl"

echo "== 1. dormir foi removido: sai com erro e aponta /autopilot --sleep"
out="$(bash "$VIGIA" dormir 2>&1)"; rc=$?
if [ "$rc" -ne 0 ]; then pass "dormir: rc nao zero"; else fail "dormir: rc 0 (o subcomando ainda existe)"; fi
assert_has "$out" "/autopilot --sleep" "dormir: mensagem aponta /autopilot --sleep"
assert_has "$out" "removido" "dormir: mensagem em pt-br diz que foi removido"
if [ ! -e "$FLAG" ]; then pass "dormir: nao criou a bandeira"; else fail "dormir: criou a bandeira"; fi

echo "== 2. acordar foi renomeado: sai com erro e aponta entregar"
out="$(bash "$VIGIA" acordar < /dev/null 2>&1)"; rc=$?
if [ "$rc" -ne 0 ]; then pass "acordar: rc nao zero"; else fail "acordar: rc 0 (o nome antigo ainda funciona)"; fi
assert_has "$out" "entregar" "acordar: mensagem aponta entregar"

echo "== 3. entregar sem --projeto entrega tudo; --projeto exige raiz existente (AP-4b)"
out="$(bash "$VIGIA" entregar < /dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "entregar sem --projeto: rc 0 (entrega tudo)"
out="$(bash "$VIGIA" entregar --projeto "$SANDBOX/nao-existe" < /dev/null 2>&1)"; rc=$?
if [ "$rc" -ne 0 ]; then pass "entregar com raiz inexistente: rc nao zero"; else fail "entregar com raiz inexistente: rc 0"; fi

echo "== 4. entregar entrega e arquiva, e nao toca a bandeira"
mkdir -p "$ST"
printf 'Pergunta AP4 para entregar\n' > "$ST/fila.md"
printf 'manual\n' > "$FLAG"
# A legacy item with no "- PROJETO:" line is delivered only by the plain entregar (AP-4b).
out="$(bash "$VIGIA" entregar < /dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "entregar com fila: rc 0"
assert_has "$out" "Pergunta AP4 para entregar" "entregar imprime a fila"
if [ ! -e "$ST/fila.md" ]; then pass "entregar tirou a fila da raiz"; else fail "entregar deixou a fila na raiz"; fi
arq="$(find "$ST/arquivo" -name fila.md 2>/dev/null | head -n1)"
if [ -n "$arq" ] && grep -qF "Pergunta AP4" "$arq"; then pass "entregar arquivou a fila integra"; else fail "entregar nao arquivou a fila"; fi
assert_eq "$(cat "$FLAG" 2>/dev/null)" "manual" "entregar: a bandeira continua com o mesmo conteudo"
out="$(bash "$VIGIA" entregar --projeto "$SANDBOX" < /dev/null 2>&1)"
assert_has "$out" "fila vazia" "entregar com fila vazia: diz fila vazia"
if [ -e "$FLAG" ]; then pass "entregar com fila vazia: bandeira continua"; else fail "entregar com fila vazia apagou a bandeira"; fi

echo "== 5. nenhum caminho de codigo liga a bandeira sozinho"
# Gate com contagem: zero ocorrencias e a condicao desejada, mas so vale se o arquivo tem o texto
# que a busca procura (escaneamento nao vazio).
n_escrita="$(grep -cE '>[[:space:]]*"?\$STATE_DIR/lider_dormindo' "$VIGIA" || true)"
assert_eq "$n_escrita" "0" "vigia.sh nao escreve a bandeira lider_dormindo em nenhum lugar"
n_auto="$(grep -cE 'bandeira_auto|lock_desde' "$VIGIA" || true)"
assert_eq "$n_auto" "0" "vigia.sh nao tem bandeira_auto nem lock_desde"
n_scan="$(grep -cE 'entregar' "$VIGIA" || true)"
if [ "${n_scan:-0}" -gt 0 ]; then pass "escaneamento nao vazio (vigia.sh cita entregar)"; else fail "escaneamento vazio: vigia.sh nao cita entregar"; fi
# Comportamento: tela travada ha 40 min, com o limiar antigo de 30 min, roda duas passadas.
mkdir -p "$ST"; printf '%s\n' $(( EPOCHSECONDS - 40*60 )) > "$ST/lock_desde" 2>/dev/null || true
rm -f "$FLAG"
PATH="$SANDBOX/bin:$PATH" LOCKED=yes bash "$VIGIA" check >/dev/null 2>&1
PATH="$SANDBOX/bin:$PATH" LOCKED=yes bash "$VIGIA" check >/dev/null 2>&1
if [ ! -e "$FLAG" ]; then pass "tela travada ha 40 min: check nao cria a bandeira"; else fail "tela travada ha 40 min: check criou a bandeira"; fi
out="$(PATH="$SANDBOX/bin:$PATH" LOCKED=yes bash "$VIGIA" check --dry-run 2>&1)"
if printf '%s' "$out" | grep -q "automatica"; then fail "dry-run ainda fala em bandeira automatica"; else pass "dry-run sem bandeira automatica"; fi

echo "== 6. SKILL.md: sem gatilhos de sono em linguagem natural e sem os comandos removidos"
desc="$(sed -n '/^description:/,/^argument-hint:/p' "$SKILL")"
n_desc_ok="$(printf '%s' "$desc" | grep -c '^description:' || true)"
assert_eq "$n_desc_ok" "1" "SKILL.md tem a descricao (scan nao vazio)"
n_gatilho="$(printf '%s' "$desc" | grep -ciE 'vou dormir|going to sleep|dormir|sleep|enfileire as perguntas|queue the questions' || true)"
assert_eq "$n_gatilho" "0" "descricao sem gatilhos de sono nem de enfileirar"
n_cmd="$(grep -cE 'vigia\.sh (dormir|acordar)|bandeira_auto' "$SKILL" || true)"
assert_eq "$n_cmd" "0" "SKILL.md sem vigia.sh dormir, vigia.sh acordar nem bandeira_auto"

echo "== 7. uso do vigia.sh lista entregar e nao lista dormir"
uso="$(bash "$VIGIA" help 2>&1)"
assert_has "$uso" "entregar" "uso lista entregar"
if printf '%s' "$uso" | grep -qE 'dormir|acordar'; then fail "uso ainda lista dormir ou acordar"; else pass "uso sem dormir nem acordar"; fi

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

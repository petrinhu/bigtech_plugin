#!/usr/bin/env bash
# vigia.sh entregar --projeto <raiz> (AP-4b): delivers and archives only the queue items of that
# project root. Items without a project root stay for the plain entregar, which still delivers
# everything. decisoes_clevel.md is not project-tagged and is untouched by --projeto.
# HOME and XDG_STATE_HOME live in mktemp.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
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
STATE="$XDG_STATE_HOME/bigtech-eficacia"
A="$SANDBOX/projeto-a"; B="$SANDBOX/projeto-b"; AX="$SANDBOX/projeto-a-extra"
mkdir -p "$HOME/.claude/sessions" "$A" "$B" "$AX" "$STATE"

# Queue with two projects, one sibling whose name starts like A, and one legacy item.
queue_fila() {
  {
    printf '## 2026-12-18 10:00 - sessao: alfa\n- PROJETO: %s\n- PERGUNTA: pergunta-do-projeto-a\n\n' "$A"
    printf '## 2026-12-18 10:01 - sessao: beta\n- PROJETO: %s\n- PERGUNTA: pergunta-do-projeto-b\n\n' "$B"
    printf '## 2026-12-18 10:02 - sessao: irma\n- PROJETO: %s\n- PERGUNTA: pergunta-da-irma-de-a\n\n' "$AX"
    printf '## 2026-12-18 10:03 - sessao: velha\n- PERGUNTA: pergunta-legado-sem-raiz\n\n'
  } > "$STATE/fila.md"
  chmod 600 "$STATE/fila.md"
  printf '[2026-12-18 10:04] decisao-do-clevel\n' > "$STATE/decisoes_clevel.md"
}
archived_fila() { find "$STATE/arquivo" -name fila.md 2>/dev/null | head -n1; }

echo "== --projeto entrega e arquiva so os itens da raiz (barra final tolerada)"
queue_fila
out="$(bash "$VIGIA" entregar --projeto "$A/" 2>&1)"; rc=$?
assert_eq "$rc" "0" "--projeto da raiz A: rc 0"
assert_has "$out" "movido para" "--projeto da raiz A: informa o arquivo"
arq="$(archived_fila)"
if [ -n "$arq" ]; then pass "--projeto: fila arquivada existe"; else fail "--projeto: nenhum fila.md arquivado"; arq=/dev/null; fi
assert_has "$(cat "$arq")" "pergunta-do-projeto-a" "arquivo traz o item do projeto A"
assert_not_has "$(cat "$arq")" "pergunta-do-projeto-b" "arquivo nao traz o item do projeto B"
assert_not_has "$(cat "$arq")" "pergunta-da-irma-de-a" "arquivo nao traz o projeto irmao (prefixo igual)"
assert_not_has "$(cat "$arq")" "pergunta-legado-sem-raiz" "arquivo nao traz o item sem raiz"
rest="$(cat "$STATE/fila.md")"
assert_has "$rest" "pergunta-do-projeto-b" "fila mantem o item do projeto B"
assert_has "$rest" "pergunta-da-irma-de-a" "fila mantem o item do projeto irmao"
assert_has "$rest" "pergunta-legado-sem-raiz" "fila mantem o item sem raiz"
assert_not_has "$rest" "pergunta-do-projeto-a" "fila nao mantem o item ja entregue"
assert_eq "$(stat -c %a "$STATE/fila.md")" "600" "fila restante continua em modo 600"
assert_eq "$(stat -c %a "$arq")" "600" "fila arquivada em modo 600"
if [ -s "$STATE/decisoes_clevel.md" ]; then pass "--projeto nao mexe em decisoes_clevel.md"; else fail "--projeto moveu decisoes_clevel.md"; fi

echo "== --projeto da mesma raiz de novo: nada a entregar, fila intacta"
before="$(md5sum < "$STATE/fila.md")"
out="$(bash "$VIGIA" entregar --projeto "$A" 2>&1)"; rc=$?
assert_eq "$rc" "0" "segunda entrega do projeto A: rc 0"
assert_eq "$(md5sum < "$STATE/fila.md")" "$before" "segunda entrega do projeto A: fila.md igual"

echo "== --projeto de uma raiz sem itens nao toca a fila"
out="$(bash "$VIGIA" entregar --projeto "$SANDBOX/inexistente-sem-itens" 2>&1)"; rc=$?
assert_eq "$rc" "2" "raiz que nao e pasta: rc 2"
mkdir -p "$SANDBOX/sem-itens"
out="$(bash "$VIGIA" entregar --projeto "$SANDBOX/sem-itens" 2>&1)"; rc=$?
assert_eq "$rc" "0" "raiz sem itens: rc 0"
assert_eq "$(md5sum < "$STATE/fila.md")" "$before" "raiz sem itens: fila.md igual"

echo "== entregar simples continua entregando tudo"
out="$(bash "$VIGIA" entregar < /dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "entregar simples: rc 0"
assert_has "$out" "movido para" "entregar simples: informa o arquivo"
if [ ! -e "$STATE/fila.md" ]; then pass "entregar simples: fila.md saiu da pasta de estado"; else fail "entregar simples: fila.md ainda existe"; fi
if [ ! -e "$STATE/decisoes_clevel.md" ]; then pass "entregar simples: decisoes_clevel.md entregue"; else fail "entregar simples: decisoes_clevel.md ficou"; fi
all="$(find "$STATE/arquivo" -name fila.md -exec cat {} + 2>/dev/null)"
assert_has "$all" "pergunta-do-projeto-b" "entregar simples: entrega o item do projeto B"
assert_has "$all" "pergunta-legado-sem-raiz" "entregar simples: entrega o item sem raiz"

echo "== --projeto sem fila nao falha"
rm -rf "$STATE/arquivo"; rm -f "$STATE/fila.md"
out="$(bash "$VIGIA" entregar --projeto "$A" 2>&1)"; rc=$?
assert_eq "$rc" "0" "sem fila.md: rc 0"
assert_has "$out" "fila vazia" "sem fila.md: informa fila vazia"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

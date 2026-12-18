#!/usr/bin/env bash
# vigia.sh entregar --sem-projeto (AP-4c): entrega e arquiva SO os itens sem linha "- PROJETO:"
# (desvios da noite, perguntas legadas) e decisoes_clevel.md e desvios_noite.md (sem raiz de
# projeto). Itens de qualquer projeto ficam em fila.md. Combinado com --projeto, recusa.
# O entregar simples continua entregando tudo. Os textos de --wake (protocolo e SKILL) citam o
# par "entregar --projeto" seguido de "entregar --sem-projeto". HOME e XDG_STATE_HOME em mktemp.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
VIGIA="$DIR/bin/vigia.sh"
PLUGIN="$DIR/../.."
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
A="$SANDBOX/projeto-a"; B="$SANDBOX/projeto-b"
mkdir -p "$HOME/.claude/sessions" "$A" "$B" "$STATE"

# Fila com dois projetos, um item legado sem raiz, um desvio da noite (sem raiz), decisao do C-level
# e desvios_noite.md (tambem sem raiz).
queue_fila() {
  {
    printf '## 2026-12-18 10:00 - sessao: alfa\n- PROJETO: %s\n- PERGUNTA: pergunta-do-projeto-a\n\n' "$A"
    printf '## 2026-12-18 10:01 - sessao: beta\n- PROJETO: %s\n- PERGUNTA: pergunta-do-projeto-b\n\n' "$B"
    printf '## 2026-12-18 10:02 - sessao: velha\n- PERGUNTA: pergunta-legado-sem-raiz\n\n'
    printf '## 2026-12-18 10:03 - sessao: vigia\n- DESVIO: MORTA: morta-noturna\n\n'
  } > "$STATE/fila.md"
  chmod 600 "$STATE/fila.md"
  printf '[2026-12-18 10:04] decisao-do-clevel\n' > "$STATE/decisoes_clevel.md"
  printf 'desvio-noite-sem-raiz\n' > "$STATE/desvios_noite.md"
}
archived() { find "$STATE/arquivo" -name "$1" 2>/dev/null | head -n1; }

echo "== 1. --sem-projeto entrega e arquiva so os itens sem raiz"
queue_fila
out="$(bash "$VIGIA" entregar --sem-projeto < /dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "--sem-projeto: rc 0"
assert_has "$out" "movido para" "--sem-projeto: informa o arquivo"
arq="$(archived fila.md)"
if [ -n "$arq" ]; then pass "--sem-projeto: fila arquivada existe"; else fail "--sem-projeto: nenhum fila.md arquivado"; arq=/dev/null; fi
assert_has "$(cat "$arq")" "pergunta-legado-sem-raiz" "arquivo traz o item sem raiz"
assert_has "$(cat "$arq")" "morta-noturna" "arquivo traz o desvio da noite sem raiz"
assert_not_has "$(cat "$arq")" "pergunta-do-projeto-a" "arquivo nao traz item do projeto A"
assert_not_has "$(cat "$arq")" "pergunta-do-projeto-b" "arquivo nao traz item do projeto B"

echo "== 2. --sem-projeto leva decisoes_clevel.md e desvios_noite.md (sem raiz) e deixa fila.md com os projetos"
dec="$(archived decisoes_clevel.md)"
if [ -n "$dec" ] && grep -qF "decisao-do-clevel" "$dec"; then pass "decisoes_clevel.md arquivado"; else fail "decisoes_clevel.md nao arquivado"; fi
desv="$(archived desvios_noite.md)"
if [ -n "$desv" ] && grep -qF "desvio-noite-sem-raiz" "$desv"; then pass "desvios_noite.md arquivado"; else fail "desvios_noite.md nao arquivado"; fi
if [ ! -e "$STATE/decisoes_clevel.md" ]; then pass "decisoes_clevel.md saiu da pasta de estado"; else fail "decisoes_clevel.md ficou na pasta"; fi
if [ ! -e "$STATE/desvios_noite.md" ]; then pass "desvios_noite.md saiu da pasta de estado"; else fail "desvios_noite.md ficou na pasta"; fi
rest="$(cat "$STATE/fila.md" 2>/dev/null)"
assert_has "$rest" "pergunta-do-projeto-a" "fila mantem o item do projeto A"
assert_has "$rest" "pergunta-do-projeto-b" "fila mantem o item do projeto B"
assert_not_has "$rest" "pergunta-legado-sem-raiz" "fila nao mantem o item sem raiz"
assert_not_has "$rest" "morta-noturna" "fila nao mantem o desvio sem raiz"
assert_eq "$(stat -c %a "$STATE/fila.md")" "600" "fila restante continua em modo 600"
assert_eq "$(stat -c %a "$arq")" "600" "fila arquivada em modo 600"

echo "== 3. segunda chamada, so com itens de projeto: nada a entregar, fila intacta"
before="$(md5sum < "$STATE/fila.md")"
out="$(bash "$VIGIA" entregar --sem-projeto < /dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "segunda --sem-projeto: rc 0"
assert_has "$out" "nenhum item sem projeto" "segunda --sem-projeto: diz que nao ha item sem projeto"
assert_eq "$(md5sum < "$STATE/fila.md")" "$before" "segunda --sem-projeto: fila.md igual"

echo "== 4. --sem-projeto e --projeto juntos sao recusados, sem mover nada"
before="$(md5sum < "$STATE/fila.md")"
out="$(bash "$VIGIA" entregar --projeto "$A" --sem-projeto < /dev/null 2>&1)"; rc=$?
if [ "$rc" -ne 0 ]; then pass "--projeto com --sem-projeto: rc nao zero"; else fail "--projeto com --sem-projeto: rc 0"; fi
assert_has "$out" "excludentes" "--projeto com --sem-projeto: diz que sao excludentes"
assert_eq "$(md5sum < "$STATE/fila.md")" "$before" "--projeto com --sem-projeto: fila.md intacta"

echo "== 5. --projeto A depois --sem-projeto: cada item sai na sua vez, B continua na fila"
out="$(bash "$VIGIA" entregar --projeto "$A" < /dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "--projeto A: rc 0"
assert_has "$(cat "$STATE/fila.md")" "pergunta-do-projeto-b" "apos --projeto A, fila mantem o item de B"
out="$(bash "$VIGIA" entregar --sem-projeto < /dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "--sem-projeto apos --projeto A: rc 0"
assert_has "$(cat "$STATE/fila.md")" "pergunta-do-projeto-b" "--sem-projeto nao leva o item de B"

echo "== 6. entregar simples continua entregando tudo, inclusive o item de B"
out="$(bash "$VIGIA" entregar < /dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "entregar simples: rc 0"
if [ ! -e "$STATE/fila.md" ]; then pass "entregar simples: fila.md saiu da pasta"; else fail "entregar simples: fila.md ficou"; fi
all="$(find "$STATE/arquivo" -name fila.md -exec cat {} + 2>/dev/null)"
assert_has "$all" "pergunta-do-projeto-b" "entregar simples: entrega o item de B"

echo "== 7. --sem-projeto sem nada na pasta: rc 0 e diz que nao ha item sem projeto"
rm -rf "$STATE/arquivo"; rm -f "$STATE/fila.md" "$STATE/decisoes_clevel.md" "$STATE/desvios_noite.md"
out="$(bash "$VIGIA" entregar --sem-projeto < /dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "sem nada: rc 0"
assert_has "$out" "nenhum item sem projeto" "sem nada: diz que nao ha item sem projeto"

echo "== 8. os textos de --wake citam entregar --projeto seguido de entregar --sem-projeto"
prot="$PLUGIN/skills/autopilot/references/protocolo.md"
skill_ap="$PLUGIN/skills/autopilot/SKILL.md"
n_prot="$(grep -c 'entregar --sem-projeto' "$prot" || true)"
if [ "${n_prot:-0}" -gt 0 ]; then pass "protocolo.md cita entregar --sem-projeto (scan nao vazio)"; else fail "protocolo.md nao cita entregar --sem-projeto"; fi
n_skill="$(grep -c 'entregar --sem-projeto' "$skill_ap" || true)"
if [ "${n_skill:-0}" -gt 0 ]; then pass "autopilot SKILL.md cita entregar --sem-projeto"; else fail "autopilot SKILL.md nao cita entregar --sem-projeto"; fi
wake_prot="$(sed -n '/^## 7\./,/^## 8\./p' "$prot")"
if printf '%s' "$wake_prot" | grep -qF 'entregar --projeto <main root>' && printf '%s' "$wake_prot" | grep -qF 'entregar --sem-projeto'; then
  pass "secao 7 do protocolo: --projeto e --sem-projeto no --wake"
else
  fail "secao 7 do protocolo: falta o par --projeto e --sem-projeto no --wake"
fi
wake_skill="$(sed -n '/^\*\*Delivering the queue/,/^## 3\./p' "$skill_ap")"
if printf '%s' "$wake_skill" | grep -qF 'entregar --projeto' && printf '%s' "$wake_skill" | grep -qF 'entregar --sem-projeto'; then
  pass "SKILL do autopilot: entrega da fila cita os dois comandos"
else
  fail "SKILL do autopilot: entrega da fila sem os dois comandos"
fi

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

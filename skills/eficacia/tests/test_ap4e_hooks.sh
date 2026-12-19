#!/usr/bin/env bash
# AP-4e (mutacao independente AP-4c): hooks de pergunta, permissao e fim de turno. Cada caso fixa
# um valor observavel da fila ou da saida do hook, para que o mutante correspondente saia vermelho:
#   F04   stop_hook_active aceita so o booleano true (1 e "true" nao saem)
#   L03/P03  gate com -I: PYTHONPATH envenenado nao muda o veredito
#   L04   falha do bloco nao derruba o hook (|| true)
#   L05/P05  bloco vazio nao gera linha na fila
#   L06/P04  escrita e parser com -I
#   P06   bloco termina em linha em branca
#   L11   XDG_STATE_HOME ausente cai em ~/.local/state
#   L14/P24  sessao casada pelo cwd quando o session_id nao casa
#   L16   lim() acha quebras e tabs na pergunta
#   L18/L20  placeholders de pergunta sem texto e de tool_input sem perguntas
#   L23   sessao com JSON corrompido nao aborta o bloco
#   P09   CLAUDE_CONFIG_DIR vale na permissao
#   P10   exec entra na lista de wrappers
#   P11/P14  limites de programa (24) e subcomando (20)
#   P15   quebra de linha marca comando composto
#   P16   segundo wrapper nao e recontado como wrapper
#   P19/P20/P21/P22  nome de ferramenta, comando nao-Bash, file_path (200) e chaves validas
#   P23   nome da sessao sem quebra no cabecalho
#   P25   programa validado por inteiro (fullmatch)
#   P27   comando malformado ainda gera a linha
# Tudo em HOME temporario; o leitor e o stub (AUTOPILOT_TEST=1, modo dormindo: raiz = cwd).
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
HOOK_LIDER="$DIR/bin/hook_lider_dormindo.sh"
HOOK_PERM="$DIR/bin/hook_permissao.sh"
HOOK_FIM="$DIR/bin/hook_fim_turno.sh"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }
assert_not() { if printf '%s' "$1" | grep -qF -- "$2"; then fail "$3 (nao devia ter '$2')"; else pass "$3"; fi; }

SANDBOX="$(realpath "$(mktemp -d)")"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
export AUTOPILOT_READER="$DIR/tests/stub_leitor.py"
export AUTOPILOT_TEST=1
export STUB_LEITOR_MODO=dormindo
unset PYTHONPATH
mkdir -p "$HOME" "$CLAUDE_CONFIG_DIR/sessions"
STATE="$XDG_STATE_HOME/bigtech-eficacia"
FILA="$STATE/fila.md"
SESS="$CLAUDE_CONFIG_DIR/sessions"
TRABALHO="$SANDBOX/work/projeto"
mkdir -p "$TRABALHO"

# Pacote envenenado: modulos que quebram o import quando o Python le PYTHONPATH (json pelo gate e
# pelo parser; fcntl pela escrita da fila, que nao e importado no inicio do Python, por isso e o que vale).
POISON="$SANDBOX/poison"
mkdir -p "$POISON"
printf 'raise ImportError("modulo envenenado")\n' > "$POISON/json.py"
printf 'raise ImportError("modulo envenenado")\n' > "$POISON/fcntl.py"

reinicia() { rm -rf "$STATE"; rm -f "$SESS"/*.json; }
sessao() { printf '{"pid":%s,"sessionId":"%s","name":"%s","cwd":"%s"}\n' "$$" "$2" "$3" "$4" > "$SESS/$1.json"; }
pergunta() {
  printf '{"session_id":"sid-x","cwd":"%s","tool_name":"AskUserQuestion","tool_input":{"questions":[{"question":"%s","options":[{"label":"Sim","description":"confirma"}]}]}}' "$TRABALHO" "$1"
}
permissao() { printf '{"session_id":"sid-x","cwd":"%s","tool_name":"%s","tool_input":%s}' "$TRABALHO" "$1" "$2"; }
bash_cmd() { permissao Bash "{\"command\":$(printf '%s' "$1" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')}"; }
ultima_linha_perm() { grep '^- PERMISSAO:' "$FILA" | tail -n1; }

echo "== 1. stop_hook_active: so o booleano true sai sem bloquear (F04)"
sessao_fim_ok=1
for valor in true false 1 '"true"'; do
  reinicia
  saida="$(printf '{"cwd":"%s","stop_hook_active":%s}' "$TRABALHO" "$valor" | bash "$HOOK_FIM" 2>/dev/null)"; rc=$?
  if [ "$valor" = "true" ]; then
    assert_eq "$saida" "" "stop_hook_active=true sai calado"
  else
    assert_has "$saida" '"decision":"block"' "stop_hook_active=$valor nao e true: bloqueia uma vez"
  fi
  assert_eq "$rc" "0" "stop_hook_active=$valor sai com rc 0"
done
saida="$(printf '[1,2]' | bash "$HOOK_FIM" 2>/dev/null)"; rc=$?
assert_eq "$saida" "" "entrada que nao e objeto JSON: sem bloqueio"
assert_eq "$rc" "0" "entrada que nao e objeto JSON: rc 0"

echo "== 2. gate e parser com -I: PYTHONPATH envenenado nao muda a fila (L03, L06, P03, P04)"
reinicia; sessao alfa sid-x alfa "$TRABALHO"
pergunta "pergunta-com-poison" | PYTHONPATH="$POISON" bash "$HOOK_LIDER" >/dev/null 2>&1
assert_has "$(cat "$FILA" 2>/dev/null)" "pergunta-com-poison" "pergunta: o gate e a escrita ignoram o modulo envenenado"
reinicia; sessao alfa sid-x alfa "$TRABALHO"
permissao Bash '{"command":"git status"}' | PYTHONPATH="$POISON" bash "$HOOK_PERM" >/dev/null 2>&1
assert_has "$(cat "$FILA" 2>/dev/null)" "PERMISSAO: Bash: git status" "permissao: o gate e o parser ignoram o modulo envenenado"

echo "== 3. falha do bloco nao derruba o hook e nao grava linha vazia (L04, L05, P05)"
reinicia
# Sessao com JSON que nao e objeto: o parser do bloco falha. O hook ainda tem de negar e sair 0.
printf '[1]\n' > "$SESS/ruim.json"
saida="$(pergunta "x" | bash "$HOOK_LIDER" 2>/dev/null)"; rc=$?
assert_has "$saida" '"permissionDecision":"deny"' "falha do parser do bloco: o hook de pergunta ainda nega"
assert_eq "$rc" "0" "falha do parser do bloco: rc 0"
assert_eq "$([ -s "$FILA" ] && echo com || echo sem)" "sem" "bloco vazio: a fila nao recebe linha"
saida="$(permissao Bash '{"command":"ls"}' | bash "$HOOK_PERM" 2>/dev/null)"; rc=$?
assert_has "$saida" '"behavior":"deny"' "falha do parser do bloco: o hook de permissao ainda nega"
assert_eq "$([ -s "$FILA" ] && echo com || echo sem)" "sem" "bloco vazio na permissao: a fila nao recebe linha"
rm -f "$SESS/ruim.json"

echo "== 4. formato do bloco: termina em linha em branca separadora (P06)"
reinicia; sessao alfa sid-x alfa "$TRABALHO"
permissao Bash '{"command":"git status"}' | bash "$HOOK_PERM" >/dev/null 2>&1
assert_eq "$(tail -c 2 "$FILA" | tr -d '\n' | wc -c)" "0" "a fila termina com duas quebras de linha"

echo "== 5. XDG_STATE_HOME ausente cai em ~/.local/state (L11)"
reinicia; sessao alfa sid-x alfa "$TRABALHO"
(unset XDG_STATE_HOME; pergunta "pergunta-xdg" | bash "$HOOK_LIDER" >/dev/null 2>&1)
assert_has "$(cat "$HOME/.local/state/bigtech-eficacia/fila.md" 2>/dev/null)" "pergunta-xdg" "padrao ~/.local/state/bigtech-eficacia"

echo "== 6. sessao casada pelo cwd quando o session_id nao casa (L14, P24)"
reinicia
sessao omega sid-outra omega "$TRABALHO"
pergunta "pergunta-cwd" | bash "$HOOK_LIDER" >/dev/null 2>&1
assert_has "$(cat "$FILA")" "- sessao: omega" "pergunta: o nome da sessao vem do cwd"
reinicia
sessao omega sid-outra omega "$TRABALHO"
permissao Bash '{"command":"git status"}' | bash "$HOOK_PERM" >/dev/null 2>&1
assert_has "$(cat "$FILA")" "- sessao: omega" "permissao: o nome da sessao vem do cwd"

echo "== 7. pergunta com quebra de linha e tab vira uma so linha (L16)"
reinicia; sessao alfa sid-x alfa "$TRABALHO"
pergunta "linha um\nlinha dois\tfim" | bash "$HOOK_LIDER" >/dev/null 2>&1
assert_has "$(cat "$FILA")" "- PERGUNTA: linha um linha dois fim" "quebra e tab viram espaco"
assert_eq "$(grep -c "^linha dois" "$FILA")" "0" "nenhuma linha solta do texto da pergunta"

echo "== 8. placeholders: pergunta sem texto e tool_input sem perguntas (L18, L20)"
reinicia; sessao alfa sid-x alfa "$TRABALHO"
permissao AskUserQuestion '{"questions":[{"options":[]}]}' | bash "$HOOK_LIDER" >/dev/null 2>&1
assert_has "$(cat "$FILA")" "- PERGUNTA: (sem texto)" "pergunta sem campo question: placeholder (sem texto)"
reinicia; sessao alfa sid-x alfa "$TRABALHO"
permissao AskUserQuestion '{}' | bash "$HOOK_LIDER" >/dev/null 2>&1
assert_has "$(cat "$FILA")" "- PERGUNTA: (tool_input sem perguntas)" "tool_input sem perguntas: placeholder"

echo "== 9. sessao corrompida ao lado de uma valida nao aborta o bloco (L23)"
reinicia
printf '{ nao e json\n' > "$SESS/a-corrompida.json"
sessao zeta sid-x zeta "$TRABALHO"
pergunta "pergunta-corrompida" | bash "$HOOK_LIDER" >/dev/null 2>&1
assert_has "$(cat "$FILA" 2>/dev/null)" "- sessao: zeta" "a sessao valida aparece mesmo com outra corrompida"

echo "== 10. CLAUDE_CONFIG_DIR vale na permissao (P09)"
reinicia
OUTRO="$SANDBOX/outra-cfg/sessions"; mkdir -p "$OUTRO"
printf '{"pid":%s,"sessionId":"sid-x","name":"config-propria","cwd":"%s"}\n' "$$" "$TRABALHO" > "$OUTRO/c.json"
permissao Bash '{"command":"git status"}' | (export CLAUDE_CONFIG_DIR="$SANDBOX/outra-cfg"; bash "$HOOK_PERM") >/dev/null 2>&1
assert_has "$(cat "$FILA" 2>/dev/null)" "- sessao: config-propria" "permissao le as sessoes de CLAUDE_CONFIG_DIR"

echo "== 11. resumo de comandos Bash: wrappers, limites e composto (P10, P11, P14, P15, P16, P25, P27)"
resumo() { reinicia; sessao alfa sid-x alfa "$TRABALHO"; bash_cmd "$1" | bash "$HOOK_PERM" >/dev/null 2>&1; ultima_linha_perm; }
assert_eq "$(resumo 'exec git push origin main')" "- PERMISSAO: Bash: exec git push (+2 args)" "exec e wrapper: exec git push (+2 args)"
assert_eq "$(resumo 'abcdefghijklmnopqrstuvwxyzabcd --x')" "- PERMISSAO: Bash: ? (+1 args)" "programa de 30 letras vira ?"
assert_eq "$(resumo 'abcdefghijklmnopqrstuvwx --x')" "- PERMISSAO: Bash: abcdefghijklmnopqrstuvwx (+1 args)" "programa de 24 letras passa"
assert_eq "$(resumo 'git abcdefghijklmnopqrstu x')" "- PERMISSAO: Bash: git (+2 args)" "subcomando de 21 caracteres e omitido"
assert_eq "$(resumo 'git abcdefghijklmnopqrst x')" "- PERMISSAO: Bash: git abcdefghijklmnopqrst (+1 args)" "subcomando de 20 caracteres passa"
assert_eq "$(resumo "$(printf 'git status\nrm -rf /x')")" "- PERMISSAO: Bash: git status (+3 args, composto)" "quebra de linha marca composto"
assert_eq "$(resumo 'sudo nice rm -rf x')" "- PERMISSAO: Bash: sudo nice rm (+2 args)" "segundo wrapper nao e descartado como wrapper"
assert_eq "$(resumo "$(printf ''"'"'rm\n'"'"' -x')")" "- PERMISSAO: Bash: ? (+1 args, composto)" "programa com quebra no nome vira ? (P25)"
assert_eq "$(resumo 'rm!x --y')" "- PERMISSAO: Bash: ? (+1 args)" "programa com caractere invalido e ? mesmo com prefixo valido"
assert_eq "$(resumo 'echo "abc')" "- PERMISSAO: Bash: echo (+1 args)" "comando com aspas nao fechadas ainda gera a linha"

echo "== 12. outras ferramentas: nome, comando e tamanho do caminho (P19, P20, P21, P22)"
reinicia; sessao alfa sid-x alfa "$TRABALHO"
permissao 'Bad Name!' '{"a":1}' | bash "$HOOK_PERM" >/dev/null 2>&1
assert_eq "$(ultima_linha_perm)" "- PERMISSAO: ?: chaves: a" "nome de ferramenta invalido vira ?"
reinicia; sessao alfa sid-x alfa "$TRABALHO"
permissao Write '{"command":"rm -rf x"}' | bash "$HOOK_PERM" >/dev/null 2>&1
assert_eq "$(ultima_linha_perm)" "- PERMISSAO: Write: chaves: command" "ferramenta nao-Bash com chave command nao vira comando"
reinicia; sessao alfa sid-x alfa "$TRABALHO"
CAMINHO="/$(printf 'a%.0s' $(seq 1 299))"
permissao Write "{\"file_path\":\"$CAMINHO\"}" | bash "$HOOK_PERM" >/dev/null 2>&1
resumo_fp="$(ultima_linha_perm | sed 's/^- PERMISSAO: Write: //')"
assert_eq "${#resumo_fp}" "200" "file_path cortado em 200 caracteres"
reinicia; sessao alfa sid-x alfa "$TRABALHO"
permissao Write '{"bad key!":1,"ok_key":2}' | bash "$HOOK_PERM" >/dev/null 2>&1
assert_eq "$(ultima_linha_perm)" "- PERMISSAO: Write: chaves: ok_key" "chaves de forma invalida nao entram no resumo"

echo "== 13. nome da sessao sem quebra no cabecalho (P23)"
reinicia
printf '{"pid":%s,"sessionId":"sid-x","name":"alfa\\nbeta","cwd":"%s"}\n' "$$" "$TRABALHO" > "$SESS/alfa.json"
permissao Bash '{"command":"git status"}' | bash "$HOOK_PERM" >/dev/null 2>&1
assert_has "$(cat "$FILA")" "- sessao: alfa beta" "nome com quebra vira uma linha no cabecalho"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OK"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

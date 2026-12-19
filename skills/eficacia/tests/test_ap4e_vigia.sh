#!/usr/bin/env bash
# AP-4e (mutacao independente AP-4c): vigia.sh - limiares padrao, transcript mais recente, chave
# de desvio por pid, parada ordenada, janela de tokens e de entregas, tempo em esperando,
# registrar, entregar (bytes exatos, escape de terminal, barra final) e a raiz por git-common-dir
# e por symlink. Idades ficam longe dos limiares (folga de minutos), porque o vigia le o relogio do
# shell ($EPOCHSECONDS) e nao ha seam de tempo: as fronteiras exatas (> versus >=) nao sao testadas
# aqui e estao registradas no relatorio. statusUpdatedAt e gravado em milissegundos, como o Claude Code.
# Tudo em HOME temporario; o aviso ao celular vai para um arquivo (EFICACIA_NOTIFY_CMD).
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

SANDBOX="$(realpath "$(mktemp -d)")"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export XDG_CONFIG_HOME="$SANDBOX/conf"
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
export AUTOPILOT_READER="$DIR/tests/stub_leitor.py"
export AUTOPILOT_TEST=1
export STUB_LEITOR_MODO=acordado
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
STATE="$XDG_STATE_HOME/bigtech-eficacia"
FILA="$STATE/fila.md"
SESS="$CLAUDE_CONFIG_DIR/sessions"
PROJ="$HOME/.claude/projects"
AVISOS="$SANDBOX/avisos.txt"
TRAB="$SANDBOX/work"
mkdir -p "$HOME" "$SESS" "$TRAB"
cat > "$SANDBOX/notifica.sh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$1" >> "$AVISOS"
STUB
chmod +x "$SANDBOX/notifica.sh"
export EFICACIA_NOTIFY_CMD="$SANDBOX/notifica.sh"

AGORA=$(date +%s)
reinicia() { rm -rf "$STATE" "$PROJ" "$SESS"/*.json "$AVISOS"; mkdir -p "$SESS"; }
# sessao ARQUIVO PID STATUS STATUS_UPDATED_EM_S CWD (o arquivo e NOME-PID.json; statusUpdatedAt em ms)
sessao() { printf '{"pid":%s,"sessionId":"sid-%s-%s","name":"%s","cwd":"%s","status":"%s","statusUpdatedAt":%s}\n' "$2" "$1" "$2" "$1" "$5" "$3" "$(( $4 * 1000 ))" > "$SESS/$1-$2.json"; }
# transcricao CWD IDADE_S [NOME]: um jsonl com idade IDADE_S na pasta do projeto (slug do cwd)
transcricao() {
  local cwd="$1" idade="$2" nome="${3:-t.jsonl}" slug
  slug="$(printf '%s' "$cwd" | sed 's/[^A-Za-z0-9]/-/g')"
  mkdir -p "$PROJ/$slug"
  printf '{"message":{"usage":{"input_tokens":1234,"output_tokens":5}}}\n' > "$PROJ/$slug/$nome"
  touch -d "@$(( AGORA - idade ))" "$PROJ/$slug/$nome"
}
avisos() { cat "$AVISOS" 2>/dev/null || true; }
# iguais ARQUIVO ESPERADO: sim se os bytes sao identicos (cmp; $(cat) apagaria a quebra final)
iguais() { if cmp -s "$1" "$2"; then printf sim; else printf nao; fi; }

echo "== 1. limiares padrao, sem eficacia.json (V01 a V04)"
reinicia
D1="$TRAB/d1"; D2="$TRAB/d2"; D3="$TRAB/d3"; D4="$TRAB/d4"; D5="$TRAB/d5"
mkdir -p "$D1" "$D2" "$D3" "$D4" "$D5"
sessao espera "$$" waiting $(( AGORA - 630 )) "$D1"          # 10,5 min aguardando: passa do padrao 10
sessao calma "$PPID" waiting $(( AGORA - 540 )) "$D5"         # 9 min: abaixo do padrao, nao alarma
sessao ociosa "$$" idle $(( AGORA - 630 )) "$D2"              # 10,5 min ociosa: passa do padrao 10
sessao trav "$$" busy $(( AGORA - 60 )) "$D3"                  # status recente, transcript 15,5 min parado
transcricao "$D3" 930
sessao shl "$$" shell $(( AGORA - 60 )) "$D4"                  # comando em execucao, transcript 60,5 min parado
transcricao "$D4" 3630
bash "$VIGIA" check >/dev/null 2>&1
out="$(avisos)"
assert_has "$out" "ESPERANDO: espera" "esperando acima do padrao de 10 min vira desvio (V01)"
assert_not "$out" "ESPERANDO: calma" "esperando abaixo de 10 min nao vira desvio"
assert_has "$out" "OCIOSA: ociosa" "ociosa acima do padrao de 10 min vira desvio (V03)"
assert_has "$out" "TRAVADA: trav" "transcript parado acima do padrao de 15 min vira TRAVADA (V02)"
assert_has "$out" "TRAVADA: shl" "comando parado acima do padrao de 60 min vira TRAVADA (V04)"

echo "== 2. transcript mais recente: a idade vem do mais novo (V11)"
reinicia
D6="$TRAB/d6"; mkdir -p "$D6"
sessao dois "$$" busy $(( AGORA - 60 )) "$D6"
transcricao "$D6" 3600 antigo.jsonl
transcricao "$D6" 60 novo.jsonl
bash "$VIGIA" check >/dev/null 2>&1
assert_not "$(avisos)" "TRAVADA: dois" "o transcript de 1 min manda na idade, o de 60 min nao"

echo "== 3. desvios de sessoes com o mesmo nome e pids diferentes tem chaves proprias (V25)"
reinicia
D7="$TRAB/d7"; mkdir -p "$D7"
sessao dup "$$" waiting $(( AGORA - 1000 )) "$D7"
sessao dup "$PPID" waiting $(( AGORA - 1000 )) "$D7"
bash "$VIGIA" check >/dev/null 2>&1
out="$(avisos)"
assert_has "$out" "ESPERANDO: dup (pid $$)" "primeiro processo de mesmo nome alarma"
assert_has "$out" "ESPERANDO: dup (pid $PPID)" "segundo processo de mesmo nome alarma tambem"

echo "== 4. segundo processo de mesmo nome, chegando depois, ganha o proprio desvio (V25)"
reinicia
D10="$TRAB/d10"; mkdir -p "$D10"
sessao dup "$$" waiting $(( AGORA - 1000 )) "$D10"
bash "$VIGIA" check >/dev/null 2>&1
rm -f "$SESS/dup-$$.json"; : > "$AVISOS"
sessao dup "$$" waiting $(( AGORA - 1000 )) "$D10"
sessao dup "$PPID" waiting $(( AGORA - 1000 )) "$D10"
bash "$VIGIA" check >/dev/null 2>&1
assert_has "$(avisos)" "ESPERANDO: dup (pid $PPID)" "o processo novo de mesmo nome alarma mesmo com o outro ja avisado"

echo "== 5. esperada com parada ordenada nao vira MORTA (V28)"
reinicia
mkdir -p "$XDG_CONFIG_HOME/bigtech" "$STATE/parada"
printf '{"esperadas":["gama"]}\n' > "$XDG_CONFIG_HOME/bigtech/eficacia.json"
: > "$STATE/parada/gama"
bash "$VIGIA" check >/dev/null 2>&1
assert_not "$(avisos)" "MORTA: gama" "parada ordenada nao alarma como morta"
rm -rf "$XDG_CONFIG_HOME/bigtech"

echo "== 6. janela de tokens: transcript de 3 h conta (V34)"
reinicia
D8="$TRAB/d8"; mkdir -p "$D8"
sessao tok "$$" idle $(( AGORA - 60 )) "$D8"
transcricao "$D8" 10800
saida="$(bash "$VIGIA" status 2>&1)"
assert_eq "$(printf '%s\n' "$saida" | awk '$1=="tok"{print $2}')" "1239" "tokens de transcript de 3 h entram na janela de 24 h"

echo "== 7. janela de entregas: commit de 30 h nao conta (V37)"
reinicia
D9="$TRAB/d9"; mkdir -p "$D9"
git init -q "$D9"
GIT_AUTHOR_DATE="@$(( AGORA - 108000 ))" GIT_COMMITTER_DATE="@$(( AGORA - 108000 ))" \
  git -C "$D9" -c user.name=teste -c user.email=teste@exemplo.invalido commit -q --allow-empty -m "feat: antigo"
sessao entrega "$$" idle $(( AGORA - 60 )) "$D9"
saida="$(bash "$VIGIA" status 2>&1)"
assert_eq "$(printf '%s\n' "$saida" | awk '$1=="entrega"{print $6}')" "0" "commit de 30 h nao entra nas entregas de 24 h"

echo "== 8. tempo em esperando sai em minutos a partir do log (V33)"
reinicia
mkdir -p "$STATE"
printf '%s\tespera30\tesperando\n%s\tespera30\tesperando\n' "$(( AGORA - 1800 ))" "$AGORA" > "$STATE/log.tsv"
saida="$(bash "$VIGIA" status 2>&1)"
minutos="$(printf '%s\n' "$saida" | awk '$1=="espera30"{print $3}')"
assert_eq "$(awk -v m="$minutos" 'BEGIN{ print (m >= 29 && m <= 31) ? "sim" : "nao" }')" "sim" "30 min de espera aparecem como 30 min"

echo "== 9. registrar grava no log de decisoes do projeto, nao numa pasta global (protocolo.md, secao 6; contrato 2.4)"
reinicia
RG="$TRAB/reg"; mkdir -p "$RG"; git init -q "$RG"
saida="$(cd "$RG" && bash "$VIGIA" registrar "" 2>&1)"; rc=$?
assert_eq "$rc" "2" "registrar sem texto sai com rc 2"
assert_eq "$([ -e "$RG/docs/decisoes_autopilot.md" ] && echo sim || echo nao)" "nao" "registrar sem texto nao grava decisao"
(cd "$RG" && bash "$VIGIA" registrar "$(printf 'primeira\nsegunda')" >/dev/null 2>&1)
assert_eq "$(wc -l < "$RG/docs/decisoes_autopilot.md" 2>/dev/null | tr -d ' ')" "1" "sem log existente, a decisao vai para docs/decisoes_autopilot.md em uma linha so"
assert_has "$(cat "$RG/docs/decisoes_autopilot.md" 2>/dev/null)" "primeira segunda" "quebra de linha no texto vira espaco no log do projeto"
assert_eq "$([ -e "$STATE/decisoes_clevel.md" ] && echo existe || echo nao)" "nao" "nenhum log global de decisoes e criado"
RG2="$TRAB/reg2"; mkdir -p "$RG2/docs"; git init -q "$RG2"
printf '# decisoes\n' > "$RG2/docs/decisoes.md"
(cd "$RG2" && bash "$VIGIA" registrar "decisao dois" >/dev/null 2>&1)
assert_has "$(cat "$RG2/docs/decisoes.md")" "decisao dois" "log existente docs/decisoes.md recebe a decisao"
assert_eq "$([ -e "$RG2/docs/decisoes_autopilot.md" ] && echo sim || echo nao)" "nao" "com log existente, nao cria o log de fallback"

echo "== 10. subcomandos e argumentos invalidos saem com erro de uso (V57, V80)"
bash "$VIGIA" subcomando-inexistente >/dev/null 2>&1; rc=$?
assert_eq "$rc" "2" "subcomando desconhecido sai com rc 2"
reinicia
bash "$VIGIA" entregar --projeto </dev/null >/dev/null 2>&1; rc=$?
assert_eq "$rc" "2" "entregar --projeto sem valor sai com rc 2"

echo "== 11. raiz por git-common-dir sem sufixo .git nao e trocada (V61)"
reinicia
A="$TRAB/sep"; mkdir -p "$A"
git init -q --separate-git-dir "$SANDBOX/gitdir-separado" "$A" >/dev/null 2>&1
mkdir -p "$STATE"
printf '## t1 - sessao: x\n- PROJETO: %s\n- PERGUNTA: pergunta-sep\n\n' "$A" > "$FILA"
saida="$(bash "$VIGIA" entregar --projeto "$A" </dev/null 2>&1)"
assert_has "$saida" "pergunta-sep" "entregar --projeto usa a pasta real quando o common dir nao termina em .git"

echo "== 12. entregar --projeto por symlink entrega a raiz real (V62)"
reinicia
A2="$TRAB/real"; mkdir -p "$A2"
ln -s "$A2" "$TRAB/atalho"
mkdir -p "$STATE"
printf '## t2 - sessao: y\n- PROJETO: %s\n- PERGUNTA: pergunta-link\n\n' "$A2" > "$FILA"
saida="$(bash "$VIGIA" entregar --projeto "$TRAB/atalho" </dev/null 2>&1)"
assert_has "$saida" "pergunta-link" "o symlink resolve para a raiz real"

echo "== 13. entrega parcial: so o bloco da raiz sai, byte a byte; cabecalho solto e outra raiz ficam (V68, V71)"
reinicia
A3="$TRAB/pa"; B3="$TRAB/pb"; mkdir -p "$A3" "$B3" "$STATE"
printf 'cabecalho solto\n## t1 - sessao: x\n- PROJETO: %s\n- PERGUNTA: p1\n\n## t2 - sessao: y\n- PROJETO: %s\n- PERGUNTA: p2\n\n' "$A3" "$B3" > "$FILA"
bash "$VIGIA" entregar --projeto "$A3" </dev/null >/dev/null 2>&1
printf '## t1 - sessao: x\n- PROJETO: %s\n- PERGUNTA: p1\n\n' "$A3" > "$SANDBOX/esp-arq"
printf 'cabecalho solto\n## t2 - sessao: y\n- PROJETO: %s\n- PERGUNTA: p2\n\n' "$B3" > "$SANDBOX/esp-fila"
assert_eq "$(iguais "$STATE"/arquivo/*/fila.md "$SANDBOX/esp-arq")" "sim" "o arquivo recebe exatamente o bloco da raiz"
assert_eq "$(iguais "$FILA" "$SANDBOX/esp-fila")" "sim" "a fila guarda o cabecalho solto e o bloco de outra raiz"
assert_eq "$([ -e "$STATE/fila.sel.tmp" ] || [ -e "$STATE/fila.md.tmp" ] && echo sobra || echo limpa)" "limpa" "nenhum arquivo temporario fica para tras"

echo "== 14. ultimo bloco sem quebra final sai igual (V69)"
reinicia
A4="$TRAB/pc"; mkdir -p "$A4" "$STATE"
printf '## t3 - sessao: z\n- PROJETO: %s\n- PERGUNTA: p3' "$A4" > "$FILA"
bash "$VIGIA" entregar --projeto "$A4" </dev/null >/dev/null 2>&1
printf '## t3 - sessao: z\n- PROJETO: %s\n- PERGUNTA: p3' "$A4" > "$SANDBOX/esp-sem-quebra"
assert_eq "$(iguais "$STATE"/arquivo/*/fila.md "$SANDBOX/esp-sem-quebra")" "sim" "bloco final identico ao original, sem quebra acrescentada"

echo "== 15. raiz do bloco com barra final casa com a raiz entregue (V65)"
reinicia
A6="$TRAB/pe"; mkdir -p "$A6" "$STATE"
printf '## t5 - sessao: v\n- PROJETO: %s/\n- PERGUNTA: pergunta-barra\n\n' "$A6" > "$FILA"
saida="$(bash "$VIGIA" entregar --projeto "$A6" </dev/null 2>&1)"
assert_has "$saida" "pergunta-barra" "bloco com barra final entra na entrega da raiz"

echo "== 16. escape de terminal nao chega a saida da entrega, com e sem --projeto (V79)"
reinicia
A5="$TRAB/pd"; mkdir -p "$A5" "$STATE"
printf '## t4 - sessao: w\n- PROJETO: %s\n- PERGUNTA: \033[31mvermelho\033[0m\n\n' "$A5" > "$FILA"
saida="$(bash "$VIGIA" entregar --projeto "$A5" </dev/null 2>&1)"
assert_eq "$(printf '%s' "$saida" | grep -c "$(printf '\033')" || true)" "0" "entregar --projeto: saida sem caractere de escape"
assert_has "$saida" "vermelho" "entregar --projeto: o texto da pergunta continua na saida"
reinicia
mkdir -p "$STATE"
printf '## t4 - sessao: w\n- PROJETO: %s\n- PERGUNTA: \033[31mvermelho\033[0m\n\n' "$A5" > "$FILA"
saida="$(bash "$VIGIA" entregar </dev/null 2>&1)"
assert_eq "$(printf '%s' "$saida" | grep -c "$(printf '\033')" || true)" "0" "entregar tudo: saida sem caractere de escape"

echo "== 17. entrega completa arquiva desvios_noite.md (V78)"
reinicia
mkdir -p "$STATE"
printf 'desvio da noite\n' > "$STATE/desvios_noite.md"
bash "$VIGIA" entregar </dev/null >/dev/null 2>&1
assert_eq "$([ -e "$STATE/desvios_noite.md" ] && echo fica || echo saiu)" "saiu" "desvios_noite.md sai da pasta de estado"
assert_eq "$(cat "$STATE"/arquivo/*/desvios_noite.md 2>/dev/null)" "desvio da noite" "desvios_noite.md fica arquivado"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OK"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

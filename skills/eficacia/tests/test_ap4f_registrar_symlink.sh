#!/usr/bin/env bash
# AP-4f: vigia.sh registrar anexa o log de decisoes do projeto sem seguir link simbolico em nenhum
# componente entre a raiz e o log (protocolo.md, secao 6; contrato flag-v2, 2.4). Casos: pasta docs
# link para fora da raiz, pasta docs link para dentro da raiz sem log (recusada: o caminho de fallback
# passa pelo link; com log existente atras de link interno o log real, dentro da raiz, recebe a decisao
# pela regra 3 do contrato 2.4), log como link, log FIFO (nao regular, nao trava), log na raiz, pasta
# inexistente (criada, modo 600 do log checado com umask 022) e anexo normal. O caso de dono diferente
# exige outro uid e sai como SKIP (sem root, sem chown).
# Tudo em HOME temporario; nenhum teste toca a sessao do lider.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
VIGIA="$DIR/bin/vigia.sh"
FAILS=0
SKIPS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
skip() { printf '  SKIP - %s\n' "$1"; SKIPS=$((SKIPS+1)); }

SANDBOX="$(realpath "$(mktemp -d)")"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export XDG_CONFIG_HOME="$SANDBOX/conf"
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
mkdir -p "$HOME" "$CLAUDE_CONFIG_DIR/sessions" "$SANDBOX/w"

# rodar <raiz> <texto>: registrar a partir da raiz; RC, OUT e ERR ficam nas variaveis.
# timeout: um FIFO sem leitor travaria o anexo antigo; 124 aparece como falha.
rodar() {
  ( cd "$1" && timeout 20 bash "$VIGIA" registrar "$2" ) >"$SANDBOX/out" 2>"$SANDBOX/err"
  RC=$?
  OUT="$(cat "$SANDBOX/out")"
  ERR="$(cat "$SANDBOX/err")"
}
# repo <nome>: pasta com repositorio git (a raiz do projeto), devolve o caminho
repo() { local r="$SANDBOX/w/$1"; mkdir -p "$r"; git init -q "$r"; printf '%s' "$r"; }
# vazia <pasta>: sim se a pasta nao tem nenhum arquivo (inclui ocultos)
vazia() { if [ -z "$(ls -A "$1")" ]; then printf sim; else printf nao; fi; }

echo "== 1. anexo normal: linha no formato antigo, cabecalho preservado (AP-4f, regra de bytes)"
R1="$(repo normal)"; mkdir -p "$R1/docs"; printf '# decisoes\n' > "$R1/docs/decisoes.md"
rodar "$R1" "decisao normal"
if [ "$RC" -eq 0 ]; then pass "anexo normal: saida 0"; else fail "anexo normal: saida $RC (err: $ERR)"; fi
if [ "$(head -n 1 "$R1/docs/decisoes.md")" = "# decisoes" ]; then pass "anexo normal: cabecalho intacto"; else fail "anexo normal: cabecalho alterado"; fi
ultima="$(tail -n 1 "$R1/docs/decisoes.md")"
if printf '%s' "$ultima" | grep -Eq '^- [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2} \[[^]]*\] decisao normal$'; then
  pass "anexo normal: linha no formato '- AAAA-MM-DD HH:MM [sessao] texto'"
else
  fail "anexo normal: formato da linha ('$ultima')"
fi
if [ "$(tail -c 1 "$R1/docs/decisoes.md" | od -An -c | tr -d ' ')" = '\n' ]; then pass "anexo normal: termina em quebra de linha"; else fail "anexo normal: sem quebra final"; fi
if printf '%s' "$OUT" | grep -qF "decisao registrada"; then pass "anexo normal: mensagem de sucesso"; else fail "anexo normal: sem mensagem de sucesso"; fi

echo "== 1b. log na raiz do projeto (DECISOES.md): anexo sem caminhar por pasta, cabecalho preservado"
R1B="$(repo rootlog)"; printf '# decisoes\n' > "$R1B/DECISOES.md"
rodar "$R1B" "decisao na raiz"
if [ "$RC" -eq 0 ]; then pass "log na raiz: saida 0"; else fail "log na raiz: saida $RC (err: $ERR)"; fi
if [ "$(head -n 1 "$R1B/DECISOES.md")" = "# decisoes" ]; then pass "log na raiz: cabecalho intacto"; else fail "log na raiz: cabecalho alterado"; fi
if tail -n 1 "$R1B/DECISOES.md" | grep -Eq '^- [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2} \[[^]]*\] decisao na raiz$'; then
  pass "log na raiz: linha anexada no formato"
else
  fail "log na raiz: linha ausente ou fora do formato"
fi

echo "== 2. pasta docs inexistente: criada; log novo com modo 600 (umask 022, para o modo nao ser mascarado)"
R2="$(repo missing)"
( umask 022; cd "$R2" && timeout 20 bash "$VIGIA" registrar "decisao em pasta nova" ) >"$SANDBOX/out" 2>"$SANDBOX/err"
RC=$?; ERR="$(cat "$SANDBOX/err")"
if [ "$RC" -eq 0 ]; then pass "pasta inexistente: saida 0"; else fail "pasta inexistente: saida $RC (err: $ERR)"; fi
if [ -d "$R2/docs" ] && [ ! -L "$R2/docs" ]; then pass "pasta inexistente: docs criada como pasta real"; else fail "pasta inexistente: docs nao criada como pasta real"; fi
if [ "$(python3 -I -c 'import os,sys; print("%o" % (os.stat(sys.argv[1]).st_mode & 0o777))' "$R2/docs")" = "755" ]; then pass "pasta inexistente: docs com modo 755"; else fail "pasta inexistente: docs sem modo 755"; fi
if grep -qF "decisao em pasta nova" "$R2/docs/decisoes_autopilot.md" 2>/dev/null; then pass "pasta inexistente: log criado com a decisao"; else fail "pasta inexistente: log sem a decisao"; fi
if [ "$(python3 -I -c 'import os,sys; print("%o" % (os.stat(sys.argv[1]).st_mode & 0o777))' "$R2/docs/decisoes_autopilot.md")" = "600" ]; then pass "pasta inexistente: log novo com modo 600"; else fail "pasta inexistente: log novo sem modo 600"; fi

echo "== 3. docs e um link para FORA da raiz: recusado, nada gravado fora"
R3="$(repo folder_out)"; FORA="$SANDBOX/fora3"; mkdir -p "$FORA"; ln -s "$FORA" "$R3/docs"
rodar "$R3" "decisao que nao pode sair"
if [ "$RC" -ne 0 ]; then pass "docs link para fora: saida nao zero (fail-closed)"; else fail "docs link para fora: saida 0"; fi
if [ "$(vazia "$FORA")" = sim ]; then pass "docs link para fora: nada gravado no destino do link"; else fail "docs link para fora: arquivo gravado fora da raiz"; fi
if printf '%s' "$ERR" | grep -q "symlink"; then pass "docs link para fora: aviso de symlink em stderr"; else fail "docs link para fora: sem aviso de symlink ($ERR)"; fi
if [ -L "$R3/docs" ]; then pass "docs link para fora: o link continua o mesmo (nao substituido)"; else fail "docs link para fora: link alterado"; fi

echo "== 4. docs e um link para DENTRO da raiz, sem log: recusado (o caminho de fallback passa pelo link)"
R4="$(repo folder_in)"; mkdir -p "$R4/real"; ln -s "$R4/real" "$R4/docs"
rodar "$R4" "decisao por link interno"
if [ "$RC" -ne 0 ]; then pass "docs link para dentro: saida nao zero"; else fail "docs link para dentro: saida 0"; fi
if [ "$(vazia "$R4/real")" = sim ]; then pass "docs link para dentro: nada gravado no destino do link"; else fail "docs link para dentro: arquivo gravado pelo link"; fi
if printf '%s' "$ERR" | grep -q "symlink"; then pass "docs link para dentro: aviso de symlink em stderr"; else fail "docs link para dentro: sem aviso de symlink ($ERR)"; fi

echo "== 4b. docs link para dentro da raiz COM log existente: o log real dentro da raiz recebe a decisao (contrato 2.4, regra 3)"
R4B="$(repo folder_in_log)"; mkdir -p "$R4B/real"; printf '# decisoes\n' > "$R4B/real/decisoes.md"; ln -s "$R4B/real" "$R4B/docs"
rodar "$R4B" "decisao pelo log interno"
if [ "$RC" -eq 0 ]; then pass "log por link interno: saida 0"; else fail "log por link interno: saida $RC (err: $ERR)"; fi
if tail -n 1 "$R4B/real/decisoes.md" | grep -qF "decisao pelo log interno"; then pass "log por link interno: decisao no log real dentro da raiz"; else fail "log por link interno: decisao fora do log real"; fi

echo "== 5. log e um link (para fora): recusado, alvo intacto (SEC-EF1b)"
R5="$(repo file_link)"; mkdir -p "$R5/docs"; printf 'ALVO-AP4F\n' > "$SANDBOX/alvo5"
ln -s "$SANDBOX/alvo5" "$R5/docs/decisoes_autopilot.md"
rodar "$R5" "decisao por link no log"
if [ "$RC" -ne 0 ]; then pass "log link: saida nao zero"; else fail "log link: saida 0"; fi
if [ "$(cat "$SANDBOX/alvo5")" = "ALVO-AP4F" ]; then pass "log link: alvo intacto"; else fail "log link: alvo alterado"; fi
if printf '%s' "$ERR" | grep -q "symlink"; then pass "log link: aviso de symlink em stderr"; else fail "log link: sem aviso de symlink ($ERR)"; fi

echo "== 6. log e um FIFO (nao regular): recusado sem travar"
R6="$(repo fifo)"; mkdir -p "$R6/docs"; mkfifo "$R6/docs/decisoes_autopilot.md"
rodar "$R6" "decisao em fifo"
if [ "$RC" -ne 124 ]; then pass "FIFO: nao trava (sem timeout)"; else fail "FIFO: travou ate o timeout"; fi
if [ "$RC" -ne 0 ]; then pass "FIFO: saida nao zero"; else fail "FIFO: saida 0"; fi
if printf '%s' "$ERR" | grep -q "regular"; then pass "FIFO: aviso de arquivo nao regular em stderr"; else fail "FIFO: sem aviso de arquivo nao regular ($ERR)"; fi

echo "== 7. log de outro dono: exige outro uid (sem root nao ha chown)"
skip "dono diferente do usuario atual: nao testavel sem root; a guarda existe no codigo, sem caso de teste"

echo
echo "resultado: $FAILS falha(s), $SKIPS skip(s)"
[ "$FAILS" -eq 0 ]

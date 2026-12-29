#!/usr/bin/env bash
# Entrega do watchcode dentro da cadeia do fim de turno (onda 2, fatia D): um so JSON com as tres respostas,
# nenhum processo a mais sem vigia, e hook de entrega ruim nunca enfraquece as outras travas.
# Roda numa copia do plugin em mktemp, para trocar o hook de entrega sem tocar no repositorio.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }
assert_not_has() { if printf '%s' "$1" | grep -qF -- "$2"; then fail "$3 (contem '$2')"; else pass "$3"; fi; }

if [ "$(uname -s)" != Linux ]; then echo "PULADO: o watchcode so roda em Linux"; exit 0; fi

SANDBOX="$(mktemp -d)"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home" XDG_STATE_HOME="$SANDBOX/state" XDG_CONFIG_HOME="$SANDBOX/config"
export XDG_RUNTIME_DIR="$SANDBOX/run" CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
export WATCHCODE_STATE_DIR="$SANDBOX/vigia" CLAUDE_CODE_SESSION_ID="sid-Teste_1" CLAUDE_PID=4242
export AUTOPILOT_READER="$DIR/tests/stub_leitor.py" STUB_LEITOR_RAIZ=/tmp AUTOPILOT_TEST=1
export FIM_TURNO_TEST=1 FIM_TURNO_AGORA="2026-12-20T12:00:00-03:00" FIM_TURNO_CARGA=0 \
       FIM_TURNO_NUCLEOS=8 FIM_TURNO_RAM_KIB=8388608
SID="$CLAUDE_CODE_SESSION_ID"
MINIMOS="$CLAUDE_CONFIG_DIR/bigtech-minimo-agentes"
mkdir -p "$HOME" "$XDG_RUNTIME_DIR" "$XDG_CONFIG_HOME/bigtech" "$MINIMOS"

PLUGIN="$SANDBOX/plugin"
mkdir -p "$PLUGIN/hooks" "$PLUGIN/skills/eficacia" "$PLUGIN/skills/autopilot"
cp "$DIR"/../../hooks/*.py "$PLUGIN/hooks/"
cp -r "$DIR/bin" "$PLUGIN/skills/eficacia/bin"
cp -r "$DIR/../autopilot/bin" "$PLUGIN/skills/autopilot/bin"
HOOK_FIM="$PLUGIN/skills/eficacia/bin/hook_fim_turno.sh"
ENTREGA="$PLUGIN/hooks/watchcode_entrega.py"
MINIMO="$PLUGIN/hooks/agentes_minimo.py"
cp "$ENTREGA" "$SANDBOX/entrega_real.py"
cp "$MINIMO" "$SANDBOX/minimo_real.py"

# python3 e timeout falsos: anotam a chamada e passam adiante. Com MATA_CADEIA, a cadeia (pid no arquivo)
# morre logo depois de o hook de entrega ter emitido e gravado. Com QUEBRA_JUNCAO, a juncao dos JSON sai com 1.
FALSOS="$SANDBOX/falsos"; CHAMADAS="$SANDBOX/chamadas"
mkdir -p "$FALSOS"; : > "$CHAMADAS"
cat > "$FALSOS/python3" <<EOF
#!/bin/bash
printf 'python3 %s\n' "\${*:0:4}" >> "$CHAMADAS"
case "\$*" in *'"systemMessage"'*) [ -z "\${QUEBRA_JUNCAO:-}" ] || { echo "+lixo"; exit 1; } ;; esac
"$(command -v python3)" "\$@"; rc=\$?
case "\$*" in *watchcode_entrega.py*) [ -z "\${MATA_CADEIA:-}" ] || kill -KILL "\$(cat "\$MATA_CADEIA")" ;; esac
exit \$rc
EOF
printf '#!/bin/bash\nprintf "timeout\\n" >> "%s"\nexec "%s" "$@"\n' "$CHAMADAS" "$(command -v timeout)" > "$FALSOS/timeout"
chmod +x "$FALSOS/python3" "$FALSOS/timeout"

# Estado do minimo armado direto (a gramatica e a origem da ordem sao cobertas no pytest).
arma_minimo() { printf '{"minimo": 2, "cobrado": false, "pendente": false}\n' > "$MINIMOS/$SID.json"; }
sem_minimo() { rm -f "$MINIMOS/$SID.json"; }
# Vigia viva, armada ha uma hora; o "daemon" e este proprio teste.
arma_vigia() {
  local campos
  rm -rf "$WATCHCODE_STATE_DIR"
  mkdir -p "$WATCHCODE_STATE_DIR/sessions" "$WATCHCODE_STATE_DIR/entrega" "$WATCHCODE_STATE_DIR/gancho"
  read -ra campos < "/proc/$$/stat"
  : > "$WATCHCODE_STATE_DIR/entrega/$SID.achados"
  printf '/proj/app\n/proj\n%s\n4242 1\n' "$(($(date +%s) - 3600))" > "$WATCHCODE_STATE_DIR/sessions/$SID"
  printf '2 %s %s 120\n' "$$" "${campos[21]}" > "$WATCHCODE_STATE_DIR/entrega/daemon"
  : > "$WATCHCODE_STATE_DIR/entrega/batimento"
}
achado() {
  printf '{"v":1,"ts":1767052800,"kind":"coredump","classe":"this","cor":"vermelho","presumido":false,"sig":11}\n' \
    >> "$WATCHCODE_STATE_DIR/entrega/$SID.achados"
}
# evento <stop_hook_active> <resposta> <prompt_id>
evento() {
  printf '{"hook_event_name":"Stop","session_id":"%s","cwd":"/tmp","stop_hook_active":%s,"background_tasks":[],"last_assistant_message":"%s","prompt_id":"%s"}' \
    "$SID" "$1" "$2" "$3"
}
# stop <stop_hook_active> [resposta] [prompt_id]: sob o mesmo limite de 5 s do hooks.json.
stop() {
  evento "$1" "${2-feito}" "${3-p1}" | PATH="${TIMEOUT_FALSO:-$FALSOS}:$FALSOS:$PATH" "$TIMEOUT_REAL" 5 bash "$HOOK_FIM" 2>"$SANDBOX/erros"
}
TIMEOUT_REAL="$(command -v timeout)"
campo() {
  printf '%s' "$1" | python3 -I -c 'import json,sys; print(json.load(sys.stdin).get(sys.argv[1],""))' "$2" 2>/dev/null \
    || printf 'SAIDA NAO E UM JSON'
}
cursor() { campo "$(cat "$WATCHCODE_STATE_DIR/entrega/$SID.entregue" 2>/dev/null)" "$1"; }
# ordem <texto> <trecho>...: diz se os trechos aparecem nessa ordem.
ordem() {
  python3 -I -c '
import sys
posicoes = [sys.argv[1].find(t) for t in sys.argv[2:]]
print("sim" if -1 not in posicoes and posicoes == sorted(posicoes) else posicoes)' "$@"
}

echo "== lider dormindo + minimo + achado: um so JSON, nessa ordem"
export STUB_LEITOR_MODO=dormindo
arma_minimo; arma_vigia; achado
out="$(stop false)"
assert_eq "$(printf '%s\n' "$out" | wc -l)" "1" "uma linha so"
assert_eq "$(campo "$out" decision)" "block" "bloqueia"
assert_eq "$(ordem "$(campo "$out" reason)" "leader asleep" "MOTIVO-MINIMO:" "WATCHCODE: 1 new finding")" "sim" \
  "os tres textos, na ordem lider, minimo, watchcode"

echo "== continuacao do turno (stop_hook_active verdadeiro): confirma a entrega e nao bloqueia"
assert_eq "$(cursor entregue)" "0" "antes: emitido, ainda nao entregue"
achado
out="$(stop true "MOTIVO-MINIMO: sem trabalho")"
assert_eq "$(campo "$out" decision)" "" "sem segundo bloqueio, mesmo com achado novo"
assert_has "$(campo "$out" systemMessage)" "sem trabalho" "o registro do minimo segue"
assert_eq "$(cursor entregue)" "$(cursor emitido)" "lider dormindo: entrega confirmada"
if [ "$(cursor entregue)" -gt 0 ] 2>/dev/null; then pass "cursor avancou"; else fail "cursor parado em 0"; fi
export STUB_LEITOR_MODO=acordado
sem_minimo; arma_vigia; achado
stop false >/dev/null
assert_eq "$(stop true)" "" "lider acordado: silencio na continuacao"
if [ "$(cursor entregue)" -gt 0 ] 2>/dev/null; then pass "lider acordado: entrega confirmada"; else fail "lider acordado: nao confirmou"; fi
assert_eq "$(stop false feito p2)" "" "confirmado: nao repete no turno seguinte"

echo "== minimo so com systemMessage + achado: os tres campos juntos"
arma_minimo; arma_vigia; achado
out="$(stop false "MOTIVO-MINIMO: sem trabalho")"
assert_eq "$(campo "$out" decision)" "block" "decision"
assert_has "$(campo "$out" reason)" "WATCHCODE: 1 new finding" "reason do watchcode"
assert_has "$(campo "$out" systemMessage)" "sem trabalho" "systemMessage do minimo"

echo "== so o achado, e o achado com a regra 2"
sem_minimo; arma_vigia; achado
out="$(stop false)"
assert_eq "$(campo "$out" decision)" "block" "so achado: bloqueia"
assert_has "$(campo "$out" reason)" "WATCHCODE: 1 new finding" "so achado: texto"
printf '{"fim_de_turno": true}\n' > "$XDG_CONFIG_HOME/bigtech/eficacia.json"
arma_vigia; achado
assert_eq "$(ordem "$(campo "$(stop false)" reason)" "Fim de turno" "WATCHCODE: 1 new finding")" "sim" "regra 2 e achado juntos"
rm -f "$XDG_CONFIG_HOME/bigtech/eficacia.json"

echo "== recibo gancho/<sid>.emitido: so depois de o texto do watchcode sair de fato"
RECIBO="$WATCHCODE_STATE_DIR/gancho/$SID.emitido"
recibo() { if [ -L "$RECIBO" ]; then echo link; elif [ -f "$RECIBO" ] && [ ! -s "$RECIBO" ]; then echo sim; elif [ -e "$RECIBO" ]; then echo outro; else echo nao; fi; }
arma_vigia
stop false >/dev/null
assert_eq "$(recibo)" "nao" "vigia armada sem achado: sem recibo"
achado
assert_has "$(campo "$(stop false)" reason)" "WATCHCODE: 1 new finding" "achado saiu"
assert_eq "$(recibo)" "sim" "achado saiu: recibo vazio"
rm -f "$RECIBO"
stop true >/dev/null
assert_eq "$(recibo)" "nao" "stop_hook_active verdadeiro, nada emitido: sem recibo"
export STUB_LEITOR_MODO=dormindo; arma_minimo
arma_vigia; achado
stop false >/dev/null
assert_eq "$(recibo)" "sim" "achado junto das outras travas: recibo"
export STUB_LEITOR_MODO=acordado; sem_minimo
arma_vigia; achado
evento false feito p1 | bash "$HOOK_FIM" >/dev/full 2>/dev/null
assert_eq "$?" "0" "escrita que falha: saida 0"
if [ "$(cursor emitido)" -gt 0 ] 2>/dev/null; then pass "controle: o hook de entrega tinha emitido"; else fail "controle: nada emitido"; fi
assert_eq "$(recibo)" "nao" "escrita que falha: sem recibo"
arma_minimo; arma_vigia
printf 'print("lixo")\n' > "$ENTREGA"
assert_has "$(campo "$(stop false)" reason)" "MOTIVO-MINIMO:" "resposta ruim do watchcode: so o minimo sai"
assert_eq "$(recibo)" "nao" "resposta ruim do watchcode: sem recibo"
cp "$SANDBOX/entrega_real.py" "$ENTREGA"; sem_minimo
# sem_seguir <caso>: o bloqueio sai igual, sem erro no stderr
sem_seguir() {
  achado
  assert_has "$(campo "$(stop false)" reason)" "WATCHCODE: 1 new finding" "$1: achado sai igual"
  assert_eq "$(cat "$SANDBOX/erros")" "" "$1: falha muda"
}
arma_vigia; echo intacto > "$SANDBOX/alvo"; ln -s "$SANDBOX/alvo" "$RECIBO"; sem_seguir "recibo e link"
assert_eq "$(recibo):$(cat "$SANDBOX/alvo")" "link:intacto" "recibo e link: alvo intacto"
arma_vigia; ln -s "$SANDBOX/alvo_novo" "$RECIBO"; sem_seguir "recibo e link quebrado"
if [ -e "$SANDBOX/alvo_novo" ]; then fail "link quebrado: alvo criado"; else pass "link quebrado: alvo nao criado"; fi
arma_vigia; mkdir "$SANDBOX/outra_pasta"; rmdir "$WATCHCODE_STATE_DIR/gancho"
ln -s "$SANDBOX/outra_pasta" "$WATCHCODE_STATE_DIR/gancho"; sem_seguir "gancho e link"
assert_eq "$(ls -A "$SANDBOX/outra_pasta")" "" "gancho e link: nada gravado do outro lado"
arma_vigia; mkfifo "$RECIBO"; sem_seguir "recibo e FIFO"
arma_vigia; rmdir "$WATCHCODE_STATE_DIR/gancho"; sem_seguir "gancho ausente"

echo "== hook de entrega ruim: as outras travas bloqueiam igual"
# travas_iguais <caso>: bloqueio do lider e do minimo, registro do minimo, e silencio sem travas.
travas_iguais() {
  local out
  export STUB_LEITOR_MODO=dormindo; arma_minimo
  out="$(stop false)"
  assert_eq "$(campo "$out" decision):$(campo "$out" reason)" "block:$REFERENCIA" "$1: lider e minimo, texto identico"
  export STUB_LEITOR_MODO=acordado; arma_minimo
  out="$(stop false)"
  assert_eq "$(campo "$out" decision):$(ordem "$(campo "$out" reason)" "MOTIVO-MINIMO:")" "block:sim" "$1: minimo sozinho"
  sem_minimo
  assert_eq "$(stop false)" "" "$1: sem trava, silencio"
  assert_eq "$(cat "$SANDBOX/erros")" "" "$1: nada no stderr"
}
rm -rf "$WATCHCODE_STATE_DIR"
export STUB_LEITOR_MODO=dormindo; arma_minimo
REFERENCIA="$(campo "$(stop false)" reason)"
assert_has "$REFERENCIA" "leader asleep" "controle: referencia sem vigia"
arma_vigia; achado
printf 'import sys\nsys.exit(1)\n' > "$ENTREGA";                                  travas_iguais "sai com 1"
printf 'isto nao e python\n' > "$ENTREGA";                                        travas_iguais "erro de sintaxe"
printf 'print("lixo")\n' > "$ENTREGA";                                            travas_iguais "saida que nao e JSON"
printf 'print("[1]")\n' > "$ENTREGA";                                             travas_iguais "JSON que nao e objeto"
printf 'print("{\\"decision\\":\\"block\\",\\"reason\\":7}")\n' > "$ENTREGA";     travas_iguais "reason que nao e texto"
printf 'print("{\\"continue\\":false}")\n' > "$ENTREGA";                          travas_iguais "campo que para a sessao"
printf 'print("x" * 300000)\n' > "$ENTREGA";                                      travas_iguais "saida gigante"
# Pendurados anotam o pid em $PENDURADOS. vivos: quantos sobraram; mata os que sobraram.
PENDURADOS="$SANDBOX/pendurados"
vivos() {
  local pid n=0
  while read -r pid; do kill -KILL "$pid" 2>/dev/null && n=$((n + 1)); done < "$PENDURADOS"
  : > "$PENDURADOS"
  echo "$n"
}
: > "$PENDURADOS"
cat > "$ENTREGA" <<EOF
import os, signal, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
open("$PENDURADOS", "a").write(f"{os.getpid()}\n")
time.sleep(30)
EOF
travas_iguais "lento e surdo a SIGTERM"
assert_eq "$(vivos)" "0" "lento e surdo a SIGTERM: nenhum processo fica para tras"
# timeout do uutils (Ubuntu 26.04): cria o grupo, mas com KILL mata so o filho direto. O neto segura o cano.
TIMEOUT_UUTILS="$SANDBOX/timeout_uutils"; TIMEOUT_INERTE="$SANDBOX/timeout_inerte"
mkdir -p "$TIMEOUT_UUTILS" "$TIMEOUT_INERTE"
cat > "$TIMEOUT_UUTILS/timeout" <<EOF
#!$(command -v python3) -I
import os, subprocess, sys
assert sys.argv[1:3] == ["-s", "KILL"]
os.setpgid(0, 0)
filho = subprocess.Popen(sys.argv[4:])
try:
    sys.exit(filho.wait(float(sys.argv[3])))
except subprocess.TimeoutExpired:
    filho.kill()
    sys.exit(137)
EOF
# O pior caso: nao cria grupo e nao corta nada. Chama o python3 real, sem o falso no meio, como em producao.
printf '#!/bin/bash\nshift 4\nexec "%s" "$@"\n' "$(command -v python3)" > "$TIMEOUT_INERTE/timeout"
chmod +x "$TIMEOUT_UUTILS/timeout" "$TIMEOUT_INERTE/timeout"
TIMEOUT_FALSO="$TIMEOUT_UUTILS" travas_iguais "timeout que so mata o filho direto"
assert_eq "$(vivos)" "0" "timeout que so mata o filho direto: nenhum processo fica para tras"
TIMEOUT_FALSO="$TIMEOUT_INERTE" travas_iguais "timeout que nao corta"
assert_eq "$(vivos)" "0" "timeout que nao corta: nenhum processo fica para tras"
cat > "$ENTREGA" <<EOF
import subprocess
neto = subprocess.Popen(["sleep", "30"], start_new_session=True)
open("$PENDURADOS", "a").write(f"{neto.pid}\n")
EOF
travas_iguais "neto em outra sessao com o cano aberto"
vivos > /dev/null
cat > "$ENTREGA" <<'EOF'
import os
while True:
    try:
        os.write(1, b"x" * 65536)
    except OSError:
        pass
EOF
travas_iguais "saida sem fim"
sed -i 's/b"x"/b"\\0"/' "$ENTREGA"  # o bash descarta NUL: o tamanho nunca enche, so o prazo corta
travas_iguais "saida sem fim de NUL"
rm -f "$ENTREGA";                                                                 travas_iguais "arquivo ausente"

echo "== trava lenta: o hook de entrega nao gasta o que falta dos 5 s"
printf 'import signal, sys, time\nopen(sys.argv[0] + ".chamado", "w").close()\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\ntime.sleep(30)\n' > "$ENTREGA"
# 1,2 s e nao 2: SECONDS conta viradas de segundo, e uma trava de 2 s ja pode marcar 3
printf 'import time\ntime.sleep(1.2)\nprint("{\\"decision\\":\\"block\\",\\"reason\\":\\"trava lenta\\"}")\n' > "$MINIMO"
assert_eq "$(campo "$(stop false)" reason)" "trava lenta" "trava de 1,2 s + entrega pendurada: bloqueio sai dentro dos 5 s"
if [ -e "$ENTREGA.chamado" ]; then pass "controle: ainda havia prazo e a entrega foi chamada"; else fail "entrega nao foi chamada"; fi
rm -f "$ENTREGA.chamado"
sed -i 's/sleep(1.2)/sleep(3.2)/' "$MINIMO"
assert_eq "$(campo "$(stop false)" reason)" "trava lenta" "trava de 3,2 s: bloqueio sai"
if [ -e "$ENTREGA.chamado" ]; then fail "sem prazo, e a entrega foi chamada"; else pass "sem prazo: entrega pulada"; fi
cp "$SANDBOX/minimo_real.py" "$MINIMO"
cp "$SANDBOX/entrega_real.py" "$ENTREGA"; sem_minimo; arma_vigia; achado
out="$(evento false feito p1 | env SECONDS=100 bash "$HOOK_FIM")"
assert_has "$(campo "$out" reason)" "WATCHCODE: 1 new finding" "SECONDS herdado do ambiente nao conta como prazo gasto"

echo "== juncao que falha: a trava sai sozinha, sem recibo"
# junta_quebrada: roda a cadeia com o python3 da juncao saindo com 1, depois de escrever lixo
junta_quebrada() {
  arma_vigia; achado
  QUEBRA_JUNCAO=1 stop false
}
export STUB_LEITOR_MODO=dormindo; arma_minimo
out="$(junta_quebrada)"
assert_eq "$(campo "$out" decision):$(ordem "$(campo "$out" reason)" "leader asleep")" "block:sim" "lider dormindo: bloqueio sai"
assert_not_has "$out" "WATCHCODE" "controle: a juncao falhou mesmo"
assert_eq "$(recibo)" "nao" "lider dormindo: sem recibo"
export STUB_LEITOR_MODO=acordado; arma_minimo
out="$(junta_quebrada)"
assert_eq "$(campo "$out" decision):$(ordem "$(campo "$out" reason)" "MOTIVO-MINIMO:")" "block:sim" "so o minimo: bloqueio sai"
assert_eq "$(recibo)" "nao" "so o minimo: sem recibo"
sem_minimo
assert_eq "$(junta_quebrada)" "" "sem trava: silencio"
assert_eq "$(recibo)" "nao" "sem trava: sem recibo"

echo "== sem o programa timeout: a entrega nao roda sem limite, e as travas valem"
SEMTO="$SANDBOX/sem_timeout"; mkdir -p "$SEMTO"
for p in bash cat dirname python3; do ln -s "$(command -v "$p")" "$SEMTO/$p"; done
arma_minimo
out="$(evento false feito p1 | PATH="$SEMTO" "$TIMEOUT_REAL" 5 "$SEMTO/bash" "$HOOK_FIM" 2>/dev/null)"
assert_has "$(campo "$out" reason)" "MOTIVO-MINIMO:" "sem timeout: minimo bloqueia"
sem_minimo

echo "== sem vigia nesta sessao: zero processos a mais"
printf 'import sys\nopen(sys.argv[0] + ".chamado", "w").close()\n' > "$ENTREGA"
rm -f "$ENTREGA.chamado"
# chamada <caso> <sim|nao>
chamada() {
  : > "$CHAMADAS"; rm -f "$ENTREGA.chamado"
  stop false >/dev/null
  if [ -e "$ENTREGA.chamado" ]; then assert_eq "sim" "$2" "$1"; else assert_eq "nao" "$2" "$1"; fi
}
arma_vigia
chamada "controle: com registro, chama" "sim"
mv "$WATCHCODE_STATE_DIR/sessions/$SID" "$WATCHCODE_STATE_DIR/sessions/outra"
chamada "so outra sessao registrada: nao chama" "nao"
assert_eq "$(sed 's|.*/||' "$CHAMADAS")" "$(printf 'agentes_minimo.py\nestado.py --evento\nfim_turno.py stop')" \
  "so os tres processos de hoje, sem timeout e sem outro python3"
rm -rf "$WATCHCODE_STATE_DIR"
chamada "sem a raiz do watchcode: nao chama" "nao"
arma_vigia
touch "$WATCHCODE_STATE_DIR/fora" "$WATCHCODE_STATE_DIR/sessions/a b" "$WATCHCODE_STATE_DIR/sessions/sidé" \
      "$WATCHCODE_STATE_DIR/sessions/$SID"$'\n' "$WATCHCODE_STATE_DIR/sessions/$(printf 'a%.0s' {1..129})" \
      "$WATCHCODE_STATE_DIR/sessions/$(printf 'a%.0s' {1..128})"
for ruim in "" "../fora" "a b" "sidé" "$SID"$'\n' "$(printf 'a%.0s' {1..129})"; do
  CLAUDE_CODE_SESSION_ID="$ruim" chamada "id invalido '${ruim:0:12}': nao chama" "nao"
done
CLAUDE_CODE_SESSION_ID="$(printf 'a%.0s' {1..128})" chamada "id de 128 caracteres: chama" "sim"
(unset CLAUDE_CODE_SESSION_ID; chamada "sem id de sessao: nao chama" "nao"; exit "$FAILS") || FAILS=$?

echo "== raiz do watchcode: a mesma da lib.sh"
mkdir -p "$XDG_RUNTIME_DIR/watchcode/sessions"; touch "$XDG_RUNTIME_DIR/watchcode/sessions/$SID"
rm -rf "$WATCHCODE_STATE_DIR"
WATCHCODE_STATE_DIR="" chamada "XDG_RUNTIME_DIR/watchcode" "sim"
mkdir -p "$HOME/.cache/watchcode/sessions"; touch "$HOME/.cache/watchcode/sessions/$SID"
WATCHCODE_STATE_DIR="" XDG_RUNTIME_DIR="" chamada "HOME/.cache/watchcode" "sim"
(cd "$SANDBOX" && mkdir -p rel/sessions && touch "rel/sessions/$SID" \
  && WATCHCODE_STATE_DIR=rel chamada "caminho relativo: nao chama" "nao"; exit "$FAILS") || FAILS=$?

echo "== cadeia morta depois da emissao: o achado volta no evento seguinte"
cp "$SANDBOX/entrega_real.py" "$ENTREGA"
export MATA_CADEIA="$SANDBOX/pid_cadeia"
# mata <prompt_id>: a cadeia grava o proprio pid e morre no meio
mata() {
  { evento false feito "$1" | PATH="$FALSOS:$PATH" bash -c 'echo $$ > "$1"; exec bash "$2"' _ "$MATA_CADEIA" "$HOOK_FIM"; } 2>/dev/null
}
arma_vigia; achado
assert_eq "$(mata p1)" "" "morta: nada saiu"
assert_eq "$(recibo)" "nao" "morta: sem recibo"
if [ "$(cursor emitido)" -gt 0 ] 2>/dev/null &&[ "$(cursor entregue)" = 0 ]; then pass "controle: a emissao ja estava gravada"
else fail "controle: cursor emitido=$(cursor emitido) entregue=$(cursor entregue)"; fi
unset MATA_CADEIA
out="$(printf '{"hook_event_name":"UserPromptSubmit","session_id":"%s","prompt":"oi","prompt_id":"p2"}' "$SID" | python3 -I "$ENTREGA")"
assert_has "$out" "WATCHCODE: 1 new finding" "volta no pedido seguinte"
export MATA_CADEIA="$SANDBOX/pid_cadeia"
arma_vigia; achado
mata p1 >/dev/null
unset MATA_CADEIA
assert_has "$(campo "$(stop false feito p2)" reason)" "WATCHCODE: 1 new finding" "volta no fim de turno seguinte"

echo
if [ "$FAILS" -eq 0 ]; then echo "PASS"; else echo "FALHAS: $FAILS"; exit 1; fi

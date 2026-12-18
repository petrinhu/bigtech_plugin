#!/usr/bin/env bash
# Projeto sem git (AP-4d; contrato flag-v2 2.2 e 6.4, ordem do lider de 18/12/2026):
#   A  o gate e o hook, com cwd fora do git, roteiam pela raiz que o LEITOR informa;
#   B  entregar --projeto <pasta> fora do git usa a raiz do leitor (nunca a pasta dada);
#      sem bandeira valida, casa so o item gravado com a propria pasta (casamento exato);
#      falha do leitor recusa a entrega (rc 2) e deixa a fila como estava;
#   C  dentro do git (worktree, subpasta, repositorio aninhado) o comportamento antigo se mantem,
#      mesmo com o leitor quebrado: a raiz vem do git;
#   D  estado.py --raiz: saida "RAIZ", "SEM_RAIZ" ou "ERRO" conforme o contrato.
# Leitor REAL (hooks/autopilot_flag.py), salvo onde o stub e declarado. O sandbox fica em HOME/.cache:
# fora de /tmp, /opt, /srv, /mnt e /media, e sem pasta .git acima dele (se houver, o teste aborta).
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
PLUGIN="$DIR/../.."
VIGIA="$DIR/bin/vigia.sh"
ESTADO="$DIR/../autopilot/bin/estado.py"
HOOK_DORM="$DIR/bin/hook_lider_dormindo.sh"
LEITOR="$PLUGIN/hooks/autopilot_flag.py"
STUB="$DIR/tests/stub_leitor.py"
FIXTURE="$PLUGIN/skills/autopilot/tests/fixtures/flags/v2-nogit-cwd-root.json"
FIXTURE_SONO="$PLUGIN/skills/autopilot/tests/fixtures/flags/v2-sleep-in-window.json"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }
assert_not_has() { if printf '%s' "$1" | grep -qF -- "$2"; then fail "$3 (contem '$2')"; else pass "$3"; fi; }

# Pasta .git acima de $1 (inclusive)? Nesse caso o sandbox nao e fora do git e o teste aborta.
tem_git_acima() {
  local d="$1"
  while :; do
    [ -e "$d/.git" ] && return 0
    [ "$d" = / ] && return 1
    d="$(dirname "$d")"
  done
}

REAL_HOME="${HOME:?HOME ausente}"
mkdir -p "$REAL_HOME/.cache" || exit 1
SANDBOX="$(mktemp -d "$REAL_HOME/.cache/ap4d-sem-git.XXXXXX")" || exit 1
trap 'rm -rf "$SANDBOX"' EXIT
case "$SANDBOX" in
  "$REAL_HOME"/.cache/ap4d-sem-git.*) ;;
  *) echo "ABORTA: sandbox fora de HOME/.cache"; exit 1 ;;
esac
if tem_git_acima "$SANDBOX"; then echo "ABORTA: ha pasta .git acima do sandbox"; exit 1; fi

export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
unset AUTOPILOT_READER AUTOPILOT_TEST STUB_LEITOR_MODO STUB_LEITOR_RAIZ GIT_DIR
STATE="$XDG_STATE_HOME/bigtech-eficacia"
mkdir -p "$HOME" "$CLAUDE_CONFIG_DIR/autonomo" "$STATE"
chmod 700 "$CLAUDE_CONFIG_DIR/autonomo"
printf '{"enabledPlugins": {"bigtech@petrinhu": true}}\n' > "$CLAUDE_CONFIG_DIR/settings.json"

PROJ="$SANDBOX/proj"
mkdir -p "$PROJ/src"
if git -C "$PROJ" rev-parse --git-dir >/dev/null 2>&1; then echo "ABORTA: projeto sem git esta dentro de um repositorio"; exit 1; fi
ROOT="$(realpath "$PROJ")"
OUTRO="$SANDBOX/outro"; mkdir -p "$OUTRO"
NOFLAG="$SANDBOX/semflag"; mkdir -p "$NOFLAG"
LNK="$SANDBOX/link-proj"; ln -s "$PROJ" "$LNK"

# Bandeira v2 dormindo na raiz do projeto sem git: base o fixture nogit, com a janela de sono do fixture de janela.
AGORA="$(date +%s)"
SLUG="$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import autopilot_flag as a; print(a.slug_do_projeto(sys.argv[2]))' "$PLUGIN/hooks" "$ROOT" 2>/dev/null)"
python3 -I - "$FIXTURE" "$FIXTURE_SONO" "$CLAUDE_CONFIG_DIR/autonomo/$SLUG.json" "$ROOT" "$AGORA" "$STATE/fila.md" "$ROOT/docs/decisoes_autopilot.md" <<'PY'
import json, sys
fixture, sono, destino, raiz, agora, fila, decisoes = sys.argv[1:8]
agora = int(agora)
with open(fixture, encoding="utf-8") as f:
    d = json.load(f)
with open(sono, encoding="utf-8") as f:
    janela = json.load(f)
for chave, valor in janela.items():
    if chave.startswith("sleep_"):
        d[chave] = valor
d["project_root"] = raiz
d["dormindo"] = True
d["nivel"] = "on"
d["ligado_em_epoch"] = agora - 7200
d["ligado_em_legivel"] = "2026-12-18T10:00:00-0300"
d["sleep_ligado_em_epoch"] = agora - 3600
d["sleep_expira_epoch"] = agora - 3600 + 36000
d["sleep_expira_legivel"] = "2026-12-18T20:00:00-0300"
d["fila"] = fila
d["decisoes"] = decisoes
with open(destino, "w", encoding="utf-8") as f:
    json.dump(d, f, ensure_ascii=False, sort_keys=True)
PY
chmod 600 "$CLAUDE_CONFIG_DIR/autonomo/$SLUG.json"

fila_padrao() {
  rm -rf "$STATE/arquivo"; rm -f "$STATE/fila.md"
  {
    printf '## 2026-12-18 10:00 - sessao: raiz\n- PROJETO: %s\n- PERGUNTA: pergunta-do-projeto-sem-git\n\n' "$ROOT"
    printf '## 2026-12-18 10:01 - sessao: outro\n- PROJETO: %s\n- PERGUNTA: pergunta-da-pasta-outro\n\n' "$OUTRO"
    printf '## 2026-12-18 10:02 - sessao: semflag\n- PROJETO: %s\n- PERGUNTA: pergunta-da-pasta-semflag\n\n' "$NOFLAG"
  } > "$STATE/fila.md"
  chmod 600 "$STATE/fila.md"
}
fila_restante() { cat "$STATE/fila.md" 2>/dev/null; }
entregue() { find "$STATE/arquivo" -name fila.md -exec cat {} + 2>/dev/null; }

EVT_SUB="{\"hook_event_name\":\"PreToolUse\",\"tool_name\":\"AskUserQuestion\",\"cwd\":\"$PROJ/src\",\"tool_input\":{\"questions\":[{\"question\":\"Seguir?\",\"options\":[{\"label\":\"Sim\"}]}]}}"
EVT_NOFLAG="{\"hook_event_name\":\"PreToolUse\",\"tool_name\":\"AskUserQuestion\",\"cwd\":\"$NOFLAG\",\"tool_input\":{\"questions\":[{\"question\":\"Seguir?\",\"options\":[{\"label\":\"Sim\"}]}]}}"

echo "== A. gate e hook com cwd em subpasta sem git (leitor real)"
gate="$(printf '%s' "$EVT_SUB" | python3 -I "$ESTADO" --evento 2>/dev/null)"
assert_eq "$gate" "$(printf 'DORMINDO\t%s' "$ROOT")" "gate: cwd em subpasta devolve a raiz da bandeira"
rm -rf "$STATE"; mkdir -p "$STATE"
printf '%s' "$EVT_SUB" | bash "$HOOK_DORM" >/dev/null 2>&1
assert_has "$(fila_restante)" "- PROJETO: $ROOT" "hook: item grava a raiz do leitor"
assert_not_has "$(fila_restante)" "- PROJETO: $ROOT/src" "hook: item nao grava o cwd"
rm -rf "$STATE"; mkdir -p "$STATE"
printf '%s' "$EVT_NOFLAG" | bash "$HOOK_DORM" >/dev/null 2>&1; rc=$?
assert_eq "$rc" "0" "hook: pasta sem bandeira sai com rc 0"
if [ -e "$STATE/fila.md" ]; then fail "hook: pasta sem bandeira gravou item"; else pass "hook: pasta sem bandeira nao grava item"; fi
rm -rf "$STATE"; mkdir -p "$STATE"
printf '%s' "$EVT_SUB" | AUTOPILOT_READER="$STUB" AUTOPILOT_TEST=1 STUB_LEITOR_MODO=erro bash "$HOOK_DORM" >/dev/null 2>&1; rc=$?
assert_eq "$rc" "0" "hook: falha do leitor e fail-open (rc 0)"
if [ -e "$STATE/fila.md" ]; then fail "hook: falha do leitor gravou item"; else pass "hook: falha do leitor nao grava item"; fi

echo "== B. entregar --projeto fora do git (leitor real)"
fila_padrao
out="$(bash "$VIGIA" entregar --projeto "$PROJ/src" </dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "subpasta: rc 0"
assert_has "$out" "movido para" "subpasta: entrega a fila da raiz da bandeira"
assert_has "$(entregue)" "pergunta-do-projeto-sem-git" "subpasta: o item da raiz sai da fila"
assert_not_has "$(entregue)" "pergunta-da-pasta-outro" "subpasta: o item de outra pasta fica"
assert_has "$(fila_restante)" "pergunta-da-pasta-outro" "subpasta: a fila mantem o item de outra pasta"

fila_padrao
out="$(bash "$VIGIA" entregar --projeto "$LNK" </dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "link simbolico para a raiz: rc 0"
assert_has "$(entregue)" "pergunta-do-projeto-sem-git" "link simbolico para a raiz: entrega o item da raiz"

fila_padrao
out="$(bash "$VIGIA" entregar --projeto "$SANDBOX/outro/../semflag" </dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "pasta sem bandeira com '..': rc 0"
assert_has "$(entregue)" "pergunta-da-pasta-semflag" "pasta sem bandeira: casamento exato entrega o item da propria pasta"
assert_has "$(fila_restante)" "pergunta-do-projeto-sem-git" "pasta sem bandeira: a fila mantem o item da raiz"

fila_padrao
LNK_SEMFLAG="$SANDBOX/semflag-link"; ln -s "$NOFLAG" "$LNK_SEMFLAG"
out="$(bash "$VIGIA" entregar --projeto "$LNK_SEMFLAG" </dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "link para pasta sem bandeira: rc 0"
assert_has "$(entregue)" "pergunta-da-pasta-semflag" "link para pasta sem bandeira: o casamento exato usa a pasta real (realpath)"

fila_padrao
antes="$(md5sum < "$STATE/fila.md")"
out="$(AUTOPILOT_READER="$STUB" AUTOPILOT_TEST=1 STUB_LEITOR_MODO=erro bash "$VIGIA" entregar --projeto "$PROJ" </dev/null 2>&1)"; rc=$?
assert_eq "$rc" "2" "leitor com erro: recusa com rc 2"
assert_has "$out" "nao resolvida" "leitor com erro: diz que a raiz nao foi resolvida"
assert_eq "$(md5sum < "$STATE/fila.md")" "$antes" "leitor com erro: fila.md igual"

fila_padrao
out="$(AUTOPILOT_READER="$STUB" STUB_LEITOR_MODO=erro bash "$VIGIA" entregar --projeto "$PROJ/src" </dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "seam sem AUTOPILOT_TEST: o leitor de stub nao e usado (rc 0)"
assert_has "$(entregue)" "pergunta-do-projeto-sem-git" "seam sem AUTOPILOT_TEST: o leitor real resolve a raiz"

echo "== B2. limitacao conhecida (AP-4d): bandeira desligada num ancestral"
# Sem a bandeira, o leitor nao acha raiz para a subpasta: o item gravado com a raiz antiga fica na fila
# (nunca se perde). Entregar pela propria raiz continua funcionando.
mv "$CLAUDE_CONFIG_DIR/autonomo/$SLUG.json" "$SANDBOX/bandeira.bak"
fila_padrao
out="$(bash "$VIGIA" entregar --projeto "$PROJ/src" </dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "limitacao: subpasta sem bandeira: rc 0"
assert_not_has "$(entregue)" "pergunta-do-projeto-sem-git" "limitacao: subpasta nao acha o item da raiz antiga"
assert_has "$(fila_restante)" "pergunta-do-projeto-sem-git" "limitacao: o item da raiz antiga fica na fila"
out="$(bash "$VIGIA" entregar --projeto "$PROJ" </dev/null 2>&1)"; rc=$?
assert_has "$(entregue)" "pergunta-do-projeto-sem-git" "limitacao: entregar pela propria raiz encontra o item"
mv "$SANDBOX/bandeira.bak" "$CLAUDE_CONFIG_DIR/autonomo/$SLUG.json"

echo "== C. dentro do git: a raiz vem do git, mesmo com o leitor quebrado"
REPO="$SANDBOX/repo"; mkdir -p "$REPO/sub"
git -C "$REPO" init -q -b main
git -C "$REPO" -c user.name=teste -c user.email=teste@exemplo.invalid commit -q --allow-empty -m base
REPO_CANON="$(realpath "$REPO")"
WT="$SANDBOX/repo-wt"
git -C "$REPO" worktree add -q "$WT" -b feat-wt 2>/dev/null
WT_CANON="$(realpath "$WT")"
queue_repo() {
  rm -rf "$STATE/arquivo"; rm -f "$STATE/fila.md"
  printf '## 2026-12-18 10:00 - sessao: repo\n- PROJETO: %s\n- PERGUNTA: pergunta-do-repo\n\n' "$REPO_CANON" > "$STATE/fila.md"
  chmod 600 "$STATE/fila.md"
}
queue_repo
out="$(AUTOPILOT_READER="$STUB" AUTOPILOT_TEST=1 STUB_LEITOR_MODO=erro bash "$VIGIA" entregar --projeto "$REPO/sub" </dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "git, subpasta, leitor quebrado: rc 0"
assert_has "$(entregue)" "pergunta-do-repo" "git, subpasta, leitor quebrado: entrega pela raiz do git"
queue_repo
out="$(AUTOPILOT_READER="$STUB" AUTOPILOT_TEST=1 STUB_LEITOR_MODO=erro bash "$VIGIA" entregar --projeto "$WT" </dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "git, worktree vinculado, leitor quebrado: rc 0"
assert_has "$(entregue)" "pergunta-do-repo" "git, worktree vinculado: entrega pela raiz principal"
queue_repo
out="$(GIT_DIR="$SANDBOX/inexistente" AUTOPILOT_READER="$STUB" AUTOPILOT_TEST=1 STUB_LEITOR_MODO=erro bash "$VIGIA" entregar --projeto "$REPO" </dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "GIT_DIR herdado apontando para outro lugar: rc 0"
assert_has "$(entregue)" "pergunta-do-repo" "GIT_DIR herdado: as variaveis GIT_ sao removidas antes do git"
INNER="$PROJ/inner"; mkdir -p "$INNER"
git -C "$INNER" init -q -b main
git -C "$INNER" -c user.name=teste -c user.email=teste@exemplo.invalid commit -q --allow-empty -m base
INNER_CANON="$(realpath "$INNER")"
rm -rf "$STATE/arquivo"; rm -f "$STATE/fila.md"
printf '## 2026-12-18 10:00 - sessao: interno\n- PROJETO: %s\n- PERGUNTA: pergunta-do-repo-aninhado\n\n' "$INNER_CANON" > "$STATE/fila.md"
out="$(bash "$VIGIA" entregar --projeto "$INNER/" </dev/null 2>&1)"; rc=$?
assert_eq "$rc" "0" "repositorio aninhado na pasta com bandeira: rc 0"
assert_has "$(entregue)" "pergunta-do-repo-aninhado" "repositorio aninhado: a raiz e o proprio repositorio"

echo "== D. estado.py --raiz: saida RAIZ, SEM_RAIZ ou ERRO"
saida() { AUTOPILOT_TEST=1 AUTOPILOT_READER="$STUB" STUB_LEITOR_MODO="$1" python3 -I "$ESTADO" --raiz "$2" 2>/dev/null; }
assert_eq "$(saida dormindo "$OUTRO")" "$(printf 'RAIZ\t%s' "$OUTRO")" "stub dormindo: RAIZ com a raiz do leitor"
assert_eq "$(saida sem_raiz_nula "$OUTRO")" "$(printf 'SEM_RAIZ\tNO_FLAG')" "stub sem raiz: SEM_RAIZ"
assert_eq "$(saida raiz_ponto "$OUTRO")" "$(printf 'ERRO\tRAIZ_INVALIDA')" "stub raiz com ponto: ERRO RAIZ_INVALIDA"
assert_eq "$(saida raiz_tab "$OUTRO")" "$(printf 'ERRO\tRAIZ_INVALIDA')" "stub raiz com tab: ERRO RAIZ_INVALIDA"
assert_eq "$(saida raiz_vt "$OUTRO")" "$(printf 'ERRO\tRAIZ_INVALIDA')" "stub raiz com vertical tab: ERRO RAIZ_INVALIDA"
assert_eq "$(saida erro "$OUTRO")" "$(printf 'ERRO\tLEITOR_RC_3')" "stub com falha: ERRO LEITOR_RC_3"
assert_eq "$(saida lixo "$OUTRO")" "$(printf 'ERRO\tLEITOR_SAIDA_NAO_JSON')" "stub com saida nao JSON: ERRO"
assert_eq "$(saida status_novo "$OUTRO")" "$(printf 'ERRO\tSCHEMA_STATUS')" "stub com status fora do contrato: ERRO SCHEMA_STATUS"
assert_eq "$(saida sem_raiz_chave "$OUTRO")" "$(printf 'ERRO\tSCHEMA_PROJECT_ROOT')" "stub sem a chave project_root: ERRO"
nosso="$(python3 -I "$ESTADO" --raiz "$NOFLAG" 2>/dev/null)"
assert_eq "${nosso%%$'\t'*}" "SEM_RAIZ" "leitor real: pasta sem bandeira e SEM_RAIZ (o status pode ser NONE_VALID por causa da bandeira vizinha)"
assert_eq "$(python3 -I "$ESTADO" --raiz "$PROJ/src" 2>/dev/null)" "$(printf 'RAIZ\t%s' "$ROOT")" "leitor real: subpasta devolve a raiz da bandeira"

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

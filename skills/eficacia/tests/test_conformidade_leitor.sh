#!/usr/bin/env bash
# Conformidade do leitor REAL (hooks/autopilot_flag.py, sem stub) com o gate (AP4B-03):
# uma bandeira v2 ACTIVE, dormindo, dentro da janela de 10 h, num repositorio git real. O gate
# tem de responder DORMINDO com a raiz canonica, e a saida do leitor tem de bater com as chaves
# e tipos documentados em skills/autopilot/references/protocolo.md (secao 10).
# CLAUDE_CONFIG_DIR, HOME e XDG_STATE_HOME em mktemp: o HOME real e a bandeira real nao sao tocados.
set -u
umask 077
DIR="$(cd "$(dirname "$0")/.." && pwd)"
PLUGIN="$DIR/../.."
ESTADO="$DIR/../autopilot/bin/estado.py"
LEITOR="$PLUGIN/hooks/autopilot_flag.py"
PROTOCOLO="$PLUGIN/skills/autopilot/references/protocolo.md"
FIXTURE="$PLUGIN/skills/autopilot/tests/fixtures/flags/v2-sleep-in-window.json"
FAILS=0
pass() { printf '  ok  - %s\n' "$1"; }
fail() { printf '  NOK - %s\n' "$1"; FAILS=$((FAILS+1)); }
assert_eq() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3 (esperado='$2' obtido='$1')"; fi; }
assert_has() { if printf '%s' "$1" | grep -qF -- "$2"; then pass "$3"; else fail "$3 (sem '$2')"; fi; }

SANDBOX="$(mktemp -d)"
trap 'rm -rf "$SANDBOX"' EXIT
export HOME="$SANDBOX/home"
export XDG_STATE_HOME="$SANDBOX/state"
export CLAUDE_CONFIG_DIR="$SANDBOX/cfg"
unset AUTOPILOT_READER AUTOPILOT_TEST
mkdir -p "$HOME" "$CLAUDE_CONFIG_DIR/autonomo"
chmod 700 "$CLAUDE_CONFIG_DIR/autonomo"
# O leitor so aceita a bandeira com o plugin habilitado em settings.json (etapa G).
printf '{"enabledPlugins": {"bigtech@petrinhu": true}}\n' > "$CLAUDE_CONFIG_DIR/settings.json"

echo "== 1. o protocolo documenta a saida do leitor (chaves e tipos)"
secao="$(sed -n '/^## 10\./,$p' "$PROTOCOLO")"
if [ -n "$secao" ]; then pass "protocolo tem a secao 10 (saida do leitor)"; else fail "protocolo sem a secao 10"; fi
for chave in '`status`' '`arquivo`' '`efetivo`' '`candidatos`' '`project_root`' '`slug`' '`nivel`' '`dormindo`' '`escopos`' '`irreversivel`'; do
  assert_has "$secao" "$chave" "secao 10 documenta $chave"
done

echo "== 2. repositorio git real e bandeira v2 dormindo, gerada a partir do fixture de janela"
PROJ="$SANDBOX/proj"
mkdir -p "$PROJ/src"
git -C "$PROJ" init -q -b main
ROOT="$(realpath "$PROJ")"
SLUG="$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import autopilot_flag as a; print(a.slug_do_projeto(sys.argv[2]))' "$PLUGIN/hooks" "$ROOT" 2>/dev/null)"
if [ -n "$SLUG" ]; then pass "slug do projeto obtido do leitor"; else fail "slug do projeto nao obtido"; fi
AGORA="$(date +%s)"
python3 -I - "$FIXTURE" "$CLAUDE_CONFIG_DIR/autonomo/$SLUG.json" "$ROOT" "$AGORA" "$XDG_STATE_HOME/bigtech-eficacia/fila.md" "$ROOT/docs/decisoes_autopilot.md" <<'PY'
import json, sys
fixture, destino, raiz, agora, fila, decisoes = sys.argv[1:7]
agora = int(agora)
with open(fixture, encoding="utf-8") as f:
    d = json.load(f)
d["project_root"] = raiz
d["git_common_dir"] = raiz + "/.git"  # E23: texto canonico igual a <project_root>/.git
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

echo "== 3. o leitor real responde ACTIVE, dormindo, nivel on e a raiz"
out="$(cd "$ROOT/src" && python3 -I "$LEITOR" estado "$ROOT/src" 2>/dev/null)"; rc=$?
assert_eq "$rc" "0" "leitor real: rc 0"
verif="$(printf '%s' "$out" | python3 -I -c '
import json, sys
d = json.load(sys.stdin)
ok = (
    set(d) == {"status", "arquivo", "efetivo", "candidatos", "project_root", "slug"}
    and d["status"] == "ACTIVE"
    and type(d["efetivo"]) is dict
    and set(d["efetivo"]) == {"nivel", "dormindo", "escopos", "irreversivel"}
    and type(d["efetivo"]["dormindo"]) is bool and d["efetivo"]["dormindo"] is True
    and d["efetivo"]["nivel"] == "on"
    and type(d["efetivo"]["escopos"]) is list and type(d["efetivo"]["irreversivel"]) is list
    and type(d["candidatos"]) is list
    and type(d["slug"]) is str
    and d["project_root"] == sys.argv[1]
)
print("forma-ok" if ok else "forma-ruim: " + json.dumps(d, ensure_ascii=False))
' "$ROOT" 2>&1)"
assert_eq "$verif" "forma-ok" "saida do leitor bate com o schema documentado"

echo "== 4. o gate, sem seam, responde DORMINDO com a raiz canonica"
EVT="{\"hook_event_name\":\"PreToolUse\",\"tool_name\":\"AskUserQuestion\",\"cwd\":\"$ROOT/src\",\"tool_input\":{}}"
out="$(printf '%s' "$EVT" | python3 -I "$ESTADO" --evento 2>"$SANDBOX/err")"
assert_eq "$out" "$(printf 'DORMINDO\t%s' "$ROOT")" "gate com leitor real: DORMINDO e a raiz"
if [ -s "$SANDBOX/err" ]; then fail "gate com leitor real: saiu linha de erro em stderr"; else pass "gate com leitor real: stderr vazio"; fi

echo
if [ "$FAILS" -eq 0 ]; then echo "TODOS OS TESTES PASSARAM"; exit 0; fi
echo "FALHAS: $FAILS"; exit 1

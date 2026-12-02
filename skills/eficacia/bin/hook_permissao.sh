#!/usr/bin/env bash
# hook_permissao.sh - PermissionRequest (doc oficial: decision.behavior "deny" + message).
# Com a bandeira lider_dormindo: nega o pedido, grava "PERMISSAO: <ferramenta>: <resumo>"
# em <estado>/fila.md (flock) e manda trocar de trabalho. Sem a bandeira: silencio, saida 0.
#
# Leitura: <config do Claude>/sessions/*.json, so o nome e o cwd da sessao (para o cabecalho).
#
# Regra de allowlist (OT-B2): a fila NAO grava texto livre de argumento, nem redigido.
#   Bash: "<wrapper> <programa> <subcomando> (+N args[, composto])"
#     - atribuicoes iniciais NOME=valor e flags do wrapper sao descartadas, sem gravar nada;
#     - wrapper gravado so se for sudo, env, nohup, time, command, exec ou nice (sem os args);
#     - programa = basename do primeiro token; ^[a-z][a-z0-9+.-]{0,23}$, sem prefixo de token
#       (sk-, sk_, ghp, gho, glpat-, xox[abpr]-, github, akia, asia, npm_, pypi-, slack, aws; sem
#       caixa), e sem digito quando passa de 12 caracteres; senao "?". Flags de wrapper com valor
#       (sudo -p/-u/..., env -u, nice -n, time -f/-o, exec -a) consomem o valor, que nao e gravado;
#     - subcomando = proximo token, so se casar ^[a-z][a-z-]{0,19}$; senao omitido;
#     - N = tokens restantes; "composto" se o comando tem &&, ||, ;, |, crase, $( ou quebra de linha.
#   Ferramenta com file_path: grava o caminho, limitado a 200 caracteres.
#   Outras ferramentas: grava so o nome da ferramenta e os NOMES das chaves de tool_input.
# Risco residual aceito e declarado: um subcomando posicional, ou um programa, de so letras
# minusculas (ate 20) que seja em si um segredo; e o caminho de file_path. O detalhe completo
# fica no transcript da sessao indicada no cabecalho.
#
# Fila com modo errado: falha fechada. Sob o flock, se fila.md for symlink ou o chmod 600
# falhar, NAO grava a entrada e escreve um aviso de uma linha em stderr. O JSON deny sai igual.
set -euo pipefail

STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia"
SESS_DIR="$HOME/.claude/sessions"
IN="$(cat || true)"
LIMPA="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/limpa_texto.py"

if [ ! -e "$STATE_DIR/lider_dormindo" ]; then
  exit 0
fi

PY_PERM='
import glob, json, os, re, shlex, sys, time
WRAP = ("sudo", "env", "nohup", "time", "command", "exec", "nice")
ATRIB = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SUB = re.compile(r"^[a-z][a-z-]{0,19}$")
CHAVE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,29}$")
FERR = re.compile(r"^[A-Za-z0-9_.:-]{1,60}$")
PROG_FORMA = re.compile(r"^[a-z][a-z0-9+.\-]{0,23}$")
PROG_PREF = re.compile(r"^(?:sk[-_]|ghp|gho|glpat-|xox[abpr]-|github|akia|asia|npm_|pypi-|slack|aws)", re.I)
# Flags de wrapper que recebem valor no token seguinte (o valor nunca e gravado).
WRAP_VAL = {
    "sudo": {"-C", "-D", "-g", "-h", "-p", "-R", "-r", "-t", "-T", "-U", "-u",
             "--close-from", "--command-timeout", "--chdir", "--group", "--host",
             "--other-user", "--prompt", "--role", "--type", "--user", "--chroot"},
    "env": {"-u", "-C", "-S"},
    "nice": {"-n"},
    "time": {"-f", "-o"},
    "exec": {"-a"},
}
def prog_ok(p):
    if not PROG_FORMA.fullmatch(p):
        return False
    if PROG_PREF.match(p):
        return False
    if len(p) > 12 and re.search(r"[0-9]", p):
        return False
    return True
def lim(v):
    return " ".join(str(v).split())
def pula_wrapper(w, toks):
    vals = WRAP_VAL.get(w, set())
    while toks:
        t = toks[0]
        if ATRIB.match(t):
            toks = toks[1:]
            continue
        if not t.startswith("-"):
            break
        toks = toks[1:]
        if t in vals and toks:
            toks = toks[1:]
    return toks
def resumo_bash(cmd):
    composto = any(s in cmd for s in ("&&", "||", ";", "|", "`", "$(", "\n", "\r"))
    try:
        toks = shlex.split(cmd, posix=True)
    except ValueError:
        toks = cmd.split()
    wrapper = ""
    while toks:
        if ATRIB.match(toks[0]):
            toks = toks[1:]
        elif os.path.basename(toks[0]) in WRAP and not wrapper:
            wrapper = os.path.basename(toks[0])
            toks = pula_wrapper(wrapper, toks[1:])
        else:
            break
    prog, sub, rest = "?", "", []
    if toks:
        p = os.path.basename(toks[0])
        prog = p if prog_ok(p) else "?"
        rest = toks[1:]
        if rest and SUB.match(rest[0]):
            sub = rest[0]
            rest = rest[1:]
    head = " ".join(x for x in (wrapper, prog, sub) if x)
    marca = ", composto" if composto else ""
    return "%s (+%d args%s)" % (head, len(rest), marca)
sess_dir = sys.argv[1]
try:
    data = json.loads(sys.stdin.read() or "{}")
except ValueError:
    data = {}
sid = str(data.get("session_id") or "")
cwd = str(data.get("cwd") or "")
sessoes = []
for p in sorted(glob.glob(os.path.join(sess_dir, "*.json"))):
    try:
        with open(p, encoding="utf-8") as f:
            sessoes.append(json.load(f))
    except (OSError, ValueError):
        continue
achou = None
if sid:
    achou = next((d for d in sessoes if str(d.get("sessionId") or "") == sid), None)
if achou is None and cwd:
    achou = next((d for d in sessoes if str(d.get("cwd") or "") == cwd), None)
nome = lim(achou.get("name") or "desconhecida") if achou is not None else "desconhecida"
ferr = str(data.get("tool_name") or "?")
if not FERR.match(ferr):
    ferr = "?"
ti = data.get("tool_input")
if not isinstance(ti, dict):
    ti = {}
cmd = ti.get("command")
fp = ti.get("file_path")
if ferr == "Bash" and isinstance(cmd, str) and cmd:
    resumo = resumo_bash(cmd)
elif isinstance(fp, str) and fp:
    resumo = lim(fp)[:200]
else:
    chaves = sorted(k for k in ti if isinstance(k, str) and CHAVE.match(k))
    resumo = ("chaves: " + ", ".join(chaves)) if chaves else "sem chaves"
print("## %s - sessao: %s" % (time.strftime("%Y-%m-%d %H:%M"), nome))
print("- PERMISSAO: %s: %s" % (ferr, resumo))
'

# Escrita atomica quanto ao caminho: open(O_NOFOLLOW) no proprio arquivo, fstat (regular, dono =
# uid), fchmod 600 e write pelo mesmo fd. Nao ha janela entre checar e abrir, porque nao ha checagem
# separada: symlink e recusado pelo kernel na abertura (ELOOP) e nada e criado no alvo.
PY_ESCRITA='
import os, stat, sys
caminho = sys.argv[1]
dados = sys.stdin.buffer.read()
try:
    fd = os.open(caminho, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
except OSError as e:
    sys.stderr.write("eficacia: fila.md e symlink ou nao abre (%s); entrada da permissao nao gravada\n" % e.strerror)
    sys.exit(1)
try:
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
        sys.stderr.write("eficacia: fila.md nao e arquivo regular do dono; entrada da permissao nao gravada\n")
        sys.exit(1)
    os.fchmod(fd, 0o600)
    v = memoryview(dados)
    while v:
        v = v[os.write(fd, v):]
except OSError as e:
    sys.stderr.write("eficacia: fila.md: %s; entrada da permissao nao gravada\n" % e.strerror)
    sys.exit(1)
finally:
    os.close(fd)
'

BLOCO="$(printf '%s' "$IN" | python3 -I -c "$PY_PERM" "$SESS_DIR" 2>/dev/null | python3 -I "$LIMPA" || true)"

falha() { printf 'eficacia: %s; entrada da permissao nao gravada\n' "$1" >&2; }

if [ -n "$BLOCO" ]; then
  if ! (
    umask 077
    mkdir -p "$STATE_DIR" || { falha "nao consegui criar a pasta de estado"; exit 1; }
    exec 9>"$STATE_DIR/.fila.lock" || { falha "nao consegui abrir o lock"; exit 1; }
    flock 9 || { falha "flock falhou"; exit 1; }
    printf '%s\n\n' "$BLOCO" | python3 -I -c "$PY_ESCRITA" "$STATE_DIR/fila.md" || { falha "escrita em fila.md recusada"; exit 1; }
  ); then
    :
  fi
fi

printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"deny","message":"leader asleep: the permission request is already in the queue: switch work"}}}'
exit 0

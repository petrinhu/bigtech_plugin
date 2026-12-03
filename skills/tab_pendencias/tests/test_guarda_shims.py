"""SEC-ES1 (decisao CISO, secao 4.6): guarda de texto dos shims de shell.

Escopo: os arquivos de tools/hooks/ sem extensao .py (os pass-through e
_chain.sh). A regra e allowlist por linha: so as formas listadas passam; o
resto reprova com o numero da linha. Mesmos tres controles da guarda AST:
positivo, negativo e varredura vazia.

Estrutura de controle (if/then/elif/else/fi) nao esta na lista da 4.6; ela
entra aqui restrita a condicao `command -v` ou `[ ... ]`, sem escrita. Isso e
pergunta em aberto ao CISO (relatorio), nao decisao silenciosa.
"""

import os
import re
import subprocess

import pytest

TESTS = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(TESTS, "..", "..", ".."))
HOOKS = "skills/tab_pendencias/tools/hooks"

# Encadeamento com _chain.sh: a forma citada na 4.6 e a variante do post-commit,
# que guarda o dirname em $d antes de chamar.
_CHAIN = r'\.\s+"(?:\$\(dirname "\$0"\)|\$d)/_chain\.sh"'
_SEM_ESCRITA = r"(?:\s+>/dev/null)?(?:\s+2>&1|\s+2>/dev/null)?"
# Dentro de [ ] e de condicao nao cabe ; | & < > (nem substituicao, ja barrada abaixo).
_COND = r"\[ [^;|&<>`]* \]"
_COND_OK = r"(?:command -v \S+" + _SEM_ESCRITA + r"|" + _COND + r")"

# Substituicao de comando so nas formas literais que os shims usam em 8a5af2b.
# Antes de procurar `$(` e crase, estas formas saem da linha.
SUBST_LITERAIS = (
    '$(dirname "$0")',
    '$(basename "$0")',
    '$(git rev-parse --git-common-dir 2>/dev/null)',
)

PERMITIDAS = [
    re.compile(r"^#.*$"),                                              # comentario
    re.compile(r"^$"),                                                  # em branco
    re.compile(r'^__name=\$\(basename "\$0"\)$'),
    re.compile(r'^d=\$\(dirname "\$0"\)$'),
    re.compile(r'^__gd=\$\(git rev-parse --git-common-dir 2>/dev/null\) \|\| exit 0$'),
    re.compile(r'^__local="\$__gd/hooks/\$__name"$'),
    re.compile(r'^[A-Za-z_][A-Za-z0-9_]*=[^;|&<>()`]*$'),              # atribuicao sem substituicao
    re.compile(r"^command -v \S+" + _SEM_ESCRITA + r"$"),              # command -v
    re.compile(r"^if " + _COND_OK + r"; then$"),                       # estrutura
    re.compile(r"^elif " + _COND_OK + r"; then$"),
    re.compile(r"^(?:else|fi|then)$"),
    re.compile(r"^if " + _COND + r"; then$"),
    # Unico `exec` permitido: o E5 literal, condicionado ao hook local existir.
    re.compile(r'^\[ -x "\$__local" \] && exec "\$__local" "\$@"$'),
    # Shell chamando script do proprio plugin (python3 ou $PY), com argumentos sem `;|&<>`.
    re.compile(r'^\[ [^;|&<>`]* \] && (?:python3|"?\$PY"?) [^;|&<>`]*\.py"?(?:\s[^;|&<>`]*)?$'),
    re.compile(r'^(?:python3|"?\$PY"?) [^;|&<>`]*\.py"?(?:\s[^;|&<>`]*)?$'),
    re.compile(r"^" + _CHAIN + r"$"),                                  # E5 / source do _chain
    re.compile(r"^exit (?:\d+|\"?\$\w+\"?)$"),                          # exit N
    re.compile(r"^exit$"),
]

# Palavras de comando que escrevem ou trocam arquivo: reprovam em qualquer linha.
PROIBIDAS = re.compile(
    r"\b(rm|cp|mv|cat|tee|source|eval|sed|curl|wget|dd|chmod|mkdir|touch|ln|unlink|truncate)\b"
)
# Redirecionamento para arquivo: so /dev/null e 2>&1 sao aceitos.
REDIRECIONA = re.compile(r">>|>(?!/dev/null)(?!&1)|2>(?!&1)(?!/dev/null)")


def escanear_linha(linha):
    """Devolve a regra violada ou None se a linha e permitida."""
    s = linha.strip()
    if s == "" or s.startswith("#"):  # comentario e linha em branco nao executam
        return None
    if PROIBIDAS.search(s):
        return "comando de escrita"
    resto = s
    for literal in SUBST_LITERAIS:
        resto = resto.replace(literal, "")
    if "$(" in resto or "`" in resto:
        return "substituição de comando"
    if REDIRECIONA.search(s.replace("2>&1", "").replace(">/dev/null", "")):
        return "redirecionamento para arquivo"
    if any(p.match(s) for p in PERMITIDAS):
        return None
    return "forma fora da allowlist"


def escanear_fonte(fonte):
    """[(linha, texto, regra)] das linhas violadas. CRLF e tratado como LF."""
    achados = []
    for n, linha in enumerate(fonte.replace("\r\n", "\n").split("\n"), start=1):
        regra = escanear_linha(linha)
        if regra is not None:
            achados.append((n, linha.strip(), regra))
    return achados


def escopo(raiz):
    """Shims: arquivos de tools/hooks/ sem extensao .py."""
    base = os.path.join(raiz, *HOOKS.split("/"))
    if not os.path.isdir(base):
        return []
    return sorted(
        item for item in os.listdir(base)
        if os.path.isfile(os.path.join(base, item)) and not item.endswith(".py")
    )


def varrer(raiz=PLUGIN):
    """(n_shims, {nome: [(linha, texto, regra)]})."""
    nomes = escopo(raiz)
    achados = {}
    for nome in nomes:
        with open(os.path.join(raiz, *HOOKS.split("/"), nome), encoding="utf-8") as fh:
            fonte = fh.read()
        v = escanear_fonte(fonte)
        if v:
            achados[nome] = v
    return len(nomes), achados


def _git_ls_files_shims():
    saida = subprocess.run(
        ["git", "ls-files", "--", HOOKS], cwd=PLUGIN,
        capture_output=True, text=True, check=True, timeout=60,
    ).stdout
    return sorted(os.path.basename(l) for l in saida.splitlines() if not l.endswith(".py"))


# --- Controles (L-36): positivo, negativo, varredura vazia ----------------

POSITIVOS = (
    "#!/bin/sh\n# comentario\n",
    'd=$(dirname "$0")\n',
    'PY=python3\n',
    '. "$(dirname "$0")/_chain.sh"\n',
    '[ -x "$__local" ] && exec "$__local" "$@"\n',
    'python3 "$(dirname "$0")/no_mdash_staged.py"\n',
    '__rc=$?\n',
    'exit "$__rc"\n',
    'if command -v python3 >/dev/null 2>&1; then\n',
    'if [ "$__rc" -ne 0 ]; then\n',
    'fi\n',
    '__gd=$(git rev-parse --git-common-dir 2>/dev/null) || exit 0\n',
)

NEGATIVOS = (  # (linha, regra esperada)
    ('cat "$f" > "$g"', "comando de escrita"),
    ('rm -rf "$d"', "comando de escrita"),
    ('cp "$a" "$b"', "comando de escrita"),
    ('mv "$a" "$b"', "comando de escrita"),
    ('tee "$f"', "comando de escrita"),
    ('source "$d/evil.sh"', "comando de escrita"),
    ('eval "$x"', "comando de escrita"),
    ('curl http://exemplo.invalido', "comando de escrita"),
    ('echo x > "$f"', "redirecionamento para arquivo"),
    ('echo x >> "$f"', "redirecionamento para arquivo"),
    ('echo x 2> "$f"', "redirecionamento para arquivo"),
    ('python3 -c "print(1)"', "forma fora da allowlist"),
    ('if [ "$(id)" ]; then', "substituição de comando"),
    ('X=`id`', "substituição de comando"),
    ('Y=$(id)', "substituição de comando"),
    ('[ -f a ] && exec sh -c x', "forma fora da allowlist"),
    ('git commit -m x', "forma fora da allowlist"),
)


def test_controle_positivo_formas_permitidas_passam():
    for linha in POSITIVOS:
        assert escanear_fonte(linha) == [], f"falso positivo em {linha!r}"


@pytest.mark.parametrize("linha, regra", NEGATIVOS)
def test_controle_negativo_cada_forma_reprova(linha, regra):
    achados = escanear_fonte(linha + "\n")
    assert achados and achados[0][2] == regra, f"{linha!r} -> {achados}"


def test_controle_varredura_vazia_nao_e_arvore_limpa(tmp_path):
    """Sem shim no escopo, a varredura devolve zero, e o piso contra o git reprova."""
    n, achados = varrer(str(tmp_path))
    assert n == 0 and achados == {}
    assert len(_git_ls_files_shims()) > 0


def test_shims_do_repo_passam_na_guarda_e_batem_com_git():
    """Todo shim rastreado foi varrido, e nenhum tem linha fora da allowlist."""
    n, achados = varrer(PLUGIN)
    assert n == len(_git_ls_files_shims()) > 0, "varredura nao cobriu os shims rastreados"
    assert not achados, f"shim com linha fora da allowlist: {achados}"


def test_crlf_nao_quebra_a_guarda():
    """Checkout Windows com CRLF: a mesma fonte passa igual."""
    fonte = 'if command -v python3 >/dev/null 2>&1; then\r\n  PY=python3\r\nfi\r\n'
    assert escanear_fonte(fonte) == []

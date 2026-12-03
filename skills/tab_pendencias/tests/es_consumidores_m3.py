"""SEC-ES1 M3 (decisao CISO, secao 7.2): cenarios de consumidor das migracoes de
chk_projeto (chk21), no_mdash e no_mdash_staged.

Cada cenario roda numa caixa de areia (pasta temporaria), tem um controle
positivo (C1, sem ataque) antes do ataque, executa o consumidor em processo
filho com timeout (um FIFO travaria o processo de teste) e confere a recusa
e que o canario de fora nao aparece na saida.

Consumidores de git_cru (git_cru_entradas, git_cru_sombra) NAO estao aqui:
seguem como xfail ate a migracao do git_cru (bloqueada, ver relatorio).
"""

import os
import shutil
import subprocess
import sys
import textwrap

from tab_helpers import ENV_GIT_TESTE

TESTS = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(TESTS, "..", "tools"))
HOOKS = os.path.join(TOOLS, "hooks")
GATE = os.path.join(HOOKS, "no_mdash_staged.py")

CANARIO = "CANARIO-M3-es-7c2e"
TABELA = ("| ID | Item | Status |\n"
          "|---|---|---|\n"
          "| 1 | primeiro | ✅ |\n"
          "| 2 | segundo | ⏳ |\n")
TIMEOUT = 20


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, env=ENV_GIT_TESTE,
                   capture_output=True, text=True, check=True, timeout=TIMEOUT)


def _repo(caixa, nome):
    pasta = os.path.join(caixa, nome)
    os.makedirs(pasta)
    _git(pasta, "init", "-q")
    with open(os.path.join(pasta, "base.txt"), "w", encoding="utf-8") as fh:
        fh.write("base\n")
    _git(pasta, "add", "base.txt")
    _git(pasta, "commit", "-qm", "base")
    return pasta


def _filho(codigo, cwd=None, argv=()):
    """Roda `codigo` (python) em processo filho com timeout. Devolve o CompletedProcess."""
    return subprocess.run([sys.executable, "-c", codigo, *argv], cwd=cwd,
                          capture_output=True, text=True, timeout=TIMEOUT)


def _chk21_codigo(raiz):
    return textwrap.dedent(f"""
        import sys, types
        sys.path.insert(0, {TOOLS!r})
        from checks import chk_projeto
        ctx = types.SimpleNamespace(root={raiz!r}, todo_path=None, config=None)
        print("\\n".join(a.message for a in chk_projeto.chk21(ctx)))
    """)


def _cenario_chk21(caixa):
    # C1: tabela regular rastreada gera achado (sem ataque).
    r = _repo(caixa, "c1")
    with open(os.path.join(r, "lista.md"), "w", encoding="utf-8") as fh:
        fh.write(TABELA)
    _git(r, "add", "lista.md")
    _git(r, "commit", "-qm", "lista")
    proc = _filho(_chk21_codigo(r))
    assert proc.returncode == 0, proc.stderr[-400:]
    assert "Tabela de checklist" in proc.stdout and "lista.md" in proc.stdout, proc.stdout

    # A5: FIFO rastreado com nome .md: nao trava e vira recusado.
    r = _repo(caixa, "fifo")
    with open(os.path.join(r, "lista.md"), "w", encoding="utf-8") as fh:
        fh.write("base\n")
    _git(r, "add", "lista.md")
    _git(r, "commit", "-qm", "lista")
    os.remove(os.path.join(r, "lista.md"))
    if hasattr(os, "mkfifo"):  # sem FIFO no NTFS: caso pulado nominalmente (SEC-ES1 7.2)
        os.mkfifo(os.path.join(r, "lista.md"))
        proc = _filho(_chk21_codigo(r))
        assert proc.returncode == 0, proc.stderr[-400:]
        assert "recusado" in proc.stdout and "lista.md" in proc.stdout, proc.stdout

    # A1: .md rastreado que e symlink para fora: nada lido de fora, canario ausente.
    fora = os.path.join(caixa, "fora.md")
    with open(fora, "w", encoding="utf-8") as fh:
        fh.write(TABELA + CANARIO + "\n")
    r = _repo(caixa, "link")
    os.symlink(fora, os.path.join(r, "doc.md"))
    _git(r, "add", "doc.md")
    _git(r, "commit", "-qm", "doc")
    proc = _filho(_chk21_codigo(r))
    assert proc.returncode == 0, proc.stderr[-400:]
    assert not any("Tabela de checklist" in ln and "doc.md" in ln
                   for ln in proc.stdout.splitlines()), proc.stdout
    assert CANARIO not in proc.stdout + proc.stderr


_OPTIN_CODIGO = textwrap.dedent("""
    import sys
    sys.path.insert(0, {hooks!r})
    sys.path.insert(0, {tools!r})
    import no_mdash
    import es_confinada as es
    try:
        publico, aviso = no_mdash.carregar_optin(sys.argv[1])
        print("OK:" + repr(publico))
    except es.Recusa as exc:
        print("RECUSA:" + exc.motivo)
""")


def _cenario_no_mdash(caixa):
    # C1: .no_mdash.json comum e lido.
    r = _repo(caixa, "c1")
    with open(os.path.join(r, ".no_mdash.json"), "w", encoding="utf-8") as fh:
        fh.write('{"publico": ["docs/*"]}')
    proc = _filho(_OPTIN_CODIGO.format(hooks=HOOKS, tools=TOOLS), argv=(r,))
    assert proc.stdout.strip() == "OK:['docs/*']", proc.stdout + proc.stderr[-300:]

    # A1: opt-in que e symlink para fora: recusado (link), canario ausente.
    fora = os.path.join(caixa, "fora.json")
    with open(fora, "w", encoding="utf-8") as fh:
        fh.write('{"publico": ["' + CANARIO + '"]}')
    r = _repo(caixa, "link")
    os.symlink(fora, os.path.join(r, ".no_mdash.json"))
    proc = _filho(_OPTIN_CODIGO.format(hooks=HOOKS, tools=TOOLS), argv=(r,))
    assert proc.stdout.strip() == "RECUSA:link", proc.stdout + proc.stderr[-300:]
    assert CANARIO not in proc.stdout + proc.stderr


def _cenario_no_mdash_staged(caixa):
    # C1: texto sem travessao, sem opt-in: o gate passa e conta o arquivo.
    r = _repo(caixa, "c1")
    with open(os.path.join(r, "public.html"), "w", encoding="utf-8") as fh:
        fh.write("<p>Passo um.</p>\n")
    _git(r, "add", "public.html")
    proc = subprocess.run([sys.executable, GATE], cwd=r, env=ENV_GIT_TESTE,
                          capture_output=True, text=True, timeout=TIMEOUT)
    assert proc.returncode == 0, proc.stdout + proc.stderr[-300:]
    assert "analisados=1" in proc.stdout, proc.stdout

    # A1: opt-in staged que e symlink para fora: o gate BLOQUEIA (rc 1), sem canario.
    fora = os.path.join(caixa, "fora-gate.json")
    with open(fora, "w", encoding="utf-8") as fh:
        fh.write('{"publico": ["' + CANARIO + '"]}')
    r = _repo(caixa, "link")
    os.symlink(fora, os.path.join(r, ".no_mdash.json"))
    _git(r, "add", ".no_mdash.json")
    proc = subprocess.run([sys.executable, GATE], cwd=r, env=ENV_GIT_TESTE,
                          capture_output=True, text=True, timeout=TIMEOUT)
    assert proc.returncode == 1, proc.stdout + proc.stderr[-300:]
    assert CANARIO not in proc.stdout + proc.stderr


_DESCOBERTA_CODIGO = textwrap.dedent("""
    import sys
    sys.path.insert(0, {tools!r})
    import git_cru
    try:
        print("OK:" + str(git_cru.raiz_verificavel(sys.argv[1])))
    except git_cru.SemRepositorio:
        print("SEMREPO")
    except git_cru.GitCruErro as exc:
        print("NAOVERIF:" + str(exc))
""")


def _descoberta(raiz):
    proc = subprocess.run([sys.executable, "-c", _DESCOBERTA_CODIGO.format(tools=TOOLS), raiz],
                          capture_output=True, text=True, timeout=TIMEOUT)
    assert proc.returncode == 0, proc.stderr[-300:]
    return proc.stdout.strip()


def _cenario_git_cru_descoberta(caixa):
    # C1: pasta .git valida, e gitfile valido (gitdir dentro da worktree), verificam.
    r = _repo(caixa, "c1")
    assert _descoberta(r).startswith("OK:"), _descoberta(r)
    wt = os.path.join(caixa, "gf")
    os.makedirs(wt)
    _git(wt, "init", "-q")
    os.rename(os.path.join(wt, ".git"), os.path.join(wt, "gd"))
    with open(os.path.join(wt, ".git"), "w", encoding="utf-8") as fh:
        fh.write("gitdir: gd\n")
    assert _descoberta(wt).startswith("OK:"), _descoberta(wt)

    # A1: .git symlink para repo de fora: nao verificavel, nunca SemRepositorio.
    fora = _repo(caixa, "fora-link")
    r = os.path.join(caixa, "link")
    os.makedirs(r)
    os.symlink(os.path.join(fora, ".git"), os.path.join(r, ".git"))
    out = _descoberta(r)
    assert out.startswith("NAOVERIF:"), out

    # A5: .git como FIFO: nao trava, nao verificavel.
    r = os.path.join(caixa, "fifo")
    os.makedirs(r)
    if hasattr(os, "mkfifo"):  # sem FIFO no NTFS: caso pulado nominalmente (SEC-ES1 7.2)
        os.mkfifo(os.path.join(r, ".git"))
        out = _descoberta(r)
        assert out.startswith("NAOVERIF:"), out

    # gitfile sem espaco apos o prefixo: nao verificavel.
    r = os.path.join(caixa, "sem-espaco")
    os.makedirs(r)
    _git(r, "init", "-q")
    os.rename(os.path.join(r, ".git"), os.path.join(r, "gd"))
    with open(os.path.join(r, ".git"), "w", encoding="utf-8") as fh:
        fh.write("gitdir:gd\n")
    out = _descoberta(r)
    assert out.startswith("NAOVERIF:"), out


_INDICE_CODIGO = textwrap.dedent("""
    import sys
    sys.path.insert(0, {tools!r})
    import git_cru
    try:
        print("OK:" + str(len(git_cru.entradas_indice(sys.argv[1]))))
    except git_cru.SemRepositorio:
        print("SEMREPO")
    except git_cru.GitCruErro as exc:
        print("NAOVERIF:" + str(exc))
""")


def _indice(raiz, env_extra=None):
    env = dict(os.environ)
    env.update(env_extra or {})
    proc = subprocess.run([sys.executable, "-c", _INDICE_CODIGO.format(tools=TOOLS), raiz],
                          capture_output=True, text=True, timeout=TIMEOUT, env=env)
    assert proc.returncode == 0, proc.stderr[-300:]
    return proc.stdout.strip()


def _cenario_git_cru_sombra(caixa):
    # C1: index regular na raiz do gitdir: lido pela porta e aceito.
    r = _repo(caixa, "c1")
    assert _indice(r).startswith("OK:"), _indice(r)
    gd = os.path.join(r, ".git")

    # A1: index que e symlink para arquivo de fora: nao verificavel.
    fora = os.path.join(caixa, "fora-index")
    with open(os.path.join(gd, "index"), "rb") as src, open(fora, "wb") as fh:
        fh.write(src.read())
    r = _repo(caixa, "link")
    gd = os.path.join(r, ".git")
    os.remove(os.path.join(gd, "index"))
    os.symlink(fora, os.path.join(gd, "index"))
    out = _indice(r)
    assert out.startswith("NAOVERIF:"), out

    # A5: index que e FIFO: nao trava, nao verificavel.
    r = _repo(caixa, "fifo")
    gd = os.path.join(r, ".git")
    os.remove(os.path.join(gd, "index"))
    if hasattr(os, "mkfifo"):  # sem FIFO no NTFS: caso pulado nominalmente (SEC-ES1 7.2)
        os.mkfifo(os.path.join(gd, "index"))
        out = _indice(r)
        assert out.startswith("NAOVERIF:"), out

    # A10: GIT_INDEX_FILE com nome fora de index, index.lock, next-index-N.lock.
    r = _repo(caixa, "nome")
    gd = os.path.join(r, ".git")
    with open(os.path.join(gd, "index"), "rb") as src, \
            open(os.path.join(gd, "outro.idx"), "wb") as fh:
        fh.write(src.read())
    out = _indice(r, {"GIT_INDEX_FILE": os.path.join(gd, "outro.idx")})
    assert out.startswith("NAOVERIF:"), out


def _cenario_git_cru_entradas(caixa):
    # C1: repo normal (objects/ pasta real, sem grafts): entradas verificam.
    r = _repo(caixa, "c1")
    assert _indice(r).startswith("OK:"), _indice(r)

    # A1: objects/ e link para pasta de fora: nao verificavel (CVE-2024-32021).
    fora = os.path.join(caixa, "fora-objs")
    os.mkdir(fora)
    r = _repo(caixa, "link-objs")
    gd = os.path.join(r, ".git")
    shutil.rmtree(os.path.join(gd, "objects"))
    os.symlink(fora, os.path.join(gd, "objects"))
    out = _indice(r)
    assert out.startswith("NAOVERIF:"), out

    # A2: info/grafts presente (mesmo vazio): nao verificavel, nunca aberto.
    r = _repo(caixa, "grafts")
    gd = os.path.join(r, ".git")
    os.makedirs(os.path.join(gd, "info"), exist_ok=True)
    with open(os.path.join(gd, "info", "grafts"), "w", encoding="utf-8") as fh:
        fh.write("")
    out = _indice(r)
    assert out.startswith("NAOVERIF:"), out

    # A3: objects/ ausente: nunca vira varredura vazia (fail-open).
    r = _repo(caixa, "sem-objects")
    shutil.rmtree(os.path.join(r, ".git", "objects"))
    out = _indice(r)
    assert out.startswith("NAOVERIF:"), out


CENARIOS = {
    "chk21": _cenario_chk21,
    "no_mdash": _cenario_no_mdash,
    "no_mdash_staged": _cenario_no_mdash_staged,
    "git_cru_descoberta": _cenario_git_cru_descoberta,
    "git_cru_sombra": _cenario_git_cru_sombra,
    "git_cru_entradas": _cenario_git_cru_entradas,
}

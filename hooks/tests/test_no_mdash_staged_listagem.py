"""
test_no_mdash_staged_listagem.py: the pre-commit gate no_mdash_staged.py reports the
staged files it leaves outside the gate (the excluded list), and keeps the default
behavior when there is no opt-in file (.no_mdash.json at the repo root).

Black-box, in temporary git repositories (tmp_path) with a throwaway HOME and an empty
global git config, so the user's core.hooksPath and identity cannot leak in. The
repository and file names avoid the substring "no_mdash": it exempts a file from the rule.

Runs under pytest with the other hook tests (hooks/tests).
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

_AQUI = Path(__file__).resolve().parent
RAIZ_PLUGIN = _AQUI.parent.parent
STAGED = RAIZ_PLUGIN / "skills" / "tab_pendencias" / "tools" / "hooks" / "no_mdash_staged.py"
EM = "\u2014"
ARQ_OPTIN = ".no_mdash.json"


@pytest.fixture
def ambiente(tmp_path):
    """HOME and global git config throwaway: nothing from the machine reaches the gate."""
    home = tmp_path / "home"
    home.mkdir()
    config_vazia = tmp_path / "gitconfig-vazio"
    config_vazia.write_text("", encoding="utf-8")
    # No Windows o tab_pendencias so aceita pastas de estado dentro do perfil
    # (USERPROFILE); sem ele o gate recusa a sombra (SEC-ES1, modo). O perfil
    # do teste e o tmp_path, nunca o do runner.
    local = home / "AppData" / "Local"
    local.mkdir(parents=True)
    ambiente = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(home),
        "USERPROFILE": str(home),
        "LOCALAPPDATA": str(local),
        "TEMP": str(local),
        "TMP": str(local),
        "GIT_CONFIG_GLOBAL": str(config_vazia),
        "GIT_CONFIG_NOSYSTEM": "1",
        "PYTHONUTF8": "1",
    }
    if os.environ.get("SYSTEMROOT"):
        ambiente["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return ambiente


def _repo(tmp_path, ambiente, optin=None):
    raiz = tmp_path / "repo"
    raiz.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(raiz)], check=True,
                   env=ambiente, capture_output=True)
    if optin is not None:
        (raiz / ARQ_OPTIN).write_text(optin, encoding="utf-8")
    return raiz


def _staged(raiz, ambiente, arquivos):
    """Writes and stages {rel: texto}, then runs the gate in the repository."""
    for rel, texto in arquivos.items():
        caminho = raiz / rel
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(texto, encoding="utf-8")
    subprocess.run(["git", "-C", str(raiz), "add", "--", *arquivos],
                   check=True, env=ambiente, capture_output=True)
    p = subprocess.run(
        [sys.executable, str(STAGED)], cwd=str(raiz), env=ambiente,
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    # Diagnostico: o stderr do gate vai para a saida capturada do pytest, que
    # aparece no log do CI quando o teste falha (ex.: recusa de estado no Windows).
    print(p.stderr, file=sys.stderr)
    return p.returncode, p.stdout, p.stderr


def test_arquivo_na_lista_e_analisado(tmp_path, ambiente):
    raiz = _repo(tmp_path, ambiente, '{"publico": ["docs/api.md"]}')
    rc, saida, erro = _staged(raiz, ambiente, {"docs/api.md": "Regra " + EM + " explicada.\n"})
    assert rc == 1, "a file in the opt-in list must be scanned and rejected"
    assert "encontrados=1 analisados=1 falharam=0" in saida
    assert "docs/api.md" in erro
    assert "outside the gate" not in saida, "a scanned file is not listed as outside"


def test_arquivo_fora_da_lista_fica_fora_do_gate(tmp_path, ambiente):
    raiz = _repo(tmp_path, ambiente, '{"publico": ["docs/api.md"]}')
    rc, saida, erro = _staged(raiz, ambiente, {"docs/outro.md": "Regra " + EM + " explicada.\n"})
    assert rc == 0
    assert "encontrados=0 analisados=0 falharam=0" in saida, "a file outside the list is not scanned"
    assert "files outside the gate (not scanned):" in saida
    linhas = [linha for linha in saida.splitlines() if linha.startswith("  docs/outro.md: ")]
    assert linhas, "the file outside the list is reported with a reason"
    assert linhas[0].split(": ", 1)[1].strip(), "the reason is not empty"
    assert "Commit blocked" not in erro
    assert EM not in saida, "the listing never prints file content"
    assert EM not in erro, "nothing is printed from the file on stderr either"


def test_listagem_nao_imprime_conteudo_de_arquivo_excluido(tmp_path, ambiente):
    # The excluded file carries a dash and a secret-like token: neither may reach stdout.
    raiz = _repo(tmp_path, ambiente, None)
    rc, saida, erro = _staged(
        raiz, ambiente, {"src/app.py": "TOKEN = 'abc123' # regra " + EM + "\n"})
    assert rc == 0
    assert EM not in saida and "abc123" not in saida
    assert EM not in erro and "abc123" not in erro


def test_listagem_trunca_em_20_linhas_com_mais_n(tmp_path, ambiente):
    raiz = _repo(tmp_path, ambiente, None)
    arquivos = {f"docs/nota-{i:02d}.md": "texto\n" for i in range(21)}
    rc, saida, _ = _staged(raiz, ambiente, arquivos)
    assert rc == 0
    linhas = [linha for linha in saida.splitlines() if linha.startswith("  docs/nota-")]
    assert len(linhas) == 20, "exactly 20 excluded files are listed"
    assert "  +1 file(s) outside the list" in saida, "the rest is summarized as +N"
    assert "encontrados=0 analisados=0 falharam=0" in saida


def test_listagem_oculta_quando_algum_arquivo_e_analisado(tmp_path, ambiente):
    # Documented choice: the listing shows only when nothing was scanned.
    raiz = _repo(tmp_path, ambiente, '{"publico": ["docs/api.md"]}')
    rc, saida, _ = _staged(raiz, ambiente, {
        "docs/api.md": "Regra " + EM + " explicada.\n",
        "src/app.py": "x = 1\n",
    })
    assert rc == 1
    assert "encontrados=1 analisados=1 falharam=0" in saida
    assert "outside the gate" not in saida, "with a scanned file the excluded list is hidden"


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Windows forbids a newline in file names (I18N-227-OPT)",
)
def test_caminho_com_quebra_de_linha_e_escapado(tmp_path, ambiente):
    # A newline in a file name must not forge a line of the listing.
    raiz = _repo(tmp_path, ambiente, None)
    rel = "docs/ruim\nFORJADO.md"
    rc, saida, _ = _staged(raiz, ambiente, {rel: "texto\n"})
    assert rc == 0
    assert not any(linha.startswith("FORJADO.md") for linha in saida.splitlines()), \
        "a newline in the path cannot start a forged line"
    assert "docs/ruim\\nFORJADO.md: " in saida, "the newline is shown escaped as \\n"


def test_arquivo_excluido_e_pulado_e_listado(tmp_path, ambiente):
    # Code never becomes public, even when the opt-in names it: it is excluded.
    raiz = _repo(tmp_path, ambiente, '{"publico": ["src/app.py"]}')
    rc, saida, erro = _staged(raiz, ambiente, {"src/app.py": "x = 1  # regra " + EM + "\n"})
    assert rc == 0
    assert "encontrados=0 analisados=0 falharam=0" in saida
    assert "src/app.py: extensao" in saida, "the excluded file is listed with its reason"
    assert "Commit blocked" not in erro


def test_sem_arquivo_de_optin_mantem_comportamento_atual(tmp_path, ambiente):
    # Documented choice: with no .no_mdash.json the default rule applies, as before the
    # listing existed. Same exit code, same candidates, same counter line; the listing
    # is additive (stdout only) and there is no warning on stderr.
    raiz = _repo(tmp_path, ambiente, None)
    rc_html, saida_html, erro_html = _staged(
        raiz, ambiente, {"public_html/index.html": "<p>Passo " + EM + " um</p>\n"})
    assert rc_html == 1, "public HTML stays rejected without an opt-in"
    assert "encontrados=1 analisados=1 falharam=0" in saida_html
    assert ARQ_OPTIN not in erro_html, "no warning when the file does not exist"

    raiz2 = _repo(tmp_path / "segundo", ambiente, None)
    rc_md, saida_md, erro_md = _staged(
        raiz2, ambiente, {"docs/guia/intro.md": "Passo " + EM + " um.\n"})
    assert rc_md == 0, "md outside the public folders passes without an opt-in"
    assert "encontrados=0 analisados=0 falharam=0" in saida_md
    assert ARQ_OPTIN not in erro_md

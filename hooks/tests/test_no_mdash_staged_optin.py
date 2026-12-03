#!/usr/bin/env python3
"""
test_no_mdash_staged_optin.py: per-project opt-in (ARQUIVO_OPTIN, .no_mdash.json
at the repo root) applied by the pre-commit gate no_mdash_staged.py.

Black-box: each test builds a temporary git repository in the system temp dir, stages
files and runs the gate through subprocess, then checks the exit code.
The repository prefix is "optin-projeto-" on purpose: the name "no_mdash"
in the path would exempt the file from the rule and give a false green.

Runs under pytest with the other hook tests (hooks/tests), or with
`python3 -I` plus unittest. The twin lives in skills/tab_pendencias/tools/hooks.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

_AQUI = os.path.dirname(os.path.abspath(__file__))
_TWIN_DIR = os.path.normpath(
    os.path.join(_AQUI, "..", "..", "skills", "tab_pendencias", "tools", "hooks")
)
STAGED = os.path.join(_TWIN_DIR, "no_mdash_staged.py")
EM = "\u2014"
ARQ_OPTIN = ".no_mdash.json"

# Canon from before the opt-in: one-argument is_user_facing, no carregar_optin.
CANON_ANTIGO = '''
EM_DASH = "\\u2014"
EN_DASH = "\\u2013"


def strip_urls(s):
    return s


def is_user_facing(file_path):
    return file_path.endswith(".html")
'''


class TestOptInStaged(unittest.TestCase):
    def setUp(self):
        self.criados = []

    def tearDown(self):
        for d in self.criados:
            shutil.rmtree(d, ignore_errors=True)

    def novo_repo(self, optin=None):
        raiz = tempfile.mkdtemp(prefix="optin-projeto-", dir=tempfile.gettempdir())
        self.criados.append(raiz)
        subprocess.run(["git", "init", "-q", raiz], check=True, capture_output=True)
        if optin is not None:
            with open(os.path.join(raiz, ARQ_OPTIN), "w", encoding="utf-8") as f:
                f.write(optin)
        self.raiz = raiz

    def staged(self, arquivos, script=STAGED):
        """Writes and stages {rel: texto}, then runs the pre-commit gate."""
        for rel, texto in arquivos.items():
            caminho = os.path.join(self.raiz, rel)
            os.makedirs(os.path.dirname(caminho), exist_ok=True)
            with open(caminho, "w", encoding="utf-8") as f:
                f.write(texto)
        subprocess.run(["git", "-C", self.raiz, "add", "--", *arquivos],
                       check=True, capture_output=True)
        p = subprocess.run(
            [sys.executable, script], cwd=self.raiz,
            capture_output=True, encoding="utf-8", errors="replace", timeout=60,
        )
        return p.returncode, p.stdout, p.stderr

    def test_listed_exact_file_is_rejected(self):
        self.novo_repo('{"publico": ["docs/api-conventions.md"]}')
        rc, _, _ = self.staged({"docs/api-conventions.md": "Rule " + EM + " explained.\n"})
        self.assertEqual(rc, 1, "a file listed in the opt-in must be rejected")

    def test_unlisted_file_passes_with_optin_present(self):
        self.novo_repo('{"publico": ["docs/api-conventions.md"]}')
        rc, _, _ = self.staged({"docs/outro.md": "Rule " + EM + " explained.\n"})
        self.assertEqual(rc, 0)

    def test_listed_folder_marks_content(self):
        self.novo_repo('{"publico": ["docs/guia/"]}')
        rc, _, _ = self.staged({"docs/guia/intro.md": "Step " + EM + " one.\n"})
        self.assertEqual(rc, 1, "a folder entry with a trailing slash must mark its content")

    def test_folder_entry_does_not_match_similar_name(self):
        self.novo_repo('{"publico": ["docs/guia/"]}')
        texto = "Step " + EM + " one.\n"
        for rel in ("docs/guia.md", "docs/guiaextra/x.md"):
            with self.subTest(arquivo=rel):
                rc, _, _ = self.staged({rel: texto})
                self.assertEqual(rc, 0)
                subprocess.run(["git", "-C", self.raiz, "rm", "--cached", "-q", "--", rel],
                               check=True, capture_output=True)

    def test_code_never_becomes_public(self):
        self.novo_repo('{"publico": ["src/app.py"]}')
        rc, _, _ = self.staged({"src/app.py": "x = 1  # rule " + EM + " here\n"})
        self.assertEqual(rc, 0, "code never becomes public through the opt-in")

    def test_without_optin_file_behavior_is_unchanged(self):
        self.novo_repo(None)
        rc_html, _, _ = self.staged({"public_html/index.html": "<p>Step " + EM + " one</p>\n"})
        self.assertEqual(rc_html, 1, "public HTML stays rejected without an opt-in")
        self.novo_repo(None)
        rc_md, _, _ = self.staged({"docs/guia/intro.md": "Step " + EM + " one.\n"})
        self.assertEqual(rc_md, 0, "md outside public folders still passes without an opt-in")

    def test_invalid_optin_follows_default_and_warns(self):
        self.novo_repo("{not json")
        rc, _, err = self.staged({"docs/guia/intro.md": "Step " + EM + " one.\n"})
        self.assertEqual(rc, 0, "an invalid opt-in follows the default rule")
        self.assertIn(ARQ_OPTIN, err, "the warning must name the file")

    def test_optin_entry_with_dotdot_is_refused_and_warns(self):
        self.novo_repo('{"publico": ["../docs/guia.md"]}')
        rc, _, err = self.staged({"docs/guia.md": "Step " + EM + " one.\n"})
        self.assertEqual(rc, 0, "an entry with '..' is refused, the default rule applies")
        self.assertIn(ARQ_OPTIN, err)

    def test_old_canon_without_optin_keeps_one_argument_call(self):
        # Red-first: an old canon with no file must behave exactly as be779d2.
        base = tempfile.mkdtemp(prefix="optin-canon-antigo-", dir=tempfile.gettempdir())
        self.criados.append(base)
        os.makedirs(os.path.join(base, "hooks"))
        script = os.path.join(base, "hooks", "no_mdash_staged.py")
        shutil.copy(STAGED, script)
        # SEC-CF1: o hook importa o gate git_cru, que vive um nivel acima
        shutil.copy(os.path.join(os.path.dirname(_TWIN_DIR), "git_cru.py"),
                    os.path.join(base, "git_cru.py"))
        # SEC-ES1: o gate e o canon importam a E/S confinada, da mesma pasta tools/
        for nome in ("es_confinada.py", "es_confinada_win.py"):
            shutil.copy(os.path.join(os.path.dirname(_TWIN_DIR), nome), os.path.join(base, nome))
        with open(os.path.join(base, "hooks", "no_mdash.py"), "w", encoding="utf-8") as f:
            f.write(CANON_ANTIGO)
        self.novo_repo(None)
        rc_md, _, _ = self.staged({"docs/nota.md": "Step " + EM + " one.\n"}, script)
        self.assertEqual(rc_md, 0, "old canon: non-public file passes, no TypeError")
        self.novo_repo(None)
        rc_html, _, _ = self.staged({"public.html": "<p>Step " + EM + " one</p>\n"}, script)
        self.assertEqual(rc_html, 1, "old canon: public HTML is still rejected")

    def test_old_canon_with_optin_file_fails_closed(self):
        base = tempfile.mkdtemp(prefix="optin-canon-antigo-", dir=tempfile.gettempdir())
        self.criados.append(base)
        os.makedirs(os.path.join(base, "hooks"))
        script = os.path.join(base, "hooks", "no_mdash_staged.py")
        shutil.copy(STAGED, script)
        # SEC-CF1: o hook importa o gate git_cru, que vive um nivel acima
        shutil.copy(os.path.join(os.path.dirname(_TWIN_DIR), "git_cru.py"),
                    os.path.join(base, "git_cru.py"))
        # SEC-ES1: o gate e o canon importam a E/S confinada, da mesma pasta tools/
        for nome in ("es_confinada.py", "es_confinada_win.py"):
            shutil.copy(os.path.join(os.path.dirname(_TWIN_DIR), nome), os.path.join(base, nome))
        with open(os.path.join(base, "hooks", "no_mdash.py"), "w", encoding="utf-8") as f:
            f.write(CANON_ANTIGO)
        self.novo_repo('{"publico": ["docs/nota.md"]}')
        rc, _, err = self.staged({"docs/nota.md": "Step " + EM + " one.\n"}, script)
        self.assertEqual(rc, 1, "old canon with an opt-in file must fail closed")
        self.assertIn("carregar_optin", err)


if __name__ == "__main__":
    unittest.main()

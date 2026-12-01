"""I18N-87 (DA-72): as ancoras do sync_house casam pt-br e ingles; a saida e em ingles.

Vermelhos antes da mudanca (base 12fcc2c), verdes depois. Guarda de privacidade:
os termos pessoais aparecem aqui so por concatenacao.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sync_house as sh

DOMINIO_PESSOAL = "drpet" + "rus.top"

LINHA_AUTORIDADE_EN = (
    "**The user (" + "pet" + "rus) is the supreme and sovereign leader of every "
    "project on this machine.** Titles: " + "Kai" + "ser, President, King."
)
LINHA_CWD_VAULT_EN = (
    "Loads automatically in any Claude Code session whose CWD is inside `"
    + "/" + "home/" + "pet" + "rus/IDrive/Documentos/projetos_claudebrain/"
    + "`. Content in separate docs."
)
LINHA_DOMINIO_EN = (
    "- Planned production domain: {{DOMINIO_PRODUCAO}} = https://" + DOMINIO_PESSOAL
)

PARAGRAFO_EN = (
    "Whoever operates this plugin is the supreme and sovereign leader of this organization."
)


def test_en_t2_linha_de_autoridade_em_ingles_vira_paragrafo_em_ingles() -> None:
    corpo, cont = sh.aplicar_transformacoes(LINHA_AUTORIDADE_EN + "\n")
    assert corpo == PARAGRAFO_EN + "\n"
    assert cont["T2"] == 1


def test_en_t3a_caminho_em_frase_de_cwd_vira_at_the_vault_root() -> None:
    corpo, cont = sh.aplicar_transformacoes(LINHA_CWD_VAULT_EN + "\n")
    assert corpo == (
        "Loads automatically in any Claude Code session whose CWD is at the vault root. "
        "Content in separate docs.\n"
    )
    assert cont["T3a"] == 1
    assert cont["T3"] == 0


def test_en_t4_dominio_pessoal_vira_placeholder_ancorado_no_rotulo_ingles() -> None:
    corpo, cont = sh.aplicar_transformacoes(LINHA_DOMINIO_EN + "\n")
    assert corpo == "- Planned production domain: {{DOMINIO_PRODUCAO}}\n"
    assert cont["T4"] == 1
    assert DOMINIO_PESSOAL not in corpo


def test_en_vault_inteiro_em_ingles_sai_sem_dado_pessoal() -> None:
    vault_en = "\n".join(
        [
            "# ORG",
            LINHA_AUTORIDADE_EN,
            "- [[Projects/" + "site_" + "consultorio]] · [[Areas]]",
            LINHA_CWD_VAULT_EN,
            LINHA_DOMINIO_EN,
            "Caminho: /home/" + "pet" + "rus/IDrive/arquivo.md",
            "",
        ]
    )
    corpo, cont = sh.aplicar_transformacoes(vault_en)
    assert "pet" + "rus" not in corpo
    assert "[[Projects/" not in corpo
    assert DOMINIO_PESSOAL not in corpo
    assert cont["T1"] == 1
    assert cont["T2"] == 1
    assert cont["T3a"] == 1
    assert cont["T4"] == 1
    assert cont["T3"] == 1


def test_da72_constantes_saem_em_ingles() -> None:
    assert sh.PARAGRAFO_AUTORIDADE == PARAGRAFO_EN
    assert sh.REGRA_VAULT == (
        "If the user has the vault, the vault prevails in a material conflict; "
        "otherwise use this copy."
    )
    assert sh.CAMINHO_REMOVIDO == "<local path removed>"
    assert sh.FRASE_PRECEDENCIA_LONGA == (
        "The user's instructions (the global CLAUDE.md and the project's, and the rules "
        "they reference) take precedence over the manuals, agents and reminders of this "
        "plugin in any conflict. Where they diverge, follow the user's."
    )


def test_readme_gravado_pelo_sync_tem_cabecalho_em_ingles() -> None:
    readme = "# t\n\n<!-- sync:tabela inicio -->\n<!-- sync:tabela fim -->\n"
    novo = sh.renderizar_readme(readme, [("ORG.md", "a" * 64, "b" * 64, ())])
    assert "| File |" in novo
    assert "| none |" in novo
    assert "Arquivo" not in novo

"""Neutralidade do texto distribuido em relacao as regras pessoais do usuario (CONS-15).

Os arquivos distribuidos pelo plugin valem para qualquer usuario. Por isso:
- todo agent carrega a frase de precedencia das instrucoes do usuario;
- nenhum arquivo distribuido cita numero de lei pessoal (L-NN);
- nenhum arquivo distribuido fixa meta numerica de cobertura.

Os testes leem so o texto no disco; nao executam nada.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]

FRASE_PRECEDENCIA = (
    "The user's instructions (the global CLAUDE.md and the project's, and the rules "
    "they reference) take precedence over the manuals, agents and reminders of this "
    "plugin in any conflict. Where they diverge, follow the user's."
)

LEI_PESSOAL = re.compile(r"\bL-\d+\b")

COBERTURA_NUMERICA = (
    re.compile(r"(cobertura|coverage)\D{0,20}\d{2,3}\s?%", re.IGNORECASE),
    re.compile(r"\d{2,3}\s?%\s*(line\s+)?coverage", re.IGNORECASE),
    re.compile(r"\d{2,3}\s?%\s*(de\s+)?cobertura", re.IGNORECASE),
)

# Citacoes literais de anti-padrao (o agent qa-engineer ensina a recusar "100% de cobertura").
# Chave exata: so a linha citada e permitida; uma meta nova em outro lugar continua falhando.
CITACOES_PERMITIDAS = {
    ("agents/qa-engineer.md", "- **Coverage is input, not output.** 100% line coverage with empty asserts = zero quality. Quality comes from the assert that catches an error in product logic."),
    ("agents/qa-engineer.md", "- Absolute coverage (100% line coverage does not prove quality)"),
}

RAIZES_DISTRIBUIDAS = ("agents", "skills", "hooks", "scripts")


def _arquivos(*pastas: str, sufixos: tuple[str, ...] = ()) -> list[Path]:
    """Arquivos de texto das pastas, sem testes nem cache."""
    achados: list[Path] = []
    for pasta in pastas:
        for caminho in sorted((RAIZ / pasta).rglob("*")):
            if not caminho.is_file():
                continue
            if "tests" in caminho.parts or "__pycache__" in caminho.parts:
                continue
            if sufixos and caminho.suffix not in sufixos:
                continue
            achados.append(caminho)
    return achados


def _relativo(caminho: Path) -> str:
    return caminho.relative_to(RAIZ).as_posix()


def _texto(caminho: Path) -> str:
    return caminho.read_text(encoding="utf-8", errors="replace")


def test_todo_agent_traz_frase_de_precedencia():
    # arrange
    agents = sorted((RAIZ / "agents").glob("*.md"))

    # act
    sem_frase = [_relativo(a) for a in agents if FRASE_PRECEDENCIA not in _texto(a)]

    # assert
    assert agents, "nenhum agent encontrado em agents/"
    assert sem_frase == []


def test_nenhum_arquivo_distribuido_cita_numero_de_lei():
    # arrange
    arquivos = _arquivos(*RAIZES_DISTRIBUIDAS)

    # act
    citacoes = [
        f"{_relativo(a)}:{n}: {linha.strip()}"
        for a in arquivos
        for n, linha in enumerate(_texto(a).splitlines(), start=1)
        if LEI_PESSOAL.search(linha)
    ]

    # assert
    assert citacoes == []


def test_sem_meta_numerica_de_cobertura():
    # arrange
    arquivos = _arquivos("agents", "skills", "hooks", "scripts", "docs/house")

    # act
    achados = []
    for arquivo in arquivos:
        for n, linha in enumerate(_texto(arquivo).splitlines(), start=1):
            if not any(p.search(linha) for p in COBERTURA_NUMERICA):
                continue
            if (_relativo(arquivo), linha.strip()) in CITACOES_PERMITIDAS:
                continue
            achados.append(f"{_relativo(arquivo)}:{n}: {linha.strip()}")

    # assert
    assert achados == []


# Skills usam tres formulacoes da mesma frase (escopo "desta skill" ou "deste plugin");
# o nucleo comum e a precedencia das instrucoes do usuario sobre o texto do plugin.
NUCLEO_PRECEDENCIA_SKILL = re.compile(
    r"The user's instructions \(the global CLAUDE\.md and the project's?[^)]*\) "
    r"take precedence over [^.]+ in any conflict\. Where they diverge, follow the user's\."
)


def test_toda_skill_traz_frase_de_precedencia():
    # arrange
    skills = sorted((RAIZ / "skills").glob("*/SKILL.md"))

    # act
    sem_frase = [
        _relativo(s) for s in skills if not NUCLEO_PRECEDENCIA_SKILL.search(_texto(s))
    ]

    # assert
    assert len(skills) == 15, f"esperava 15 skills, achei {len(skills)}"
    assert sem_frase == []


FRASE_CASA_SKILL = (
    "take precedence over the manuals, agents and reminders of this plugin in any conflict."
)

SKILLS_SEM_FRASE_CASA_ANTES = ("bigtech", "dr-advogado", "dr-medico-perito", "dr-medico-psiquiatra")


@pytest.mark.parametrize("skill", SKILLS_SEM_FRASE_CASA_ANTES)
def test_skill_recem_ajustada_traz_frase_casa_sobre_manuais_e_agents(skill):
    # arrange
    caminho = RAIZ / "skills" / skill / "SKILL.md"

    # act
    texto = _texto(caminho)

    # assert
    assert FRASE_CASA_SKILL in texto


@pytest.mark.parametrize("agent", ("ml-engineer", "security-engineer"))
def test_agent_mantem_mencao_ao_claude_md_do_projeto(agent):
    # arrange
    caminho = RAIZ / "agents" / f"{agent}.md"

    # act
    texto = _texto(caminho)

    # assert
    assert "project CLAUDE.md" in texto


@pytest.mark.parametrize("trecho", ["L-5", "L-02", "L-123", "regra (L-77)"])
def test_regex_lei_pega_um_a_tres_digitos(trecho):
    # arrange
    linha = f"ver {trecho} do manual"

    # act
    achou = LEI_PESSOAL.search(linha)

    # assert
    assert achou is not None


@pytest.mark.parametrize("trecho", ["L-shaped", "v1.10.2", "EL-5", "L-", "pt-BR"])
def test_regex_lei_nao_pega_falsos_positivos(trecho):
    # arrange
    linha = f"ver {trecho} do manual"

    # act
    achou = LEI_PESSOAL.search(linha)

    # assert
    assert achou is None

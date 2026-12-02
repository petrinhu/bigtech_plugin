"""Nomes privados no sync_house (DA-87): regra hibrida R1/R2 e portao R3.

Fonte dos termos:
  - automaticos: pastas de 1o nivel, nao ocultas, de <vault>/Projects e <vault>/Areas
  - privados: ~/.config/bigtech/termos_privados.txt (uma linha por termo)
  - publicos: ~/.config/bigtech/termos_publicos.txt (nomes que o lider classificou como publicos)

Todos os testes usam vault falso em tmp_path e HOME descartavel. Nomes aqui sao ficticios.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sync_house as sh

CHAVE = b"\x02" * 32
MARCA = "{{PROJETO_PRIVADO}}"


@pytest.fixture(autouse=True)
def _home_descartavel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home_descartavel"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("BIGTECH_VAULT", raising=False)
    return home


def _config(home: Path, privados: str | None = None, publicos: str | None = None) -> None:
    pasta = home / ".config" / "bigtech"
    pasta.mkdir(parents=True, exist_ok=True)
    if privados is not None:
        (pasta / "termos_privados.txt").write_text(privados, encoding="utf-8")
    if publicos is not None:
        (pasta / "termos_publicos.txt").write_text(publicos, encoding="utf-8")


def _chave(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    arq = tmp_path / "sync_house.key"
    arq.write_text(CHAVE.hex() + "\n", encoding="utf-8")
    arq.chmod(0o600)
    monkeypatch.setenv("BIGTECH_SYNC_KEY_FILE", str(arq))


def _vault(
    tmp_path: Path,
    texto: str = "Texto limpo.\n",
    pastas_projects: tuple[str, ...] = (),
    pastas_areas: tuple[str, ...] = (),
) -> Path:
    vault = tmp_path / "vault"
    for nome in pastas_projects:
        (vault / "Projects" / nome).mkdir(parents=True, exist_ok=True)
    for nome in pastas_areas:
        (vault / "Areas" / nome).mkdir(parents=True, exist_ok=True)
    vault.mkdir(exist_ok=True)
    for manual in sh.MANUAIS:
        (vault / f"{manual}.md").write_text(texto, encoding="utf-8")
    return vault


def _house(tmp_path: Path) -> Path:
    house = tmp_path / "house"
    house.mkdir()
    readme = "# docs/house\n\n<!-- sync:tabela inicio -->\n<!-- sync:tabela fim -->\n"
    (house / "README.md").write_text(readme, encoding="utf-8")
    return house


# ---------------------------------------------------------------------------
# R1: caminho (Projects/, Areas/, ~/) com nome de pasta ou termo da lista
# ---------------------------------------------------------------------------


def test_r1_troca_nome_de_pasta_em_caminho_projects_areas_e_home() -> None:
    termos = sh.Termos(automaticos=frozenset({"projeto_alfa", "area_beta"}))
    texto = "Veja Projects/projeto_alfa/notas e Areas/area_beta.\nLocal: ~/projeto_alfa/x/ fim."
    novo, _ = sh.aplicar_nomes(texto, termos)
    assert novo == (
        f"Veja {MARCA}/notas e {MARCA}.\nLocal: ~/{MARCA}/x/ fim."
    )


def test_r1_troca_wikilink_de_projeto_no_texto_bruto() -> None:
    termos = sh.Termos(automaticos=frozenset({"projeto_alfa"}))
    novo, _ = sh.aplicar_nomes("[[Projects/projeto_alfa]]", termos)
    assert novo == f"[[{MARCA}]]"


def test_r1_nao_toca_pasta_oculta(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    (vault / "Projects" / ".oculto").mkdir(parents=True)
    termos = sh.carregar_termos(vault)
    texto = "Use ~/.oculto/x e Projects/.oculto/y."
    novo, _ = sh.aplicar_nomes(texto, termos)
    assert ".oculto" not in termos.automaticos
    assert novo == texto


def test_projeto_novo_em_caminho_sai_sozinho(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _chave(tmp_path, monkeypatch)
    vault = _vault(
        tmp_path,
        texto="Veja Projects/projeto_alfa/notas aqui.\n",
        pastas_projects=("projeto_alfa",),
    )
    house = _house(tmp_path)
    assert sh.main(["--vault", str(vault), "--house", str(house), "--write"]) == 0
    gerado = (house / "ORG.md").read_text(encoding="utf-8")
    assert "projeto_alfa" not in gerado
    assert MARCA + "/notas" in gerado


# ---------------------------------------------------------------------------
# R2: prosa solta, so termos da lista local, com fronteira de palavra
# ---------------------------------------------------------------------------


def test_r2_troca_termo_da_lista_em_prosa_com_fronteira() -> None:
    termos = sh.Termos(privados=frozenset({"gamma"}))
    novo, _ = sh.aplicar_nomes("O gamma e o gamma-x, mas nao gamma_y.", termos)
    assert novo == f"O {MARCA} e o {MARCA}-x, mas nao {MARCA}_y."


def test_r2_nao_troca_termo_que_e_parte_de_palavra_maior() -> None:
    termos = sh.Termos(privados=frozenset({"gam"}))
    novo, _ = sh.aplicar_nomes("gamma xgam gamx", termos)
    assert novo == "gamma xgam gamx"


def test_r2_trata_underscore_como_separador_nos_dois_lados() -> None:
    termos = sh.Termos(privados=frozenset({"gamma"}))
    novo, _ = sh.aplicar_nomes("gamma_x e x_gamma e x_gamma_y.", termos)
    assert novo == f"{MARCA}_x e x_{MARCA} e x_{MARCA}_y."


def test_portao_trata_underscore_como_separador_nos_dois_lados() -> None:
    termos = sh.Termos(automaticos=frozenset({"beta"}))
    achados = sh.portao_nomes("Veja beta_x e x_beta.\nSem nome aqui: betamax.\n", termos)
    assert achados == [(1, "beta"), (1, "beta")]


# ---------------------------------------------------------------------------
# R3: portao fail-closed para nome de pasta em prosa sem classificacao
# ---------------------------------------------------------------------------


def test_nome_de_pasta_em_prosa_faz_write_falhar_sem_gravar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _chave(tmp_path, monkeypatch)
    vault = _vault(
        tmp_path,
        texto="Linha limpa.\nO projeto_alfa aparece aqui.\n",
        pastas_projects=("projeto_alfa",),
    )
    house = _house(tmp_path)
    readme_antes = (house / "README.md").read_text(encoding="utf-8")

    rc = sh.main(["--vault", str(vault), "--house", str(house), "--write"])

    assert rc != 0
    assert sorted(p.name for p in house.iterdir()) == ["README.md"]
    assert (house / "README.md").read_text(encoding="utf-8") == readme_antes
    assert "ORG.md:2" in capsys.readouterr().err


def test_nome_de_pasta_em_prosa_faz_check_falhar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _chave(tmp_path, monkeypatch)
    vault = _vault(
        tmp_path,
        texto="Linha limpa.\nO projeto_alfa aparece aqui.\n",
        pastas_projects=("projeto_alfa",),
    )
    house = _house(tmp_path)

    rc = sh.main(["--vault", str(vault), "--house", str(house), "--check"])

    assert rc == 2
    assert "ORG.md:2" in capsys.readouterr().err


def test_nome_publico_passa_sem_troca_e_sem_portao(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, _home_descartavel: Path
) -> None:
    _chave(tmp_path, monkeypatch)
    _config(_home_descartavel, publicos="projeto_alfa\n")
    vault = _vault(
        tmp_path,
        texto="Veja projeto_alfa e Projects/projeto_alfa/x.\n",
        pastas_projects=("projeto_alfa",),
    )
    house = _house(tmp_path)

    assert sh.main(["--vault", str(vault), "--house", str(house), "--write"]) == 0
    gerado = (house / "ORG.md").read_text(encoding="utf-8")
    assert "projeto_alfa" in gerado
    assert MARCA not in gerado
    assert sh.main(["--vault", str(vault), "--house", str(house), "--check"]) == 0


def test_termo_em_lista_e_publicos_ao_mesmo_tempo_e_trocado(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, _home_descartavel: Path
) -> None:
    _chave(tmp_path, monkeypatch)
    _config(_home_descartavel, privados="gamma\n", publicos="gamma\n")
    vault = _vault(tmp_path, texto="O gamma aparece.\n")
    house = _house(tmp_path)

    assert sh.main(["--vault", str(vault), "--house", str(house), "--write"]) == 0
    gerado = (house / "ORG.md").read_text(encoding="utf-8")
    assert MARCA in gerado
    assert "gamma" not in gerado


def test_nome_de_3_caracteres_em_prosa_dispara_o_portao(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _chave(tmp_path, monkeypatch)
    vault = _vault(tmp_path, texto="Quem e ana hoje.\n", pastas_areas=("ana",))
    house = _house(tmp_path)

    rc = sh.main(["--vault", str(vault), "--house", str(house), "--write"])

    assert rc != 0
    assert sorted(p.name for p in house.iterdir()) == ["README.md"]
    assert "ORG.md:1" in capsys.readouterr().err

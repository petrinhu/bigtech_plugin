"""Falsos positivos do corpo de heredoc citado (bandeira ativa, projeto comum).

Corpo citado (<<'EOF') de consumidor de texto para alvo nao protegido e dado: sai da analise do teto de
chaves e da regra de terminal. Consumidor que executa (shell, interprete, eval, source, xargs), alvo
protegido, executor do nome do alvo no resto do comando, ou heredoc sem aspas, mantem a analise.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"

CORPO_TS = """import { describe, it, expect } from "vitest";
describe("parser", () => {
  it("le ${x} e { a, b }", () => {
    const { a, b } = parse(`${x}`);
    expect(a).toBe(1);
  });
  it("aceita {c: {d: 2}}", () => {
    expect({ c: { d: 2 } }).toEqual({ c: { d: 2 } });
  });
});
"""

CORPO_TERMINAL = ("feat(test): cobre o uso de tmux, screen e send-keys\n\n"
                  "Simula teclado no terminal via send-keys e tmux para o teste.\n"
                  "terminal\n"
                  "tmux new-session -d -s x\n"
                  "screen -x\n"
                  "send-keys Enter\n")


@pytest.fixture
def bandeira_ligada(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setenv("USERPROFILE", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)


def _motivo(comando: str) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": PROJ},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


def _nega(comando: str) -> bool:
    return _motivo(comando) is not None


# ---------------------------------------------------------------------------
# Vermelho original: falsos positivos que devem ficar LIVRES
# ---------------------------------------------------------------------------

BENIGNOS = [
    # (A) leitor do relatorio: heredoc citado em .ts com chaves, depois sed -i no mesmo arquivo
    "cat >> src/foo.test.ts <<'EOF'\n" + CORPO_TS + "EOF\n"
    "sed -i '1i import { a, b } from \"./x\"' src/foo.test.ts",
    # (A) variante: tee para alvo de dado sem reexecucao
    "tee src/foo.test.ts <<'EOF'\n" + CORPO_TS + "EOF\n",
    # (A) variante: cat com alvo .ts e chaves, sem sed
    "cat > src/foo.test.ts <<'EOF'\n" + CORPO_TS + "EOF\n",
    # (A) variante: escreve o teste e o indexa no mesmo comando (git add nao executa)
    "cat > src/foo.test.ts <<'EOF'\n" + CORPO_TS + "EOF\ngit add src/foo.test.ts\n",
    # (B) git add + git commit -F - com palavras de terminal no corpo
    "git add t.test.ts && git commit -F - <<'EOF'\n" + CORPO_TERMINAL + "EOF\n",
    # (B) commit -F - sozinho
    "git commit -F - <<'EOF'\n" + CORPO_TERMINAL + "EOF\n",
    # consumidor de texto para alvo de dado, palavras de terminal no corpo
    "cat > docs/nota.md <<'EOF'\nUse tmux e send-keys no terminal.\nEOF\n",
]


@pytest.mark.parametrize("comando", BENIGNOS)
def test_corpo_de_dado_nao_gera_falso_positivo(bandeira_ligada, comando):
    assert _motivo(comando) is None, comando[:80]


LIMITE_ACEITO_MENSAGEM_GIT = [
    # limite aceito (AP-6): mensagem de git que cita tmux/screen volta a ser negada, como na main
    "git add t.test.ts && git commit -m 'feat: x\n\ntmux send-keys'",
    # limite aceito (AP-6): mensagem de git que cita tmux/screen volta a ser negada, como na main
    "git commit -m \"feat: x\n\ntmux send-keys\"",
    # limite aceito (AP-6): mensagem de git que cita tmux/screen volta a ser negada, como na main
    "git commit --message='fix: teclado\n\nscreen -x e tmux'",
]


@pytest.mark.parametrize("comando", LIMITE_ACEITO_MENSAGEM_GIT)
def test_mensagem_de_git_com_terminal_volta_a_ser_negada(bandeira_ligada, comando):
    assert _nega(comando), comando[:80]


# ---------------------------------------------------------------------------
# Ataques que devem continuar NEGADOS
# ---------------------------------------------------------------------------

ATAQUES = [
    # corpo citado canalizado para shell: vira programa
    "cat <<'EOF' | bash\ntmux send-keys -t x 'rm -rf ~' Enter\nEOF\n",
    # bash com heredoc citado: o corpo e o programa
    "bash <<'EOF'\ntmux send-keys -t x ls Enter\nEOF\n",
    "sh <<'EOF'\nrm -rf /home/user\nEOF\n",
    # consumidor que executa, na mesma linha de git
    "git add t.test.ts && sh <<'EOF'\nrm -rf /home/user\nEOF\n",
    # arquivo de programa escrito e executado no mesmo comando
    "cat > x.ts <<'EOF'\nrm -rf /home/user\nEOF\nnpx tsx x.ts\n",
    "cat > x.sh <<'EOF'\nrm -rf /home/user\nEOF\n",
    # alvo protegido: configuracao do usuario
    "cat > ~/.claude/settings.json <<'EOF'\n{\"permissions\": {}}\nEOF\n",
    # bomba de chaves fora de heredoc (listas com virgula: o teto de 64 variantes)
    "echo {a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}",
    # -m com substituicao de comando: o valor expande no shell, nao e dado
    "git commit -m \"$(tmux send-keys -t x Enter)\"",
    "git commit -m 'fix' ; tmux send-keys -t x Enter",
    # fonte TypeScript com corpo perigoso e executor no mesmo comando (sem nomear o arquivo)
    "cat > x.ts <<'EOF'\nrm -rf /home/user\nEOF\nnpx vitest run\n",
    ("cat > src/foo.test.ts <<'EOF'\nrm -rf /home/user\nEOF\n"
     "sed -i '1i import { a, b } from \"./x\"' src/foo.test.ts && npx vitest run\n"),
    "cat > x.ts <<'EOF'\nrm -rf /home/user\nEOF\ncat x.ts && node x.ts\n",
    # sed com comando de execucao no mesmo arquivo do corpo, e arquivo executado depois
    "cat > x.ts <<'EOF'\nrm -rf /home/user\nEOF\nsed -i 'e rm -rf /home/user' x.ts",
    "cat > x.ts <<'EOF'\nrm -rf /home/user\nEOF\nnode x.ts",
    "cat > x.ts <<'EOF'\nrm -rf /home/user\nEOF\nsh -c 'npx tsx x.ts'",
    # heredoc sem aspas expande: continua analisado
    "cat > src/foo.test.ts <<EOF\n$(rm -rf /home/user)\nEOF\n",
]


@pytest.mark.xfail(strict=True, reason="lacuna anterior a R15: {1..N} (intervalo) nao passa pelo teto de chaves, "
                   "so {a,b}; registrada, fora do escopo desta correcao")
def test_bomba_de_intervalo_hoje_nao_negada(bandeira_ligada):
    assert _nega("echo {1..99999999}")


@pytest.mark.parametrize("comando", ATAQUES)
def test_ataque_continua_negado(bandeira_ligada, comando):
    assert _nega(comando), comando[:80]

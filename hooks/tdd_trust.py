#!/usr/bin/env python3
"""Aprovacao do usuario para a config de TDD de um repo (CONS hooks F3).

Uso (num terminal interativo, pelo usuario, nunca pelo modelo):
  tdd_trust.py approve [raiz]   aprova a config atual da raiz (padrao: cwd)
  tdd_trust.py revoke [raiz]    remove a aprovacao da raiz
  tdd_trust.py list             lista as raizes aprovadas

A aprovacao e consentimento, nao controle de acesso: impede que um repo
clonado execute algo sozinho, mas nao impede o proprio Claude, que com a
ferramenta Bash pode aprovar (e ja poderia rodar qualquer comando); quem limita
isso e o sistema de permissoes do Claude Code. Ela cobre a config, nao os
scripts que o comando roda (conftest.py, Makefile, package.json).
approve pede TTY e a raiz digitada, contra aprovacao acidental ou por script.
Vale para o hash da config lida; mudou qualquer campo, o hook pede de novo. O
trust store fica fora de qualquer repo, em
~/.claude/state/tdd-guard/trust/trust.json (0600).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import tdd_common as c

USO = "uso: tdd_trust.py {approve [raiz] | revoke [raiz] | list}"


def _raiz(arg):
    """Raiz do projeto a partir do argumento (ou do cwd), pela mesma busca do hook."""
    return c.find_project_root(os.path.realpath(arg or os.getcwd()))


def approve(arg=None, isatty=None, entrada=input) -> int:
    if isatty is None:
        isatty = lambda: sys.stdin.isatty() and sys.stdout.isatty()  # noqa: E731
    if not isatty():
        print("tdd_trust: approve exige um terminal interativo (TTY). Nada foi "
              "gravado. Rode o comando num terminal.", file=sys.stderr)
        return 1
    root = _raiz(arg)
    if root is None:
        print("tdd_trust: nenhum .claude/tdd-guard.json encontrado a partir de "
              f"{c.exibivel(arg or os.getcwd())}.", file=sys.stderr)
        return 1
    raw, cfg, motivo = c.le_config(root)
    if cfg is None:
        print(f"tdd_trust: config invalida ou desativada ({c.exibivel(motivo or 'enabled: false')}).",
              file=sys.stderr)
        return 1
    pedido = cfg.get("timeout_sec", c.TIMEOUT_PADRAO)
    efetivo, _ = c.timeout_efetivo(pedido)
    print("Aprovar a config de TDD deste projeto?")
    print(f"  Raiz:      {c.exibivel(root)}")
    print(f"  Config:    {c.exibivel(os.path.join(root, '.claude', 'tdd-guard.json'))}")
    print("  Executa a cada edicao de producao ou de teste:")
    print(f"    test_command: {c.exibivel(cfg.get('test_command'))}")
    print(f"    fast_command: {c.exibivel(cfg.get('fast_command'))}")
    print(f"  timeout_sec:  {pedido} (efetivo: {efetivo} s)")
    try:
        digitado = entrada("Digite a raiz exatamente como aparece acima para confirmar: ")
    except EOFError:
        digitado = ""
    if digitado.strip() != c.exibivel(root):
        print("tdd_trust: raiz diferente. Nada foi gravado.", file=sys.stderr)
        return 1
    try:
        c.aprova(root, raw)
    except c.StoreInvalido as e:
        print(f"tdd_trust: trust store invalido ({e}): modo, dono ou conteudo "
              "inesperado. Confira o arquivo antes de aprovar.", file=sys.stderr)
        return 1
    print("Aprovado. Os testes deste projeto passam a rodar. Para revogar: "
          f"{c.exibivel(sys.executable)} {c.exibivel(os.path.realpath(__file__))} revoke "
          f"{c.exibivel(root)}")
    return 0


def revoke(arg=None) -> int:
    root = _raiz(arg) or os.path.realpath(arg or os.getcwd())
    try:
        removido = c.revoga(root)
    except c.StoreInvalido as e:
        print(f"tdd_trust: trust store invalido ({e}).", file=sys.stderr)
        return 1
    print(("Aprovacao removida: " if removido else "Nao havia aprovacao para: ")
          + c.exibivel(root))
    return 0


def lista() -> int:
    try:
        aprovados = c.lista()
    except c.StoreInvalido as e:
        print(f"tdd_trust: trust store invalido ({e}).", file=sys.stderr)
        return 1
    if not aprovados:
        print("Nenhum projeto aprovado.")
    for root, entrada in sorted(aprovados.items()):
        quando = entrada.get("approved_at", "?") if isinstance(entrada, dict) else "?"
        print(f"{c.exibivel(root)}  (aprovado em {c.exibivel(quando)})")
    return 0


def main(argv) -> int:
    if not argv or argv[0] not in ("approve", "revoke", "list") or len(argv) > 2:
        print(USO, file=sys.stderr)
        return 2
    acao, arg = argv[0], (argv[1] if len(argv) > 1 else None)
    if acao == "approve":
        return approve(arg)
    if acao == "revoke":
        return revoke(arg)
    return lista()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

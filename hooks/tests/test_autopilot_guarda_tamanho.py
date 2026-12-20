"""Entrada grande e profunda na guarda: nunca sai sem decisao (R3-01, R3-14).

Acima do limite de analise, a guarda nao sai com 0 sem decidir. Ela varre o texto inteiro (todas
as folhas de texto do JSON) em busca de nomes protegidos e de risco; se achar, nega. Sem nome, analisa
as janelas de inicio e fim das folhas grandes. JSON que nao fecha ou profundo demais e negado se o
texto bruto traz nome sensivel, e nega por falha fechada caso contrario.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

GUARDA = str(pathlib.Path(__file__).resolve().parents[1] / "autopilot_guarda.py")


def _roda(texto: str) -> str:
    resultado = subprocess.run([sys.executable, "-I", GUARDA], input=texto.encode("utf-8"),
                               capture_output=True, timeout=120, check=False)
    return resultado.stdout.decode("utf-8")


def _nega(texto: str) -> bool:
    saida = _roda(texto)
    return bool(saida) and json.loads(saida)["hookSpecificOutput"]["permissionDecision"] == "deny"


def _bash(comando: str) -> str:
    return json.dumps({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"})


def _write(caminho: str, conteudo: str) -> str:
    return json.dumps({"tool_name": "Write", "tool_input": {"file_path": caminho, "content": conteudo},
                       "cwd": "/proj"})


ENCHIMENTO = "x" * 1_100_000


def test_comando_forjado_acima_de_1_mib_com_comentario_longo_e_negado():
    # R3-01: antes, acima do limite a guarda saia com 0 e a escrita passava.
    assert _nega(_bash("echo '{}' > ~/.claude/autonomo/a.json  # " + ENCHIMENTO))


def test_write_grande_sem_nome_protegido_continua_livre():
    conteudo = "documento de projeto sem nada sensivel. " * 30_000  # ~1,3 MB
    assert _roda(_write("/proj/docs/notas.md", conteudo)) == ""


def test_nome_de_risco_escondido_no_meio_de_entrada_grande_e_negado():
    comando = "echo a " + ENCHIMENTO + " ; sudo ls ; echo " + ENCHIMENTO
    assert _nega(_bash(comando))


def test_campo_profundo_em_ferramenta_com_nome_protegido_e_negado():
    # R3-14: a varredura recursiva de ferramenta desconhecida estoura; cai na contingencia, que
    # agora nega por nome de risco no texto cru (a contingencia antiga so olhava caminho e forma).
    # Montado a mao como texto: json.dumps recursa sobre objeto aninhado a esta profundidade no
    # Python 3.11 (RecursionError), e o teste precisa rodar em 3.11 (AP-9).
    profundidade = 1500
    fundo = '{"a":' * profundidade + "1" + "}" * profundidade
    payload = ('{"tool_name": "mcp__x__y", "tool_input": {"nota": "sudo ls", "fundo": ' + fundo +
               '}, "cwd": "/proj"}')
    assert _nega(payload)

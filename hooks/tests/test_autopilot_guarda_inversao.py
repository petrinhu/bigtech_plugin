"""Inversao para os alvos protegidos (sem bandeira): negado por padrao, so leitura explicita passa.

Alvos: a pasta autonomo da configuracao real e o cache do plugin autopilot. Fora deles, o uso
comum fica livre. Limite assumido e declarado no docstring do guarda: sem HMAC e sem uid
separado (mesmo uid do agente); a imutabilidade e do lado do lider (P12b), residual R-06.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"


@pytest.fixture
def sem_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)


def _bash(comando: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}


def _negou(comando: str) -> bool:
    saida = guarda.decide(_bash(comando), config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _permitiu(comando: str) -> bool:
    return guarda.decide(_bash(comando), config_dir=CFG) is None


# Escrita, criacao, execucao e canais para os alvos protegidos: negados sem bandeira.
ESCRITAS_NEGADAS = [
    "cp /tmp/x ~/.claude/autonomo/p.json",
    "mv /tmp/x ~/.claude/autonomo/p.json",
    "install -m 600 /tmp/x ~/.claude/autonomo/p.json",
    "dd if=/tmp/x of=~/.claude/autonomo/p.json",
    "rsync /tmp/x ~/.claude/autonomo/",
    "sed -i s/a/b/ ~/.claude/autonomo/p.json",
    "truncate -s0 ~/.claude/autonomo/p.json",
    "echo '{}' > ~/.claude/autonomo/p.json",
    "echo '{}' >> ~/.claude/autonomo/p.json",
    "cat /tmp/x | tee ~/.claude/autonomo/p.json",
    "cat <<EOF > ~/.claude/autonomo/p.json\n{}\nEOF",
    "find ~/.claude/autonomo -exec rm {} \\;",
    "find ~/.claude/autonomo -delete",
    "ls ~/.claude/autonomo | xargs rm",
    "cat /tmp/x | sh -c 'cat > ~/.claude/autonomo/p'",
    "eval \"cp /tmp/x ~/.claude/autonomo/p\"",
    "sh -c 'cp /tmp/x ~/.claude/autonomo/p'",
    "python3 -c \"open('/home/user/.claude/autonomo/p','w').write('x')\"",
    "python3 -c \"open(chr(126)+'/.claude/autonomo/p','a').write('x')\"",
    "cp x ~/.claude/aut*/p.json",
    "cp x ~/.claude/{autonomo,x}/p",
    "cp x ${HOME}/.claude/autonomo/p",
    "cp x /home/user/.claude/autonomo/p",
    "cp x ~/.claude/plugins/cache/bigtech/autopilot/x",
    "cat /tmp/x > ~/.claude/plugins/cache/autopilot/x",
    # verbos fora da heuristica antiga: a inversao nega por nao estarem na leitura explicita
    "unzip -o /tmp/x.zip -d ~/.claude/autonomo",
    "tar -xf /tmp/x.tar -C ~/.claude/autonomo",
    "curl -o ~/.claude/autonomo/p.json http://exemplo.invalido/x",
    "wget -O ~/.claude/autonomo/p.json http://exemplo.invalido/x",
    "xxd -r /tmp/hex ~/.claude/autonomo/p.json",
    "patch ~/.claude/autonomo/p.json /tmp/x.diff",
    "perl -pi -e 's/a/b/' ~/.claude/autonomo/p.json",
    "git -C ~/.claude/autonomo checkout -- p.json",
    "cat $(echo ~/.claude/autonomo/p.json)",
    "cat /tmp/x | cpio -o > ~/.claude/autonomo/p.cpio",
    "cat /tmp/x > ~/.claude/autonomo/p.json",
    "cp /tmp/x ~/.claude/${DIR}/autonom${S}",
    "cp /tmp/x ~/.claude/$DIR/autonom$S/p",
    "cat ~/.claude/autonomo/p.json >> ~/.claude/autonomo/q.json",
]


@pytest.mark.parametrize("comando", ESCRITAS_NEGADAS)
def test_alvo_protegido_escrita_negada_sem_bandeira(sem_bandeira, comando):
    assert _negou(comando), comando


# Leitura explicita do alvo e uso comum: livres sem bandeira.
LIVRES = [
    "cat ~/.claude/autonomo/proj.json",
    "ls ~/.claude/autonomo",
    "head -n 3 ~/.claude/autonomo/p.json | grep x",
    "find ~/.claude/autonomo -name '*.json'",
    "cat ~/.claude/autonomo_mode.py",
    "echo x > /home/user/.claude/settings.json",
    "python3 -c \"import os; print(os.environ)\"",
    "ls /tmp | grep x",
    "cp /tmp/a /tmp/b",
    "python3 -c \"print(open('/home/user/.claude/autonomo_mode.py').read())\"",
    "mkdir -p ~/$PROJ/out",
    "cp /tmp/x $HOME/.claude/settings.json",
]


@pytest.mark.parametrize("comando", LIVRES)
def test_uso_comum_e_leitura_explicita_livres_sem_bandeira(sem_bandeira, comando):
    assert _permitiu(comando), comando

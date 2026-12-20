"""Auxiliares dos testes do autopilot (cmd, origem e guarda). Nao e um teste.

Fornece caminhos do plugin, uma sandbox de configuracao e de repositorio
temporarios e uma forma de rodar um hook como o host roda: processo filho,
`python3 -I`, JSON no stdin.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = HOOKS_DIR.parent
CMD_HOOK = HOOKS_DIR / "autopilot_cmd.py"
GUARDA_HOOK = HOOKS_DIR / "autopilot_guarda.py"
CONTRATO_FIXTURES = PLUGIN_ROOT / "skills" / "autopilot" / "tests" / "fixtures" / "flags"


def ambiente_limpo(config_dir: Path, home: Path, state_home: Path) -> dict[str, str]:
    """Ambiente minimo: sem variaveis GIT_*, com a configuracao isolada."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({
        "CLAUDE_CONFIG_DIR": str(config_dir),
        "HOME": str(home),
        "XDG_STATE_HOME": str(state_home),
        "CLAUDE_PLUGIN_ROOT": str(PLUGIN_ROOT),
    })
    env.pop("PYTHONPATH", None)
    return env


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, env={k: v for k, v in os.environ.items()
                                                    if not k.startswith("GIT_")})


def cria_repositorio(base: Path) -> Path:
    repo = base / "proj"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "teste@example.invalid")
    git(repo, "config", "user.name", "teste")
    (repo / "README.md").write_text("teste\n", encoding="utf-8")
    git(repo, "add", "README.md")
    git(repo, "commit", "-q", "-m", "chore: inicio")
    return repo.resolve()


def cria_configuracao(base: Path, *, plugin_ligado: bool = True) -> tuple[Path, Path, Path]:
    """Devolve (config_dir, home, state_home) com settings do plugin conforme o teste pede."""
    config_dir = base / "cfg"
    home = base / "home"
    state_home = base / "state"
    for pasta in (config_dir, home, state_home):
        pasta.mkdir(parents=True, exist_ok=True)
    settings = {"enabledPlugins": {"bigtech@petrinhu": plugin_ligado}}
    (config_dir / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
    return config_dir, home, state_home


def payload_prompt(prompt: str, cwd: Path, session_id: str = "s-teste-1",
                   prompt_id: str = "p-teste-1") -> dict:
    return {
        "cwd": str(cwd),
        "hook_event_name": "UserPromptSubmit",
        "prompt": prompt,
        "prompt_id": prompt_id,
        "session_id": session_id,
    }


def grava_bandeira(config_dir: Path, state_home: Path, repo: Path, *, nivel: str = "on",
                   dormindo: bool = False, agora: int, ligado_ha_s: int = 7200) -> Path:
    """Grava uma bandeira v2 valida (flag-v2 4.3), modo 0600 em pasta 0700, para o caminho do repo.

    O nome vem do slug do contrato (2.2), calculado pelo proprio modulo do escritor.
    """
    import autopilot_flag as flag  # importado so aqui: depende do modulo do escritor

    pasta = config_dir / "autonomo"
    pasta.mkdir(mode=0o700, exist_ok=True)
    pasta.chmod(0o700)
    ligado = agora - ligado_ha_s
    registro: dict = {
        "version": 2,
        "project_root": str(repo),
        "ligado_em_epoch": ligado,
        "ligado_em_legivel": "2026-12-18T10:00:00-0300",
        "nivel": nivel,
        "dormindo": dormindo,
        "escopos": ["push", "merge", "tag", "clean"],
        "nunca": ["spend", "dangerous"],
        "ordem_verbatim": "/autopilot --on",
        "origem": {
            "comando": "/autopilot",
            "prompt_id": "p-semente-1",
            "session_id": "s-semente-1",
            "prompt_sha256": "0" * 64,
        },
        "escritor": {"plugin": "bigtech", "versao": "2.4.0", "install_id": "a" * 64},
        "fila": str(state_home / "bigtech-eficacia" / "fila.md"),
        "decisoes": str(repo / "docs" / "decisoes_autopilot.md"),
    }
    if nivel == "yolo":
        registro["irreversivel"] = list(flag.CLASSES)
        registro["yolo_ligado_em_epoch"] = ligado
        registro["yolo_expira_epoch"] = ligado + flag.JANELA_YOLO
        registro["yolo_expira_legivel"] = "2026-12-18T18:00:00-0300"
    if dormindo:
        registro["sleep_ligado_em_epoch"] = ligado
        registro["sleep_expira_epoch"] = ligado + flag.JANELA_SONO
        registro["sleep_expira_legivel"] = "2026-12-18T20:00:00-0300"
    alvo = pasta / f"{flag.slug_do_projeto(str(repo))}.json"
    alvo.write_text(json.dumps(registro), encoding="utf-8")
    alvo.chmod(0o600)
    return alvo


def roda_com_terminal(comando: list[str], env: dict[str, str], cwd: Path, entrada: str):
    """Roda o hook com um pseudo-terminal de controle, como uma sessao interativa.

    Sem isso, a checagem de origem nao humana (ORIGEM_NAO_HUMANA) recusaria a escrita
    em qualquer ambiente sem tty, como o da fila de pesados.
    """
    import fcntl
    import pty
    import termios

    mestre, escravo = pty.openpty()

    def torna_controle() -> None:
        os.setsid()
        fcntl.ioctl(escravo, termios.TIOCSCTTY, 0)

    try:
        return subprocess.run(comando, input=entrada.encode("utf-8"), capture_output=True,
                              cwd=str(cwd), env=env, timeout=60, preexec_fn=torna_controle,
                              pass_fds=(escravo,))
    finally:
        os.close(escravo)
        os.close(mestre)


_WRAPPER_CLAUDE: Path | None = None


def copia_claude(pasta: Path) -> Path:
    """Copia o shell para `pasta/claude` e devolve o caminho do executavel fake do claude.

    A identidade do ancestral e provada pelo realpath de /proc/<pid>/exe (autopilot_cmd
    `_executavel_claude`). Um symlink nao serve: realpath resolve o alvo (sh/bash) e o basename
    some. So uma copia real, com esse nome, e identificada como claude.
    """
    destino = pasta / "claude"
    shutil.copy2(os.path.realpath("/bin/sh"), destino)
    destino.chmod(0o755)
    return destino


def comando_sob_claude(comando: list[str]) -> list[str]:
    """Envolve o comando num shell copiado e chamado `claude` (ancestral comprovado pelo executavel).

    O shell espera o filho, entao ele fica como pai do hook e e o ancestral claude.
    """
    global _WRAPPER_CLAUDE
    if _WRAPPER_CLAUDE is None or not _WRAPPER_CLAUDE.exists():
        pasta = Path(tempfile.mkdtemp(prefix="ap6-claude-"))
        _WRAPPER_CLAUDE = copia_claude(pasta)
    return [str(_WRAPPER_CLAUDE), "-c", '"$@"; exit $?', "sh", *comando]


def inicia_sob_claude(comando: list[str]) -> subprocess.Popen:
    """Sobe o comando sob o wrapper `claude` sem esperar: stdin/stdout em pipe, para o teste
    ler o pid do filho enquanto o ancestral ainda esta vivo."""
    return subprocess.Popen(comando_sob_claude(comando), stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE)


def roda_hook(script: Path, payload: object, env: dict[str, str], cwd: Path,
              *, bruto: str | None = None) -> subprocess.CompletedProcess:
    """Roda o hook como o host: `python3 -I <script>`, JSON no stdin, cwd dado."""
    entrada = bruto if bruto is not None else json.dumps(payload)
    return subprocess.run(
        [sys.executable, "-I", str(script)],
        input=entrada.encode("utf-8"),
        capture_output=True,
        cwd=str(cwd),
        env=env,
        timeout=60,
    )

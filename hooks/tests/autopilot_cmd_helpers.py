"""Auxiliares dos testes do autopilot (cmd, origem e guarda). Nao e um teste.

Fornece caminhos do plugin, uma sandbox de configuracao e de repositorio
temporarios e uma forma de rodar um hook como o host roda: processo filho,
`python3 -I`, JSON no stdin.
"""
from __future__ import annotations

import json
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = HOOKS_DIR.parent
CMD_HOOK = HOOKS_DIR / "autopilot_cmd.py"
GUARDA_HOOK = HOOKS_DIR / "autopilot_guarda.py"
CONTRATO_FIXTURES = PLUGIN_ROOT / "skills" / "autopilot" / "tests" / "fixtures" / "flags"

# Filho em sessao propria (POSIX): ele e lider do grupo, pgid == pid. Assim o grupo inteiro
# (shell wrapper, hook e netos) pode ser morto de uma vez com killpg. Windows ignora a flag.
_NOVA_SESSAO = os.name != "nt"
# Prazo para drenar a saida depois de matar o grupo: um neto que escapou do grupo nao pode
# segurar o teste para sempre.
SEGUNDOS_APOS_MORTE = 5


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


def mata_grupo(proc: subprocess.Popen) -> None:
    """Mata o filho e tudo que ficou no grupo dele (POSIX: killpg; Windows: so o filho)."""
    if not _NOVA_SESSAO:
        proc.kill()
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass  # o grupo ja nao existe: nada a matar


def executa_com_limite(comando: list[str], timeout: float, *, entrada: bytes | None = None,
                       **kw) -> subprocess.CompletedProcess:
    """Roda `comando` com prazo total de `timeout` segundos e nunca trava o teste.

    Argv literal em lista, sem shell. O filho vira lider de sessao (ver _NOVA_SESSAO). Se o
    prazo estoura, o grupo inteiro e morto e a falha diz o que o processo escreveu ate la.
    Netos que seguram o pipe nao travam a drenagem: ela tem prazo proprio.
    """
    kw.setdefault("stdin", subprocess.PIPE if entrada is not None else subprocess.DEVNULL)
    kw.setdefault("stdout", subprocess.PIPE)
    kw.setdefault("stderr", subprocess.PIPE)
    kw.setdefault("start_new_session", _NOVA_SESSAO)
    proc = subprocess.Popen(comando, **kw)
    try:
        saida, erro = proc.communicate(entrada, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        mata_grupo(proc)
        try:
            proc.communicate(timeout=SEGUNDOS_APOS_MORTE)
        except subprocess.TimeoutExpired:
            pass  # um neto fora do grupo ainda segura o pipe: o teste falha mesmo assim
        finally:
            proc.wait(timeout=SEGUNDOS_APOS_MORTE)
        parcial_out = (exc.stdout or b"")[-800:]
        parcial_err = (exc.stderr or b"")[-800:]
        raise AssertionError(
            f"processo do teste passou de {timeout} s e foi morto (grupo SIGKILL): "
            f"{comando[0]!r}; stdout parcial={parcial_out!r}; stderr parcial={parcial_err!r}"
        ) from None
    return subprocess.CompletedProcess(comando, proc.returncode, saida, erro)


def encerra_grupo(proc: subprocess.Popen, espera: float = 10) -> None:
    """Fecha o stdin do filho e espera; se ele nao sair no prazo, mata o grupo."""
    if proc.stdin is not None and not proc.stdin.closed:
        proc.stdin.close()
    try:
        proc.wait(timeout=espera)
    except subprocess.TimeoutExpired:
        mata_grupo(proc)
        proc.wait(timeout=SEGUNDOS_APOS_MORTE)
        raise AssertionError(f"filho nao saiu {espera} s apos fechar o stdin; grupo morto")


def le_linha_com_limite(pipe, segundos: float) -> str:
    """Le uma linha do stdout do filho com prazo (POSIX: select + os.read, um byte por vez).

    Um filho que nao escreve a linha no prazo falha o teste com mensagem, em vez de travar.
    Le so ate o fim da linha, para nao consumir nada alem dela.
    """
    fd = pipe.fileno()
    prazo = time.monotonic() + segundos
    buf = b""
    while not buf.endswith(b"\n"):
        restante = prazo - time.monotonic()
        pronto, _, _ = select.select([fd], [], [], max(restante, 0))
        if not pronto:
            raise AssertionError(f"filho nao escreveu a linha em {segundos} s; lido={buf!r}")
        pedaco = os.read(fd, 1)
        if not pedaco:
            raise AssertionError(f"filho fechou o stdout sem escrever a linha; lido={buf!r}")
        buf += pedaco
    return buf.decode("utf-8").strip()


def git(cwd: Path, *args: str) -> None:
    resultado = executa_com_limite(["git", "-C", str(cwd), *args], 30,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   env={k: v for k, v in os.environ.items()
                                        if not k.startswith("GIT_")})
    if resultado.returncode != 0:
        raise subprocess.CalledProcessError(resultado.returncode, resultado.args)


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
        # start_new_session ja fez setsid() antes deste preexec_fn: aqui so o terminal de
        # controle. Um segundo setsid() falharia com EPERM.
        fcntl.ioctl(escravo, termios.TIOCSCTTY, 0)

    try:
        return executa_com_limite(comando, 60, entrada=entrada.encode("utf-8"),
                                  cwd=str(cwd), env=env, preexec_fn=torna_controle,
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
    ler o pid do filho enquanto o ancestral ainda esta vivo. Sessao propria: o teste mata o
    grupo com encerra_grupo se algo travar."""
    return subprocess.Popen(comando_sob_claude(comando), stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, start_new_session=_NOVA_SESSAO)


def roda_hook(script: Path, payload: object, env: dict[str, str], cwd: Path,
              *, bruto: str | None = None) -> subprocess.CompletedProcess:
    """Roda o hook como o host: `python3 -I <script>`, JSON no stdin, cwd dado, prazo de 60 s."""
    entrada = bruto if bruto is not None else json.dumps(payload)
    return executa_com_limite([sys.executable, "-I", str(script)], 60,
                              entrada=entrada.encode("utf-8"), cwd=str(cwd), env=env)

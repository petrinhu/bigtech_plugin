#!/usr/bin/env python3
"""
o hook global de pre-commit (core.hooksPath)/no_mdash_staged.py

Portao de pre-commit GLOBAL (core.hooksPath) contra em-dash (U+2014) e
en-dash (U+2013) em conteudo staged user-facing. Fecha o buraco que o
hook PreToolUse do no_mdash.py (do usuário) nao cobre: escrita feita por
Bash (sed -i, python -c, heredoc) nao passa pelas tools Write/Edit/
MultiEdit, entao chega ao commit sem revisao.

Fonte de verdade UNICA da definicao de "user-facing": a funcao
is_user_facing() do no_mdash.py do usuário, importada aqui (nunca
copiada). O escopo dessa funcao nao e alterado por este arquivo.

Antes de contar em-dash/en-dash, o conteudo staged passa por
strip_glyph_blocks() do modulo canonico (tambem importada, nunca
copiada): remove pares casados GLYPH_BLOCK_START/GLYPH_BLOCK_END, que
marcam desenho de glifos (nao texto lido). Se o modulo canonico em disco
for uma versao antiga sem essa funcao, o comportamento e fail-closed --
conta o conteudo inteiro sem subtrair nada, com aviso em stderr, nunca
AttributeError.

Le o CONTEUDO STAGED (git show :<arquivo>), nao a working tree, porque
so o staged e o que vai de fato para o commit.

Contrato de saida:
  - exit 0: nada encontrado, ou nenhum candidato user-facing staged.
  - exit 1: em-dash/en-dash encontrado em algum candidato, OU a analise
    de algum candidato falhou (git show quebrou) -- ambos contam como
    reprovacao, nunca sucesso silencioso.
  - exit 0 com aviso em stderr: SO quando o cwd nao esta dentro de um
    repositorio git (nada a varrer). Fail-open documentado, nunca silencioso.
  - exit 1 com motivo em stderr: quando o git nao pode ser resolvido por caminho
    absoluto no PATH (B-2, fail-secure). Sem git o gate recusa, nao libera.
  - exit 1 com aviso em stderr: quando o no_mdash.py de referencia nao
    existe no disco (fail-closed). O aviso diz qual caminho procurou.

Uso: chamado pelo shim pre-commit (core.hooksPath global) ANTES do source de
_chain.sh (que usa exec e substitui o processo, entao nada depois dele
roda).
"""
import os
import posixpath
import re
import sys

_AQUI = os.path.dirname(os.path.abspath(__file__))
# Gate unico de git (SEC-CF1): tools/git_cru.py, um nivel acima deste hook.
sys.path.insert(0, os.path.normpath(os.path.join(_AQUI, "..")))
import es_confinada as es  # noqa: E402
import git_cru  # noqa: E402

_NO_MDASH_PATH = os.path.normpath(
    os.path.join(_AQUI, "..", "hooks", "no_mdash.py")
)


def _carregar_no_mdash():
    """Importa o no_mdash.py canonico (mesma pasta deste gate) pelo nome do modulo.
    Sem ele: None, e main reprova (fail-closed)."""
    if _AQUI not in sys.path:
        sys.path.insert(0, _AQUI)
    try:
        import no_mdash as modulo
    except ImportError:
        return None
    return modulo


def _arquivos_staged(repo_root: str) -> list[str]:
    """Arquivos staged do commit (indice differs de HEAD, ou novos), via
    plumbing pelo gate (SEC-CF1). Sem diff --cached: porcelana roda programas
    do repo auditado."""
    return git_cru.staged_vs_head(repo_root)


def _conteudo_staged(repo_root: str, caminho: str) -> str:
    """Le o conteudo STAGED (blob do indice), cru, sem filtro."""
    entradas = git_cru.entradas_indice(repo_root, caminho)
    if caminho not in entradas:
        raise RuntimeError(f"{caminho} nao esta no indice")
    dados = git_cru.git_cru(["cat-file", "blob", entradas[caminho][1]],
                            cwd=repo_root)
    return dados.decode("utf-8", "replace")


# Excecao de origem (F3c, HUM-08; secao 1.4 do PLANO-humanizar.md). A base e
# sempre a versao no HEAD, nunca a do agente: arquivo que ja existe no HEAD se
# compara com ele mesmo; arquivo novo <raiz>_humanizado[_n].<ext> ou
# <raiz>_original[_n].<ext> se compara com <raiz>.<ext> do HEAD.
_ORIGEM_RE = re.compile(
    r"^(?P<raiz>.+)_(?:humanizado|original)(?:_\d+)?\.(?P<ext>[^./]+)$"
)


def _existe_no_head(repo_root: str, caminho: str) -> bool:
    return caminho in git_cru.entradas_head(repo_root, caminho)


def _conteudo_head(repo_root: str, caminho: str) -> str:
    entradas = git_cru.entradas_head(repo_root, caminho)
    if caminho not in entradas:
        raise RuntimeError(f"{caminho} nao esta no HEAD")
    dados = git_cru.git_cru(["cat-file", "blob", entradas[caminho][1]],
                            cwd=repo_root)
    return dados.decode("utf-8", "replace")


def _caminho_base(repo_root: str, caminho: str):
    if _existe_no_head(repo_root, caminho):
        return caminho
    m = _ORIGEM_RE.match(posixpath.basename(caminho))
    if not m:
        return None
    irmao = posixpath.join(
        posixpath.dirname(caminho), f"{m.group('raiz')}.{m.group('ext')}"
    )
    return irmao if _existe_no_head(repo_root, irmao) else None


def _resumo_contagens(novo: dict, base: dict, classes) -> str:
    partes = []
    for marca, classe in classes:
        chave = (marca, classe)
        partes.append(
            f"{marca} {classe}: staged={novo[chave]} base={base[chave]}"
        )
    return "; ".join(partes)


def _motivo_origem(modulo, repo_root: str, caminho: str, bruto: str):
    """None: permitido pela excecao de origem (cada classe <= a da base).
    Texto: motivo do bloqueio. Sem base, reprova como antes (fail-closed)."""
    if not hasattr(modulo, "contar_travessoes"):
        return "canonical module has no contar_travessoes (old version); blocking"
    try:
        base_path = _caminho_base(repo_root, caminho)
        if base_path is None:
            return "no base in HEAD to compare against; blocking"
        base_txt = _conteudo_head(repo_root, base_path)
    except Exception as e:
        return f"base in HEAD unreadable ({e}); blocking"
    novo = modulo.contar_travessoes(bruto)
    base = modulo.contar_travessoes(base_txt)
    for chave in modulo.CLASSES:
        if novo[chave] > base[chave]:
            return (
                f"count above the base {base_path} "
                f"({_resumo_contagens(novo, base, modulo.CLASSES)}); blocking"
            )
    return None


def _escapar_caminho(caminho: str) -> str:
    """Shows a path on one line: control characters (newline included) become
    escapes, so a file name cannot forge lines of the listing. Printable text,
    accents included, is kept as it is."""
    saida = []
    for c in caminho:
        if c == "\n":
            saida.append("\\n")
        elif c == "\r":
            saida.append("\\r")
        elif c == "\t":
            saida.append("\\t")
        elif c.isprintable():
            saida.append(c)
        else:
            saida.append(f"\\x{ord(c):02x}")
    return "".join(saida)


def _executa() -> int:
    # B-2 (fail secure): sem git por caminho absoluto o gate reprova, nao libera.
    # A resolucao e a do git_cru (A-1): nunca o diretorio atual nem entrada relativa.
    try:
        git_cru.git_executavel()
    except git_cru.GitCruErro as exc:
        print(f"no_mdash_staged: FAILED. {exc}. Commit bloqueado.", file=sys.stderr)
        return 1

    modulo = _carregar_no_mdash()
    if modulo is None:
        # Fail-closed: sem o canon a varredura nao roda, e silencio
        # aqui deixaria passar em-dash em todo commit da maquina. Reprova e
        # diz onde procurou, para o dono corrigir o caminho.
        print(
            f"no_mdash_staged: FAILED. Canonical module no_mdash.py was not "
            f"found at {_NO_MDASH_PATH} (searched relative to "
            f"{_AQUI}). Without it the dash scan does not run; "
            f"restore the reference no_mdash.py or fix the path.",
            file=sys.stderr,
        )
        return 1

    # Fail-open SO sem .git nenhum acima (SemRepositorio). Repo que existe e
    # nao se verifica (reftable, gitfile externo, symlink...) bloqueia com o
    # motivo: liberar aqui seria passar em-dash em silencio.
    try:
        repo_root = git_cru.raiz_verificavel()
    except git_cru.GitCruErro as exc:
        print(
            f"no_mdash_staged: FAILED. repositorio nao verificavel ({exc}). "
            "O gate nao libera commit sem conseguir ler o repo.",
            file=sys.stderr,
        )
        return 1
    if not repo_root:
        print(
            "no_mdash_staged: not inside a git repository; "
            "gate disabled (documented fail-open).",
            file=sys.stderr,
        )
        return 0

    staged = _arquivos_staged(repo_root)
    if hasattr(modulo, "carregar_optin"):
        # Per-project opt-in (ARQUIVO_OPTIN at the repo root), read by the canon.
        # Without the file, publico is None and the default rule applies, as before.
        # Recusa do opt-in (SEC-ES1) propaga: main bloqueia, nunca cai no padrao.
        publico, aviso_optin = modulo.carregar_optin(repo_root)
        if aviso_optin:
            print(f"no_mdash_staged: {aviso_optin}", file=sys.stderr)
        candidatos = []
        excluidos = []
        for f in staged:
            ok, motivo = modulo.decidir(f, publico, f)
            if ok:
                candidatos.append(f)
            else:
                excluidos.append((f, motivo))
    else:
        raizes = git_cru.raizes(repo_root)
        try:
            optin_existe = es.tipo(raizes.worktree, getattr(modulo, "ARQUIVO_OPTIN", ".no_mdash.json")) != "ausente"
        finally:
            for r in (raizes.worktree, raizes.gitdir, raizes.commondir):
                r.fechar()
        if optin_existe:
            # Fail-closed: an old canon would silently ignore the opt-in.
            print(
                f"no_mdash_staged: FAILED. the opt-in file exists but the canonical "
                f"module has no carregar_optin (old version on disk); cannot apply "
                f"the opt-in.",
                file=sys.stderr,
            )
            return 1
        # Same call as before the opt-in existed (no file, old canon).
        candidatos = [f for f in staged if modulo.is_user_facing(f)]
        excluidos = []
    encontrados = len(candidatos)
    analisados = 0
    falharam = 0
    violacoes = []

    for caminho in candidatos:
        try:
            conteudo = _conteudo_staged(repo_root, caminho)
        except Exception as e:
            falharam += 1
            print(f"no_mdash_staged: failed to analyze {caminho}: {e}", file=sys.stderr)
            continue
        analisados += 1
        bruto = conteudo

        if hasattr(modulo, "strip_glyph_blocks"):
            conteudo, avisos_glifos = modulo.strip_glyph_blocks(conteudo)
            for aviso in avisos_glifos:
                print(f"no_mdash_staged: {caminho}: {aviso}", file=sys.stderr)
        else:
            print(
                f"no_mdash_staged: {caminho}: canonical module has no "
                f"strip_glyph_blocks (old version on disk); counting "
                f"without subtracting glyph blocks (fail-closed).",
                file=sys.stderr,
            )

        limpo = modulo.strip_urls(conteudo)
        n_em = limpo.count(modulo.EM_DASH)
        n_en = limpo.count(modulo.EN_DASH)
        if n_em or n_en:
            motivo = _motivo_origem(modulo, repo_root, caminho, bruto)
            if motivo is not None:
                violacoes.append((caminho, n_em, n_en, motivo))

    print(f"encontrados={encontrados} analisados={analisados} falharam={falharam}")
    if encontrados == 0:
        # Zero declarado, nunca silencioso: outros consumidores
        # continuam lendo a linha de contagem acima, inalterada.
        print(
            f"no_mdash_staged: 0 user-facing file(s) among {len(staged)} "
            f"staged file(s); no content scanned by the dash gate."
        )

    # Com nada analisado, diz quem ficou de fora e por que (no maximo 20 linhas;
    # o resto vira "+N"). Só stdout, depois da linha de contagem. Aditivo: não muda
    # código de saída nem a linha de contagem. Só caminho e motivo; nunca conteúdo.
    if analisados == 0 and excluidos:
        print("no_mdash_staged: files outside the gate (not scanned):")
        for caminho, motivo in excluidos[:20]:
            print(f"  {_escapar_caminho(caminho)}: {motivo}")
        if len(excluidos) > 20:
            print(f"  +{len(excluidos) - 20} file(s) outside the list")

    if analisados + falharam != encontrados:
        print(
            "no_mdash_staged: count mismatch (analisados+falharam != "
            "encontrados) -- broken scan, treated as a failure.",
            file=sys.stderr,
        )
        return 1

    if not violacoes and falharam == 0:
        return 0

    if violacoes:
        linhas = ["Commit blocked: staged user-facing text contains punctuation"]
        linhas.append(
            "typical of generative AI (em-dash/en-dash). Rewrite, replacing it with:"
        )
        linhas.append("  - comma for short pauses (e.g.: 'Text, explanation')")
        linhas.append(
            "  - semicolon between independent clauses (e.g.: 'A; B')"
        )
        linhas.append("  - colon before an explanation (e.g.: 'Text: explanation')")
        linhas.append("  - parentheses for asides (e.g.: 'Text (aside)')")
        linhas.append("  - plain hyphen (-) for compounds and ranges (e.g.: '1990-2000')")
        linhas.append("")
        for caminho, n_em, n_en, motivo in violacoes:
            partes = []
            if n_em:
                partes.append(f"em-dash (U+2014): {n_em} occurrence(s)")
            if n_en:
                partes.append(f"en-dash (U+2013): {n_en} occurrence(s)")
            linhas.append(f"  {caminho}: " + " | ".join(partes))
            linhas.append(f"    origin exception: {motivo}")
        print("\n".join(linhas), file=sys.stderr)

    return 1


def main() -> int:
    try:
        return _executa()
    except es.Recusa as exc:
        print(f"no_mdash_staged: FAILED. {exc.mensagem()} Commit bloqueado.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except git_cru.GitCruErro as exc:
        # Qualquer recusa do git_cru que escape de main() reprova com motivo.
        print(
            f"no_mdash_staged: FAILED. repositorio nao verificavel ({exc}). "
            "Commit bloqueado.",
            file=sys.stderr,
        )
        sys.exit(1)

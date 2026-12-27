#!/usr/bin/env bash
# Foto do repositorio para o AP-4f (vazamento). Biblioteca: so define a funcao, nao roda nada.
# Uso: . lib_instantanea.sh; instantanea <raiz> > arquivo. Uma linha por log de decisao (com hash) e uma
# por arquivo novo nao rastreado. Usada pelo passo do CI que roda as suites da eficacia uma vez, e pela
# prova em test_ap4f_arvore_intacta.sh.
instantanea() {
  (
    cd "$1" || exit 1
    find . -maxdepth 2 -path ./.git -prune -o -iname 'decis*' -type f -print | sort | while IFS= read -r f; do
      printf 'LOG %s %s\n' "$f" "$(sha256sum < "$f" | cut -c1-64)"
    done
    git --no-pager status --porcelain --untracked-files=all 2>/dev/null | sed -n 's/^?? /NOVO /p' | sort
  )
}

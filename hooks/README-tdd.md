# Hook de TDD (guard + runner)

Enforcement determinístico do ciclo red/green/refactor, **opt-in por projeto**.
Faz parte do plugin **bigtech**; o registro dos eventos está em `hooks/hooks.json`.

- **Tipo:** How-to / Reference
- **Audiência:** desenvolvedores que usam Claude Code e querem disciplina de TDD automatizada

---

## Como ativar num projeto

Crie o arquivo `.claude/tdd-guard.json` na **raiz do projeto** (o mesmo nível onde fica a pasta `.git`):

```json
{
  "preset": "python-pytest",
  "strict": true,
  "exclude_globs": ["scripts/**", "prototypes/**"]
}
```

Sem esse arquivo o hook fica completamente inerte. As skills proj_software e proj_jogo criam o arquivo quando o projeto já tem código de produto (`hooks/tdd_init.py`), e ele só passa a agir depois da sua aprovação.

Depois de criar (ou mudar) o arquivo, **aprove a config uma vez** num terminal (ver
[Confiança por repositório](#confiança-por-repositório)). Até a aprovação, os testes não
rodam e o guard fica inativo.

### Onde a config é procurada

A busca sobe do diretório do arquivo editado e **para na raiz do repositório**, o
primeiro diretório que tem `.git` (pasta ou arquivo, como em worktree e submódulo),
inclusive. Uma config acima da raiz do repositório nunca é lida. Sem `.git`, a busca
sobe até logo abaixo do `$HOME` (se o projeto estiver dentro dele) ou fica só no
próprio diretório do arquivo (se estiver fora). O `$HOME` nunca vira raiz de projeto, e
nada acima dele é lido.

### Campos do arquivo de configuração

| Campo | Tipo | Default | Descrição |
|---|---|---|---|
| `preset` | string | - | Nome do preset de stack (ver lista abaixo) |
| `strict` | bool | `true` | Reservado para uso futuro; atualmente não altera o comportamento do guard |
| `test_command` | string | depende do preset | Comando completo para rodar a suíte |
| `fast_command` | string | `null` | Comando alternativo rápido (subset da suíte); se presente, o runner usa este em vez de `test_command` |
| `production_globs` | array de strings | depende do preset | Padrões glob para arquivos de produção |
| `test_globs` | array de strings | depende do preset | Padrões glob para arquivos de teste |
| `exclude_globs` | array de strings | `[]` | Padrões glob isentos de qualquer verificação |
| `timeout_sec` | número maior que 0, ou `null` | `120` | Tempo máximo (segundos) para a suíte rodar antes de timeout. Teto de 170 s: `null` e valores acima de 170 rodam com 170 s, com um aviso único. `0` é config inválida |
| `enabled` | bool | `true` | `false` desativa o hook para o projeto sem remover o arquivo |

Qualquer campo listado acima sobrescreve o valor herdado do preset. O preset é aplicado primeiro; os campos explícitos do arquivo vêm depois e ganham.

---

## Confiança por repositório

O `test_command` (ou `fast_command`) roda no shell a cada edição. Ele vem de um arquivo
do próprio repositório, então um repositório clonado de terceiros poderia executar
qualquer comando na sua máquina assim que o Claude editasse um arquivo. Mesmo um preset
sem comando próprio executa código do repositório (`conftest.py`, `vitest.config`,
`CMakeLists.txt`). Por isso a confiança é no **repositório**, dada por você uma vez.

Na primeira edição num projeto com config ainda não aprovada, o hook não roda nada,
deixa o guard inativo e mostra um aviso (uma vez por sessão) com a raiz, o comando que
seria executado e a linha exata para aprovar. O modelo recebe só a informação de que o
guard está inativo, sem o comando de aprovação.

### Aprovar (uma vez por projeto)

Num terminal interativo, rode a linha que o aviso mostra. Ela tem o formato:

```bash
python3 <raiz-do-plugin>/hooks/tdd_trust.py approve <raiz-do-projeto>
```

O aviso traz o caminho absoluto do plugin e o mesmo interpretador Python que o hook
usa; copie a linha dele. Com outro interpretador (um venv ativo, por exemplo), o
comando do preset muda e a aprovação não casa. Sem `<raiz-do-projeto>`, vale a raiz
achada a partir do diretório atual.

O `approve` mostra a raiz, a config, o `test_command`, o `fast_command` e o timeout
efetivo, e pede que você **digite a raiz** exatamente como aparece. Só então grava.

### O que a confiança protege e o que não protege

- **Protege:** um repositório clonado não executa nada sozinho. Nenhum comando de
  teste roda sem uma aprovação sua.
- **Não protege contra o próprio Claude:** com a ferramenta Bash, ele consegue aprovar
  (abrindo um pseudo-terminal ou chamando o módulo direto). Mas, com esse mesmo Bash, ele
  já poderia rodar qualquer comando. Quem limita isso é o sistema de permissões do Claude
  Code (o modo de permissão e as regras `deny` e `ask`), não este plugin. A aprovação é
  consentimento, não controle de acesso.
- **Cobre a config, não os scripts:** a aprovação vale para o `.claude/tdd-guard.json`,
  não para os arquivos que o comando executa (`conftest.py`, `Makefile`,
  `package.json`). Quem edita um repositório aprovado muda o que vai rodar.

### Revogar e listar

```bash
python3 <raiz-do-plugin>/hooks/tdd_trust.py revoke <raiz-do-projeto>
python3 <raiz-do-plugin>/hooks/tdd_trust.py list
```

### Regras

- **Qualquer mudança na config pede nova aprovação**: a aprovação vale para o hash da
  config inteira (todos os campos, a raiz e os comandos resolvidos). Mudou
  `test_command`, `timeout_sec`, um glob ou o preset, o aviso volta.
- **Terminal e raiz digitada:** sem terminal interativo, `approve` sai com código 1 e
  não grava nada, e com terminal ele só grava depois que você digita a raiz. Isso evita
  aprovação por acidente ou por script. Não é uma barreira contra o Claude (ver abaixo).
- **Sem bypass:** nenhuma variável de ambiente nem arquivo dentro do repositório libera a
  execução. `TDD_GUARD=off` continua desligando o hook (o lado seguro).
- **Onde fica:** `$HOME/.claude/state/tdd-guard/trust/trust.json` (pasta `0700`,
  arquivo `0600`), fora de qualquer repositório e nunca versionado. Arquivo com modo
  mais aberto, de outro dono, link simbólico ou JSON inválido não vale, e um arquivo
  de confiança dentro do próprio projeto também não.
- **Ambiente sem TTY** (remoto, CI): rode o `approve` uma vez em qualquer terminal
  interativo (o `ssh` aloca um), ou provisione o `trust.json` do usuário, que é um
  arquivo do usuário, fora do repositório.

---

## Presets disponíveis

São 9 presets prontos para uso. O `cpp-ctest` não compila: sem um `test_command` que faça o build antes do `ctest`, a suíte fica verde para sempre e o guard trava a produção. O `tdd_init.py` gera o comando com build. Esse comando roda pela fila `pesado`, achada pelo nome no PATH (na falta, no caminho antigo, dentro da pasta de configuração). Sem o pesado ou com a fila ocupada, sai com 126 (rodada não feita, o guard só avisa).

| Preset | Comando padrão | Extensões de produção | Extensões de teste |
|---|---|---|---|
| `python-pytest` | `pytest -x -q` | `**/*.py` | `tests/**`, `**/test_*.py`, `**/*_test.py`, `conftest.py` |
| `php-phpunit` | `vendor/bin/phpunit` | `**/*.php` | `tests/**`, `**/*Test.php` |
| `node-vitest` | `npx vitest run` | `**/*.js`, `**/*.ts`, `**/*.jsx`, `**/*.tsx` | `**/*.test.*`, `**/*.spec.js`, `**/*.spec.ts` |
| `node-jest` | `npx jest` | `**/*.js`, `**/*.ts`, `**/*.jsx`, `**/*.tsx` | `__tests__/**`, `**/*.test.js`, `**/*.test.ts` |
| `go-test` | `go test ./...` | `**/*.go` | `**/*_test.go` |
| `rust-cargo` | `cargo test --quiet` (pelo pesado, teto 2 min, `timeout_sec` 165) | `**/*.rs` | `tests/**`, `**/*_test.rs` |
| `node-npm` | `npm test --silent` (só com `scripts.test` real, não o placeholder do `npm init`) | `**/*.js`, `**/*.ts`, `**/*.jsx`, `**/*.tsx` | `__tests__/**`, `test/**`, `tests/**`, `**/*.test.js`, `**/*.test.ts`, `**/*.spec.js`, `**/*.spec.ts` |
| `cpp-ctest` | `ctest --output-on-failure` | `**/*.cpp`, `**/*.cc`, `**/*.cxx`, `**/*.h`, `**/*.hpp` | `tests/**`, `**/test_*.cpp`, `**/*_test.cpp` |
| `dotnet-test` | `dotnet test` | `**/*.cs` | `**/*Tests.cs`, `**/*Test.cs` |

### Regras de detecção do `tdd_init.py`

- **Uma stack por raiz.** Se a raiz tiver marcadores de mais de uma stack com preset (por exemplo `Cargo.toml` + `package.json` com teste real, ou `pyproject.toml` + `go.mod`), o `tdd_init.py` sai com 3 e diz quais stacks achou. Não escolhe pela ordem: um runner errado daria verde falso. A skill pergunta ao usuário qual stack roda os testes e escreve o `test_command` à mão, ou fica sem o guarda.
- **pyproject.toml, setup.py e requirements*.txt só contam como Python de teste** se declararem `pytest` (dependência ou `[tool.pytest*]`) ou se o repo tiver `test_*.py`, `*_test.py` ou arquivos sob `tests/`. Um arquivo só de ferramentas (ruff, maturin, black, requests) não faz do projeto uma stack de teste Python: `cmake` + `pyproject.toml` ou `requirements.txt` de ferramentas vira `cpp-ctest`. Sem nenhuma outra stack na raiz, o arquivo Python basta para o preset `python-pytest` (projeto novo, antes do primeiro teste). Comentário (`# pytest`) não conta como declaração.
- **Placeholder não conta.** Um `package.json` sem `scripts.test` real (o placeholder do `npm init`) não é stack com preset. Com `Cargo.toml` junto, a stack é `rust-cargo`.
- **C/C++ exige registro no CTest.** Um projeto CMake sem `enable_testing()`, `add_test()`, `include(CTest)`, `gtest_discover_tests(`, `catch_discover_tests(`, `doctest_discover_tests(`, `qt_add_test(` ou `ecm_add_tests(` (comentários e literais de string não contam) em algum `CMakeLists.txt` ou `*.cmake` sai com 3, com a mensagem "falta registrar testes no CTest".
- **Rust: `#[cfg(test)]` inline conta como produção.** Os testes em módulo `#[cfg(test)]` dentro de `src/*.rs` caem em `production_globs` (`**/*.rs`), porque só `tests/**` e `**/*_test.rs` são de teste. O efeito é que alterar `src/*.rs` sem tocar um teste de `tests/` pode bloquear a produção, ou seja, falso vermelho. Nunca gera falso verde. Para Rust, escreva o teste em `tests/` (teste de integração) ou em `**/*_test.rs` para o guarda reconhecer.

### Mudanças desde a 2.3.11

- **CMake sem nenhum registro de teste é recusado (intencional).** Um projeto CMake sem `enable_testing()`/`add_test()` (ou `gtest_discover_tests()`, `catch_discover_tests()`, `doctest_discover_tests()`, `qt_add_test()`, `ecm_add_tests()`) sai com 3 e a mensagem pede para acrescentar esses registros e rodar de novo. Motivo: `ctest` com zero testes dá verde sempre, então o guarda não guardaria nada. A 2.3.11 aceitava esse projeto como `cpp-ctest`.
- **pyproject só de ferramentas + stack de teste real dá o preset dela (melhora intencional).** Um `pyproject.toml` de ferramentas (ruff, maturin, black) junto de `package.json` com jest, `go.mod` ou `Cargo.toml` não escolhe mais `python-pytest` por engano: o preset passa a ser `node-jest`, `go-test` ou `rust-cargo`. Na 2.3.11 o `python-pytest` rodava o runner errado.

### Exemplo: sobrescrevendo o comando e adicionando exclusões

```json
{
  "preset": "python-pytest",
  "test_command": "pytest -x -q src/tests/",
  "fast_command": "pytest -x -q src/tests/ -k smoke",
  "timeout_sec": 60,
  "exclude_globs": ["migrations/**", "scripts/**"]
}
```

### Exemplo: sem preset, globs manuais

```json
{
  "test_command": "make test",
  "production_globs": ["src/**/*.rb"],
  "test_globs": ["spec/**/*_spec.rb"],
  "timeout_sec": 90
}
```

---

## Como funciona

### tdd_guard.py (PreToolUse)

Intercepta toda escrita de arquivo (ferramentas `Write` e `Edit`) **antes** de ela acontecer.

Fluxo de decisão:

1. Se o usuário desligou o guard (ver seção *Para o usuário*), permite sem verificação.
2. Se o arquivo editado não pertence a um projeto com `.claude/tdd-guard.json`, permite (inerte).
   Se a config não foi aprovada (ver *Confiança por repositório*), permite também, com aviso.
3. Classifica o arquivo pelo caminho relativo: `excluded` / `test` / `production` / `ignored`.
4. Se não é `production`, permite. **Escrever ou editar teste nunca é bloqueado.**
5. Se o usuário ativou o modo refatoração (ver seção *Para o usuário*), permite editar produção com suíte verde.
6. Lê o estado mais recente em `$HOME/.claude/state/tdd-guard/<hash>/last-run.json`:
   - Estado ausente: bloqueia com mensagem pedindo um teste vermelho.
   - `ran=false` (runner não executou): **fail-open** com aviso; não bloqueia.
   - `has_red=true`: permite (há teste vermelho, produção pode avançar).
   - `has_red=false` (tudo verde): bloqueia pedindo um novo teste que falhe; para sair do ciclo, peça ao usuário.

Avisos com exit 0 (fail-open, runner que não rodou, erro interno) saem em JSON no stdout,
não em stderr: a doc de hooks diz que o Claude nunca vê stderr de hook com exit 0. O JSON
tem `systemMessage` (mostrado ao usuário, em pt-br) e `hookSpecificOutput.additionalContext`
(lido pelo Claude, junto do resultado da ferramenta, em inglês, com o mesmo sentido). Detalhe técnico
interpolado do plugin (ex.: `invalid JSON`, `timeout`) sai em inglês nos dois. Texto de erro do SO
(`str(e)` de `OSError`) sai no idioma do sistema, sem tradução. O bloqueio (exit 2) não muda: continua
em stderr, em pt-br, que o Claude lê.

### tdd_runner.py (PostToolUse)

Roda após cada escrita de arquivo de produção ou teste.

1. Localiza a raiz do projeto pelo mesmo mecanismo de busca ascendente.
2. Sem aprovação do usuário para a config atual, não executa nada e avisa.
3. Classifica o arquivo; se não é `production` nem `test`, não faz nada.
4. Executa `fast_command` (se definido) ou `test_command` com `shell=True` e `cwd=<raiz>`,
   num grupo de processos próprio. No timeout, mata o grupo inteiro (o shell e os
   processos que ele abriu) e grava `ran=false, reason=timeout`.
5. Grava o resultado em `$HOME/.claude/state/tdd-guard/<hash>/last-run.json`. O `<hash>` é os primeiros 16 hex do SHA-256 do caminho absoluto da raiz do projeto.
6. **Nunca retorna exit code diferente de 0.** O fluxo do Claude Code nunca é interrompido pelo runner.

> O diretório de estado fica sob o `HOME` de quem usa o plugin (`$HOME/.claude/state/...`),
> resolvido em runtime via `os.path.expanduser("~")`. Nenhum caminho é fixado no código.

### Campos gravados no estado

```json
{
  "ran": true,
  "command": "pytest -x -q",
  "exit_code": 1,
  "has_red": true,
  "totals": { "passed": 4, "failed": 1 },
  "tail": "... ultimas 20 linhas da saida ...",
  "ts": 1749740000
}
```

Quando o runner não consegue executar:

```json
{
  "ran": false,
  "reason": "timeout",
  "ts": 1749740000
}
```

---

## Para o usuário (não para o modelo)

Esta seção é para quem opera o projeto. Desligar o guard ou mudar de fase é decisão do usuário, feita no ambiente da sessão ou no `.claude/tdd-guard.json`.

### Desligar o guard na sessão atual

```bash
export TDD_GUARD=off
```

Todos os hooks ficam inertes até o fim da sessão do terminal. Nenhum arquivo é modificado.

### Modo refatoração (suíte verde, sem novo teste)

```bash
export TDD_PHASE=refactor
```

Permite editar produção mesmo com `has_red=false`. Use quando a suíte já passou e você quer reorganizar código sem adicionar funcionalidade nova.

### Isentar arquivos pelo caminho

No `.claude/tdd-guard.json`:

```json
{
  "preset": "python-pytest",
  "exclude_globs": [
    "prototypes/**",
    "scripts/**",
    "migrations/**",
    "setup.py"
  ]
}
```

Arquivos que casam com `exclude_globs` são classificados como `excluded` e nunca bloqueados, independente do estado da suíte.

---

## Classificação de arquivos

A precedência é: `excluded` > `test` > `production` > `ignored`.

Um arquivo `pkg/test_x.py` casa tanto com `test_globs` (`**/test_*.py`) quanto com `production_globs` (`**/*.py`), mas é classificado como `test` porque teste tem precedência sobre produção.

---

## Executor isolado e limite de processos

O `tdd_runner` roda `test_command` (ou `fast_command`) com `shell=True` e
`cwd` na raiz do projeto. O `timeout_sec` (120 s por padrão, teto de 170 s) corta a execução,
mas não há limite de processos nem de memória. Por isso, teste que abre janela,
usa o foco ou o input, ou roda binário sob teste **não deve rodar na sessão viva
do usuário**. Aponte `test_command` para um executor isolado com limite de
processos e de memória.

Exemplo com Docker (Podman aceita as mesmas opções):

```json
{
  "test_command": "docker run --rm --pids-limit 256 --memory 2g --cpus 2 -v \"$(pwd):/work\" -w /work <imagem-de-teste> pytest -x -q",
  "timeout_sec": 170
}
```

- `<imagem-de-teste>`: imagem com as dependências do projeto.
- `--pids-limit` limita o número de processos (corta laço que cria processo sem fim);
  `--memory` e `--cpus` limitam recursos.
- O `timeout_sec` continua valendo: estourou o prazo, o runner registra `ran: false`
  e o guard permite a edição com aviso.
- Sem executor isolado disponível, a suíte roda no host. Quem decide aceitar isso
  é o usuário; as regras do usuário sobre isolamento prevalecem.
- Desligar o guard ou entrar em modo refatoração é decisão do usuário (ver seção *Para o usuário*).

## Limitações conhecidas

- **Custo de execução a cada edição:** a suíte roda após cada `Write`/`Edit` em arquivo relevante. Use `fast_command` para rodar um subset de testes mais rápido (ex: apenas a tag `smoke` ou os testes do módulo atual).
- **Erro de coleta conta como red:** se o pytest falha na fase de coleta (import error, fixture quebrada), o exit code é diferente de zero, logo `has_red=true`. Isso é intencional: um projeto com suíte quebrada não está verde.
- **Exit code 126/127 = fail-open:** se o binário do test runner não for encontrado (ex: `pytest` não instalado no venv ativo), o runner grava `ran=false` e o guard faz fail-open com aviso. Nenhuma edição é bloqueada; corrija o `test_command` ou o ambiente.
- **Timeout = fail-open:** suíte que excede `timeout_sec` grava `ran=false, reason=timeout`. O guard também faz fail-open. Aumente o `timeout_sec` (até o teto de 170 s, abaixo dos 180 s que o Claude Code dá ao hook) ou use `fast_command`.
- **Nenhum arquivo de configuração = nenhum efeito:** o hook nunca atua em projetos sem `.claude/tdd-guard.json`. Isso é intencional.

---

## Estrutura de arquivos

```
hooks/
    tdd_common.py        # lógica pura: presets, classify, estado, glob_match
    tdd_guard.py         # PreToolUse: evaluate() -> (exit_code, msg)
    tdd_runner.py        # PostToolUse: run_suite() -> dict; grava estado
    tdd_trust.py         # CLI do usuário: approve / revoke / list
    tests/
        conftest.py
        test_tdd_common.py
        test_tdd_guard.py
        test_tdd_runner.py
        test_tdd_trust.py
    README-tdd.md        # este arquivo

$HOME/.claude/state/tdd-guard/
    <hash16>/
        last-run.json    # estado mais recente por projeto
    trust/
        trust.json       # aprovações do usuário, por raiz (0600)
    notified/            # marcadores de aviso já mostrado na sessão
```

Os hooks resolvem o módulo irmão `tdd_common` inserindo o próprio diretório
(`pathlib.Path(__file__).parent`) no `sys.path` em runtime; funcionam de
qualquer cwd, sem depender de variável de ambiente ou caminho fixo.

Para rodar a suíte do próprio hook (a partir da raiz do plugin):

```bash
python3 -m pytest hooks/tests/ -v
```

---

## Registro no plugin

O plugin registra os hooks em `hooks/hooks.json` (eventos `PreToolUse` e
`PostToolUse`), usando `${CLAUDE_PLUGIN_ROOT}` para resolver o caminho dos
scripts. Nada precisa ser configurado manualmente em `settings.json` quando o
plugin está instalado.

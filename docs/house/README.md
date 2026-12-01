# docs/house: manuais canônicos da casa (cópia de distribuição)

Sincronizado a partir do **vault claudebrain** (autoridade) pelo script `scripts/sync_house.py`. Se o usuário tiver o vault na máquina, **o vault prevalece** em conflito material; senão use esta cópia.

Esta pasta é **gerada**: não editar à mão. Para regenerar, rode `python3 scripts/sync_house.py --vault <raiz do vault> --write`; para conferir, `--check` (sai 1 se algum arquivo divergir do vault).

| Campo | Valor |
|---|---|
| Origem | raiz do vault claudebrain (caminho omitido por privacidade; informe `--vault`) |
| Gaps no vault | **nenhum** (12/12 presentes) |
| Segredos | sem tokens/credenciais reais (ver scan abaixo) |
| Data de sync | `sync_date` no cabeçalho de cada arquivo |

## Lista dos 12 arquivos (10 manuais, `audit-seo` e o CLAUDE do vault)

| # | Arquivo house | Origem vault | Status |
|---|---|---|---|
| 1 | [CONTRACT.md](CONTRACT.md) | `CONTRACT.md` | OK |
| 2 | [TESTES.md](TESTES.md) | `TESTES.md` | OK |
| 3 | [TOOLING.md](TOOLING.md) | `TOOLING.md` | OK |
| 4 | [pipeline_release_1.0.md](pipeline_release_1.0.md) | `pipeline_release_1.0.md` | OK |
| 5 | [DEPLOY_CHECKLIST.md](DEPLOY_CHECKLIST.md) | `DEPLOY_CHECKLIST.md` | OK |
| 6 | [lideranca_pipeline_release.md](lideranca_pipeline_release.md) | `lideranca_pipeline_release.md` | OK |
| 7 | [ORG.md](ORG.md) | `ORG.md` | OK |
| 8 | [Standards.md](Standards.md) | `Standards.md` | OK (**ausente** no plugin antes da CONS-04B) |
| 9 | [AGILE.md](AGILE.md) | `AGILE.md` | OK |
| 10 | [AUDITORIAS.md](AUDITORIAS.md) | `AUDITORIAS.md` | OK |
| 11 | [audit-seo.md](audit-seo.md) | `audit-seo.md` | OK (domínio pessoal vira `{{DOMINIO_PRODUCAO}}`, T4) |
| 12 | [CLAUDE-vault.md](CLAUDE-vault.md) | `CLAUDE.md` do vault | OK (nome diferente de propósito: não é CLAUDE.md do plugin nem carregado de subpasta; caminho virou "na raiz do vault", T3a) |

Cada arquivo começa por um bloco HTML comment (`docs/house sync`) com origem, data, contagem de transformações e a regra de precedência. O **corpo** (após `-->\n`) é o do vault com as transformações de privacidade listadas abaixo. Sem transformação aplicada, o corpo é byte-idêntico ao vault.

## Transformações (todas de privacidade ou estruturais)

| Id | O que faz |
|---|---|
| T1 | Sai a linha que contém wikilink de `Projects/` ou `Areas/` (nomes de projetos e áreas pessoais). |
| T2 | A linha de autoridade pessoal vira o parágrafo padrão do plugin: "Quem opera este plugin é o líder supremo e soberano desta organização." |
| T3a | Caminho do vault na frase "cuja CWD esteja dentro de" vira "na raiz do vault". Roda antes da T3. |
| T3 | Caminho que começa na raiz de usuário vira `<caminho local removido>`. |
| T4 | Linha "- Dominio previsto em producao:" vira `{{DOMINIO_PRODUCAO}}`. |
| T5 | Link markdown relativo cujo alvo não existe em `docs/house` (marca `link-externo`, separada das de privacidade) vira só o nome do arquivo, sem link. Ex.: o link para um arquivo fora desta pasta vira o nome dele como texto simples. |

Nenhuma transformação altera o conteúdo do texto; T5 só tira o link de alvos fora de `docs/house`. Wikilinks `[[X]]` de outros tipos, URLs, âncoras e os links para arquivos desta pasta ficam como estão no vault.

Caminho do vault para o `--check` local: `--vault`, depois a variável `BIGTECH_VAULT`, depois o arquivo local `~/.config/bigtech/vault_path` (uma linha, fora do repo).

## SHA-256

- **`hmac_vault_sha256`**: HMAC-SHA256 do texto do vault com uma chave local que não está no repo (`~/.config/bigtech/sync_house.key`, modo 600). Autentica a versão do vault sincronizada. Não há sha256 do texto do vault em lugar nenhum desta pasta: o texto antes da redação tem pouca entropia (nomes de projeto, caminhos), e um hash cru permitiria testar palpites até desfazer a redação. Sem a chave, `--check` sai 3 e avisa que não conferiu a versão do vault.
- **`sha256_corpo_transformado`**: hash do corpo depois das transformações, com prefixo de domínio `corpo-transformado`. É o que está no arquivo; não é o hash do vault.

<!-- sync:tabela inicio -->
| File | hmac_vault_sha256 (local key) | sha256_transformed_body | Transformations applied |
|---|---|---|---|
| CONTRACT.md | `b80805dab3a5277249038850c9686d77d2b5cea561ca36d301e87969aaaccd38` | `e181016eb80fb244b63d260b7483d4fbc0062574cbce38fb8d6f1eaf6909bf9a` | T1 |
| TESTES.md | `dd97cea88d0a1e63be3733c1f949089ae9e100b0adc1109c62566fa099c06c9b` | `2cf55251e5256b7c4bb5808a1dd8a881271ad4a69242c018a1736e0630bca5cd` | T1 |
| TOOLING.md | `6877ecad80d50266a55b10d8826ee892d69b982d266afe64d67484ca96d4edcd` | `827fb0dc01e41f499f3c01a58cd5935fd4d65a82b9487dbcf3e66b8cefea5c75` | none |
| pipeline_release_1.0.md | `83f197c6d757380dbeb06fc1748459c1ab67a3c816839b8e40f58fc60b8c54de` | `b0a2c67d75d9f723917601573603c9fefd90ba3ec0a21fed06ca0b44090d3bd2` | none |
| DEPLOY_CHECKLIST.md | `5c0f3c3311c99d6f8187fdb331a1f0c412307e9eb61c954c51e508edaed6334b` | `58cc94da30337e0897b329d59b2e8f73ffa788f1c82c810f544ade7dca177527` | T1 |
| lideranca_pipeline_release.md | `5cc0c2094619f93ca840129448c63d45f229ad3c6d9b56398cd28c8ceaff021f` | `f7088e277848e3c52097e0bbe4ad1076ebd9e44823fcb35277c5dcbbd25ad780` | none |
| ORG.md | `2a0e860605fa4314150ac8c9add0a0cf596e00b76b373a9872c5746a353bca46` | `114d1b431ef210bdfde615e97799261cc8b7938dd61d61417321146732ad6e23` | T2 |
| Standards.md | `95cbda6ed863162d9138021292e07296644c3c2c87a17a5ab028711e10c02ff6` | `ed770974330002a14f1c49577cc74257433e5f801cf8b53fe1160558e9eec140` | T1 |
| AGILE.md | `90dcdf912582575561e4292c1b3277adc5bf5214921e89e8785bd129f92bfeab` | `e74b958f76b8361f24428643f73c0ff9d2d2aafe9c9377a352d0ae70c9f7fa1d` | T1 |
| AUDITORIAS.md | `93ef36e33c70d31906601cde1638abfb7f74d5f066fdbca492538c365e80832f` | `13016b9511f7c60b94d13ca88d65d4f0b166f546d0c6fd7649d52804ff64f4e0` | T1 |
| audit-seo.md | `43d64f35b92ca5aeb28f32baaf3e153275faa9bf6686011a97c8cafd6ecbb946` | `f78703b12f9c4d1d1b6ec4a4f9f3b4dc57fcffe40074f0faeb5bf5c8450e17d3` | T4 |
| CLAUDE-vault.md | `083f601dff7b20e1343da79460941533f38a02bc01458c0d4f32f27e78f14635` | `efeeffb634df69fbbbc995258b8b3d1609c483d86ab1fb2bc5f63e3d2cbbca30` | T3a, T5 |
<!-- sync:tabela fim -->

## Caminhos antigos (removidos)

As cópias antigas dos manuais, que ficavam na pasta de manuais legada e nos arquivos soltos de `docs/` (raiz), saíram do plugin na CONS-13. A cópia canônica é esta pasta, `docs/house/`. Os históricos das cópias antigas ficam no git e nos relatórios de `docs/campanha/`.

**Canônico de distribuição:** `docs/house/`.  
**Autoridade com vault local:** vault claudebrain na raiz.

## Scan de segredos (2026-08-16)

Comando: `rg -i 'password|token|api_key|secret' docs/house/`

**Veredito: LIMPO de credenciais reais.** Hits são falso-positivos documentais:

| Classe | Exemplos |
|---|---|
| Header de sync | `sem segredos: não incluir tokens/credenciais` (12×) |
| Política / checklist | T8 secrets scan, "No hardcoded secrets", gitleaks, age+sops |
| Design tokens | "design token system", "theme tokens", "Tokens (cores, tipografia…)" |
| Anti-exemplos no CONTRACT §8.2 | strings fictícias `sk-live-abc123xyz789`, `token=mypassword`, `limitless_api_key` (ilustram o que **não** fazer) |

## Re-sync

Quando o vault mudar materialmente:

1. Rodar `python3 scripts/sync_house.py --vault <raiz do vault> --write` (regenera os 12 arquivos e a tabela acima; exige a chave local e o vault).
2. Rodar `python3 scripts/sync_house.py --vault <raiz do vault> --check` antes de commitar (saída 0 = em dia; 3 = sem chave, não conferido).
3. Commit local; push só com autorização do líder.

# docs/house: canonical house manuals (distribution copy)

Synced from the **claudebrain vault** (authority) by the script `scripts/sync_house.py`. If the user has the vault on this machine, **the vault prevails** in a material conflict; otherwise use this copy.

This folder is **generated**: do not edit it by hand. To regenerate, run `python3 scripts/sync_house.py --vault <vault root> --write`; to check, run `--check` (exits 1 if any file diverges from the vault).

| Field | Value |
|---|---|
| Source | claudebrain vault root (path omitted for privacy; pass `--vault`) |
| Gaps in the vault | **none** (12/12 present) |
| Secrets | no real tokens or credentials (see the scan below) |
| Sync date | `sync_date` in the header of each file |

## List of the 12 files (10 manuals, `audit-seo` and the vault CLAUDE)

| # | House file | Vault source | Status |
|---|---|---|---|
| 1 | [CONTRACT.md](CONTRACT.md) | `CONTRACT.md` | OK |
| 2 | [TESTES.md](TESTES.md) | `TESTES.md` | OK |
| 3 | [TOOLING.md](TOOLING.md) | `TOOLING.md` | OK |
| 4 | [pipeline_release_1.0.md](pipeline_release_1.0.md) | `pipeline_release_1.0.md` | OK |
| 5 | [DEPLOY_CHECKLIST.md](DEPLOY_CHECKLIST.md) | `DEPLOY_CHECKLIST.md` | OK |
| 6 | [lideranca_pipeline_release.md](lideranca_pipeline_release.md) | `lideranca_pipeline_release.md` | OK |
| 7 | [ORG.md](ORG.md) | `ORG.md` | OK |
| 8 | [Standards.md](Standards.md) | `Standards.md` | OK (**absent** from the plugin before CONS-04B) |
| 9 | [AGILE.md](AGILE.md) | `AGILE.md` | OK |
| 10 | [AUDITORIAS.md](AUDITORIAS.md) | `AUDITORIAS.md` | OK |
| 11 | [audit-seo.md](audit-seo.md) | `audit-seo.md` | OK (personal domain becomes `{{DOMINIO_PRODUCAO}}`, T4) |
| 12 | [CLAUDE-vault.md](CLAUDE-vault.md) | `CLAUDE.md` of the vault | OK (the name differs on purpose: it is neither the plugin's CLAUDE.md nor loaded from a subfolder; the path became "at the vault root", T3a) |

Each file starts with an HTML comment block (`docs/house sync`) that holds the origin (`origem`), the `sync_date`, the count of transformations (`transformacoes`) and the precedence rule (`regra`). The **body** (after `-->\n`) is the vault's text with the privacy transformations listed below. With no transformation applied, the body is byte-identical to the vault.

## Transformations (all privacy or structural)

| Id | What it does |
|---|---|
| T1 | Removes the line that contains a wikilink to `Projects/` or `Areas/` (names of personal projects and areas). |
| T2 | The line starting with `**O usuário (<name>)` or `**The user (<name>)` becomes the plugin's standard paragraph: "Whoever operates this plugin is the supreme and sovereign leader of this organization." |
| T3a | In the vault path phrase "cuja CWD esteja dentro de" (or "whose CWD is inside"), the path becomes "at the vault root". Runs before T3. |
| T3 | A path that starts at the user root (the prefix mounted in the script) becomes `<local path removed>`. |
| T4 | In the line "- Dominio previsto em producao:" (or "- Planned production domain:"), the value becomes `{{DOMINIO_PRODUCAO}}`. |
| T5 | A relative markdown link whose target does not exist in `docs/house` (marked `link-externo`, kept apart from the privacy marks) becomes just the file name, without a link. Example: a link to a file outside this folder becomes its name as plain text. |

No transformation changes the text content. T5 only removes the link to targets outside `docs/house`. Wikilinks `[[X]]` of other kinds, URLs, anchors and links to files in this folder stay as they are in the vault.

Vault path for the local `--check`: `--vault`, then the `BIGTECH_VAULT` variable, then the local file `~/.config/bigtech/vault_path` (one line, outside the repo).

## SHA-256

- **`hmac_vault_sha256`**: HMAC-SHA256 of the vault text, with a local key that is not in the repo (`~/.config/bigtech/sync_house.key`, mode 600). It authenticates the synced vault version. No plain sha256 of the vault text exists anywhere in this folder: the text before redaction has little entropy (project names, paths), so a raw hash would allow guessing until the redaction is undone. Without the key, `--check` exits 3 and prints a line starting with `NAO CONFERIDO:` (the vault version was not authenticated).
- **`sha256_corpo_transformado`**: hash of the body after the transformations, with the domain prefix `corpo-transformado`. This is what is in the file; it is not the hash of the vault.

<!-- sync:tabela inicio -->
| File | hmac_vault_sha256 (local key) | sha256_transformed_body | Transformations applied |
|---|---|---|---|
| CONTRACT.md | `b80805dab3a5277249038850c9686d77d2b5cea561ca36d301e87969aaaccd38` | `e181016eb80fb244b63d260b7483d4fbc0062574cbce38fb8d6f1eaf6909bf9a` | T1 |
| TESTES.md | `dd97cea88d0a1e63be3733c1f949089ae9e100b0adc1109c62566fa099c06c9b` | `2cf55251e5256b7c4bb5808a1dd8a881271ad4a69242c018a1736e0630bca5cd` | T1 |
| TOOLING.md | `6877ecad80d50266a55b10d8826ee892d69b982d266afe64d67484ca96d4edcd` | `827fb0dc01e41f499f3c01a58cd5935fd4d65a82b9487dbcf3e66b8cefea5c75` | none |
| pipeline_release_1.0.md | `f8021fa8b8a573b3f17570bcc94d24b10be4e009a2ae86762fdabdb55b49e8f0` | `457462255b5206304f1ce13cffc3735fcf64676dee52e13916d2d0379306a31a` | none |
| DEPLOY_CHECKLIST.md | `5c0f3c3311c99d6f8187fdb331a1f0c412307e9eb61c954c51e508edaed6334b` | `58cc94da30337e0897b329d59b2e8f73ffa788f1c82c810f544ade7dca177527` | T1 |
| lideranca_pipeline_release.md | `5cc0c2094619f93ca840129448c63d45f229ad3c6d9b56398cd28c8ceaff021f` | `f7088e277848e3c52097e0bbe4ad1076ebd9e44823fcb35277c5dcbbd25ad780` | none |
| ORG.md | `2a0e860605fa4314150ac8c9add0a0cf596e00b76b373a9872c5746a353bca46` | `114d1b431ef210bdfde615e97799261cc8b7938dd61d61417321146732ad6e23` | T2 |
| Standards.md | `95cbda6ed863162d9138021292e07296644c3c2c87a17a5ab028711e10c02ff6` | `ed770974330002a14f1c49577cc74257433e5f801cf8b53fe1160558e9eec140` | T1 |
| AGILE.md | `90dcdf912582575561e4292c1b3277adc5bf5214921e89e8785bd129f92bfeab` | `e74b958f76b8361f24428643f73c0ff9d2d2aafe9c9377a352d0ae70c9f7fa1d` | T1 |
| AUDITORIAS.md | `93ef36e33c70d31906601cde1638abfb7f74d5f066fdbca492538c365e80832f` | `13016b9511f7c60b94d13ca88d65d4f0b166f546d0c6fd7649d52804ff64f4e0` | T1 |
| audit-seo.md | `43d64f35b92ca5aeb28f32baaf3e153275faa9bf6686011a97c8cafd6ecbb946` | `f78703b12f9c4d1d1b6ec4a4f9f3b4dc57fcffe40074f0faeb5bf5c8450e17d3` | T4 |
| CLAUDE-vault.md | `083f601dff7b20e1343da79460941533f38a02bc01458c0d4f32f27e78f14635` | `efeeffb634df69fbbbc995258b8b3d1609c483d86ab1fb2bc5f63e3d2cbbca30` | T3a, T5 |
<!-- sync:tabela fim -->

## Old paths (removed)

The old copies of the manuals, which lived in the legacy manuals folder and in the loose files at the `docs/` root, left the plugin in CONS-13. The canonical copy is this folder, `docs/house/`. The history of the old copies stays in git and in the reports under `docs/campanha/`.

**Canonical for distribution:** `docs/house/`.  
**Authority with a local vault:** the claudebrain vault at the root.

## Secret scan (2026-08-16)

Command: `rg -i 'password|token|api_key|secret' docs/house/`

**Verdict: CLEAN of real credentials.** The hits are documentary false positives:

| Class | Examples |
|---|---|
| Sync header | `sem segredos: não incluir tokens/credenciais` (12×) |
| Policy / checklist | T8 secrets scan, "No hardcoded secrets", gitleaks, age+sops |
| Design tokens | "design token system", "theme tokens", "Tokens (cores, tipografia…)" |
| Anti-examples in CONTRACT §8.2 | fictitious strings `sk-live-abc123xyz789`, `token=mypassword`, `limitless_api_key` (they illustrate what **not** to do) |

## Re-sync

When the vault changes materially:

1. Run `python3 scripts/sync_house.py --vault <vault root> --write`. It regenerates the 12 files and the table above, and requires the local key and the vault. It prints `docs/house gravado: 12 manuais e README`.
2. Run `python3 scripts/sync_house.py --vault <vault root> --check` before committing. Exit 0 = up to date (it prints `docs/house em dia com o vault (versao autenticada por HMAC)`); exit 3 = no local key, not verified.
3. Local commit; push only with the leader's authorization.

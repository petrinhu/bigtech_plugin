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
| T6 | A wikilink whose target does not resolve to a file in `docs/house` (marked `link-externo`, CONS-10A) becomes plain text: the alias (label) when there is one, otherwise the target name, without folder, anchor or `.md`. A wikilink that resolves to a file in this folder stays as it is. Code (inline spans between backticks and fenced blocks) is not touched. |

Why the wikilinks to targets outside the folder used to stay: T6 did not exist yet. Those targets (PARA folders, memory notes, the vault's TODO and CLAUDE) do not exist in the plugin, so an Obsidian link would point to nothing here. T6 keeps only the readable text, and the output never contains the vault path: it is the name or the label. Wikilinks in code are not links, so they stay (for example the C++ attribute `[[nodiscard]]`).

No transformation changes the text content, except T5 and T6, which turn a link into its text. URLs, anchors, links to files in this folder and wikilinks that resolve here stay as they are in the vault.

Vault path for the local `--check`: `--vault`, then the `BIGTECH_VAULT` variable, then the local file `~/.config/bigtech/vault_path` (one line, outside the repo).

## SHA-256

- **`hmac_vault_sha256`**: HMAC-SHA256 of the vault text, with a local key that is not in the repo (`~/.config/bigtech/sync_house.key`, mode 600). It authenticates the synced vault version. No plain sha256 of the vault text exists anywhere in this folder: the text before redaction has little entropy (project names, paths), so a raw hash would allow guessing until the redaction is undone. Without the key, `--check` exits 3 and prints a line starting with `NAO CONFERIDO:` (the vault version was not authenticated).
- **`sha256_corpo_transformado`**: hash of the body after the transformations, with the domain prefix `corpo-transformado`. This is what is in the file; it is not the hash of the vault.

<!-- sync:tabela inicio -->
| File | hmac_vault_sha256 (local key) | sha256_transformed_body | Transformations applied |
|---|---|---|---|
| CONTRACT.md | `67b8e8fdd1ad6c0e9917ff46c18b2e986a53ee5a915872e9247aba1334bdb8e7` | `e9e113b8dd7f70987f61dd1788354c6541ce3ded5ccb6d21b4a6a3fa9410e79e` | T1, T6 |
| TESTES.md | `a31477b5e23121b3a0ce782834d36aa13b72751fae93a7966ad849419f726cc7` | `9eef23024dc6b986458c813c00f0d86b31ff58b6760e65943aa87a5e39505c34` | T1, T6 |
| TOOLING.md | `2921bd8f193fce90bde52a5f135895882ffba07b4e967d74c211ab49e9313547` | `7f874d26d307ed74b033ced14b853a9e0795587e48ba85ba0fdc1a57ed4dd716` | T6 |
| pipeline_release_1.0.md | `dfdf346ca6de0665e42add5273edda2d58787486cbcf607dd8582199c4614e8c` | `7f984b6d5bf26db7246d687de010c55d357f78ad75f10106a5272bb7b7d1629c` | T6 |
| DEPLOY_CHECKLIST.md | `5c0f3c3311c99d6f8187fdb331a1f0c412307e9eb61c954c51e508edaed6334b` | `0619b2a639af60214783466d4571df91da7088f161252559168f3811b09828ca` | T1, T6 |
| lideranca_pipeline_release.md | `5cc0c2094619f93ca840129448c63d45f229ad3c6d9b56398cd28c8ceaff021f` | `7ac3fe6bcf8dcf4d47b089ec00a1195e9f846d1d194860da74da39b70bc1f393` | T6 |
| ORG.md | `2a0e860605fa4314150ac8c9add0a0cf596e00b76b373a9872c5746a353bca46` | `617a81b67abc95b223b21ed4978f6ae84150f256ce3f02f6ecdb28580ba6f4f6` | T2, T6 |
| Standards.md | `ca8a08098f367dd54c5faeabcdf825764ca89e3fc159261efae98108fb2d915b` | `973df48d941f561aa811799cb0bb0234c0b05a825b38439abfc216d7c6f0fc0f` | T1, T6 |
| AGILE.md | `88dcf7ae2ce658591ef6e1c98f8efd58764e7fbdb6d4d08f15aab0106fcaea85` | `f45e43c0387fddd9bf3cf752601283bb7555e32392287209a82ce838a617d41a` | T1, T6 |
| AUDITORIAS.md | `f039c7e0bc79fdd39424effb44dff1a917c586cb461093ab47c740d067cc6161` | `967de35dce5c00672286fd073acae269b48cda6fe5a752566ee1d790db46642e` | T1, T6 |
| audit-seo.md | `43d64f35b92ca5aeb28f32baaf3e153275faa9bf6686011a97c8cafd6ecbb946` | `f78703b12f9c4d1d1b6ec4a4f9f3b4dc57fcffe40074f0faeb5bf5c8450e17d3` | T4 |
| CLAUDE-vault.md | `e4670d5d88fdede3bf0051b1e32cc92b6e760c238843e094253968b69381a9dd` | `669b019a07890fdd97028690f98b4c5153eb952eb9a3b50ed269f93f78b6b777` | T3a, T5 |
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

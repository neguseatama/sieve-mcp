# docs/skills.md — the skills of the repository

## English

The repository carries three agent skills, each one folder with a
`SKILL.md` file whose frontmatter carries the `name` and the
`description` an agent indexes:

| Folder | What it teaches |
| --- | --- |
| `skills/sieve-share-safely/` | Hand an external file or folder to an agent safely: observe, prepare, measure, read. |
| `skills/sieve-notes-material/` | Turn a selection of the vault's notes into a shareable material and read it under a token budget. |
| `skills/sieve-verify-reply/` | Check a reply against the material it was written from, and re-check the run records. |

To install a skill into an agent environment, copy the skill's folder
(as `skills/<name>/SKILL.md`) into the folder the agent reads its
skills from - for a Claude Code install, that is the `skills/` folder
of the project or of the user. The agent picks the skill up by its
frontmatter; nothing else is needed. Formats that bundle skills as a
plugin archive or a store package are not shipped by this repository.

## 日本語

リポジトリは 3 つのエージェント用スキルを運びます。各スキルは 1
フォルダで、`SKILL.md` のフロントマターにエージェントが読む `name` と
`description` を置きます。

| フォルダ | 教えること |
| --- | --- |
| `skills/sieve-share-safely/` | 外部のファイルやフォルダを、観測 → 共有コピーの作成 → 計測 → 読み出しの順で安全に渡す手順。 |
| `skills/sieve-notes-material/` | ノート群の選択範囲を共有できる材料にして、トークンの予算に合わせて読む手順。 |
| `skills/sieve-verify-reply/` | 返答を材料と照らして観測し、処理記録を再確認する手順。 |

スキルをエージェント環境へ入れるときは、スキルのフォルダを
（`skills/<name>/SKILL.md` の形のまま）エージェントがスキルを読む
フォルダへ置きます。Claude Code なら、プロジェクトまたは利用者の
`skills/` フォルダがその場所です。エージェントはフロントマターで
スキルを見つけます。プラグインの束やストアの形式での同梱は、この
リポジトリは行いません。

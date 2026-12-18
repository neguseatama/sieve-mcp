# docs/tools.md — 道具の入力と応答の形

起動:

```
sieve-mcp-server --root DIR [--root DIR ...] --out DIR
                 [--max-read-chars N] [--max-file-bytes N] [--max-files N]
                 [--numbered-names]
```

- `--root` は 1 つ以上・`--out` は必須。いずれも存在するフォルダで、互いを含んではいけない（違反は終了符号 2）。
- `--max-read-chars` は `read_handoff` の 1 回の長さの上限（既定 8,000・上限 20,000）。`--max-file-bytes` は 1 ファイルのバイト上限（既定 5 MiB）。`--max-files` は 1 回の実行のファイル数の上限（既定 512）。
- `--numbered-names` は、応答に出るファイルの名前を連番に替える起動時フラグ（既定は無効・末尾の節）。

すべての道具の入力は JSON Schema つきのオブジェクトで、`tools/list` の `inputSchema` が正。未知の鍵・欠けた鍵・型の違いは `invalid_arguments`。応答は `structuredContent`（下の形）と、同じ内容の JSON 文字列 1 個の `content` の両方で、失敗には `isError: true` がつく。

## 誤りの 8 語（閉じた一覧）

| 語 | 固定文 |
| --- | --- |
| `path_not_allowed` | The path is not allowed. |
| `not_found` | The path does not exist. |
| `not_a_regular_file` | The path is not a regular file. |
| `too_large` | The file or the folder exceeds the size limits. |
| `unsupported_type` | The file type is not supported. |
| `invalid_arguments` | The tool arguments are invalid. |
| `run_failed` | The engine run failed. |
| `read_not_allowed` | Reading this file is not allowed. |

失敗の応答は `{"ok": false, "code": <語>, "message": <固定文>}`。例外の文面・パス・ファイル名は入らない。

## パスの規則

- 道具の引数のパスは、`--root` からの相対パス。絶対パスは、その実体がいずれかの `--root`（読む側）または `--out`（読み返す側）の中にあるときだけ受け付ける。
- `..` を含む形・途中にシンボリックリンクを含む形・特殊ファイルは、常に `path_not_allowed` または `not_a_regular_file`。
- 応答に出るパスは、`--root` または `--out` からの相対パスで、区切りはどの OS でも `/`。

## prepare_for_sharing

- 入力: `path`（必須）・`name`（出力フォルダの名前・省略可）・`same_value`（省略可・真なら同じ値に同じ記号）。
- `path` はファイルでもフォルダでもよい。フォルダは Gate の ingest が `.obsidian/`・`.trash/` を読み飛ばす。
- 出力フォルダは `--out` の下の連番（`0001`、`0002`、…）。`name` を与えたときはその名前（英数字と `.`・`-`・`_`・64 文字まで・既存は `invalid_arguments`）。
- 応答: `output_dir`（`--out` からの相対）・`items`（`path`・`status`（`flagged` / `clean` / `unobserved`）・理由の語・`redact_spans`（そのファイルの置き換えの件数））・`hidden_kinds`（隠れた文字の種類の語ごとの件数: `zero_width_space`・`word_joiner`・`bom_mid_text`・`tag_chars`・`bidi_control`）・`redactions`（`total`（実行全体の置き換えの件数）と `by_mode`（モードの語ごとの件数・語の昇順。語は Tray の受領書が運ぶ `label` / `same-value`））・`handoff_files`（`handoff/` のファイル名と大きさ）・`record_digest`（`sha256:` つき・同じ中身なら場所が変わっても同じ値）。置き換えた値・元の値の文字は出ない。件数 0 のときも `redactions` と `redact_spans` は出る（`total` は 0・`by_mode` は空）。

## read_handoff

- 入力: `path`（必須・`--out` の下の `handoff/` の中）・`offset`・`limit`・`chunk`・`max_tokens`・`diet`（いずれも省略可）。
- 読めるのは拡張子 `.txt` / `.md` / `.html` / `.csv` の UTF-8 のテキストだけ。`local/` は `read_not_allowed`、受領書の JSON は `unsupported_type`、UTF-8 でない本文も `unsupported_type`。
- 通常の読みは `offset`・`limit` の区切り（既定の上限は `--max-read-chars`）。
- 予算の読み: `chunk`（1 から）と `max_tokens`（1 以上）を一緒に指定すると、Notes の分割が切った `chunk` 番目の塊の本文を返す。`chunk` 単独・`max_tokens` 単独・`offset`・`limit` との同時指定は `invalid_arguments`。範囲外の `chunk` も `invalid_arguments`。応答に `chunk`・`chunk_count`・`chunk_tokens`・`oversize` が加わり、`next_offset` は `null`。`--max-read-chars` を超える塊は切らずに `invalid_arguments`。
- `diet`（真偽・省略可）: 真なら本文に Notes のダイエットを適用してから読む（`offset`・`limit` と `chunk` の両方と併用できる）。`total_chars` は適用後の文字数。ファイルは書き変わらない。
- 応答: `content`・`total_chars`・`next_offset`（終わりでは `null`）。

## inspect_token_budget

- 入力: `path`（必須・`--out` の下の `handoff/` の中。`read_handoff` と同じ読める範囲の規則）・`max_tokens`（省略可・整数 1 以上）。
- 応答（キーの昇順）: `path`・`metrics`（`bytes`・`chars`・`lines`・`tokens`。Notes の計測の値。大きさは UTF-8 の保存形）・`diet`（`tokens`・`saved_tokens`・`saved_percent`・`applied`（ダイエットの語ごとの回数・語の昇順）。適用した場合の数値だけ。ファイルは書かない）・`chunks`（`max_tokens` を渡したときだけ: `count`・`oversize_count`・`tokens`（各塊のトークン数）。ファイルの本文そのものの分割）。
- 本文・見出し・キーワードの文字は出ない。

## analyze_handoff_structure

- 入力: `path`（必須・`handoff/` の中の `.md` / `.txt`。それ以外は `unsupported_type`）。
- 応答（キーの昇順）:
- `blocks`: ブロックの種類語ごとの件数（Notes の種類語。件数 0 の語は出ない・語の昇順）。
- `headings`: `by_level`（見出しの段ごとの件数・段の昇順）・`count`・`max_level`。
- `sections`: 見出しの行ごとに 1 つ、見出しの前に本文があれば先頭に 1 つ（`preamble: true`・段は 0）。各要素は `index`（1 から）・`level`（見出しの段）・`lines`・`sha256`（その部分の本文の UTF-8 のダイジェスト）・`tokens`（その部分の本文の概算トークン）。部分は見出しの行から次の見出しの行の直前まで（段に関係なく切る）。連結すると元の本文になる。
- `section_count`: 全体の数。部分の数が 200 を超えるときは `sections` を先頭 200 件で切り、`truncated: true` が加わり、`section_count` は全体の数。
- 見出しの文字・本文の文字は出ない。

## observe_hidden_text

- 入力: `path`（必須）・`only_hidden`（省略可）。
- 応答は Tray の `check_paths` の形のまま（`check_version: 1`・`excluded_dirs`・`items`・`summary`）。`items` の `path` は root 相対の POSIX 形に置き換えたもの。本文・種類語の個数以外の文字列は出ない。

## verify_record

- 入力: `record`（`--out` の下の処理記録のパス）・`against`（対象のフォルダ）。
- 処理記録の種類で当てはめが変わる: `sieve-gate` と `sieve-clean` は `against` に記録の出力フォルダ（連番フォルダ）を取り、`sieve-manifest` は `against` に一覧の作成元（連番フォルダの下の `local/staging`）を取る。
- 応答: `overall`（`match` / `differs` / `not_verifiable`）・`scope`・`reasons`（`path` と理由語。理由語は `output_missing` / `output_changed` / `input_missing` / `input_changed` / `item_added` の閉じた集合）・`not_verifiable_reason`（`handoff_incomplete` / `receipt_unreadable` / `receipt_digest_mismatch` / `receipt_version_unsupported` / `settings_unavailable`）。

## remove_metadata

- 入力: `path`（必須・`.jpg` / `.jpeg` / `.png` / `.docx` / `.xlsx` / `.pptx` / `.pdf` が対象、それ以外は `not_applicable`）・`name`（省略可）。
- Tray の clean（`run_clean`）を呼ぶ。元のファイルは書き換えない。コピーは出力フォルダの `handoff/`、除去した値の記録は `local/`（読み返しの対象外）。
- 応答: `output_dir`・`items`（`path`・`status`（`cleaned` / `refused` / `not_applicable`）・`reason`・`format`・`categories_before`・`categories_after`（分類 8 語: `author`・`time`・`software`・`location`・`device`・`title_subject`・`thumbnail`・`custom`）・`content_checksum_match`・`output`）・`record_path`・`record_digest`。除去した値は応答に入らない。

## create_file_list

- 入力: `path`（必須）・`name`（省略可）。
- フォルダの対象は Tray の Gate ingest と同じ走査で `.obsidian/`・`.trash/` を落としてから、Tray の manifest に渡す（一時の staging で実行して消す）。
- 応答: `output_dir`・`file_count`・`overall_sha256`（木全体のチェックサム・64 文字）・`record_path`。

## pack_handoff

- 入力: `path`（必須・`--root` の中のノート群のフォルダ）・`roots`（必須・`path` からの相対パスの配列・1 つ以上）・`hops`・`direction`（`out` / `in` / `both`）・`component`・`where`・`exclude`・`granularity`（`full` / `sections` / `outline` / `info`）・`template`（エンジン同梱の 11 種の名前）・`asks`（テンプレートの問いへの答え・名前から文字列への対応）・`goal`・`constraints`・`budget_tokens`（1 以上）・`diet`（いずれも省略可。渡したものだけがエンジンに渡る）。
- `roots` の各項目は、`path` の中にある普通のファイルでなければならず、外の項目・無い項目は `path_not_allowed` / `not_found` / `not_a_regular_file`。`granularity` と `template` の語は、呼び出し時にエンジンの定数と照合される（サーバーは語の写しを持たない）。
- エンジンの pack を元のノート群に対して実行（読むだけ）し、得られた材料のテキストを、共有コピーと同じ隠れた文字の除去・値の置き換えに通して、新しい連番フォルダの `handoff/pack.md` に書く。`budget_tokens` で分割されたときは `handoff/pack-01.md`、`pack-02.md`、…。`handoff/pack-receipt.json`（受領書）も添う。stage の実行記録は `local/` に入る。
- 応答: `output_dir`・`notes`（材料に入ったノートの数）・`tokens`（エンジンのノート単位の概算の合計）・`parts`（`path` と `tokens` の配列。未分割のときは材料 1 件）・`inspection`（検品の種類ごとの件数だけ。パスは出さない）・`redactions`（`total` と `by_mode`）・`hidden_kinds`・`handoff_files`・`receipt_digest`（受領書のバイト列の sha256・`sha256:` つき）。ノートの本文・見出し・ノート名の文字は出ない。

## check_reply

- 入力: `output_dir`（必須・`--out` の下の実行フォルダ）・`paths`（省略可・その実行の `handoff/` の中の相対パスの配列）・`reply`（必須・200000 文字まで。超えると `invalid_arguments`）・`min_chars`（省略可・既定 8）。
- `paths` を省略すると、`handoff/` の中の `pack*.md` が材料になり、無ければすべての `.visible.txt`（相対パスの昇順）。材料は `read_handoff` と同じ読みの規則（`handoff/` の中・拡張子・大きさ・UTF-8）で読まれ、その実行の `handoff/` の外に逃げる指定は `path_not_allowed` または `read_not_allowed`。
- エンジンの reply check の引用と数式の観測（`exact` / `spacing` / `absent` / `short`）を材料に対して行う。リンクの観測は返さない。
- 応答: `quotes`・`math`（各要素は `type`（引用のみ）・`start_line`・`end_line`・`chars`・`sha256`（先頭 8 桁）・`level`・`matches`（`path` の昇順・`exact` のとき行つき））と `totals`（`quotes`・`quotes_by_level`・`math`・`math_by_level`）。返答の引用・数式・材料の文字は出ない。同じ入力は同じ応答になり、CRLF は LF と同じ観測になる。

## observe_vault

- 入力: `path`（必須・`--root` の下のノート群のフォルダ）・`aliases`（省略可・真なら別名も解決する）・`checks`（省略可・文字列の配列。語は `markdown` / `attachments` / `duplicates` の閉じた集合で、呼び出し時に Notes の定数と照合される（サーバーは語の写しを持たない）。それ以外の語・未知の鍵・型の違いは `invalid_arguments`）。
- 観測のみの道具で、何も書かない。ノートの本体は読むだけで、vault は呼び出しの前後でバイト一致する。
- 応答（キーの昇順）: `path`（問いのフォルダ・root 相対）・`totals`（Notes の `index_vault` の `totals` のうち数値の鍵をそのまま）・`link_states`（同じく `totals` の `link_states`）・`counts`（Notes の `diagnose_vault` の `counts`。件数 0 の語も含む）・`findings`（1 件ごとに `note`・`line`・`kind`。`kind` が `duplicate_note_content` のときだけ `paths`（重複グループのメンバーのパス）と `name`（内容のチェックサム）が加わる）。リンクの名前・本文・見出しの文字は出ない。`findings` は 200 件で切り、超えるときは `truncated: true` が加わる（`counts` は全体の数）。
- 応答のパスの向き: `path` は root 相対、`findings` の `note` と `paths` は問いのフォルダからの相対（`/` 区切り）。

## export_notes

- 入力: `path`（必須・`--root` の下のフォルダ、またはその中の 1 ノート）・`format`（必須・`html` / `epub` / `slides`）・`aliases`（省略可）・`theme`（Notes の `EXPORT_THEMES` の語。`epub` では指定すると `invalid_arguments`）・`math`（`raw` / `mathml`）・`embeds`（Notes の `EXPORT_SITE_EMBEDS` の語。`html` に渡る。`slides` はエンジンの流れに embeds の語が無いため渡せない）・`toc`（真偽。`html` に渡る）・`tag_pages`（真偽・省略可。フォルダの `html` に渡る）・`date_pages`（真偽・省略可。フォルダの `html` に渡る）・`speaker_notes`（Notes の `EXPORT_SLIDES_SPEAKER_NOTES` の語 `keep` / `hide` / `split`。`slides` に渡る）・`footnotes`（Notes の `EXPORT_FOOTNOTES` の語 `raw` / `render`。3 形式のどれにでも渡る。省略は引数を渡さない＝従来と同じバイト）・`highlight`（Notes の `EXPORT_HIGHLIGHT` の語 `none` / `syntax`。`html` と `slides` に渡る。`syntax` はエンジンが色分けの対象とする言語のコードブロックを色分けし、返り値の `highlight`（`blocks`・`languages`・`plain`）も運ぶ）・`paper`（Notes の `EXPORT_PAPER` の語 `a4` / `a5` / `b5` / `letter`。`html` に渡り、出力の `@page` 規則として載る）・`orientation`（Notes の `EXPORT_ORIENTATION` の語 `portrait` / `landscape`。`html` に渡る）・`margin`（Notes の `EXPORT_MARGIN` の語 `narrow` / `normal` / `wide`。`html` に渡り、出力の `@page` 規則として `paper` の規則の後ろに載る。`epub` と `slides` はエンジンの判断で同じ閉じた語で退く）・`author`（文字列。`epub` に渡り、本の `dc:creator` として載る）・`description`（文字列。`epub` に渡り、本の `dc:description` として載る）・`cover`（vault 内の画像の相対パス・`png` / `jpg` / `jpeg` / `gif`。`epub` に渡り、本に `OEBPS/cover.EXT` として載る。応答にバイト列は出ない）・`publisher`（文字列。`epub` に渡り、本の `dc:publisher` として載る）・`rights`（文字列。`epub` に渡り、本の `dc:rights` として載る）・`name`（出力フォルダの名前・省略可）。語は呼び出し時に Notes の定数と照合され、使えない組み合わせは `invalid_arguments`（`speaker_notes` を `html` や `epub` に、`tag_pages`・`date_pages` を `html` 以外やノート 1 つに、`paper`・`orientation` を `html` 以外に、`highlight` を `epub` に、`author`・`description`・`cover`・`publisher`・`rights` を `epub` 以外に指定した場合を含む）。`cover` の画像の内実（有効なバイト・vault の中であること）はエンジンの判断で、外れるときは同じ閉じた語で退く。
- 書き出し先は `--out` の下の連番フォルダの `handoff/`。1 ノートの `html` は `<ノート名>.html`、フォルダの `html` は Notes の `export_vault` の出力一式（フォルダの構造ごと。`tag_pages` でタグごとの頁、`date_pages` でノートの日付の月ごとの頁が加わる）、`slides` は 1 ノートの `.slides.html`（`speaker_notes` が `split` のときは隣に `<名前>.notes.html` も書かれる）、`epub` は `notes.epub`。`handoff/` の下にある限り、既存の `read_handoff` で読み返せる。
- 生成物は Notes のエンジンが書いたバイトのまま置かれる。`pack_handoff` が材料テキストに通す隠れた文字の除去と値の置き換えは通さない（その工程は HTML を可視テキストに変え、EPUB を生成せず、応答の `sha256` がエンジンの値と一致しなくなるため）。原本のノート群は書き変わらず、`--root` の中には何も書かない。
- 応答: `output_dir`（`--out` からの相対）・Notes の返り値の数値と語をそのまま（`chapters`・`links`・`embeds`・`math`・`sha256`・`exit_code`・`tag_pages`・`date_pages` など。エンジンの `path` は実際の `handoff/` の名前に置き換わる。`speaker_notes` が `split` のときはエンジンの `speaker_notes`（`slides_with_notes` と `notes` の件数）・`notes_path`（隣に書かれた注のファイル名）・`notes_sha256` も運ぶ。`footnotes` が `render` のときはエンジンの `footnotes`（`rendered`・`undefined`・`unused` の 3 件数）も運ぶ。`highlight` が `syntax` のときはエンジンの `highlight`（`blocks`・`languages`・`plain`）も、`cover` を渡したときはエンジンの `cover`（`path`・`bytes`・`page`）も運ぶ。フォルダの `html` ではエンジンの `files` の代わりに応答の `files` が名前と大きさを運ぶ）・`files`（`handoff/` の下の名前と大きさ・名前の昇順）。本文の文字は出ない。

## list_vault_tags

- 入力: `path`（必須・`--root` の下のノート群のフォルダ）・`with_notes`（真偽・省略可）。未知の鍵・型の違いは `invalid_arguments`。
- 観測のみの道具で、何も書かない。ノートの本体は読むだけで、vault は呼び出しの前後でバイト一致する。
- 応答（キーの昇順）: `path`（問いのフォルダ・root 相対）・`totals`（Notes の `tags_vault` の `totals` のうち数値の鍵をそのまま）・`tags`（1 件ごとに `name`・`notes`・`occurrences`・`inline`・`frontmatter`。件数の多い順）・`with_notes` が真のときだけ `note_tags`（1 件ごとに `path`（問いのフォルダからの相対・`/` 区切り）と `tags`（`name`・`occurrences`・ノート内のタグの昇順））。
- タグの名前は、`--numbered-names` を付けても置き換えない（道具の目的のため）。本文・見出しの文字は出ない。`tags` と `note_tags` は 200 件で切り、超えるときは `truncated: true` が加わる（`totals` は全体の数）。

## list_vault_attachments

- 入力: `path`（必須・`--root` の下のノート群のフォルダ）。未知の鍵・型の違いは `invalid_arguments`。
- 観測のみの道具で、何も書かない。vault は呼び出しの前後でバイト一致する。
- 応答（キーの昇順）: `path`（問いのフォルダ・root 相対）・`totals`（Notes の `attachments_vault` の `totals` の数値の鍵をそのまま: `attachments`・`referenced`・`unreferenced`・`bytes`・`duplicate_groups`・`duplicate_files`）・`attachments`（1 件ごとに `path`（問いのフォルダからの相対・`/` 区切り）・`bytes`・`sha256`・`referenced_by`（参照したノートの数）・`state`（`referenced` / `unreferenced`））・`duplicates`（同じバイトの添付のグループの、エンジンの形のまま・パスの配列の配列）。
- 本文・見出しの文字は出ない。`attachments` と `duplicates` は 200 件で切り、超えるときは `truncated: true` が加わる（`totals` は全体の数）。

## map_vault_graph

- 入力: `path`（必須・`--root` の下のノート群のフォルダ）・`view`（必須・`links` / `folders` / `tree`。語は Notes の `GRAPH_VIEWS` と呼び出し時に照合され、サーバーは語の写しを持たない）・`aliases`（真偽・省略可）。未知の鍵・型の違い・範囲外の語は `invalid_arguments`。
- 観測のみの道具で、何も書かない。vault は呼び出しの前後でバイト一致する。
- 応答（キーの昇順）: `path`（問いのフォルダ・root 相対）・`view`（問いの語）・`totals`（Notes の `graph_vault` の `totals` の数値の鍵をそのまま: `nodes`・`edges`・`links_outside_scope`、`links` のときはさらに `components`・`cycles`・`isolated`）・`view` が `links` のときだけ `components`（1 件ごとに `id`（`c1`、`c2`、…）・`size`・`paths`（問いのフォルダからの相対パス・`/` 区切り））・`cycles`（同じ形）・`isolated`（つながりの無いノートのパスの配列）。`folders`・`tree` では `components`・`cycles`・`isolated` は出ない（エンジンが計算しないため）。
- ノートの一覧（`nodes`）・辺の一覧（`edges`）・描画のテキスト（SVG など）は運ばない。本文・見出しの文字は出ない。`components`・`cycles`・`isolated` は 200 件で切り、超えるときは `truncated: true` が加わる（`totals` は全体の数）。グラフのノード数の上限は `--max-files` と同じ値で、超えるノート群は `run_failed`。

## compare_submissions

- 入力: `path`（必須・`--root` の下のフォルダ。ファイルは `not_a_regular_file`）・`exclude_quotes`（真偽・省略可）・`exclude_bibliography`（真偽・省略可）・`name`（出力フォルダの名前・省略可）。未知の鍵・型の違いは `invalid_arguments`。
- Tray の cohort（`run_cohort`）を呼ぶ。フォルダの中の文書・ソースコード・テキストを総当たりで比べ、どの組が似ているかを、本文を出さずに返す。書き出し先は `--out` の下の連番フォルダの `handoff/cohort-receipt.json`（受領書）。人が読む HTML の頁（本文の抜粋つき）は同じフォルダの `local/cohort-report.html` だけに置かれ、`local/` は `read_handoff` の対象外なので AI からは読めない。`handoff/` の受領書の JSON は既存の規則どおり `unsupported_type`。
- フォルダのファイル数の上限は `--max-files` と同じ値で、超えるときは `too_large`。`lang` は道具の引数ではなく、サーバーが既定の `en` で呼ぶ。エンジンが `ValueError` を投げるとき（出力先と入力が包含関係など）は、既存の道具と同じ固定語 `run_failed`（例外の文面・パスは出ない）。
- 応答（キーの昇順）: `output_dir`（`--out` からの相対）・`summary`（受領書の `summary` をそのまま: `items`・`compared`・`not_compared`・`not_compared_by_reason`・`referee`（`RED`・`YELLOW`・`GREEN`・`total`）・`scope`・`generic`・`flagged`）・`pairs`（1 件ごとに `a`・`b`（問いのフォルダからの相対パス・`/` 区切り）・`referee`（`class`・`mask`）・`spans`（`count`・`total_length`）。受領書の組に `scope`・`generic` の鍵があるときはその値をそのまま運ぶ）・`digest`（受領書の `digest`・`sha256:` つき。エンジンの版の情報を含むため、版が違えば変わる）・`handoff_files`（`handoff/` のファイル名と大きさ）。
- 本文・抜粋・見出しの文字は出ない。`pairs` は 200 件で切り、超えるときは `truncated: true` が加わる（`summary` は全体の数）。同じ入力は同じ `summary`・`pairs` になり、問いのフォルダは呼び出しの前後でバイト一致する。

## probe_observe

- 入力: `analysis`（必須・`compare` / `stability` / `coverage` / `series` の閉じた集合）・`observations`（必須・`--root` の下の録音ファイルの相対パスの配列。`series` は 2 つ以上、他は 1 つ）・`references`（`compare`・`coverage`・`series` で必須。名前とパスの 2 つの鍵を持つオブジェクトの配列。`name` は参照の名前で空でなく等号を含まず重複しない。`path` は `--root` の下のファイル）・`declare`（`compare`・`series` で必須・`references` の名前のどれか）・`min_samples`・`min_cells`（整数 1 以上・省略可。`coverage` には渡せない）・`top`（整数 1 以上・省略可・`compare` のみ）・`gaps`（真偽・省略可・`series` のみ）。未知の鍵・型の違い・使えない組み合わせは `invalid_arguments`。
- 観測のみの道具で、何も書かない。録音と参照のファイルは呼び出しの前後でバイト一致する。エンジンは Probe の CLI を機械 readable の json 形式で同じプロセス内で呼び、その実行中もプロトコルの通信は reserved の記述子で続く（呼び出しの前後で別の道具が正常に返る）。
- 応答（キーの昇順）: `analysis`（問いの語）・`exit_code`（0 は「許容内で宣言した参照が最近傍」など、1 は結果としての外れ、2 は `too_few_samples` を含む）・`inputs`（エンジンの入力行のまま: `file`（ファイル名）・`name`・`role`・`sha256`。`stability` はエンジンの 1 入力を 1 行の配列で運ぶ）・`result`。
- `result` の形（`analysis` ごと）:
  - `compare`: `status`・`nearest`・`common_cells`・`s_obs`・`margin`・`references`（1 件ごとに `name`・`rank`・`distance`・`s_ref`）・`per_cell`（1 件ごとに `cell`・`distances`（参照の名前ごとの距離）・`noise_obs`・`noise_ref`）・`top_cells`（`top` を指定したときだけ。1 件ごとに `cell`・`distance`・`contribution`・`noise_obs`・`noise_ref`）。`too_few_samples` のときは `s_obs` 以降が出ない。参照 1 件のときは `margin` が出ない。
  - `stability`: `status`・`noise`（測れたときだけ）・`cells`・`per_cell`（1 件ごとに `cell`・`noise`・`mode_share`・`distinct`・`samples`）。
  - `coverage`: `references`（1 件ごとに `name`・`samples`・`unseen_samples`・`unseen_share`・`per_cell`（1 件ごとに `cell`・`unseen`・`samples`・`share`））。
  - `series`: `declared`（問いの語）・`rows`（1 件ごとに `index`・`file`・`label`・`collected_on`・`status`・`nearest`・`margin`（`next`・`next_distance`・`value`・`word`）・`distance`・`s_obs`・`s_ref`、`gaps` のとき `room`・`room_change`。`too_few_samples` の行は `status` と `nearest` まで）。
- 数値（距離・ノイズ・マージン・部屋）は Probe が出した 6 桁の文字列のまま運ばれる。回答の文字はどの応答にも出ない。
- 誤り: Probe の `format_error` と `usage_error`（使い方の誤り）は既存の固定語 `invalid_arguments` に写り、Probe の語（`declared_not_in_references` など）が応答の `detail` に語だけ入る（ファイルの内容は出ない）。録音が `--root` の外・存在しない・フォルダのときは既存の語 `path_not_allowed`・`not_found`・`not_a_regular_file`。
- `--numbered-names` のとき: `inputs` の `file` と `series` の `file`・`label`（`series` では観測行の `name` も）は元のファイル名を出さず、4 桁の連番に替わる。番号は入力の並び（観測を先に、参照を後ろに）で 1 から振り、同じファイルは同じ番号。参照の `name` は利用者が付けた名前なので置き換えない。

## rearrange_pdf

- 入力: `operation`（必須・`split` / `merge` / `rotate` の閉じた集合）・`path`（`split` と `rotate` で必須・`--root` の下の PDF）・`paths`（`merge` で必須・`--root` の下の PDF の相対パスの配列。書かれた順に結合する）・`pages`（省略可・ページ範囲の文字列。`split` は `1-2,3-5` の形で 1 範囲に 1 ファイル、`rotate` は回すページ。`rotate` で欠けたときは全部のページが回る）・`angle`（`rotate` で必須・`90` / `180` / `270` の閉じた集合）・`name`（出力フォルダ名・省略可）。未知の鍵・型の違い・対象でない組み合わせ（`merge` に `path`、`rotate` に `angle` なし、`split` に `paths`、など）は `invalid_arguments`。`name` に既に使われている名前を渡したときも同じ語で答える（実行は上書きしない）。
- 出力は実行フォルダの `handoff/` の下に、エンジンと同じ名前の規則で書かれる: 分割 `<元の名前>_<始まり3桁>-<終わり3桁>.pdf`、結合 `merged.pdf`、回転 `<元の名前>_rotated.pdf`。原本は読むだけで、処理は Tray の pdf ページそのままで、サーバー側の処理は何も足さない。
- 応答（キーの昇順）: `files`（出力ファイルごとに `file`・`pages`・`sha256`）・`ok`・`operation`・`output_dir`・`tool`。ページの本文は出ない。
- 誤り: Tray の語がそのまま入る（`encrypted`・`unreadable`・`exists`・ページ範囲の語 `range_syntax`・`range_out_of_bounds`・`range_empty`）。応答は `ok` が偽のオブジェクトで、`tool` と `operation` と `error`（語だけ）を運ぶ。根の外のパス・存在しないパス・フォルダは既存の語 `path_not_allowed`・`not_found`・`not_a_regular_file`。
- `--numbered-names` のとき: `files` の `file` は `0001.pdf` の形になり、対応表（4 桁 → 出力ファイルの名前）は実行の `local/names.json` にだけ書く（`handoff/` には書かない）。

## ocr_pages

- 入力: `path`（必須・`--root` の下の PDF または PNG・JPEG の画像）・`pages`（PDF のとき必須・ページ範囲の文字列。画像には渡せない）・`language`（省略可・Tray の言語の選び方に従うタグ。省略すると OS の既定の言語で走る）・`name`（出力フォルダ名・省略可）。OCR の走査の大きさはエンジン自身の 150 dpi で固定です。未知の鍵・型の違い・画像に `pages`、PDF に `pages` なし、範囲の構文の誤りと範囲外、は `invalid_arguments`（ページ範囲の語の集合は `rearrange_pdf` だけが持つ）。`name` に既に使われている名前を渡したときも同じ語で答える（実行は上書きしない）。
- PDF か画像かは拡張子で分ける（Tray の定数）。出力は実行フォルダの `handoff/` の下のテキストファイル: PDF のページは `<元の名前>_p003.txt`、画像は `<元の名前>.txt`。認識した本文は応答に出ないので、`read_handoff` で読む。処理は Tray の OCR ページそのままで、Linux には OS 標準の経路がない（`os_unsupported`）。
- 認識の結果は観測である: OS の版と言語で変わりうる。
- 応答（キーの昇順）: `files`（ページごとに `page`・`chars`・`file`・`sha256`。画像のとき `page` は null）・`language`・`ok`・`output_dir`・`route`（使った経路の語 `vision-swift` / `vision-jxa` / `winrt`）・`system_version`（OS の版）・`tool`。
- 誤り: Tray の語がそのまま入る（`os_unsupported`・`runtime_missing`・`language_missing`・`image_too_large`・`encrypted`・`unreadable`・`exists`・`failed`）。応答は `ok` が偽のオブジェクトで、`tool` と `error`（語だけ）と `route`（語または null）と `system_version` と `language`（語または null）を運び、`language_missing` のときは使える言語の一覧が `available` に入る。根の外のパスは既存の語。
- `--numbered-names` のとき: `files` の `file` は `0001.txt` の形になり、対応表（4 桁 → 出力ファイルの名前）は実行の `local/names.json` にだけ書く（`handoff/` には書かない）。

## mask_folder

- 入力: `path`（必須・`--root` の下のフォルダ）・`rules`（必須・規則の行の配列。1 項目が 1 行で、Tray の設定の行と同じ文法に従う。規則の spec（`PATTERN:MODE` の形・例 `鈴木一郎:same-value`）と、接頭辞 builtin: の後ろに組み込みの spec を置く形（例 `builtin:phone-jp:same-value`）の 2 つの形。解釈は Tray そのままで、サーバーは何も足さない）・`name`（出力フォルダ名・省略可）。未知の鍵・型の違い・空の項目・改行を含む項目は `invalid_arguments`。`name` に既に使われている名前を渡したときも同じ語で答える（実行は上書きしない）。
- Tray の mask ページのフォルダ全体の流れ（`mask_folder_run`）を呼ぶ。マスクした木は実行フォルダの `handoff/` の下に、入力と同じ名前の規則で書かれ、既存の `read_handoff` で読み返せる。バイナリのファイルと vault のフォルダは出力に現れない（`totals` の `skipped_files` と `skipped_hidden_dirs` が数える）。受領書は `handoff/` の下の `receipt.json`（受領書の JSON は既存の規則どおり `read_handoff` の対象外で、中身の集計は応答が運ぶ）。フォルダのファイル数が `--max-files` を超えるときは `too_large`。原本は書き変わらない。
- 応答（キーの昇順）: `files`（受領書のファイルごとの行・受領書の順で `index`（通し番号）・`integrity`（バイトの整合の確認結果）・`redactions`（マスキング数））・`ok`・`output_dir`（`--out` からの相対）・`symbols`（記号ごとに `files`（ファイル数）・`occurrences`（出現数）・`symbol`。エンジンの序数の順）・`tool`・`totals`（受領書の合計: `files`・`redactions`・`skipped_files`・`skipped_hidden_dirs`・`name_matches`・`mask_folder_rows` の並びと名前のまま）。ファイルのパス・本文・マスクした値は出ない。同じ入力と同じ規則は、出力も応答もバイトまで同じになる。
- 誤り: 設定の誤り（spec の形の誤り・使えないモード・使えない組み込みの名前）は、エンジンの文を 1 行で応答の `detail` に載せて `invalid_arguments`。根の外のパス・存在しないパス・フォルダでない入力は既存の語 `path_not_allowed` / `not_found` / `not_a_regular_file`。エンジンの読み書きの失敗は `run_failed`。
- `--numbered-names` のとき: 応答はもともとファイルの名前を運ばないため、変わらない（出力の木は入力と同じ名前のまま残る）。

## verify_anonymization

- 入力: `path`（必須・`--root` の下の表。読める形式はエンジンの判断で csv・json・xml・xlsx）・`config`（必須・`--root` の下の匿名化の設定ファイル・JSON）・`k`・`l`（整数・省略可。省略は設定の値、設定にも無ければエンジンの既定。エンジンの検査（k は 2 以上・l は 1 以上）がそのまま当たる）。未知の鍵・型の違い・負の数は `invalid_arguments`。
- 観測のみの道具で、何も書かない。表と設定のファイルは呼び出しの前後でバイト一致する。判定は Tray の crowd ページの verify（`crowd_verify`）そのままで、k と l の上書きはエンジンの設定の解釈（`crowd_parse_config`）に乗る。
- 応答（キーの昇順）: エンジンの所見をそのまま（`classes`（同値類の数）・`classes_below_k`（k に満たない同値類の数）・`identifier_columns_present`（識別子として残る列）・`k`・`l`・`records`（レコード数）・`rows_below_k`（k に満たない行の数）・`sensitive`（敏感な列ごとに `classes_below_l`・`column`・`min_distinct`）・`smallest_class`（最小の同値類）・`status`（`satisfied` / `not_satisfied`）・`unique_rows`（一意な行の数）・`version`）と `reasons`（満たさなかった項目の語の配列）・`ok`・`path`（問いの表・root 相対）・`tool`。セルの値は出ない。
- 誤り: 設定と表の食い違い（設定の列が表に無い・表の列に役割が無い）・設定の JSON の誤り・k と l の範囲外・表の形式の外・符号化の外は、エンジンの文（または語）を 1 行で応答の `detail` に載せて `invalid_arguments`。設定のファイルが UTF-8 で読めないときは既存の語 `unsupported_type`。根の外のパス・存在しないパス・フォルダは既存の語。

## --numbered-names（起動時フラグ・既定は無効）

有効にすると、応答に出るファイルの名前が連番（`0001`、`0002`、…）に替わり、元の名前は応答に出ません。

- `prepare_for_sharing` は Gate の `include_paths=False` の流れに乗ります: `handoff/` のコピーが `0001.visible.txt` の形になり、受領書の項目は `path` の代わりに `index` を運び、応答の `items[].path` は同じ 4 桁です。`remove_metadata` は clean の `no_paths=True` の流れに乗ります: コピーが `0001.png` の形になり、応答の `items[].path` は 4 桁・`output` は番号付きのコピー名です。`create_file_list` は `local/staging` への写しを `0001.txt` の形で作ってから manifest に渡します（応答の形は変わりません）。
- 対応表（4 桁 → 元の相対パス）は、実行ごとの `local/names.json` にだけ書きます（`handoff/` には書かない）。`local/` は `read_handoff` の対象外です。
- `observe_hidden_text`・`observe_vault`・`list_vault_tags`・`list_vault_attachments`・`map_vault_graph` は何も書かない道具のため、対応表は書かれません。番号はその応答の中だけの対で、呼び出しごとに 1 から振り直します。`observe_vault` は `findings` の `note` と `paths` を、問いのフォルダの中のパスの昇順に振った 4 桁に替えます。3 つの地図の道具は、応答が運ぶパス（`note_tags` の `path`・`attachments` と `duplicates` のパス・`components` と `cycles` の `paths` と `isolated`）を同じ規則で連番に替えます。タグの名前は置き換えません。
- `export_notes` は handoff の生成物の名前を `0001.html` の形（最後の拡張子を残し、フォルダの構造は平らに並べ替え、`notes.epub` の固定名はそのまま）に替え、対応表（4 桁 → 生成物の相対パス）を実行の `local/names.json` にだけ書きます。応答の `files` と `manifest` の `path` も番号の形です。`speaker_notes` が `split` のときは、隣に書かれた `<名前>.notes.html` も番号の形になり、応答の `notes_path` も番号で運びます。
- `compare_submissions` はエンジンの `include_paths=False` の流れに乗ります: 受領書の項目は `path` の代わりに `index` を運び、応答の `pairs` の `a`・`b` は同じ 4 桁です。対応表（4 桁 → 元の相対パス）は、実行ごとの `local/names.json` にだけ書きます（エンジンと同じ走査の整列順）。受領書の JSON はもともと `read_handoff` の対象外です。
- `probe_observe` は何も書かない道具のため、対応表は書かれません。番号は入力の並び（観測を先に、参照を後ろに）で 1 から振った 4 桁で、`inputs` の `file`、`series` の `file`・`label` と観測行の `name` が替わり、参照の `name` は利用者が付けた名前なので替わりません。
- `mask_folder` は応答にファイルの名前を運ばないため、対応表は書かれません（出力の木は入力と同じ名前のまま残ります）。`verify_anonymization` も何も書かない道具のため、対応表は書かれません。
- `rearrange_pdf` と `ocr_pages` は出力を `handoff/` に書く道具です: 応答の `files` の `file` は `0001.pdf`・`0001.txt` の形（最後の拡張子を残す）に替わり、対応表（4 桁 → 出力ファイルの名前）は実行の `local/names.json` にだけ書きます。
- `verify_record` の理由の `path` も、番号の流れで作られた記録なら番号の形です（木全体の理由は固定の `.`）。フラグを無効のまま作られた記録は、記録に残った名前をそのまま運びます。
- 誤りの応答は固定文（8 語）で、フラグの有無で変わらず、ファイル名を含みません。
- 番号の並びは、各エンジンが乗る走査の整列順（決定的）です。

# docs/tools.ja.md - 道具の一覧

`tools/gen_tools_docs.py` が、動いているサーバーから作る。道具の名前・
引数のスキーマ・並びは `tools/list` から、応答の鍵と断りの語は、最小の
サンプルの木の上で道具ごとに 1 回ずつ実測した呼び出しから。作り直しは
`python tools/gen_tools_docs.py`。このファイルは手で直さず、生成器の
ほうを直す。

サーバーは `sieve-mcp-server --root DIR --out DIR` で起動する。道具は
root の中だけを読み、出力フォルダの下だけに書く。`--memory-db PATH` を
足すと一覧は 39 から 51 に増える。11 の記憶の道具が、AI の判断と作業の
到達点を 1 つの SQLite ファイルに書く。サーバーが書く場所としては、
出力フォルダの外でただ一つの場所。応答は `structuredContent` に乗り、
同じ中身の JSON が `content` にも 1 つのテキストとして乗る。

## 断り

断りは、閉じた 8 語のうちの 1 語と、固定の 1 文で答える。例外の文面・
パス・ファイル名は入らない。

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

エンジンに渡る前に上がった断りは、次の形で答える（空の呼び出しでの
実測）:

    {"code": "invalid_arguments", "message": "The tool arguments are invalid.", "ok": false}

エンジン自身の語が応答の `error` に乗る場合と、1 行の文が `detail` に
乗る場合がある。各道具の項目には、実測した断りが答えた語と、その語の
乗った鍵を書く。

## prepare_for_sharing

ファイルやフォルダを、隠れた文字を除き同じ値を同じ記号で覆って、新しい出力フォルダに写す。写したものはその下の `handoff/` で読み返せる。

- 引数: `path`（必須）・`name`（省略可）・`same_value`（省略可）
- 応答の鍵: `handoff_files`・`hidden_kinds`・`items`・`ok`・`output_dir`・`record_digest`・`redactions`・`tool`
- 断り: `not_found`
- 呼び出し例:

    {"path": "sample.txt"}

## read_handoff

前の実行の `handoff/` の UTF-8 のテキストを、区切って・予算の塊で・ダイエットを通して読む。描いた図の SVG は、XML の文字のまま読み返せる。

- 引数: `path`（必須）・`offset`（省略可）・`limit`（省略可）・`chunk`（省略可）・`max_tokens`（省略可）・`diet`（省略可）
- 応答の鍵: `content`・`next_offset`・`ok`・`path`・`tool`・`total_chars`
- 断り: `unsupported_type`
- 呼び出し例:

    {"path": "0001/handoff/sample.txt.visible.txt"}

## observe_hidden_text

ファイルやフォルダを、何も書かずに観測し、隠れた文字と見えない文字を見つける。Word・Excel・PowerPoint は、コメント・挿入・プロパティ・隠れたシート・行・列・名前・発表者ノート・隠れたスライドの種類で答える。

- 引数: `path`（必須）・`only_hidden`（省略可）
- 応答の鍵: `check_version`・`excluded_dirs`・`items`・`kind`・`summary`・`tool`
- 断り: `not_found`
- 呼び出し例:

    {"path": "sample.txt"}

## verify_record

実行の処理記録をフォルダに対して確かめ直し、`match`・`differs`・`not_verifiable` と閉じた語の理由で答える。

- 引数: `record`（必須）・`against`（必須）
- 応答の鍵: `ok`・`overall`・`reasons`・`scope`・`tool`
- 断り: `invalid_arguments`
- 呼び出し例:

    {"against": "0001", "record": "0001/handoff/gate-receipt.json"}

## remove_metadata

JPEG・PNG・Office・PDF からメタデータを除いたコピーを、新しい出力フォルダに作る。

- 引数: `path`（必須）・`name`（省略可）
- 応答の鍵: `items`・`ok`・`output_dir`・`record_digest`・`record_path`・`tool`
- 断り: `not_found`
- 呼び出し例:

    {"path": "photo.png"}

## create_file_list

ファイルやフォルダを、ファイルごとのハッシュと木全体のチェックサムつきの一覧にする。

- 引数: `path`（必須）・`name`（省略可）
- 応答の鍵: `file_count`・`ok`・`output_dir`・`overall_sha256`・`record_path`・`tool`
- 断り: `not_found`
- 呼び出し例:

    {"path": "notes"}

## inspect_token_budget

読む前に handoff のテキストを測る。大きさ・概算トークン・ダイエットの効果・分割の計画が数値で出る。

- 引数: `path`（必須）・`max_tokens`（省略可）
- 応答の鍵: `diet`・`metrics`・`ok`・`path`・`tool`
- 断り: `invalid_arguments`
- 呼び出し例:

    {"path": "0001/handoff/sample.txt.visible.txt"}

## analyze_handoff_structure

handoff の markdown・テキストのブロックの種類・見出し・部分の構造を、部分ごとのダイジェストつきで写し取る。

- 引数: `path`（必須）
- 応答の鍵: `blocks`・`headings`・`ok`・`path`・`section_count`・`sections`・`tool`
- 断り: `unsupported_type`
- 呼び出し例:

    {"path": "0001/handoff/sample.txt.visible.txt"}

## pack_handoff

ノートの選択範囲を 1 つの共有できる材料にまとめ、トークンの予算では番号つきの部分に分割し、受領書を添える。

- 引数: `path`（必須）・`roots`（必須）・`hops`（省略可）・`direction`（省略可）・`component`（省略可）・`where`（省略可）・`exclude`（省略可）・`granularity`（省略可）・`template`（省略可）・`asks`（省略可）・`goal`（省略可）・`constraints`（省略可）・`budget_tokens`（省略可）・`diet`（省略可）・`search`（省略可）
- 応答の鍵: `handoff_files`・`hidden_kinds`・`inspection`・`notes`・`ok`・`output_dir`・`parts`・`receipt_digest`・`redactions`・`tokens`・`tool`
- 断り: `not_found`
- 呼び出し例:

    {"path": "vault", "roots": ["index.md"]}

## check_reply

返答の文を前の実行の材料と照らし、どの引用と数式が一致するかを、本文を出さずに報告する。

- 引数: `output_dir`（必須）・`paths`（省略可）・`reply`（必須）・`min_chars`（省略可）
- 応答の鍵: `math`・`ok`・`quotes`・`tool`・`totals`
- 断り: `not_found`
- 呼び出し例:

    {"output_dir": "0002", "reply": "The answer quotes the material here."}

## observe_vault

ノートのフォルダを何も書かずに観測する。索引の合計・リンクの状態・診断の点検（markdown・attachments・duplicates・mermaid・math・chart・canvas）・ノートごとの検出。数式の検出は、エンジンが描けないと決めた語で答える。

- 引数: `path`（必須）・`aliases`（省略可）・`checks`（省略可）
- 応答の鍵: `counts`・`findings`・`link_states`・`path`・`totals`
- 断り: `invalid_arguments`
- 呼び出し例:

    {"checks": ["markdown", "attachments", "duplicates"], "path": "vault"}

## export_notes

ノートのフォルダまたは 1 ノートを `html`・`epub`・`slides` で、実行フォルダの `handoff/` へエンジンが書いたまま書き出す。フォルダの `html` には、タグと日付のページ、被リンクの一節、近傍の図、サイト全体のグラフページ、図の着色、期限のタスクを重ねた月間カレンダーを付けられる。`diagrams` を付けると、mermaid と chart の囲みを SVG として描き込む。

- 引数: `path`（必須）・`format`（必須）・`aliases`（省略可）・`theme`（省略可）・`math`（省略可）・`embeds`（省略可）・`toc`（省略可）・`tag_pages`（省略可）・`date_pages`（省略可）・`speaker_notes`（省略可）・`highlight`（省略可）・`paper`（省略可）・`orientation`（省略可）・`margin`（省略可）・`author`（省略可）・`description`（省略可）・`cover`（省略可）・`publisher`（省略可）・`rights`（省略可）・`diagrams`（省略可）・`backlinks`（省略可）・`local_graph`（省略可）・`local_depth`（省略可）・`graph_page`（省略可）・`graph_color`（省略可）・`calendar`（省略可）・`calendar_tasks`（省略可）・`name`（省略可）・`footnotes`（省略可）
- 応答の鍵: `command`・`embeds`・`exit_code`・`files`・`footnotes`・`notes_version`・`ok`・`output_dir`・`path`・`tool`
- 断り: `invalid_arguments`
- 呼び出し例:

    {"format": "html", "path": "vault/note.md"}

## list_vault_tags

ノートのフォルダのタグを、何も書かずに地図にする。頼めばノートごとの表も付く。

- 引数: `path`（必須）・`with_notes`（省略可）
- 応答の鍵: `note_tags`・`path`・`tags`・`totals`
- 断り: `not_found`
- 呼び出し例:

    {"path": "vault", "with_notes": true}

## list_vault_attachments

ノートのフォルダの添付を、何も書かずに地図にする。参照されるもの・単独のもの・同じバイトのもの。

- 引数: `path`（必須）
- 応答の鍵: `attachments`・`duplicates`・`path`・`totals`
- 断り: `not_found`
- 呼び出し例:

    {"path": "vault"}

## map_vault_graph

ノートのフォルダのつながりを、何も書かずに地図にする。`links`・`folders`・`tree` の視点。

- 引数: `path`（必須）・`view`（必須）・`aliases`（省略可）
- 応答の鍵: `components`・`cycles`・`isolated`・`path`・`totals`・`view`
- 断り: `invalid_arguments`
- 呼び出し例:

    {"path": "vault", "view": "links"}

## compare_submissions

フォルダの中の文書・ソースコード・テキストを総当たりで比べ、どの組が似ているかを返す。

- 引数: `path`（必須）・`exclude_quotes`（省略可）・`exclude_bibliography`（省略可）・`name`（省略可）
- 応答の鍵: `digest`・`handoff_files`・`ok`・`output_dir`・`pairs`・`summary`・`tool`
- 断り: `not_a_regular_file`
- 呼び出し例:

    {"path": "submissions"}

## probe_observe

1 語回答の分布が宣言した参照の分布にどれだけ近いかを観測する（`compare`・`stability`・`coverage`・`series`）。

- 引数: `analysis`（必須）・`observations`（必須）・`references`（省略可）・`declare`（省略可）・`min_samples`（省略可）・`min_cells`（省略可）・`top`（省略可）・`gaps`（省略可）
- 応答の鍵: `analysis`・`exit_code`・`inputs`・`result`
- 断り: `invalid_arguments`
- 呼び出し例:

    {"analysis": "compare", "declare": "A", "observations": ["recording.json"], "references": [{"name": "A", "path": "reference-a.json"}, {"name": "B", "path": "reference-b.json"}]}

## rearrange_pdf

PDF を分割・結合・回転して、エンジン自身の名前の規則で新しい出力フォルダに書く。

- 引数: `operation`（必須）・`path`（省略可）・`paths`（省略可）・`pages`（省略可）・`angle`（省略可）・`name`（省略可）
- 応答の鍵: `files`・`ok`・`operation`・`output_dir`・`tool`
- 断り: `unreadable`（語は `error` に乗る）
- 呼び出し例:

    {"operation": "split", "pages": "1-2,3-5", "path": "document.pdf"}

## ocr_pages

PDF のページや PNG・JPEG の画像を、OS 標準の文字認識でテキストファイルに書く。応答はファイルの名前とページごとの文字数を運び、本文は `read_handoff` で読み返す。

- 引数: `path`（必須）・`pages`（省略可）・`language`（省略可）・`name`（省略可）
- 応答の鍵: `error`・`language`・`ok`・`route`・`system_version`・`tool`（`unreadable` の断りでの実測）
- 断り: `invalid_arguments`
- 呼び出し例:

    {"pages": "1-3", "path": "document.pdf"}

## mask_folder

フォルダ全体を、エンジンの規則の行でマスキングして新しい出力フォルダに書く。バイナリと vault のフォルダは外れる。

- 引数: `path`（必須）・`rules`（必須）・`keep_comments`（省略可）・`keep_properties`（省略可）・`name`（省略可）
- 応答の鍵: `docx`・`files`・`ok`・`output_dir`・`symbols`・`tool`・`totals`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"path": "folder", "rules": ["鈴木一郎:same-value", "builtin:phone-jp:same-value"]}

## verify_anonymization

匿名化した表を設定に対して判定する（`k` と `l` の上書きを含む）。何も書かない。

- 引数: `path`（必須）・`config`（必須）・`k`（省略可）・`l`（省略可）
- 応答の鍵: `classes`・`classes_below_k`・`identifier_columns_present`・`k`・`l`・`ok`・`path`・`reasons`・`records`・`rows_below_k`・`sensitive`・`smallest_class`・`status`・`tool`・`unique_rows`・`version`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"config": "crowd.json", "path": "people.csv"}

## diff_versions

文書の新旧を並べて、どの文が変わったかを、観測のタグつきで答える。確認の記録があると、確認済みの文は次も確認済みのまま。テキストの 2 形に加えて Word と ODF の文書をファイルで読み、`html` を付けるとエンジン自身の 1 枚にまとまった html 報告が JSON の隣に乗る。

- 引数: `old`（必須）・`new`（必須）・`lang`（省略可）・`review`（省略可）・`html`（省略可）・`name`（省略可）
- 応答の鍵: `counts`・`html_path`・`json_path`・`ok`・`output_dir`・`pending`・`skipped`・`tags`・`tool`
- 断り: `not_found`
- 呼び出し例:

    {"html": true, "lang": "ja", "new": "dv/n.docx", "old": "dv/o.docx"}

## link_tables

公開した表に、外の表がどれだけ届くかを、突き合わせの列で観測する。何も書かない。

- 引数: `public`（必須）・`external`（必須）・`config`（必須）・`columns`（必須）・`name`（省略可）
- 応答の鍵: `external`・`external_records`・`leave_one_out`・`matches`・`ok`・`on`・`one_match_permille`・`path`・`public_records`・`tool`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"columns": ["age", "zip"], "config": "link/config.json", "external": "link/external.csv", "public": "link/public.csv"}

## list_properties

ノートのフォルダのプロパティを、何も書かずに一覧にする。キー・型・表記ゆれの組、頼めば値の上位。

- 引数: `path`（必須）・`with_values`（省略可）・`top`（省略可）
- 応答の鍵: `key_variants`・`keys`・`ok`・`path`・`tool`・`totals`
- 断り: `not_found`
- 呼び出し例:

    {"path": "props", "with_values": true}

## observe_properties

ノートのフォルダのプロパティを、定義ファイルに対して、何も書かずに観測する。所見の種類と、ノートごとのキー名。

- 引数: `path`（必須）・`schema`（省略可）
- 応答の鍵: `counts`・`notes`・`ok`・`path`・`tool`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"path": "props", "schema": "props/properties.json"}

## edit_properties

選んだノートのプロパティを、コピーに対して編集する。コピーは新しい出力フォルダにでき、原本は 1 バイトも変わらない。

- 引数: `path`（必須）・`ops`（必須）・`notes`（省略可）・`name`（省略可）・`search`（省略可）
- 応答の鍵: `changed`・`notes`・`ok`・`output_dir`・`reject_words`・`rejected`・`tool`
- 断り: `not_found`
- 呼び出し例:

    {"notes": ["n1.md"], "ops": [{"key": "tags", "op": "list_add", "value": "c"}], "path": "props"}

## list_diagrams

ノートまたはノートのフォルダの mermaid・chart の囲みを、何も書かずに一覧にする。描画が数える番号・囲みの行・種類の語・通知と誤りの件数。

- 引数: `path`（必須）
- 応答の鍵: `notes`・`ok`・`path`・`tool`・`totals`
- 断り: `not_found`
- 呼び出し例:

    {"path": "dg"}

## render_diagram

mermaid か chart の囲み 1 つを、決定的な SVG として新しい出力フォルダの `handoff/diagram.svg` に描く。ラベルはファイルの中だけに乗り、`read_handoff` で読み返せる。

- 引数: `path`（必須）・`block`（省略可）・`lang`（省略可）・`name`（省略可）
- 応答の鍵: `errors`・`exit_code`・`files`・`notices`・`ok`・`output_dir`・`points`・`series`・`tool`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"path": "dg/plan.md"}

## list_canvases

vault またはフォルダの `.canvas` ファイルを、何も書かずに一覧にする。キャンバスごとのノード・矢印・`file` ノード・見つからないノードの数と状態の語、合計。キャンバスの文字と id は出ない。

- 引数: `path`（必須）
- 応答の鍵: `canvases`・`ok`・`path`・`tool`・`totals`
- 断り: `not_found`
- 呼び出し例:

    {"path": "cv"}

## render_canvas

`.canvas` ファイル 1 つを、決定的な SVG として新しい出力フォルダの `handoff/canvas.svg` に描く。ノードの文字やラベルはファイルの中だけに乗り、`read_handoff` で読み返せる。

- 引数: `path`（必須）・`lang`（省略可）・`name`（省略可）
- 応答の鍵: `edges`・`errors`・`files`・`groups`・`nodes`・`notices`・`ok`・`output_dir`・`tool`
- 断り: `unsupported_type`
- 呼び出し例:

    {"path": "cv/c.canvas"}

## list_searches

ノートのフォルダの保存した検索を、何も書かずに一覧する。名前・述語の数・説明の有無、`counts` を付ければ当たるノートの数。文法が受けない検索は、数の代わりに理由の語で答える。

- 引数: `path`（必須）・`counts`（省略可）
- 応答の鍵: `ok`・`path`・`searches`・`tool`・`totals`
- 断り: `not_found`
- 呼び出し例:

    {"counts": true, "path": "sv"}

## run_search

保存した検索を 1 つ、何も書かずに走らせる。当たったノートの相対パスの一覧（`top` で切り詰め、全体の数を隣に）。ノートの本文は乗らない。

- 引数: `path`（必須）・`name`（必須）・`top`（省略可）
- 応答の鍵: `notes`・`ok`・`path`・`tool`・`totals`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"name": "下書き", "path": "sv"}

## list_views

ノートのフォルダの保存したビュー（表）を、何も書かずに一覧にする。名前・列の書き方そのもの、`counts` を付ければ表の行数。条件が拒むビューは、数の代わりに理由の語で答える。

- 引数: `path`（必須）・`counts`（省略可）
- 応答の鍵: `ok`・`path`・`tool`・`totals`・`views`
- 断り: `not_found`
- 呼び出し例:

    {"counts": true, "path": "sv"}

## export_view

保存したビュー（表）1 つを csv・Markdown・html で、新しい出力フォルダの `handoff/view.csv`（または `view.md`・`view.html`）に書き出す。セルの値はファイルの中だけに乗り、`read_handoff` で読み返せる。

- 引数: `path`（必須）・`name`（必須）・`format`（必須）・`lang`（省略可）・`name_out`（省略可）
- 応答の鍵: `columns`・`files`・`format`・`ok`・`output_dir`・`path`・`rows`・`tool`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"format": "csv", "name": "一覧", "path": "sv"}

## render_graph

ノートのフォルダのリンクの図を、決定的な SVG として新しい出力フォルダの `handoff/graph.svg` に描く。1 つのノートの近傍・保存した検索・述語・タグとフォルダの色分け・テーマ・孤立ノートの目印が図を形づくる。応答は数だけ、ノート名はファイルの中だけに乗り、`read_handoff` で読み返せる。

- 引数: `path`（必須）・`focus`（省略可）・`depth`（省略可）・`search`（省略可）・`where`（省略可）・`color_by`（省略可）・`theme`（省略可）・`mark_orphans`（省略可）・`aliases`（省略可）・`name`（省略可）
- 応答の鍵: `components`・`edges`・`files`・`focused`・`groups`・`nodes`・`ok`・`output_dir`・`tool`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"color_by": "tag", "depth": 1, "focus": "b.md", "path": "gv"}

## render_calendar

ある月またはある年の日付のあるノートのカレンダーを、決定的な SVG として新しい出力フォルダの `handoff/calendar.svg` に描く。月と年のどちらか一方だけを 渡し、週の始まりと曜日の語が格子を形づくり、日付のある ノートが 1 つもない月は空の格子を描き、`tasks` を付けると その月の期限のタスクが重なる（年には付けられない）。応答は 月または年・週の始まり・行の数・合計・日ごとの件数だけ、ノートの名前はどの出力にも乗らず、`read_handoff` で 読み返せる。

- 引数: `path`（必須）・`month`（省略可）・`year`（省略可）・`week_start`（省略可）・`lang`（省略可）・`tasks`（省略可）・`aliases`（省略可）・`name`（省略可）
- 応答の鍵: `days`・`files`・`month`・`ok`・`output_dir`・`tool`・`total`・`week_start`・`weeks`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"month": "2026-12", "path": "cal"}

## count_tasks

ノートのフォルダのタスクを、何も書かずに数える。応答は 合計だけ（ノートの数・タスクのあるノートの数・未完了・完了・その他）、`due_month` を渡すとその月の期限の数と期限の 形でない日付の数が隣に乗る。ノートの名前とタスクの文字は 乗らない。

- 引数: `path`（必須）・`due_month`（省略可）・`aliases`（省略可）
- 応答の鍵: `done`・`notes`・`notes_with_tasks`・`open`・`other`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"due_month": "2026-12", "path": "tk"}

## render_task_board

ノートのフォルダのタスクを、かんばんの決定的な SVG として新しい出力フォルダの `handoff/board.svg` に描く。`lang` の 語が列の名前を選び、同じタスクはいつも同じバイトを描く。応答は列の数とカードの数と `truncated` だけ。カードの文字とノートの名前はファイルの中だけに乗り、タスクが 1 件もない フォルダはエンジンの語で答えて何も書かない。

- 引数: `path`（必須）・`lang`（省略可）・`name`（省略可）
- 応答の鍵: `cards`・`columns`・`errors`・`exit_code`・`files`・`notices`・`ok`・`output_dir`・`tool`・`truncated`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"path": "tk"}

## render_task_flow

ノートのフォルダのタスクを、流れ図の決定的な SVG として新しい出力フォルダの `handoff/flow.svg` に描く。`lang` の 語が状態の名前を選び、同じタスクはいつも同じバイトを描く。応答はノードの数とリンクの数と `truncated` だけ。ノートの名前と状態の名前はファイルの中だけに乗り、タスクが 1 件もないフォルダはエンジンの語で答えて何も書かない。

- 引数: `path`（必須）・`lang`（省略可）・`name`（省略可）
- 応答の鍵: `errors`・`exit_code`・`files`・`links`・`nodes`・`notices`・`ok`・`output_dir`・`tool`・`truncated`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"path": "tk"}

## render_task_schedule

ノートのフォルダの期限つきタスクを、ガントまたは年表の 決定的な SVG として新しい出力フォルダの `handoff/gantt.svg`（または `timeline.svg`）に描く。`kind` の語が形を選び、`lang` の語が決まり言葉を選び、応答はセッションとタスクの件数（年表は期間と行事の件数）と `truncated` だけ。タスクの文字はファイルの中だけに乗り、期限つきタスクがないフォルダはエンジンの語で答えて何も 書きません。

- 引数: `path`（必須）・`kind`（必須）・`lang`（省略可）・`name`（省略可）
- 応答の鍵: `errors`・`exit_code`・`files`・`notices`・`ok`・`output_dir`・`sections`・`tasks`・`tool`・`truncated`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"kind": "gantt", "path": "tk"}

## remember_decision

判断を 1 件、記憶のデータベースに保存する。要約と理由は エンジンの覆いの管を通り、応答は状態の語と判断の番号と 確認の語と数だけ。呼ぶのは AI なので、記録は人が sieve-recall CLI で確認するまで提案中のまま。

- 引数: `entity`（必須）・`category`（必須）・`summary`（必須）・`reason`（必須）・`path`（省略可）・`note_rel_path`（省略可）・`supersedes_id`（省略可）・`receipt_run_id`（省略可）・`receipt_digest`（省略可）
- 応答の鍵: `decision_id`・`hidden_removed`・`note_sha256`・`redaction_count`・`review`・`status`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"category": "goal", "entity": "app", "reason": "理由", "summary": "目的"}

## recall_decisions

ある実体の判断を、何も書かずに一覧する。項目ごとに エンジン自身の欄が乗る（種類・覆われた要約と理由・確認の語・ノートの相対パス・変更検知の語・置き換えの鎖）。新しい番号 から並ぶ。

- 引数: `entity`（必須）・`query`（省略可）・`category`（省略可）・`include_superseded`（省略可）・`limit`（省略可）・`path`（省略可）
- 応答の鍵: `items`・`total`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"entity": "app"}

## save_checkpoint

作業の到達点を 1 件、記憶のデータベースに保存する。現状と 次の手はエンジンの覆いの管を通り、選んだ判断が到達点に 結ばれる。応答は状態の語と到達点の番号と数だけ。

- 引数: `entity`（必須）・`session_label`（必須）・`current_state`（必須）・`next_action`（必須）・`path`（省略可）・`prompt_note_path`（省略可）・`pack_template_name`（省略可）・`decision_ids`（省略可）・`close_previous`（省略可）・`receipt_run_id`（省略可）・`receipt_digest`（省略可）
- 応答の鍵: `checkpoint_id`・`hidden_removed`・`prompt_sha256`・`redaction_count`・`status`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"current_state": "状態", "entity": "app", "next_action": "次", "session_label": "m1"}

## resume_session

ある実体の開いた到達点と、そこに結ばれた判断を答える。新しいセッションで作業の続きを受け取るための呼び出し。json の形はエンジンの答え（固定の注意文つき）をそのまま乗せ、md の形はエンジンの描画が書く、貼り付けられる Markdown を 乗せる。`history` の深さを渡すと、その実体の過去の チェックポイントが答えに付くので、直近の経緯も乗ります。`budget` を渡すと、md の形が指定の文字数に収まります。

- 引数: `entity`（必須）・`session_label`（省略可）・`history`（省略可）・`path`（省略可）・`lang`（省略可）・`format`（省略可）・`budget`（省略可）
- 応答の鍵: `active_decisions`・`checkpoint`・`notice`・`status`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"entity": "app", "history": 1}

## memory_doctor

記憶の健康診断の所見を、何も書かずに答える。実体ごとの 承認待ち（proposed の判断とチェックポイントの合計）、エンジンの上限を超えて開いているチェックポイント、実体・区分・要約が同じで置き換えられていない判断、そしてノートのフォルダを指定したときは、リンクしたノートが 書き換わったり見つからなかったりした記録。応答には所見の 種類・実体の名前・件数や id だけが乗り、本文は出ません。

- 引数: `path`（省略可）
- 応答の鍵: `findings`・`total`
- 断り: `path_not_allowed`
- 呼び出し例:

    {"path": "."}

## export_memory

記憶を Markdown のファイルとして、新しい実行フォルダの `handoff/memory/` に書き出す。索引・実体ごとの判断の ファイル・チェックポイントのファイル。`include_proposed` を付けない限り proposed の記録は出ず、応答には件数と ファイルの数だけが乗ります。

- 引数: `include_proposed`（省略可）・`lang`（省略可）・`name`（省略可）
- 応答の鍵: `checkpoints`・`decisions`・`files`・`ok`・`output_dir`・`tool`
- 断り: `invalid_arguments`
- 呼び出し例:

    {"include_proposed": true, "lang": "ja"}

## memory_overview

記憶のデータベースにある全実体の現在の状態を、何も書かずに 1 回で答える。実体ごとの判断の数・提案中の数・開いている チェックポイントの数と、一番新しい開いたチェックポイント、全体の実体の数と切り詰めの有無。次のセッションに持ち越した 記録があるかを、呼び出し 1 回で分かります。

- 引数: 
- 応答の鍵: `entities`・`ok`・`tool`・`total`・`truncated`
- 断り: `invalid_arguments`
- 呼び出し例:

    {}

## render_memory_diagram

ある実体の判断とチェックポイントを、流れ図または時系列の 決定的な SVG として新しい出力フォルダの `handoff/memory-flow.svg`（または `memory-timeline.svg`）に描く。`confirmed_only` を付けると確認済みの記録だけを 描き、`limit` が描く記録の数を決め、同じ記録はいつも同じ バイトを描く。応答は件数だけ、描いたファイルは `read_handoff` で読み返せます。

- 引数: `entity`（必須）・`kind`（必須）・`confirmed_only`（省略可）・`limit`（省略可）・`lang`（省略可）・`name`（省略可）
- 応答の鍵: `checkpoints`・`decisions`・`edges`・`errors`・`files`・`nodes`・`notices`・`ok`・`output_dir`・`tool`・`truncated`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"entity": "app", "kind": "flow"}

## memory_find

記憶のデータベースの判断と到達点を、言葉で探します（大文字小文字は問わない）。応答には項目ごとの種類・番号・実体・区分か状態・題と、当たった欄の名前、切る前の全体の件数が乗り、本文は出ません。

- 引数: `text`（必須）・`entity`（省略可）・`kind`（省略可）・`include_superseded`（省略可）・`limit`（省略可）
- 応答の鍵: `items`・`query`・`total`・`truncated`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"text": "目的"}

## memory_where

あるノートを根拠にする判断と到達点を、置き換えられたものも含めて番号の順で答え、それぞれに今の観測の語を付けます。ノートを直す前に、何が触れられるかが分かります。

- 引数: `note`（必須）・`path`（必須）
- 応答の鍵: `checkpoints`・`counts`・`decisions`・`note`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"note": "app.md", "path": "."}

## memory_changes

ある日付またはチェックポイントから記録されたものを、エンジンの描画が書く、貼り付けられる Markdown で答えます。次のセッションの冒頭にそのまま乗せられます。

- 引数: `entity`（省略可）・`since`（省略可）・`since_checkpoint`（省略可）・`limit`（省略可）・`path`（省略可）・`lang`（省略可）
- 応答の鍵: `markdown`
- 断り: `invalid_arguments`（エンジンの 1 行が `detail` に乗る）
- 呼び出し例:

    {"entity": "app", "since_checkpoint": 1}

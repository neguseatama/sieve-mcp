"""The generated tool listing: ``docs/tools.md`` and
``docs/tools.ja.md``.

The listing is built from the running server: the tool names, the
argument schemas and the order come from ``tools/list``
(``protocol.TOOL_DEFS``), and the reply keys and the refusal words
come from one measured call per tool over a minimal sample tree.  The
hand-written parts are the one-line sentences (what the tool can do,
stated first) and the minimal call examples; everything else is the
server's own data, rendered by the templates below.  Every registered
tool needs its own hand-written entry - a missing or an extra entry
fails the run, so a new tool cannot ship with a stale listing.

``python tools/gen_tools_docs.py`` writes the two files.
``python tools/gen_tools_docs.py --check`` writes nothing and answers 1
when a committed file drifts from a fresh generation (the staleness
test rides it).  The measurement is deterministic: the rendered text
carries key names and words only - never reply values, paths or file
sizes - so the same tree answers the same bytes on every system.
"""

import argparse
import difflib
import io
import json
import struct
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import sieve_notes                                       # noqa: E402

from sieve_mcp_server import protocol                    # noqa: E402
from sieve_mcp_server.errors import CODES, MESSAGES      # noqa: E402
from sieve_mcp_server.memory import (MEMORY_TOOL_DEFS,    # noqa: E402
                                     MEMORY_TOOL_NAMES, MemoryLayer)
from sieve_mcp_server.paths import Spaces                # noqa: E402
from sieve_mcp_server.tools import ToolLayer             # noqa: E402

DOC_PATHS = {
    "en": REPO_ROOT / "docs" / "tools.md",
    "ja": REPO_ROOT / "docs" / "tools.ja.md",
}

# ---------------------------------------------------------------------
# The hand-written fragments: the one-line sentence per tool (what the
# tool can do, stated first) and the minimal call example.  Everything
# else in the listing is measured or read from the registry.

# the engine's own check words, read when the generator starts - the
# words never copy here (the observation's schema description carries
# the same words, built the same way)
CHECKS_WORDS_EN = ", ".join(sieve_notes.DIAGNOSE_CHECKS)
CHECKS_WORDS_JA = "・".join(sieve_notes.DIAGNOSE_CHECKS)

WHAT = {
    "prepare_for_sharing": {
        "en": "Copies a file or a folder into a fresh output folder "
              "with the hidden characters stripped and the repeated "
              "values masked, ready to ride to another AI.",
        "ja": "ファイルやフォルダを、隠れた文字を除き同じ値を同じ記号で"
              "覆って、新しい出力フォルダに写す。写したものはその下の "
              "`handoff/` で読み返せる。",
    },
    "read_handoff": {
        "en": "Reads a UTF-8 text file from a previous run's `handoff/` "
              "in slices, in token-budget pieces, or through the text "
              "diet; the drawn diagram SVG reads back as the XML text "
              "it is.",
        "ja": "前の実行の `handoff/` の UTF-8 のテキストを、区切って・"
              "予算の塊で・ダイエットを通して読む。描いた図の SVG は、"
              "XML の文字のまま読み返せる。",
    },
    "observe_hidden_text": {
        "en": "Observes a file or a folder for hidden and invisible "
              "text without writing anything: the Word, the workbook "
              "and the deck documents answer their own kinds (the "
              "comments, the tracked insertions, the properties, the "
              "hidden sheets, rows, columns and slides, the defined "
              "names, the speaker notes).",
        "ja": "ファイルやフォルダを、何も書かずに観測し、隠れた文字と見えない"
              "文字を見つける。Word・Excel・PowerPoint は、コメント・挿入・"
              "プロパティ・隠れたシート・行・列・名前・発表者ノート・隠れた"
              "スライドの種類で答える。",
    },
    "verify_record": {
        "en": "Re-checks a run record against its folder and answers "
              "`match`, `differs` or `not_verifiable` with the closed "
              "reason words.",
        "ja": "実行の処理記録をフォルダに対して確かめ直し、`match`・"
              "`differs`・`not_verifiable` と閉じた語の理由で答える。",
    },
    "remove_metadata": {
        "en": "Copies a JPEG, PNG, Office or PDF file with its "
              "metadata stripped into a fresh output folder.",
        "ja": "JPEG・PNG・Office・PDF からメタデータを除いたコピーを、"
              "新しい出力フォルダに作る。",
    },
    "create_file_list": {
        "en": "Lists a file or a folder into a manifest with per-file "
              "hashes and the whole-tree checksum.",
        "ja": "ファイルやフォルダを、ファイルごとのハッシュと木全体の"
              "チェックサムつきの一覧にする。",
    },
    "inspect_token_budget": {
        "en": "Measures a handoff text before reading it: the size, "
              "the estimated tokens, the diet effect and the chunk "
              "plan, as numbers only.",
        "ja": "読む前に handoff のテキストを測る。大きさ・概算トークン・"
              "ダイエットの効果・分割の計画が数値で出る。",
    },
    "analyze_handoff_structure": {
        "en": "Maps the block kinds, the headings and the sections of "
              "a handoff markdown or text file, with a digest per "
              "section.",
        "ja": "handoff の markdown・テキストのブロックの種類・見出し・"
              "部分の構造を、部分ごとのダイジェストつきで写し取る。",
    },
    "pack_handoff": {
        "en": "Packs a selection of notes into one shareable material "
              "file, split into numbered parts under a token budget, "
              "with the pack receipt.",
        "ja": "ノートの選択範囲を 1 つの共有できる材料にまとめ、トークン"
              "の予算では番号つきの部分に分割し、受領書を添える。",
    },
    "check_reply": {
        "en": "Checks a reply text against a previous run's material "
              "and reports which quotes and math match it, without "
              "carrying the texts themselves.",
        "ja": "返答の文を前の実行の材料と照らし、どの引用と数式が一致"
              "するかを、本文を出さずに報告する。",
    },
    "observe_vault": {
        "en": "Observes a note folder without writing anything: the "
              "index totals, the link states, the diagnose checks ("
              + CHECKS_WORDS_EN + ") and "
              "the per-note findings; the math findings name the "
              "engine's own cannot-render words.",
        "ja": "ノートのフォルダを何も書かずに観測する。索引の合計・リンク"
              "の状態・診断の点検（" + CHECKS_WORDS_JA + "）・ノートごとの"
              "検出。数式の検出は、エンジンが描けないと決めた語で答える。",
    },
    "export_notes": {
        "en": "Exports a note folder or one note as `html`, `epub` or "
              "`slides` into a run folder's `handoff/`, as the engine "
              "wrote it; the folder `html` form can add the tag and "
              "the date pages, the backlinks section, the neighborhood "
              "figure, the whole-site graph page, the figure coloring "
              "and the month calendar with the due tasks overlaid, and "
              "the `diagrams` switch draws the mermaid and the chart "
              "fences as the inline SVGs.",
        "ja": "ノートのフォルダまたは 1 ノートを `html`・`epub`・`slides` "
              "で、実行フォルダの `handoff/` へエンジンが書いたまま書き"
              "出す。フォルダの `html` には、タグと日付のページ、被リンク"
              "の一節、近傍の図、サイト全体のグラフページ、図の着色、期限"
              "のタスクを重ねた月間カレンダーを付けられる。`diagrams` を"
              "付けると、mermaid と chart の囲みを SVG として描き込む。",
    },
    "list_vault_tags": {
        "en": "Maps the tags of a note folder without writing "
              "anything, with the per-note tag table on request.",
        "ja": "ノートのフォルダのタグを、何も書かずに地図にする。頼めば"
              "ノートごとの表も付く。",
    },
    "list_vault_attachments": {
        "en": "Maps the attachments of a note folder without writing "
              "anything: referenced, unreferenced and byte-identical.",
        "ja": "ノートのフォルダの添付を、何も書かずに地図にする。参照され"
              "るもの・単独のもの・同じバイトのもの。",
    },
    "map_vault_graph": {
        "en": "Maps the connections of a note folder - the `links`, "
              "`folders` or `tree` view - without writing anything.",
        "ja": "ノートのフォルダのつながりを、何も書かずに地図にする。"
              "`links`・`folders`・`tree` の視点。",
    },
    "compare_submissions": {
        "en": "Compares the documents, the code and the text files of "
              "one folder pair-wise and reports which pairs resemble "
              "each other.",
        "ja": "フォルダの中の文書・ソースコード・テキストを総当たりで"
              "比べ、どの組が似ているかを返す。",
    },
    "probe_observe": {
        "en": "Observes how close a recording's one-word answers stay "
              "to declared reference recordings (`compare`, "
              "`stability`, `coverage`, `series`).",
        "ja": "1 語回答の分布が宣言した参照の分布にどれだけ近いかを観測"
              "する（`compare`・`stability`・`coverage`・`series`）。",
    },
    "rearrange_pdf": {
        "en": "Splits, merges or rotates a PDF into a fresh output "
              "folder with the engine's own output names.",
        "ja": "PDF を分割・結合・回転して、エンジン自身の名前の規則で"
              "新しい出力フォルダに書く。",
    },
    "ocr_pages": {
        "en": "Reads a PDF's pages or a PNG/JPEG image into text files "
              "through the OS's own text recognition; the reply names "
              "the files and the per-page char counts, and "
              "`read_handoff` reads the text back.",
        "ja": "PDF のページや PNG・JPEG の画像を、OS 標準の文字認識で"
              "テキストファイルに書く。応答はファイルの名前とページごとの"
              "文字数を運び、本文は `read_handoff` で読み返す。",
    },
    "mask_folder": {
        "en": "Masks a whole folder with the engine's own rule lines "
              "into a fresh output folder, the binaries and the vault "
              "folders aside.",
        "ja": "フォルダ全体を、エンジンの規則の行でマスキングして新しい"
              "出力フォルダに書く。バイナリと vault のフォルダは外れる。",
    },
    "verify_anonymization": {
        "en": "Judges an anonymized table against its config, the `k` "
              "and `l` overrides included, without writing anything.",
        "ja": "匿名化した表を設定に対して判定する（`k` と `l` の上書きを"
              "含む）。何も書かない。",
    },
    "diff_versions": {
        "en": "Lines up two versions of one document and answers which "
              "sentences changed, with the engine's own observation "
              "tags; the confirmation record keeps the checked "
              "sentences checked, the text kinds and the Word and the "
              "ODF documents read as files, and the `html` switch "
              "writes the engine's own self-contained report beside "
              "the JSON.",
        "ja": "文書の新旧を並べて、どの文が変わったかを、観測のタグつきで"
              "答える。確認の記録があると、確認済みの文は次も確認済みの"
              "まま。テキストの 2 形に加えて Word と ODF の文書をファイル"
              "で読み、`html` を付けるとエンジン自身の 1 枚にまとまった html 報告が "
              "JSON の隣に乗る。",
    },
    "link_tables": {
        "en": "Observes how far one external table reaches into a "
              "published table on the matched columns, without writing "
              "anything.",
        "ja": "公開した表に、外の表がどれだけ届くかを、突き合わせの列で"
              "観測する。何も書かない。",
    },
    "list_properties": {
        "en": "Inventories the properties of a note folder without "
              "writing anything: the keys, the types, the key variants "
              "and, when asked, the top values.",
        "ja": "ノートのフォルダのプロパティを、何も書かずに一覧にする。"
              "キー・型・表記ゆれの組、頼めば値の上位。",
    },
    "observe_properties": {
        "en": "Observes a note folder's properties against a definition "
              "file without writing anything: the finding kinds and the "
              "per-note key names.",
        "ja": "ノートのフォルダのプロパティを、定義ファイルに対して、何も"
              "書かずに観測する。所見の種類と、ノートごとのキー名。",
    },
    "edit_properties": {
        "en": "Edits the properties of the chosen notes on their copies "
              "in a fresh output folder - the originals never change.",
        "ja": "選んだノートのプロパティを、コピーに対して編集する。コピー"
              "は新しい出力フォルダにでき、原本は 1 バイトも変わらない。",
    },
    "list_diagrams": {
        "en": "Lists the mermaid and chart fences of a note or a note "
              "folder without writing anything: the block numbers the "
              "render counts, the fence lines, the kind words and the "
              "per-kind notice and error counts.",
        "ja": "ノートまたはノートのフォルダの mermaid・chart の囲みを、"
              "何も書かずに一覧にする。描画が数える番号・囲みの行・種類の"
              "語・通知と誤りの件数。",
    },
    "render_diagram": {
        "en": "Draws one mermaid or chart block as a deterministic SVG "
              "into a fresh output folder's handoff/diagram.svg - the "
              "labels ride the file alone, and read_handoff reads it "
              "back.",
        "ja": "mermaid か chart の囲み 1 つを、決定的な SVG として新しい"
              "出力フォルダの `handoff/diagram.svg` に描く。ラベルは"
              "ファイルの中だけに乗り、`read_handoff` で読み返せる。",
    },
    "list_canvases": {
        "en": "Lists the `.canvas` files of a vault or a folder without "
              "writing anything: the node, edge, file-node and missing "
              "counts and the status word of each canvas, with the "
              "totals - no canvas text and no id.",
        "ja": "vault またはフォルダの `.canvas` ファイルを、何も書かずに"
              "一覧にする。キャンバスごとのノード・矢印・`file` ノード・"
              "見つからないノードの数と状態の語、合計。キャンバスの文字と"
              " id は出ない。",
    },
    "render_canvas": {
        "en": "Draws one `.canvas` file as a deterministic SVG into a "
              "fresh output folder's handoff/canvas.svg - the node "
              "texts and the labels ride the file alone, and "
              "read_handoff reads it back.",
        "ja": "`.canvas` ファイル 1 つを、決定的な SVG として新しい出力"
              "フォルダの `handoff/canvas.svg` に描く。ノードの文字や"
              "ラベルはファイルの中だけに乗り、`read_handoff` で読み返せる。",
    },
    "render_graph": {
        "en": "Draws the link graph of a note folder as a deterministic "
              "SVG into a fresh output folder's handoff/graph.svg; one "
              "note's neighborhood, a saved search, the predicates, the "
              "tag or folder coloring, the theme and the orphan marks "
              "shape the drawing - the reply carries the counts alone, "
              "the note names ride the file alone, and read_handoff "
              "reads it back.",
        "ja": "ノートのフォルダのリンクの図を、決定的な SVG として新しい"
              "出力フォルダの `handoff/graph.svg` に描く。1 つのノートの"
              "近傍・保存した検索・述語・タグとフォルダの色分け・テーマ・"
              "孤立ノートの目印が図を形づくる。応答は数だけ、ノート名は"
              "ファイルの中だけに乗り、`read_handoff` で読み返せる。",
    },
    "render_calendar": {
        "en": "Draws the month calendar of one month's dated notes, or"
              " the year calendar of one year's dated notes, as a "
              "deterministic SVG into a fresh output folder's "
              "handoff/calendar.svg; exactly one of the month and the "
              "year rides, the week start and the weekday words shape "
              "the grid, a month without dated notes draws the empty "
              "grid, and the `tasks` switch overlays the month's due "
              "tasks (the year carries none) - the reply carries the "
              "month or the year, the week start, the row count, the "
              "total and the per-day counts alone, no note name rides "
              "any output, and read_handoff reads the drawn file back.",
        "ja": "ある月またはある年の日付のあるノートのカレンダーを、"
              "決定的な SVG として新しい出力フォルダの "
              "`handoff/calendar.svg` に描く。月と年のどちらか一方だけを "
              "渡し、週の始まりと曜日の語が格子を形づくり、日付のある "
              "ノートが 1 つもない月は空の格子を描き、`tasks` を付けると "
              "その月の期限のタスクが重なる（年には付けられない）。応答は "
              "月または年・週の始まり・行の数・合計・日ごとの件数だけ、"
              "ノートの名前はどの出力にも乗らず、`read_handoff` で "
              "読み返せる。",
    },
    "count_tasks": {
        "en": "Counts the task items of a note folder without writing "
              "anything: the sums ride alone (the notes, the notes "
              "with tasks, the open, the done and the other tasks), "
              "and `due_month` adds the month's due counts and the bad "
              "due forms - no note name and no task text.",
        "ja": "ノートのフォルダのタスクを、何も書かずに数える。応答は "
              "合計だけ（ノートの数・タスクのあるノートの数・未完了・完了・"
              "その他）、`due_month` を渡すとその月の期限の数と期限の "
              "形でない日付の数が隣に乗る。ノートの名前とタスクの文字は "
              "乗らない。",
    },
    "render_task_board": {
        "en": "Draws the task items of a note folder as the kanban "
              "board's deterministic SVG into a fresh output folder's "
              "handoff/board.svg; the `lang` word picks the column "
              "names, the same tasks always draw the same bytes, and "
              "the reply carries the column and card counts and the "
              "truncated flag alone - the card texts and the note "
              "names ride the file alone, and a folder without tasks "
              "answers the engine's own word and writes nothing.",
        "ja": "ノートのフォルダのタスクを、かんばんの決定的な SVG として"
              "新しい出力フォルダの `handoff/board.svg` に描く。`lang` の "
              "語が列の名前を選び、同じタスクはいつも同じバイトを描く。"
              "応答は列の数とカードの数と `truncated` だけ。カードの文字と"
              "ノートの名前はファイルの中だけに乗り、タスクが 1 件もない "
              "フォルダはエンジンの語で答えて何も書かない。",
    },
    "render_task_schedule": {
        "en": "Draws the due tasks of a note folder as the gantt's "
              "or the timeline's deterministic SVG into a fresh "
              "output folder's handoff/gantt.svg (or timeline.svg); "
              "the kind word picks the shape, the lang word picks the "
              "fixed words, and the reply carries the section and "
              "task counts (the period and event counts for the "
              "timeline) and the truncated flag alone - the task "
              "texts ride the file alone, and a folder without due "
              "tasks answers the engine's own word and writes "
              "nothing.",
        "ja": "ノートのフォルダの期限つきタスクを、ガントまたは年表の "
              "決定的な SVG として新しい出力フォルダの "
              "`handoff/gantt.svg`（または `timeline.svg`）に描く。"
              "`kind` の語が形を選び、`lang` の語が決まり言葉を選び、"
              "応答はセッションとタスクの件数（年表は期間と行事の件数）と "
              "`truncated` だけ。タスクの文字はファイルの中だけに乗り、"
              "期限つきタスクがないフォルダはエンジンの語で答えて何も "
              "書きません。",
    },
    "render_task_flow": {
        "en": "Draws the task items of a note folder as the flow "
              "diagram's deterministic SVG into a fresh output "
              "folder's handoff/flow.svg; the `lang` word picks the "
              "state names, the same tasks always draw the same "
              "bytes, and the reply carries the node and link counts "
              "and the truncated flag alone - the note names and the "
              "state names ride the file alone, and a folder without "
              "tasks answers the engine's own word and writes "
              "nothing.",
        "ja": "ノートのフォルダのタスクを、流れ図の決定的な SVG として"
              "新しい出力フォルダの `handoff/flow.svg` に描く。`lang` の "
              "語が状態の名前を選び、同じタスクはいつも同じバイトを描く。"
              "応答はノードの数とリンクの数と `truncated` だけ。ノートの"
              "名前と状態の名前はファイルの中だけに乗り、タスクが 1 件も"
              "ないフォルダはエンジンの語で答えて何も書かない。",
    },
    "remember_decision": {
        "en": "Records one design decision into the memory database: "
              "the summary and the reason ride the engine's masking "
              "pipeline, the reply carries the status word, the "
              "decision id, the review word and the counts only, and "
              "the record stays proposed until a human confirms it "
              "with the sieve-recall CLI.",
        "ja": "判断を 1 件、記憶のデータベースに保存する。要約と理由は "
              "エンジンの覆いの管を通り、応答は状態の語と判断の番号と "
              "確認の語と数だけ。呼ぶのは AI なので、記録は人が "
              "sieve-recall CLI で確認するまで提案中のまま。",
    },
    "recall_decisions": {
        "en": "Lists the decisions of one entity from the memory "
              "database without writing anything: the engine's own "
              "fields ride per item - the category, the masked "
              "summary and reason, the review word, the note relative "
              "path, the drift word and the supersession links - "
              "newest id first.",
        "ja": "ある実体の判断を、何も書かずに一覧する。項目ごとに "
              "エンジン自身の欄が乗る（種類・覆われた要約と理由・確認の語・"
              "ノートの相対パス・変更検知の語・置き換えの鎖）。新しい番号 "
              "から並ぶ。",
    },
    "save_checkpoint": {
        "en": "Records one session checkpoint into the memory "
              "database: the current state and the next action ride "
              "the engine's masking pipeline, the chosen decisions "
              "tie to the checkpoint, and the reply carries the "
              "status word, the checkpoint id and the counts only.",
        "ja": "作業の到達点を 1 件、記憶のデータベースに保存する。現状と "
              "次の手はエンジンの覆いの管を通り、選んだ判断が到達点に "
              "結ばれる。応答は状態の語と到達点の番号と数だけ。",
    },
    "resume_session": {
        "en": "Answers the open checkpoint of one entity with its "
              "active decisions, ready to continue the work in a new "
              "session: the json form rides the engine's answer with "
              "the fixed notice, and the md form rides the "
              "paste-ready Markdown the engine's own renderer writes. "
              "The `history` depth attaches the past checkpoints of "
              "the same entity, so the recent course rides the "
              "answer, and the `budget` cuts the md form to the given "
              "character count.",
        "ja": "ある実体の開いた到達点と、そこに結ばれた判断を答える。"
              "新しいセッションで作業の続きを受け取るための呼び出し。json "
              "の形はエンジンの答え（固定の注意文つき）をそのまま乗せ、md "
              "の形はエンジンの描画が書く、貼り付けられる Markdown を "
              "乗せる。`history` の深さを渡すと、その実体の過去の "
              "チェックポイントが答えに付くので、直近の経緯も乗ります。"
              "`budget` を渡すと、md の形が指定の文字数に収まります。",
    },
    "memory_doctor": {
        "en": "Answers the memory's health findings without writing "
              "anything: the proposed backlog per entity (the proposed "
              "decisions and checkpoints together), the open "
              "checkpoints past the engine's cap, the unreplaced "
              "decisions that share the entity, category and summary, "
              "and - with a note folder - the linked notes that "
              "changed or disappeared.  The reply carries the finding "
              "kinds, the entity names and the counts or ids alone.",
        "ja": "記憶の健康診断の所見を、何も書かずに答える。実体ごとの "
              "承認待ち（proposed の判断とチェックポイントの合計）、"
              "エンジンの上限を超えて開いているチェックポイント、"
              "実体・区分・要約が同じで置き換えられていない判断、"
              "そしてノートのフォルダを指定したときは、リンクしたノートが "
              "書き換わったり見つからなかったりした記録。応答には所見の "
              "種類・実体の名前・件数や id だけが乗り、本文は出ません。",
    },
    "export_memory": {
        "en": "Writes the memory out as Markdown files into a fresh "
              "run folder's handoff/memory/ - the index, one file per "
              "entity's decisions and the checkpoints.  The proposed "
              "records stay out unless the `include_proposed` switch "
              "rides, and the reply carries the counts and the file "
              "names alone.",
        "ja": "記憶を Markdown のファイルとして、新しい実行フォルダの "
              "`handoff/memory/` に書き出す。索引・実体ごとの判断の "
              "ファイル・チェックポイントのファイル。`include_proposed` "
              "を付けない限り proposed の記録は出ず、応答には件数と "
              "ファイルの数だけが乗ります。",
    },
    "memory_find": {
        "en": "Searches the decisions and the checkpoints of the "
              "memory database for one text (the case makes no "
              "difference) without writing anything - the reply "
              "carries the kind, the id, the entity, the category or "
              "the status, the title and the matched field names per "
              "item, with the whole count beside the cut, and the "
              "body texts stay out.",
        "ja": "記憶のデータベースの判断と到達点を、言葉で探します"
              "（大文字小文字は問わない）。応答には項目ごとの種類・番号・"
              "実体・区分か状態・題と、当たった欄の名前、切る前の全体の"
              "件数が乗り、本文は出ません。",
    },
    "memory_where": {
        "en": "Answers the decisions and the checkpoints that stand "
              "on one note - the replaced ones included, ascending by "
              "id - each with the drift word the note rides now, so a "
              "note edit shows what it would touch before it happens.",
        "ja": "あるノートを根拠にする判断と到達点を、置き換えられたものも"
              "含めて番号の順で答え、それぞれに今の観測の語を付けます。"
              "ノートを直す前に、何が触れられるかが分かります。",
    },
    "memory_changes": {
        "en": "Answers what was recorded since a day or a checkpoint "
              "as the paste-ready Markdown the engine's own renderer "
              "writes, ready to open the next session.",
        "ja": "ある日付またはチェックポイントから記録されたものを、"
              "エンジンの描画が書く、貼り付けられる Markdown で答えます。"
              "次のセッションの冒頭にそのまま乗せられます。",
    },
    "memory_overview": {
        "en": "Answers every entity's present state from the memory "
              "database in one call without writing anything: the "
              "decision, proposed and open checkpoint counts and the "
              "newest open checkpoint per entity, with the whole "
              "entity count and the truncated flag beside - one call "
              "tells whether the work has a record to resume.",
        "ja": "記憶のデータベースにある全実体の現在の状態を、何も書かずに "
              "1 回で答える。実体ごとの判断の数・提案中の数・開いている "
              "チェックポイントの数と、一番新しい開いたチェックポイント、"
              "全体の実体の数と切り詰めの有無。次のセッションに持ち越した "
              "記録があるかを、呼び出し 1 回で分かります。",
    },
    "render_memory_diagram": {
        "en": "Draws one entity's decisions and checkpoints as the "
              "flow diagram or the timeline of a deterministic SVG "
              "into a fresh output folder's handoff/memory-flow.svg "
              "(or memory-timeline.svg); the confirmed records only "
              "on request, the record cap shapes the drawing, and the "
              "same records always draw the same bytes - the reply "
              "carries the counts alone, and read_handoff reads the "
              "drawn file back.",
        "ja": "ある実体の判断とチェックポイントを、流れ図または時系列の "
              "決定的な SVG として新しい出力フォルダの "
              "`handoff/memory-flow.svg`（または `memory-timeline.svg`）"
              "に描く。`confirmed_only` を付けると確認済みの記録だけを "
              "描き、`limit` が描く記録の数を決め、同じ記録はいつも同じ "
              "バイトを描く。応答は件数だけ、描いたファイルは "
              "`read_handoff` で読み返せます。",
    },
    "list_searches": {
        "en": "Lists the saved searches of a note folder without "
              "writing anything: the names with the predicate counts, "
              "the description flags and, when asked, the note counts "
              "the searches match; a search the grammar refuses "
              "answers its reason word instead of a count.",
        "ja": "ノートのフォルダの保存した検索を、何も書かずに一覧する。"
              "名前・述語の数・説明の有無、`counts` を付ければ当たるノート"
              "の数。文法が受けない検索は、数の代わりに理由の語で答える。",
    },
    "run_search": {
        "en": "Runs one saved search without writing anything: the "
              "matched notes' relative paths, cut at the top cap with "
              "the whole count beside the list - no note text.",
        "ja": "保存した検索を 1 つ、何も書かずに走らせる。当たったノート"
              "の相対パスの一覧（`top` で切り詰め、全体の数を隣に）"
              "。ノートの本文は乗らない。",
    },
    "list_views": {
        "en": "Lists the saved views of a note folder without writing "
              "anything: the names with the column forms as they are "
              "written and, when asked, the row counts the views "
              "build; a view whose conditions refuse answers its "
              "reason word instead of a count.",
        "ja": "ノートのフォルダの保存したビュー（表）を、何も書かずに"
              "一覧にする。名前・列の書き方そのもの、`counts` を付ければ"
              "表の行数。条件が拒むビューは、数の代わりに理由の語で答える。",
    },
    "export_view": {
        "en": "Exports the table of one saved view as csv, markdown or "
              "html into a fresh output folder's handoff/view.csv (or "
              "view.md, view.html) - the cell values ride the file "
              "alone, which read_handoff reads back.",
        "ja": "保存したビュー（表）1 つを csv・Markdown・html で、新しい"
              "出力フォルダの `handoff/view.csv`（または `view.md`・"
              "`view.html`）に書き出す。セルの値はファイルの中だけに乗り、"
              "`read_handoff` で読み返せる。",
    },
}

# The minimal call examples (hand-written): one arguments object per
# tool, rendered as one JSON line in both listings.

CALLS = {
    "prepare_for_sharing": {"path": "sample.txt"},
    "read_handoff": {"path": "0001/handoff/sample.txt.visible.txt"},
    "observe_hidden_text": {"path": "sample.txt"},
    "verify_record": {"record": "0001/handoff/gate-receipt.json",
                      "against": "0001"},
    "remove_metadata": {"path": "photo.png"},
    "create_file_list": {"path": "notes"},
    "inspect_token_budget": {"path": "0001/handoff/sample.txt.visible.txt"},
    "analyze_handoff_structure": {
        "path": "0001/handoff/sample.txt.visible.txt"},
    "pack_handoff": {"path": "vault", "roots": ["index.md"]},
    "check_reply": {"output_dir": "0002",
                    "reply": "The answer quotes the material here."},
    "observe_vault": {"path": "vault",
                      "checks": ["markdown", "attachments", "duplicates"]},
    "export_notes": {"path": "vault/note.md", "format": "html"},
    "list_vault_tags": {"path": "vault", "with_notes": True},
    "list_vault_attachments": {"path": "vault"},
    "map_vault_graph": {"path": "vault", "view": "links"},
    "compare_submissions": {"path": "submissions"},
    "probe_observe": {"analysis": "compare",
                      "observations": ["recording.json"],
                      "references": [{"name": "A",
                                      "path": "reference-a.json"},
                                     {"name": "B",
                                      "path": "reference-b.json"}],
                      "declare": "A"},
    "rearrange_pdf": {"operation": "split", "path": "document.pdf",
                      "pages": "1-2,3-5"},
    "ocr_pages": {"path": "document.pdf", "pages": "1-3"},
    "mask_folder": {"path": "folder",
                    "rules": ["鈴木一郎:same-value",
                              "builtin:phone-jp:same-value"]},
    "verify_anonymization": {"path": "people.csv", "config": "crowd.json"},
    "diff_versions": {"old": "dv/o.docx", "new": "dv/n.docx",
                      "lang": "ja", "html": True},
    "link_tables": {"public": "link/public.csv",
                    "external": "link/external.csv",
                    "config": "link/config.json",
                    "columns": ["age", "zip"]},
    "list_properties": {"path": "props", "with_values": True},
    "observe_properties": {"path": "props",
                           "schema": "props/properties.json"},
    "edit_properties": {"path": "props", "notes": ["n1.md"],
                        "ops": [{"op": "list_add", "key": "tags",
                                 "value": "c"}]},
    "list_diagrams": {"path": "dg"},
    "render_diagram": {"path": "dg/plan.md"},
    "list_canvases": {"path": "cv"},
    "render_canvas": {"path": "cv/c.canvas"},
    "render_graph": {"path": "gv", "focus": "b.md", "depth": 1,
                     "color_by": "tag"},
    "render_calendar": {"path": "cal", "month": "2026-12"},
    "count_tasks": {"path": "tk", "due_month": "2026-12"},
    "render_task_board": {"path": "tk"},
    "render_task_flow": {"path": "tk"},
    "render_task_schedule": {"path": "tk", "kind": "gantt"},
    "render_task_schedule": {"path": "tk", "kind": "gantt"},
    "remember_decision": {"entity": "app", "category": "goal",
                          "summary": "目的", "reason": "理由"},
    "recall_decisions": {"entity": "app"},
    "save_checkpoint": {"entity": "app", "session_label": "m1",
                        "current_state": "状態", "next_action": "次"},
    "resume_session": {"entity": "app", "history": 1},
    "memory_doctor": {"path": "."},
    "export_memory": {"include_proposed": True, "lang": "ja"},
    "memory_overview": {},
    "render_memory_diagram": {"entity": "app", "kind": "flow"},
    "memory_find": {"text": "目的"},
    "memory_where": {"note": "app.md", "path": "."},
    "memory_changes": {"entity": "app", "since_checkpoint": 1},
    "memory_find": {"text": "目的"},
    "memory_where": {"note": "app.md", "path": "."},
    "memory_changes": {"entity": "app", "since_checkpoint": 1},
    "list_searches": {"path": "sv", "counts": True},
    "run_search": {"path": "sv", "name": "下書き"},
    "list_views": {"path": "sv", "counts": True},
    "export_view": {"path": "sv", "name": "一覧", "format": "csv"},
}

# The refusal scenarios (hand-written, deterministic on every system):
# the arguments each tool answers its measured refusal word to.  The
# run-relative paths ({run1}, {run2}, {visible}, {receipt}) resolve to
# the measured sample runs before the calls go out.

REFUSALS = {
    "prepare_for_sharing": {"path": "missing.txt"},
    "read_handoff": {"path": "{receipt}"},
    "observe_hidden_text": {"path": "missing.txt"},
    "verify_record": {"record": "{receipt}", "against": "va2"},
    "remove_metadata": {"path": "missing.png"},
    "create_file_list": {"path": "missing.txt"},
    "inspect_token_budget": {"path": "{visible}", "chunk": 1},
    "analyze_handoff_structure": {"path": "{receipt}"},
    "pack_handoff": {"path": "va2", "roots": ["missing.md"]},
    "check_reply": {"output_dir": "9999", "reply": "text"},
    "observe_vault": {"path": "va2", "checks": ["stars"]},
    "export_notes": {"path": "va2", "format": "pdf"},
    "list_vault_tags": {"path": "missing"},
    "list_vault_attachments": {"path": "missing"},
    "map_vault_graph": {"path": "va2", "view": "stars"},
    "compare_submissions": {"path": "cs/a.txt"},
    "probe_observe": {"analysis": "guess",
                      "observations": ["probe/obs.json"]},
    "rearrange_pdf": {"operation": "split", "path": "broken.pdf",
                      "pages": "1"},
    "ocr_pages": {"path": "meta.png", "pages": "1"},
    "mask_folder": {"path": "mf", "rules": ["foo"]},
    "verify_anonymization": {"path": "mv/people.csv",
                             "config": "mv/crowd-mismatch.json"},
    "diff_versions": {"old": "missing.md", "new": "compare/v2.md"},
    "link_tables": {"public": "link/public.csv",
                    "external": "link/external.csv",
                    "config": "link/config-bad.json",
                    "columns": ["age"]},
    "list_properties": {"path": "missing"},
    "observe_properties": {"path": "props",
                           "schema": "props/properties-bad.json"},
    "edit_properties": {"path": "props", "notes": ["missing.md"],
                        "ops": [{"op": "list_add", "key": "tags",
                                 "value": "c"}]},
    "list_diagrams": {"path": "missing"},
    "render_diagram": {"path": "dg/plan.md", "block": 9},
    "list_canvases": {"path": "missing"},
    "render_canvas": {"path": "cv/a.md"},
    "render_graph": {"path": "gv", "focus": "zz.md"},
    "render_calendar": {"path": "cal", "month": "2026-13"},
    "count_tasks": {"path": "tk", "due_month": "2026-13"},
    "render_task_board": {"path": "cal"},
    "render_task_flow": {"path": "cal"},
    "render_task_schedule": {"path": "cal", "kind": "gantt"},
    "remember_decision": {"entity": "A B", "category": "goal",
                          "summary": "目的", "reason": "理由"},
    "recall_decisions": {"entity": "app", "category": "ない"},
    "save_checkpoint": {"entity": "app", "session_label": "m1",
                        "current_state": "状態", "next_action": "次",
                        "decision_ids": [999]},
    "resume_session": {"entity": "app", "history": 11},
    "memory_doctor": {"path": "../outside"},
    "memory_doctor": {"path": "../outside"},
    "export_memory": {"path": "../outside"},
    "memory_overview": {"unexpected": 1},
    "render_memory_diagram": {"entity": "missing", "kind": "flow"},
    "memory_find": {"text": "  "},
    "memory_where": {"note": "../outside", "path": "."},
    "memory_changes": {},
    "list_searches": {"path": "missing"},
    "run_search": {"path": "sv", "name": "ない"},
    "list_views": {"path": "missing"},
    "export_view": {"path": "sv", "name": "ない", "format": "csv"},
}

# The measured success calls: one minimal call per tool over the
# sample tree.  ``ocr_pages`` rides the input refusal of a pdf-shaped
# broken sample, which answers before the OS recognition on every
# system - the reply keys stay the same everywhere.

SUCCESS = {
    "prepare_for_sharing": {"path": "sample.txt"},
    "read_handoff": {"path": "{visible}"},
    "observe_hidden_text": {"path": "memo.docx"},
    "verify_record": {"record": "{receipt}", "against": "{run1}"},
    "remove_metadata": {"path": "meta.png"},
    "create_file_list": {"path": "va2"},
    "inspect_token_budget": {"path": "{visible}"},
    "analyze_handoff_structure": {"path": "{visible}"},
    "pack_handoff": {"path": "va2", "roots": ["index.md"]},
    "check_reply": {"output_dir": "{run2}",
                    "reply": "「計画」の部分に答える。"},
    "observe_vault": {"path": "va2",
                      "checks": ["markdown", "attachments", "duplicates"]},
    "export_notes": {"path": "va2/ideas/plan.md", "format": "html"},
    "list_vault_tags": {"path": "va2", "with_notes": True},
    "list_vault_attachments": {"path": "va2"},
    "map_vault_graph": {"path": "va2", "view": "links"},
    "compare_submissions": {"path": "cs"},
    "probe_observe": {"analysis": "stability",
                      "observations": ["probe/obs.json"],
                      "min_samples": 5, "min_cells": 2},
    "rearrange_pdf": {"operation": "split", "path": "doc.pdf",
                      "pages": "1-2"},
    "ocr_pages": {"path": "broken.pdf", "pages": "1"},
    "mask_folder": {"path": "mf", "rules": ["鈴木一郎:same-value"]},
    "verify_anonymization": {"path": "mv/people.csv",
                             "config": "mv/crowd.json"},
    "diff_versions": {"old": "dv/o.docx", "new": "dv/n.docx",
                      "lang": "ja", "html": True},
    "link_tables": {"public": "link/public.csv",
                    "external": "link/external.csv",
                    "config": "link/config.json",
                    "columns": ["age", "zip"]},
    "list_properties": {"path": "props", "with_values": True, "top": 5},
    "observe_properties": {"path": "props",
                           "schema": "props/properties.json"},
    "edit_properties": {"path": "props", "notes": ["n1.md"],
                        "ops": [{"op": "rename_key", "key": "title",
                                 "new_key": "name"}]},
    "list_diagrams": {"path": "dg"},
    "render_diagram": {"path": "dg/plan.md"},
    "list_canvases": {"path": "cv"},
    "render_canvas": {"path": "cv/c.canvas"},
    "render_graph": {"path": "gv", "focus": "b.md", "depth": 1,
                     "color_by": "tag"},
    "render_calendar": {"path": "cal", "month": "2026-12"},
    "count_tasks": {"path": "tk"},
    "render_task_board": {"path": "tk"},
    "render_task_flow": {"path": "tk"},
    "render_task_schedule": {"path": "tk", "kind": "gantt"},
    "render_task_schedule": {"path": "tk", "kind": "gantt"},
    "remember_decision": {"entity": "app", "category": "goal",
                          "summary": "目的", "reason": "理由"},
    "recall_decisions": {"entity": "app"},
    "save_checkpoint": {"entity": "app", "session_label": "m1",
                        "current_state": "状態", "next_action": "次"},
    "resume_session": {"entity": "app"},
    "memory_doctor": {"path": "."},
    "export_memory": {"include_proposed": True, "lang": "ja"},
    "memory_overview": {},
    "render_memory_diagram": {"entity": "app", "kind": "flow"},
    "memory_find": {"text": "目的"},
    "memory_where": {"note": "app.md", "path": "."},
    "memory_changes": {"entity": "app", "since_checkpoint": 1},
    "memory_find": {"text": "目的"},
    "memory_where": {"note": "app.md", "path": "."},
    "memory_changes": {"entity": "app", "since_checkpoint": 1},
    "list_searches": {"path": "sv", "counts": True},
    "run_search": {"path": "sv", "name": "下書き"},
    "list_views": {"path": "sv", "counts": True},
    "export_view": {"path": "sv", "name": "一覧", "format": "csv"},
}

HEAD = {
    "en": """# docs/tools.md - the tool listing

Generated by `tools/gen_tools_docs.py` from the running server: the
tool names, the argument schemas and the order come from `tools/list`,
and the reply keys and the refusal words come from one measured call
per tool over a minimal sample tree.  Regenerate the file with
`python tools/gen_tools_docs.py`; edit the generator, not this file.

Start the server as `sieve-mcp-server --root DIR --out DIR`; the tools
read only inside the roots and write only under the output folder.
Adding `--memory-db PATH` grows the listing from 39 to 51 tools: the
eleven memory tools write the AI's decisions and the session checkpoints
into one SQLite file - the one place outside the output folder the
server writes.  A reply rides `structuredContent`, and the same JSON
rides `content` as one text part.
""",
    "ja": """# docs/tools.ja.md - 道具の一覧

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
""",
}

REFUSAL_HEAD = {
    "en": """
## Refusals

Every refusal carries one closed word and one fixed sentence - no
exception text, no path, no file name.  The eight words and their
sentences:

| Word | Fixed sentence |
| --- | --- |
""",
    "ja": """
## 断り

断りは、閉じた 8 語のうちの 1 語と、固定の 1 文で答える。例外の文面・
パス・ファイル名は入らない。

| 語 | 固定文 |
| --- | --- |
""",
}

REFUSAL_SHAPE = {
    "en": """
A refusal raised before the engine answers in this shape - measured
with an empty call:

    {example}

Some engines answer their own word in the reply's `error` field, or
ride one engine line in `detail`.  The per-tool entries below name the
word each measured refusal answered, with the field beside it.
""",
    "ja": """
エンジンに渡る前に上がった断りは、次の形で答える（空の呼び出しでの
実測）:

    {example}

エンジン自身の語が応答の `error` に乗る場合と、1 行の文が `detail` に
乗る場合がある。各道具の項目には、実測した断りが答えた語と、その語の
乗った鍵を書く。
""",
}

LABELS = {
    "en": {"args": "Arguments", "keys": "Reply keys",
           "refusal": "Refusal", "call": "Example call",
           "required": "required", "optional": "optional",
           "pad": " ", "open": "(", "close": ")", "join": ", ",
           "frame_error": "the word rides `error`",
           "frame_detail": "one engine line rides `detail`",
           "keys_note": "measured on the `%s` refusal"},
    "ja": {"args": "引数", "keys": "応答の鍵", "refusal": "断り",
           "call": "呼び出し例", "required": "必須", "optional": "省略可",
           "pad": "", "open": "（", "close": "）", "join": "・",
           "frame_error": "語は `error` に乗る",
           "frame_detail": "エンジンの 1 行が `detail` に乗る",
           "keys_note": "`%s` の断りでの実測"},
}

# ---------------------------------------------------------------------
# The minimal sample tree the measured calls ride.

def _png_chunk(ctype: bytes, payload: bytes) -> bytes:
    return (struct.pack(">I", len(payload)) + ctype + payload
            + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF))


def _png_bytes() -> bytes:
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    out = bytearray(b"\x89PNG\r\n\x1a\n")
    out += _png_chunk(b"IHDR", ihdr)
    out += _png_chunk(b"tEXt", b"Author\x00Sample Author")
    out += _png_chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00"))
    out += _png_chunk(b"IEND", b"")
    return bytes(out)


def _pdf_bytes(page_widths, height=100) -> bytes:
    """A minimal blank-page PDF: one page per written width (points),
    no dates, no document id."""
    bodies = ["<< /Type /Catalog /Pages 2 0 R >>"]
    count = len(page_widths)
    kids = " ".join("%d 0 R" % i for i in range(3, 3 + count))
    bodies.append("<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, count))
    for width in page_widths:
        bodies.append("<< /Type /Page /Parent 2 0 R"
                      " /MediaBox [0 0 %d %d] /Resources << >> >>"
                      % (width, height))
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, body in enumerate(bodies, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % index + body.encode("ascii") + b"\nendobj\n"
    xref_at = len(out)
    out += b"xref\n0 %d\n" % (count + 3)
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += (b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n"
            b"%%%%EOF\n" % (count + 3, xref_at))
    return bytes(out)


def _probe_recording(label: str) -> dict:
    """One probe observation document: two cells, ten one-word answers
    per cell, in the engine's own document shape."""
    answers = {
        "p01": ["north", "north", "north", "north", "north",
                "south", "south", "south", "south", "south"],
        "p02": ["up", "up", "up", "down", "down",
                "down", "down", "down", "down", "down"],
    }
    samples = []
    for cell in sorted(answers):
        for index, answer in enumerate(answers[cell]):
            samples.append({"cell": cell, "sample": index,
                            "answer": answer})
    return {"probe_obs_version": 1, "meta": {"label": label},
            "samples": samples}


def _sample_tree(root: Path) -> None:
    (root / "sample.txt").write_text(
        "共有したい一行です。\nzero\u200bwidth の文字も入ります。\n",
        encoding="utf-8")
    (root / "meta.png").write_bytes(_png_bytes())
    (root / "doc.pdf").write_bytes(_pdf_bytes([100, 110]))
    (root / "broken.pdf").write_bytes(b"this is not a pdf\n")
    # the note folder: an index with links and alias names, one note
    # with tags, two content-identical notes, one unreferenced file
    (root / "va2" / "ideas").mkdir(parents=True)
    (root / "va2" / "figures").mkdir(parents=True)
    (root / "va2" / "index.md").write_text(
        "# 索引\n\n[[計画書]] と [[プラン#先頭]] と [[plan]] と [[無い]]\n",
        encoding="utf-8")
    (root / "va2" / "ideas" / "plan.md").write_text(
        "---\naliases: [計画書, プラン]\ntags: [t]\n---\n\n# 計画\n\n"
        "本文\n", encoding="utf-8")
    for name in ("dup1.md", "dup2.md"):
        (root / "va2" / name).write_text("# 重複\n\n本文\n",
                                         encoding="utf-8")
    (root / "va2" / "figures" / "u.png").write_bytes(b"x")
    # the submissions folder: two texts that share almost everything
    # and one unrelated text
    shared = ("The quick brown fox jumps over the lazy dog. Sieve "
              "engines observe rather than judge. This sentence is "
              "shared by two submissions for testing purposes only.\n")
    cs = root / "cs"
    cs.mkdir()
    (cs / "a.txt").write_text(shared, encoding="utf-8", newline="\n")
    (cs / "b.txt").write_text(
        shared.replace("\n", " Extra tail.\n"), encoding="utf-8",
        newline="\n")
    (cs / "c.txt").write_text(
        "Completely different content about gardens, tomatoes, and "
        "the slow patience of summer evenings.\n",
        encoding="utf-8", newline="\n")
    # the probe recording folder
    probe = root / "probe"
    probe.mkdir()
    (probe / "obs.json").write_text(
        json.dumps(_probe_recording("obs"), ensure_ascii=True, indent=1),
        encoding="utf-8", newline="\n")
    # the masking sample and the table check samples
    (root / "mf").mkdir()
    (root / "mf" / "a.txt").write_text(
        "鈴木一郎です。090-1234-5678 まで。\n", encoding="utf-8")
    mv = root / "mv"
    mv.mkdir()
    (mv / "people.csv").write_text(
        "group,flag\na,甲\na,乙\nb,甲\nb,乙\n", encoding="utf-8")
    (mv / "crowd.json").write_text(
        '{"k": 2, "columns": {"group": {"role": "qi", "type": "exact"},'
        ' "flag": {"role": "sensitive"}}}', encoding="utf-8")
    (mv / "crowd-mismatch.json").write_text(
        '{"k": 2, "columns": {"group": {"role": "qi", "type": "exact"},'
        ' "flag": {"role": "sensitive"}, "age": {"role": "qi",'
        ' "type": "exact"}}}', encoding="utf-8")
    # the two versions the comparison rides, with the confirmation
    # record that marks the new version's price sentence checked
    compare = root / "compare"
    compare.mkdir()
    (compare / "v1.md").write_text(
        "本製品はすべての利用者に提供されます。\n"
        "料金は月額1000円です。\n"
        "返金は受け付けます。\n"
        "詳細は別紙を参照してください。\n", encoding="utf-8", newline="\n")
    (compare / "v2.md").write_text(
        "本製品はすべての利用者に提供されます。\n"
        "料金は月額1200円です。\n"
        "返金は受け付けません。\n"
        "詳細は別紙を参照してください。\n"
        "本製品は必ず動作します。\n", encoding="utf-8", newline="\n")
    (root / "review.json").write_text(
        '{"8b4d751a1f139f70f6cd5d6d928a23711fc9a4cf0aae28c1d2a4696a7f04'
        '8423": {"status": "checked", "note": null}}\n',
        encoding="utf-8", newline="\n")
    # the Word documents of the same paragraphs the comparison rides:
    # the older one carries one comment anchor, whose kind the reader
    # does not hand over and the reply answers as a skip word
    def _diff_docx(paragraphs, comment=False):
        body = "".join(
            "<w:p><w:r><w:t xml:space=\"preserve\">%s</w:t></w:r></w:p>"
            % text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;") for text in paragraphs)
        if comment:
            body += ("<w:p><w:r><w:commentReference w:id=\"1\"/></w:r>"
                     "</w:p>")
        xml = ("<?xml version=\"1.0\" encoding=\"UTF-8\" "
               "standalone=\"yes\"?>"
               "<w:document xmlns:w=\"http://schemas.openxmlformats.org/"
               "wordprocessingml/2006/main\"><w:body>%s</w:body>"
               "</w:document>" % body)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("word/document.xml", xml)
        return buf.getvalue()

    dv = root / "dv"
    dv.mkdir()
    (dv / "o.docx").write_bytes(
        _diff_docx((compare / "v1.md").read_text(encoding="utf-8")
                   .splitlines(), comment=True))
    (dv / "n.docx").write_bytes(
        _diff_docx((compare / "v2.md").read_text(encoding="utf-8")
                   .splitlines()))
    # the note folder the graph render draws: one note linked to two
    # present notes and one missing name, one linked to one of them,
    # two unlinked, and the two tags the coloring and the predicates
    # ride
    gv = root / "gv"
    gv.mkdir()
    (gv / "a.md").write_text(
        "---\ntags: [x]\n---\n\n[[b]] と [[c]] と [[zz]]\n",
        encoding="utf-8", newline="\n")
    (gv / "b.md").write_text("---\ntags: [y]\n---\n\n[[c]]\n",
                             encoding="utf-8", newline="\n")
    (gv / "c.md").write_text("", encoding="utf-8", newline="\n")
    (gv / "d.md").write_text("", encoding="utf-8", newline="\n")
    # the dated-note vault the calendar render draws: two notes dated
    # in december, one dated in november, one without a date
    cal = root / "cal"
    cal.mkdir()
    (cal / "a.md").write_text(
        "---\ndate: 2026-12-03\n---\n\n# A\n", encoding="utf-8",
        newline="\n")
    (cal / "b.md").write_text(
        "---\ndate: 2026-12-03\n---\n\n# B\n", encoding="utf-8",
        newline="\n")
    (cal / "c.md").write_text(
        "---\ndate: 2026-11-30\n---\n\n# C\n", encoding="utf-8",
        newline="\n")
    (cal / "d.md").write_text("# D\n", encoding="utf-8", newline="\n")
    # the task vault the counts tool and the task overlay ride: one
    # note with the task lines (two due in december, one of them not a
    # real calendar day) and one dated note without tasks
    tk = root / "tk"
    tk.mkdir()
    (tk / "p.md").write_text(
        "# p\n\n"
        "- [ ] 設計 #todo 📅 2026-12-30\n"
        "- [x] 実装 ✅ 2026-12-20\n"
        "- [ ] 検収 due:: 2026-12-31\n"
        "- [-] 中止\n"
        "- [/] 進行中\n"
        "- [x] 提出 📅 2026-12-30\n"
        "- [ ] 無効 📅 2026-02-30\n", encoding="utf-8", newline="\n")
    (tk / "q.md").write_text(
        "---\ndate: 2026-12-30\n---\n\n# Q\n",
        encoding="utf-8", newline="\n")
    # the published table and the external table the match rides, with
    # its config and one config that names an absent column
    link = root / "link"
    link.mkdir()
    (link / "public.csv").write_text(
        "age,zip,sex,diagnosis\n"
        "20-24,15100**,F,cold\n"
        "20-24,15100**,F,flu\n"
        "30-34,16000**,M,none\n"
        "40-44,17000**,F,none\n", encoding="utf-8", newline="\n")
    (link / "external.csv").write_text(
        "name,age,zip,sex\n"
        "A,21,1510011,F\n"
        "B,22,1510012,F\n"
        "C,31,1600001,M\n"
        "D,70,9999999,M\n", encoding="utf-8", newline="\n")
    (link / "config.json").write_text(
        '{\n'
        ' "k": 5,\n'
        ' "columns": {\n'
        '  "age": { "role": "qi", "type": "numeric",'
        ' "widths": [5, 10, 20] },\n'
        '  "zip": { "role": "qi", "type": "prefix", "length": 4 },\n'
        '  "sex": { "role": "qi", "type": "exact" }\n'
        ' }\n'
        '}\n', encoding="utf-8", newline="\n")
    (link / "config-bad.json").write_text(
        '{"k": 5, "columns": {"birth_date": {"role": "qi",'
        ' "type": "exact"}}}', encoding="utf-8", newline="\n")
    # the property notes the two readings and the edit ride, with the
    # definition file and one definition file that is not one
    props = root / "props"
    props.mkdir()
    (props / "a.md").write_text(
        "---\nstatus: draft\ntags: [x]\n---\n\n本文A\n",
        encoding="utf-8", newline="\n")
    (props / "b.md").write_text(
        "---\nstatus: published\nTags: [y]\n---\n\n本文B\n",
        encoding="utf-8", newline="\n")
    (props / "c.md").write_text(
        "---\nstatus: draft\n---\n\n本文C\n",
        encoding="utf-8", newline="\n")
    (props / "n1.md").write_text(
        "---\ntitle: \"Plan: 2027\"   # keep\ntags: [a, b]\n"
        "draft: true\npriority: 3\ndue: 2027-01-15\naliases:\n"
        "  - alpha\n  - beta\nmeta:\n  x: 1\nnote: |\n  body line\n"
        "---\n\n# 本文\n\nテスト本文。\n", encoding="utf-8", newline="\n")
    (props / "properties.json").write_text(
        '{\n'
        ' "schema": 1,\n'
        ' "keys": {\n'
        '  "status": { "type": "string", "required": true },\n'
        '  "tags": { "type": "list" },\n'
        '  "priority": { "type": "number" }\n'
        ' }\n'
        '}\n', encoding="utf-8", newline="\n")
    (props / "properties-bad.json").write_text(
        '{"status": {"type": "string"}}\n', encoding="utf-8",
        newline="\n")
    # the diagram note the two diagram tools ride: one chart fence (the
    # first block) and one mermaid fence (the second)
    dg = root / "dg"
    dg.mkdir()
    (dg / "plan.md").write_text(
        "# 図\n\n```chart\ntype: bar\nlabels: [1月, 2月, 3月]\n"
        "values: [12, 18, 9]\n```\n\n```mermaid\nstateDiagram-v2\n"
        "[*] --> Idle\nIdle --> [*]\n```\n",
        encoding="utf-8", newline="\n")
    # the canvas vault the two canvas tools ride: the three-node canvas
    # (the text node, the file node the vault carries and the one it
    # does not), and the canvas whose text no JSON reads
    cv = root / "cv"
    (cv / ".sieve-notes").mkdir(parents=True)
    (cv / "a.md").write_text("# A\n", encoding="utf-8", newline="\n")
    (cv / "c.canvas").write_text(
        '{"nodes":[{"id":"n1","type":"text","text":"# 計画\\n'
        '設計から始める","x":0,"y":0,"width":240,"height":100},'
        '{"id":"n2","type":"file","file":"a.md","x":320,"y":0,'
        '"width":240,"height":100},{"id":"n3","type":"file",'
        '"file":"zz.md","x":320,"y":160,"width":240,"height":100,'
        '"color":"4"}],"edges":[{"id":"e1","fromNode":"n1",'
        '"toNode":"n2","fromSide":"right","toSide":"left",'
        '"label":"参照"}]}',
        encoding="utf-8", newline="\n")
    (cv / "broken.canvas").write_text("{", encoding="utf-8", newline="\n")
    # the saved-search and saved-view sample the four definition tools
    # ride: three small notes and the two definition files (the draft
    # search with a description, the empty one, and the two views - the
    # four-column list and the one whose search the file does not carry)
    sv = root / "sv"
    (sv / ".sieve-notes").mkdir(parents=True)
    (sv / "a.md").write_text(
        "---\nstatus: draft\ntags: [x]\n---\n\n本文A\n",
        encoding="utf-8", newline="\n")
    (sv / "b.md").write_text(
        "---\nstatus: published\nTags: [y]\n---\n\n本文B\n",
        encoding="utf-8", newline="\n")
    (sv / "c.md").write_text(
        "---\nstatus: draft\n---\n\n本文C\n",
        encoding="utf-8", newline="\n")
    (sv / ".sieve-notes" / "searches.json").write_text(
        json.dumps({"schema": 1, "searches": [
            {"name": "下書き",
             "where": ["property:status=draft"],
             "description": "status が draft のノート"},
            {"name": "空",
             "where": ["tag:なし"]},
            {"name": "誤り",
             "where": ["foo:bar"]},
        ]}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    (sv / ".sieve-notes" / "views.json").write_text(
        json.dumps({"schema": 1, "views": [
            {"name": "一覧",
             "columns": ["name", "property:status", "tags",
                         "property:priority"]},
            {"name": "誤り",
             "search": "存在しない検索",
             "columns": ["name"]},
        ]}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    # the Word document the observation's office kinds ride: one
    # comment (the anchor rides the body), one tracked insertion and
    # two core properties - the comment text stays out of every reply
    docx_entries = {
        "_rels/.rels":
            "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
            "<Relationships xmlns=\"http://schemas.openxmlformats.org/"
            "package/2006/relationships\"><Relationship Id=\"rId1\" "
            "Type=\"http://schemas.openxmlformats.org/officeDocument/"
            "2006/relationships/officeDocument\" "
            "Target=\"word/document.xml\"/></Relationships>",
        "word/document.xml":
            "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
            "<w:document xmlns:w=\"http://schemas.openxmlformats.org/"
            "wordprocessingml/2006/main\"><w:body>"
            "<w:p><w:r><w:t>公開する本文です。</w:t></w:r>"
            "<w:commentRangeStart w:id=\"1\"/>"
            "<w:commentReference w:id=\"1\"/>"
            "<w:commentRangeEnd w:id=\"1\"/></w:p>"
            "<w:p><w:ins w:id=\"9\" w:author=\"Reviewer\""
            " w:date=\"2026-01-01T00:00:00Z\"><w:r><w:t>追加分。</w:t>"
            "</w:r></w:ins></w:p></w:body></w:document>",
        "word/_rels/document.xml.rels":
            "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
            "<Relationships xmlns=\"http://schemas.openxmlformats.org/"
            "package/2006/relationships\"><Relationship Id=\"rId10\" "
            "Type=\"http://schemas.openxmlformats.org/officeDocument/"
            "2006/relationships/comments\" Target=\"comments.xml\"/>"
            "</Relationships>",
        "word/comments.xml":
            "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
            "<w:comments xmlns:w=\"http://schemas.openxmlformats.org/"
            "wordprocessingml/2006/main\"><w:comment w:id=\"1\" "
            "w:author=\"Reviewer\" w:date=\"2026-01-01T00:00:00Z\">"
            "<w:p><w:r><w:t>ここを見直してください。</w:t></w:r></w:p>"
            "</w:comment></w:comments>",
        "docProps/core.xml":
            "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
            "<cp:coreProperties xmlns:cp=\"http://schemas."
            "openxmlformats.org/package/2006/metadata/core-properties\" "
            "xmlns:dc=\"http://purl.org/dc/elements/1.1/\">"
            "<dc:title>計画書</dc:title><dc:creator>作成者</dc:creator>"
            "</cp:coreProperties>",
    }
    docx_types = "".join(
        "<Override PartName=\"%s\" ContentType=\"%s\"/>" % pair
        for pair in (
            ("/word/document.xml",
             "application/vnd.openxmlformats-officedocument."
             "wordprocessingml.document.main+xml"),
            ("/word/comments.xml",
             "application/vnd.openxmlformats-officedocument."
             "wordprocessingml.comments+xml"),
            ("/docProps/core.xml",
             "application/vnd.openxmlformats-officedocument."
             "package.core-properties+xml"),
            ("/_rels/.rels",
             "application/vnd.openxmlformats-officedocument."
             "package.relationships+xml"),
            ("/word/_rels/document.xml.rels",
             "application/vnd.openxmlformats-officedocument."
             "package.relationships+xml")))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            "<?xml version=\"1.0\" encoding=\"UTF-8\" "
            "standalone=\"yes\"?><Types xmlns=\"http://schemas."
            "openxmlformats.org/package/2006/content-types\">%s</Types>"
            % docx_types)
        for name, data in docx_entries.items():
            z.writestr(name, data)
    (root / "memo.docx").write_bytes(buf.getvalue())


# ---------------------------------------------------------------------
# The measurement: one success call and one refusal call per tool, over
# one shared sample tree.  The rendered text carries the top-level key
# names and the refusal words only.

def _measure() -> dict:
    names = [tool["name"] for tool in protocol.TOOL_DEFS] \
        + list(MEMORY_TOOL_NAMES)
    for table in (WHAT, CALLS, SUCCESS, REFUSALS):
        missing = [name for name in names if name not in table]
        extra = [name for name in table if name not in names]
        if missing or extra:
            raise SystemExit(
                "the hand-written tables and the registry disagree: "
                "missing=%s extra=%s" % (missing, extra))
    with tempfile.TemporaryDirectory(prefix="sieve-mcp-docs-") as td:
        root = Path(td) / "root"
        out = Path(td) / "out"
        root.mkdir()
        out.mkdir()
        _sample_tree(root)
        layer = ToolLayer(Spaces([str(root)], str(out)))
        memory = MemoryLayer(Spaces([str(root)], str(out)),
                             Path(td) / "memory" / "memory.db")
        # the measured writes carry the label the initialize handshake
        # would ride - the engine refuses an empty source label
        memory.source_client = "docs"

        def reply(name, args):
            called = memory if name in MEMORY_TOOL_NAMES else layer
            return protocol.tool_call_payload(called, name, args)

        gate = reply("prepare_for_sharing", SUCCESS["prepare_for_sharing"])
        pack = reply("pack_handoff", SUCCESS["pack_handoff"])
        if gate.get("ok") is not True or pack.get("ok") is not True:
            raise SystemExit("the sample runs failed: %s %s"
                             % (sorted(gate), sorted(pack)))
        fills = {
            "run1": gate["output_dir"],
            "run2": pack["output_dir"],
            "visible": "%s/handoff/sample.txt.visible.txt"
                       % gate["output_dir"],
            "receipt": "%s/handoff/gate-receipt.json"
                       % gate["output_dir"],
        }

        def fill(args):
            return {
                key: (value.format(**fills)
                      if isinstance(value, str) else value)
                for key, value in args.items()
            }

        keys = {}
        refusals = {}
        for name in names:
            payload = reply(name, fill(SUCCESS[name]))
            ok = payload.get("ok")
            if ok is False and name != "ocr_pages":
                raise SystemExit("the success call refused: %s -> %s"
                                 % (name, sorted(payload)))
            keys[name] = {
                "top": sorted(payload),
                "refusal_word": (payload.get("error")
                                 or payload.get("code"))
                if ok is False else None,
            }
            rpayload = reply(name, fill(REFUSALS[name]))
            if rpayload.get("ok") is not False:
                raise SystemExit("the refusal call answered: %s -> %s"
                                 % (name, sorted(rpayload)))
            word = rpayload.get("code") or rpayload.get("error")
            if not word:
                raise SystemExit("the refusal carries no word: %s"
                                 % name)
            frame = ("error" if "error" in rpayload
                     else ("detail" if rpayload.get("detail") else ""))
            refusals[name] = {"word": word, "frame": frame}
        example = reply(names[0], {})
        if example.get("ok") is not False or "code" not in example:
            raise SystemExit("the empty call did not refuse")
        return {"keys": keys, "refusals": refusals,
                "example": example, "names": names}


# ---------------------------------------------------------------------
# The rendering.

def _json_line(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(", ", ": "))


def _arg_line(schema, labels) -> str:
    props = schema.get("properties", {})
    required = schema.get("required", [])
    parts = []
    for name in props:
        mark = "required" if name in required else "optional"
        parts.append("`%s`%s%s%s%s" % (name, labels["pad"],
                                       labels["open"], labels[mark],
                                       labels["close"]))
    return labels["join"].join(parts)


def _render(lang: str, measured: dict) -> str:
    labels = LABELS[lang]
    schemas = dict(protocol._TOOL_SCHEMAS)
    schemas.update({d["name"]: d["inputSchema"] for d in MEMORY_TOOL_DEFS})
    out = [HEAD[lang], REFUSAL_HEAD[lang]]
    for code in CODES:
        out.append("| `%s` | %s |\n" % (code, MESSAGES[code]))
    out.append(REFUSAL_SHAPE[lang].format(
        example=_json_line(measured["example"])))
    for name in measured["names"]:
        keys = measured["keys"][name]
        refusal = measured["refusals"][name]
        key_items = labels["join"].join(
            "`%s`" % key for key in keys["top"])
        line = "- %s: %s" % (labels["keys"], key_items)
        if keys["refusal_word"]:
            line += "%s%s%s%s" % (labels["pad"], labels["open"],
                                  labels["keys_note"]
                                  % keys["refusal_word"], labels["close"])
        out.append("\n## %s\n\n%s\n\n" % (name, WHAT[name][lang]))
        out.append("- %s: %s\n" % (
            labels["args"], _arg_line(schemas[name], labels)))
        out.append("%s\n" % line)
        frame_note = ""
        if refusal["frame"]:
            frame_note = "%s%s%s%s" % (
                labels["pad"], labels["open"],
                labels["frame_%s" % refusal["frame"]], labels["close"])
        out.append("- %s: `%s`%s\n" % (
            labels["refusal"], refusal["word"], frame_note))
        out.append("- %s:\n\n    %s\n" % (
            labels["call"], _json_line(CALLS[name])))
    return "".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Write the generated tool listing "
                    "(docs/tools.md and docs/tools.ja.md).")
    parser.add_argument(
        "--check", action="store_true",
        help="write nothing; answer 1 when a committed file drifts "
             "from a fresh generation")
    args = parser.parse_args(argv)
    measured = _measure()
    texts = {lang: _render(lang, measured) for lang in DOC_PATHS}
    if args.check:
        stale = False
        for lang, path in DOC_PATHS.items():
            old = (path.read_text(encoding="utf-8")
                   if path.exists() else "")
            if old != texts[lang]:
                stale = True
                rel = str(path.relative_to(REPO_ROOT))
                print("stale: %s" % rel)
                sys.stdout.writelines(difflib.unified_diff(
                    old.splitlines(True), texts[lang].splitlines(True),
                    fromfile=rel, tofile="generated"))
        if stale:
            print("the tool listing drifted - regenerate with "
                  "python tools/gen_tools_docs.py")
            return 1
        return 0
    for lang, path in DOC_PATHS.items():
        path.write_text(texts[lang], encoding="utf-8")
        print("wrote %s" % path.relative_to(REPO_ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

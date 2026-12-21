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
import json
import struct
import sys
import tempfile
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from sieve_mcp_server import protocol                    # noqa: E402
from sieve_mcp_server.errors import CODES, MESSAGES      # noqa: E402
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
              "diet.",
        "ja": "前の実行の `handoff/` の UTF-8 のテキストを、区切って・"
              "予算の塊で・ダイエットを通して読む。",
    },
    "observe_hidden_text": {
        "en": "Observes a file or a folder for hidden and invisible "
              "text without writing anything.",
        "ja": "ファイルやフォルダを、何も書かずに観測し、隠れた文字と"
              "見えない文字を見つける。",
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
              "index totals, the link states, the diagnose counts and "
              "the per-note findings.",
        "ja": "ノートのフォルダを何も書かずに観測する。索引の合計・リンク"
              "の状態・診断の件数・ノートごとの検出。",
    },
    "export_notes": {
        "en": "Exports a note folder or one note as `html`, `epub` or "
              "`slides` into a run folder's `handoff/`, as the engine "
              "wrote it.",
        "ja": "ノートのフォルダまたは 1 ノートを `html`・`epub`・`slides` "
              "で、実行フォルダの `handoff/` へエンジンが書いたまま書き"
              "出す。",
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
}

# The measured success calls: one minimal call per tool over the
# sample tree.  ``ocr_pages`` rides the input refusal of a pdf-shaped
# broken sample, which answers before the OS recognition on every
# system - the reply keys stay the same everywhere.

SUCCESS = {
    "prepare_for_sharing": {"path": "sample.txt"},
    "read_handoff": {"path": "{visible}"},
    "observe_hidden_text": {"path": "sample.txt"},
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
}

HEAD = {
    "en": """# docs/tools.md - the tool listing

Generated by `tools/gen_tools_docs.py` from the running server: the
tool names, the argument schemas and the order come from `tools/list`,
and the reply keys and the refusal words come from one measured call
per tool over a minimal sample tree.  Regenerate the file with
`python tools/gen_tools_docs.py`; edit the generator, not this file.

Start the server as `sieve-mcp-server --root DIR --out DIR`; the tools
read only inside the roots and write only under the output folder.  A
reply rides `structuredContent`, and the same JSON rides `content` as
one text part.
""",
    "ja": """# docs/tools.ja.md - 道具の一覧

`tools/gen_tools_docs.py` が、動いているサーバーから作る。道具の名前・
引数のスキーマ・並びは `tools/list` から、応答の鍵と断りの語は、最小の
サンプルの木の上で道具ごとに 1 回ずつ実測した呼び出しから。作り直しは
`python tools/gen_tools_docs.py`。このファイルは手で直さず、生成器の
ほうを直す。

サーバーは `sieve-mcp-server --root DIR --out DIR` で起動する。道具は
root の中だけを読み、出力フォルダの下だけに書く。応答は
`structuredContent` に乗り、同じ中身の JSON が `content` にも 1 つの
テキストとして乗る。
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


# ---------------------------------------------------------------------
# The measurement: one success call and one refusal call per tool, over
# one shared sample tree.  The rendered text carries the top-level key
# names and the refusal words only.

def _measure() -> dict:
    names = [tool["name"] for tool in protocol.TOOL_DEFS]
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

        def reply(name, args):
            return protocol.tool_call_payload(layer, name, args)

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
            labels["args"], _arg_line(
                protocol._TOOL_SCHEMAS[name], labels)))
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

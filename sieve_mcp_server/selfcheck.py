"""The ``--self-check`` auxiliary command: the whole flow in one
process - the protocol handshake, the tool list, the established tools
over bundled samples, the memory roundtrip over one temporary database,
and the standard error forms - with the exit contract 0 (all matched)
/ 1 (a difference) / 2 (the check could not run)."""

import hashlib
import json
import os
import stat
import struct
import sys
import tempfile
import zlib
from pathlib import Path

import sieve_recall
import sieve_notes

from . import __version__
from .errors import StartupError
from .paths import Spaces
from .protocol import (SUPPORTED_PROTOCOL_VERSIONS, TOOL_DEFS, Channel,
                       handle_line)

_HIDDEN_SAMPLE = "visible line\nhidden:\u200bzero\u2060join\u202ebil\n"
_VISIBLE_SAMPLE = "visible line\nhidden:zerojoinbil\n"

# the canvas sample: the three-node canvas (the text node, the file
# node the vault carries and the one it does not) with the one labeled
# edge, the same closed subset the engine's canvas command reads
_CANVAS_SAMPLE = (
    '{"nodes":[{"id":"n1","type":"text","text":"# 計画\\n設計から始める",'
    '"x":0,"y":0,"width":240,"height":100},{"id":"n2","type":"file",'
    '"file":"a.md","x":320,"y":0,"width":240,"height":100},{"id":"n3",'
    '"type":"file","file":"zz.md","x":320,"y":160,"width":240,'
    '"height":100,"color":"4"}],"edges":[{"id":"e1","fromNode":"n1",'
    '"toNode":"n2","fromSide":"right","toSide":"left",'
    '"label":"参照"}]}')


def _png_chunk(ctype: bytes, payload: bytes) -> bytes:
    return (struct.pack(">I", len(payload)) + ctype + payload
            + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF))


def _png_with_meta() -> bytes:
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\x00\x00")
    return (b"\x89PNG\r\n\x1a\n"
            + _png_chunk(b"IHDR", ihdr)
            + _png_chunk(b"tEXt", b"Author\x00Sample Author")
            + _png_chunk(b"tEXt", b"Comment\x00sample comment")
            + _png_chunk(b"IDAT", idat)
            + _png_chunk(b"IEND", b""))


def _png_cover() -> bytes:
    """A valid one-pixel png without metadata: the epub cover sample."""
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\x40\x80\xc0")
    return (b"\x89PNG\r\n\x1a\n"
            + _png_chunk(b"IHDR", ihdr)
            + _png_chunk(b"IDAT", idat)
            + _png_chunk(b"IEND", b""))


def _pdf_bytes(page_widths, height=100) -> bytes:
    """A minimal blank-page PDF: one page per written width (points),
    no dates, no document id - the bytes never carry a clock."""
    bodies = []
    count = len(page_widths)
    kids = " ".join("%d 0 R" % i for i in range(3, 3 + count))
    bodies.append("<< /Type /Catalog /Pages 2 0 R >>")
    bodies.append("<< /Type /Pages /Kids [%s] /Count %d >>"
                  % (kids, count))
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


class _Difference(Exception):
    def __init__(self, problems):
        self.problems = problems
        super().__init__("self-check differences")


class _Runner:
    """The in-process protocol runner: requests go through the real
    ``handle_line``, the answers land in one scratch file.  The memory
    layer rides only when a memory database rides the check."""

    def __init__(self, spaces, memory_db=None):
        self.spaces = spaces
        from .tools import ToolLayer
        self.layer = ToolLayer(spaces)
        self.memory_layer = None
        if memory_db is not None:
            from .memory import MemoryLayer
            self.memory_layer = MemoryLayer(spaces, memory_db)
        self._fh = tempfile.TemporaryFile("w+b")
        self.channel = Channel(self._fh.fileno())
        self.checks = 0
        self.problems = []

    def request(self, obj) -> dict:
        line = json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n"
        handle_line(line, self.channel, self.layer, self.memory_layer)
        return self._read_one()

    def raw_request(self, raw: bytes) -> dict:
        handle_line(raw, self.channel, self.layer, self.memory_layer)
        return self._read_one()

    def _read_one(self) -> dict:
        self._fh.seek(0)
        lines = self._fh.read().splitlines()
        self._fh.seek(0)
        self._fh.truncate()
        if len(lines) != 1:
            self.problems.append("expected exactly one answer line, "
                                 "got %d" % len(lines))
            return {}
        return json.loads(lines[0].decode("utf-8"))

    def expect(self, condition, message) -> None:
        self.checks += 1
        if not condition:
            self.problems.append(message)

    def close(self) -> None:
        self._fh.close()


def _build_fixture(base: Path) -> Path:
    root = base / "root"
    (root / ".obsidian").mkdir(parents=True)
    (root / ".trash").mkdir()
    (root / ".obsidian" / "workspace.json").write_text("{}\n",
                                                       encoding="utf-8")
    (root / ".trash" / "junk.txt").write_text("junk\n", encoding="utf-8")
    (root / "sample.txt").write_text(_HIDDEN_SAMPLE, encoding="utf-8")
    (root / "note.md").write_text(
        "# note\n\nfirst body line.\n\nsecond body line.\n",
        encoding="utf-8")
    (root / "meta.png").write_bytes(_png_with_meta())
    return root


def _build_notes_fixture(base: Path) -> Path:
    """The sample the map tools and the export options ride: the tag
    vault (one frontmatter tag, one inline pair), the link vault (one
    resolved link, two content-identical notes, one unreferenced
    attachment), one speaker-notes deck, and the print, color and book
    vault (one plain note, one toml code block, one valid cover
    figure, one one-byte fake figure)."""
    root = base / "notes"
    vt = root / "vt"
    vt.mkdir(parents=True)
    (vt / "a.md").write_text("# 甲\n\n#idea #x/y\n", encoding="utf-8")
    (vt / "b.md").write_text("---\ntags: [idea]\n---\n\n# 乙\n",
                             encoding="utf-8")
    (vt / "c.md").write_text("# 丙\n", encoding="utf-8")
    nv = root / "nv"
    (nv / "ideas").mkdir(parents=True)
    (nv / "figures").mkdir(parents=True)
    (nv / "index.md").write_text(
        "# 索引\n\n[[計画書]] と [[プラン#先頭]] と [[plan]] と "
        "[[無い]]\n", encoding="utf-8")
    (nv / "ideas" / "plan.md").write_text(
        "---\naliases: [計画書, プラン]\ntags: [t]\n---\n\n# 計画\n\n"
        "本文\n", encoding="utf-8")
    for name in ("dup1.md", "dup2.md"):
        (nv / name).write_text("# 重複\n\n本文\n", encoding="utf-8")
    (nv / "figures" / "u.png").write_bytes(b"x")
    (root / "deck.md").write_text(
        "---\ntitle: 発表\n---\n\n"
        "# 発表\n\n導入。\n\n> [!speaker] 話すこと\n"
        "> 最初に挨拶する。\n\n---\n\n"
        "## 背景\n\n- 一\n\n> [!speaker]\n> 二つ目の枚の注。\n\n---\n\n"
        "## まとめ\n\n結論。\n", encoding="utf-8")
    fx = root / "fx"
    fx.mkdir()
    (fx / "fn.md").write_text(
        "---\ntitle: 脚注\n---\n\n本文[^a]と続き[^b]。\n\n"
        "[^a]: 甲\n[^b]: 乙\n", encoding="utf-8", newline="\n")
    px = root / "px"
    (px / "figures").mkdir(parents=True)
    (px / "paper.md").write_text("# 用紙\n\n本文。\n", encoding="utf-8",
                                 newline="\n")
    (px / "code.md").write_text(
        "# 計算\n\n```toml\n[t]\nk = \"v\" # c\nb = true\nn = 3\n```\n",
        encoding="utf-8", newline="\n")
    (px / "figures" / "cover.png").write_bytes(_png_cover())
    (px / "figures" / "u.png").write_bytes(b"x")
    return root


def _tree_digest(base: Path) -> str:
    """One digest over every regular file of a fixture tree - the
    byte-identity check of the write-free tools."""
    digest = hashlib.sha256()
    for p in sorted(base.rglob("*")):
        if p.is_file() and not p.is_symlink():
            digest.update(
                p.relative_to(base).as_posix().encode("utf-8"))
            digest.update(p.read_bytes())
    return digest.hexdigest()


def _run_map_checks(runner) -> None:
    """The map tools and the export options over the notes sample: the
    measured values, the closed words and the byte-identity of the
    write-free reads."""
    root = runner.spaces.roots[0]
    before = _tree_digest(root)

    listed = runner.request({
        "jsonrpc": "2.0", "id": 30, "method": "tools/call",
        "params": {"name": "list_vault_tags",
                   "arguments": {"path": "vt", "with_notes": True}},
    })
    lt = (listed.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        list(lt.keys()) == ["note_tags", "path", "tags", "totals"],
        "list_vault_tags: the reply keys do not ride in the ascending "
        "order")
    runner.expect(
        (lt.get("totals") or {}).get("notes") == 3
        and (lt.get("totals") or {}).get("tags_distinct") == 2
        and (lt.get("totals") or {}).get("tag_occurrences") == 3,
        "list_vault_tags: the totals do not match the sample")
    tags = lt.get("tags") or []
    runner.expect(
        len(tags) == 2 and tags[0].get("name") == "idea"
        and tags[0].get("occurrences") == 2
        and tags[0].get("frontmatter") == 1
        and tags[1].get("name") == "x/y",
        "list_vault_tags: the tag rows do not match the sample")
    note_tags = lt.get("note_tags") or []
    runner.expect(
        len(note_tags) == 3 and note_tags[0].get("path") == "a.md"
        and [t.get("name") for t in (note_tags[0].get("tags") or [])]
        == ["idea", "x/y"]
        and note_tags[2].get("tags") == [],
        "list_vault_tags: the per-note table does not match the sample")
    runner.expect(
        "甲" not in json.dumps(lt, ensure_ascii=False),
        "list_vault_tags: the note text leaked into the reply")

    without_notes = runner.request({
        "jsonrpc": "2.0", "id": 31, "method": "tools/call",
        "params": {"name": "list_vault_tags", "arguments": {"path": "vt"}},
    })
    lt2 = (without_notes.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        "note_tags" not in lt2
        and (lt2.get("totals") or {}).get("tags_distinct") == 2,
        "list_vault_tags: the per-note table rides without the ask")

    listed_att = runner.request({
        "jsonrpc": "2.0", "id": 32, "method": "tools/call",
        "params": {"name": "list_vault_attachments",
                   "arguments": {"path": "nv"}},
    })
    la = (listed_att.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        (la.get("totals") or {}) == {"attachments": 1, "bytes": 1,
                                     "duplicate_files": 0,
                                     "duplicate_groups": 0,
                                     "referenced": 0, "unreferenced": 1},
        "list_vault_attachments: the totals do not match the sample")
    atts = la.get("attachments") or []
    runner.expect(
        len(atts) == 1 and atts[0].get("path") == "figures/u.png"
        and atts[0].get("bytes") == 1
        and atts[0].get("referenced_by") == 0
        and atts[0].get("state") == "unreferenced",
        "list_vault_attachments: the attachment row does not match the "
        "sample")
    runner.expect(
        len(str(atts[0].get("sha256") or "")) == 64
        and la.get("duplicates") == [],
        "list_vault_attachments: the digest or the duplicates do not "
        "match the sample")

    graphed = runner.request({
        "jsonrpc": "2.0", "id": 33, "method": "tools/call",
        "params": {"name": "map_vault_graph",
                   "arguments": {"path": "nv", "view": "links"}},
    })
    mg = (graphed.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        list(mg.keys()) == ["components", "cycles", "isolated", "path",
                            "totals", "view"],
        "map_vault_graph: the reply keys do not ride in the ascending "
        "order")
    runner.expect(
        (mg.get("totals") or {}) == {"components": 3, "cycles": 0,
                                     "edges": 1, "isolated": 2,
                                     "links_outside_scope": 0, "nodes": 4},
        "map_vault_graph: the totals do not match the sample")
    comps = mg.get("components") or []
    runner.expect(
        len(comps) == 3 and comps[0].get("id") == "c1"
        and comps[0].get("size") == 2
        and comps[0].get("paths") == ["ideas/plan.md", "index.md"],
        "map_vault_graph: the components do not match the sample")
    runner.expect(
        mg.get("isolated") == ["dup1.md", "dup2.md"]
        and mg.get("cycles") == [],
        "map_vault_graph: the isolated list or the cycles do not match "
        "the sample")
    runner.expect(
        "nodes" not in mg and "edges" not in mg
        and "output_text" not in mg,
        "map_vault_graph: the node or the edge lists ride the reply")
    runner.expect(
        "索引" not in json.dumps(mg, ensure_ascii=False)
        and "計画" not in json.dumps(mg, ensure_ascii=False),
        "map_vault_graph: the note text leaked into the reply")

    folder_view = runner.request({
        "jsonrpc": "2.0", "id": 34, "method": "tools/call",
        "params": {"name": "map_vault_graph",
                   "arguments": {"path": "nv", "view": "folders"}},
    })
    mf = (folder_view.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        "components" not in mf and "cycles" not in mf
        and "isolated" not in mf
        and set((mf.get("totals") or {}))
        == {"nodes", "edges", "links_outside_scope"},
        "map_vault_graph: the folder view carries the links-only keys")

    refused_view = runner.request({
        "jsonrpc": "2.0", "id": 35, "method": "tools/call",
        "params": {"name": "map_vault_graph",
                   "arguments": {"path": "nv", "view": "bogus"}},
    })
    runner.expect(
        ((refused_view.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "map_vault_graph: the unknown view word does not answer with "
        "the closed word")

    refused_key = runner.request({
        "jsonrpc": "2.0", "id": 36, "method": "tools/call",
        "params": {"name": "list_vault_tags",
                   "arguments": {"path": "vt", "unknown_key": True}},
    })
    runner.expect(
        ((refused_key.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "the map tools do not refuse the unknown key with the closed "
        "word")

    exported_tags = runner.request({
        "jsonrpc": "2.0", "id": 37, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "vt", "format": "html",
                                 "tag_pages": True}},
    })
    et = (exported_tags.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        et.get("ok") is True and et.get("tag_pages") == 2,
        "export_notes: the tag pages do not ride the folder export")
    runner.expect(
        "tags/index.html" in [f.get("name")
                              for f in (et.get("files") or [])],
        "export_notes: the tag pages do not land in the file list")

    refused_single = runner.request({
        "jsonrpc": "2.0", "id": 38, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "vt/a.md", "format": "html",
                                 "tag_pages": True}},
    })
    runner.expect(
        ((refused_single.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "export_notes: the tag pages on the single note do not answer "
        "with the closed word")

    exported_split = runner.request({
        "jsonrpc": "2.0", "id": 39, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "deck.md", "format": "slides",
                                 "speaker_notes": "split"}},
    })
    es = (exported_split.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        es.get("ok") is True and es.get("slides") == 3
        and (es.get("speaker_notes") or {}).get("notes") == 2
        and es.get("notes_path") == "deck.notes.html",
        "export_notes: the split speaker notes do not ride the reply")
    runner.expect(
        len(str(es.get("notes_sha256") or "")) == 64
        and "deck.notes.html" in [f.get("name")
                                  for f in (es.get("files") or [])],
        "export_notes: the companion notes file does not ride the file "
        "list")

    exported_hide = runner.request({
        "jsonrpc": "2.0", "id": 40, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "deck.md", "format": "slides",
                                 "speaker_notes": "hide"}},
    })
    eh = (exported_hide.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        eh.get("ok") is True and "notes_path" not in eh
        and "notes_sha256" not in eh,
        "export_notes: the hide word keeps the companion file out of "
        "the reply")

    refused_speaker = runner.request({
        "jsonrpc": "2.0", "id": 41, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "vt", "format": "html",
                                 "speaker_notes": "split"}},
    })
    runner.expect(
        ((refused_speaker.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "export_notes: the speaker notes on the html form do not answer "
        "with the closed word")

    refused_word = runner.request({
        "jsonrpc": "2.0", "id": 42, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "deck.md", "format": "slides",
                                 "speaker_notes": "bogus"}},
    })
    runner.expect(
        ((refused_word.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "export_notes: the unknown speaker-notes word does not answer "
        "with the closed word")

    # the footnotes option: the render word carries the engine's own
    # three counts, the omitted option answers the engine's render
    # word, the wrong word refuses (the sample's two definitions sit
    # one after another)
    exported_footnotes = runner.request({
        "jsonrpc": "2.0", "id": 43, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "fx/fn.md", "format": "html",
                                 "footnotes": "render"}},
    })
    ef = (exported_footnotes.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        ef.get("ok") is True
        and ef.get("footnotes") == {"rendered": 2, "undefined": 0,
                                    "unused": 0},
        "export_notes: the footnotes render does not match the sample")
    exported_plain = runner.request({
        "jsonrpc": "2.0", "id": 44, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "fx/fn.md", "format": "html"}},
    })
    ep = (exported_plain.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        ep.get("ok") is True
        and ep.get("footnotes") == {"rendered": 2, "undefined": 0,
                                    "unused": 0},
        "export_notes: the omitted footnotes option does not ride the "
        "render counts")
    refused_footnotes = runner.request({
        "jsonrpc": "2.0", "id": 45, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "fx/fn.md", "format": "html",
                                 "footnotes": "bogus"}},
    })
    runner.expect(
        ((refused_footnotes.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "export_notes: the unknown footnotes word does not answer with "
        "the closed word")

    # the print paper and the orientation: the page rules ride the
    # produced html (the print theme carries its fixed margin), the
    # omitted options ride none, the wrong word and form refuse
    exported_paper = runner.request({
        "jsonrpc": "2.0", "id": 46, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "px/paper.md", "format": "html",
                                 "theme": "print", "paper": "a4",
                                 "orientation": "landscape"}},
    })
    xp = (exported_paper.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        xp.get("ok") is True
        and [f.get("name") for f in (xp.get("files") or [])]
        == ["paper.html"],
        "export_notes: the print paper export does not match the "
        "sample")
    paper_html = (runner.spaces.out / xp.get("output_dir")
                  / "handoff" / "paper.html").read_text(encoding="utf-8")
    runner.expect(
        paper_html.count("@page{margin:18mm}") == 1
        and paper_html.count("@page{size:A4 landscape}") == 1,
        "export_notes: the page rules do not ride the produced html")
    exported_paperless = runner.request({
        "jsonrpc": "2.0", "id": 47, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "px/paper.md",
                                 "format": "html"}},
    })
    xp2 = (exported_paperless.get("result") or {}).get(
        "structuredContent") or {}
    paperless_html = (runner.spaces.out / xp2.get("output_dir")
                      / "handoff" / "paper.html").read_text(
                          encoding="utf-8")
    runner.expect(
        xp2.get("ok") is True and "@page{" not in paperless_html
        and "highlight" not in xp2 and "cover" not in xp2,
        "export_notes: the omitted options do not answer the old "
        "bytes")

    # the print margin: the engine's own @page rule rides after the
    # paper rule, and the wrong word refuses
    exported_margin = runner.request({
        "jsonrpc": "2.0", "id": 54, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "px/paper.md",
                                 "format": "html",
                                 "theme": "print", "paper": "a4",
                                 "margin": "wide"}},
    })
    xm = (exported_margin.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        xm.get("ok") is True
        and [f.get("name") for f in (xm.get("files") or [])]
        == ["paper.html"],
        "export_notes: the print margin export does not match the "
        "sample")
    margin_html = (runner.spaces.out / xm.get("output_dir")
                   / "handoff" / "paper.html").read_text(
                       encoding="utf-8")
    runner.expect(
        margin_html.count("@page{margin:18mm}") == 1
        and margin_html.count("@page{size:A4}") == 1
        and margin_html.count("@page{margin:25mm}") == 1
        and margin_html.index("@page{margin:18mm}")
        < margin_html.index("@page{size:A4}")
        < margin_html.index("@page{margin:25mm}"),
        "export_notes: the margin rule does not ride after the paper "
        "rule")
    refused_margin = runner.request({
        "jsonrpc": "2.0", "id": 55, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "px/paper.md",
                                 "format": "html",
                                 "margin": "tight"}},
    })
    runner.expect(
        ((refused_margin.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "export_notes: the unknown margin word does not answer with "
        "the closed word")

    # the book options: the cover numbers ride the reply (the path,
    # the bytes and the page flag), the publisher and the rights stay
    # inside the book, the fake figure, the wrong form and the wrong
    # word refuse
    exported_cover = runner.request({
        "jsonrpc": "2.0", "id": 48, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "px", "format": "epub",
                                 "author": "著者名",
                                 "description": "説明",
                                 "cover": "figures/cover.png",
                                 "publisher": "出版者",
                                 "rights": "権利"}},
    })
    xc = (exported_cover.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        xc.get("ok") is True
        and xc.get("cover") == {"path": "figures/cover.png",
                                "bytes": len(_png_cover()),
                                "page": True}
        and len(str(xc.get("sha256") or "")) == 64,
        "export_notes: the cover numbers do not ride the reply")
    runner.expect(
        "author" not in xc and "description" not in xc,
        "export_notes: the book texts ride the reply")
    runner.expect(
        "publisher" not in xc and "rights" not in xc,
        "export_notes: the book publisher and rights ride the reply")
    refused_fake = runner.request({
        "jsonrpc": "2.0", "id": 49, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "px", "format": "epub",
                                 "cover": "figures/u.png"}},
    })
    runner.expect(
        ((refused_fake.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "export_notes: the fake cover does not answer with the closed "
        "word")
    refused_book = runner.request({
        "jsonrpc": "2.0", "id": 50, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "px/paper.md",
                                 "format": "html",
                                 "author": "著者名"}},
    })
    runner.expect(
        ((refused_book.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "export_notes: the book options on the html form do not answer "
        "with the closed word")

    # the syntax color: the engine's counts ride the reply, the
    # unknown word and the epub form refuse
    exported_syntax = runner.request({
        "jsonrpc": "2.0", "id": 51, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "px/code.md", "format": "html",
                                 "highlight": "syntax"}},
    })
    xs = (exported_syntax.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        xs.get("ok") is True
        and xs.get("highlight") == {"blocks": 1,
                                    "languages": {"toml": 1},
                                    "plain": 0},
        "export_notes: the syntax color counts do not match the "
        "sample")
    refused_color = runner.request({
        "jsonrpc": "2.0", "id": 52, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "px/code.md",
                                 "format": "html",
                                 "highlight": "bogus"}},
    })
    runner.expect(
        ((refused_color.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "export_notes: the unknown color word does not answer with the "
        "closed word")
    refused_paper = runner.request({
        "jsonrpc": "2.0", "id": 53, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "px", "format": "epub",
                                 "paper": "a4"}},
    })
    runner.expect(
        ((refused_paper.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "export_notes: the paper word on the epub form does not answer "
        "with the closed word")

    # the site-graph switches: the readable site rides the folder html
    # form, the reply carries the engine's own numbers with the graph
    # page's manifest row, the note bodies and the names stay out, and
    # the broken combinations answer before any run
    exported_site = runner.request({
        "jsonrpc": "2.0", "id": 56, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "nv", "format": "html",
                                 "backlinks": True, "local_graph": True,
                                 "local_depth": 1, "graph_page": True,
                                 "graph_color": "folder"}},
    })
    esg = (exported_site.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        esg.get("ok") is True and esg.get("pages") == 4
        and esg.get("exit_code") == 0,
        "export_notes: the site-graph flags do not ride the folder "
        "export")
    runner.expect(
        "graph.html" in [row.get("path")
                         for row in (esg.get("manifest") or [])]
        and [row.get("path") for row in (esg.get("manifest") or [])]
        == [f.get("name") for f in (esg.get("files") or [])],
        "export_notes: the graph page does not ride the manifest and "
        "the file list")
    site_blob = json.dumps(esg, ensure_ascii=False)
    runner.expect(
        all(word not in site_blob for word in
            ("索引", "計画", "本文", "重複")),
        "export_notes: a note name or a body line entered the site "
        "reply")
    refused_site_color = runner.request({
        "jsonrpc": "2.0", "id": 57, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "nv", "format": "html",
                                 "graph_color": "tag"}},
    })
    runner.expect(
        ((refused_site_color.get("result") or {}).get(
            "structuredContent") or {}).get("code")
        == "invalid_arguments",
        "export_notes: the color word without a figure does not answer "
        "with the closed word")
    refused_site_depth = runner.request({
        "jsonrpc": "2.0", "id": 58, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "nv", "format": "html",
                                 "local_depth": 4}},
    })
    runner.expect(
        ((refused_site_depth.get("result") or {}).get(
            "structuredContent") or {}).get("code")
        == "invalid_arguments",
        "export_notes: the depth over three does not answer with the "
        "closed word")
    refused_site_note = runner.request({
        "jsonrpc": "2.0", "id": 59, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "nv/index.md", "format": "html",
                                 "backlinks": True}},
    })
    runner.expect(
        ((refused_site_note.get("result") or {}).get(
            "structuredContent") or {}).get("code")
        == "invalid_arguments",
        "export_notes: the site-graph switches on the single note do "
        "not answer with the closed word")

    runner.expect(
        _tree_digest(root) == before,
        "the map tools and the exports changed the vault")


def _build_submissions_fixture(base: Path) -> Path:
    """The sample the cohort tool rides: three plain text submissions
    - two of them share almost the whole text, one is unrelated."""
    root = base / "submissions"
    cs = root / "cs"
    cs.mkdir(parents=True)
    (cs / "a.txt").write_text(
        "The quick brown fox jumps over the lazy dog. Sieve engines are "
        "deterministic and observe rather than judge. This sentence is "
        "shared by two submissions for testing purposes only.\n",
        encoding="utf-8")
    (cs / "b.txt").write_text(
        "The quick brown fox jumps over the lazy dog. Sieve engines are "
        "deterministic and observe rather than judge. This sentence is "
        "shared by two submissions for testing purposes only. "
        "Extra tail.\n",
        encoding="utf-8")
    (cs / "c.txt").write_text(
        "Completely different content about gardens, tomatoes, and the "
        "slow patience of summer evenings, with nothing in common.\n",
        encoding="utf-8")
    return root


def _run_cohort_checks(runner) -> None:
    """The cohort tool over the submissions sample: the measured
    summary and the one resembling pair, the closed words, the body
    text staying out, the unreadable report side and the byte-identity
    of the input folder."""
    root = runner.spaces.roots[0]
    before = _tree_digest(root)

    compared = runner.request({
        "jsonrpc": "2.0", "id": 50, "method": "tools/call",
        "params": {"name": "compare_submissions",
                   "arguments": {"path": "cs"}},
    })
    cs_payload = (compared.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        list(cs_payload.keys()) == ["digest", "handoff_files", "ok",
                                    "output_dir", "pairs", "summary",
                                    "tool"],
        "compare_submissions: the reply keys do not ride in the "
        "ascending order")
    runner.expect(cs_payload.get("tool") == "compare_submissions",
                  "compare_submissions: the tool name is missing")
    summary = cs_payload.get("summary") or {}
    runner.expect(
        summary.get("items") == 3 and summary.get("compared") == 3
        and summary.get("not_compared") == 0
        and summary.get("not_compared_by_reason") == {}
        and summary.get("referee") == {"RED": 1, "YELLOW": 0,
                                       "GREEN": 2, "total": 3}
        and summary.get("scope") == {"pairs": 0, "short_circuited": 0}
        and summary.get("generic") == {"pairs": 0}
        and summary.get("flagged") == 1,
        "compare_submissions: the summary does not match the sample")
    pairs = cs_payload.get("pairs") or []
    runner.expect(
        len(pairs) == 1 and pairs[0].get("a") == "a.txt"
        and pairs[0].get("b") == "b.txt"
        and (pairs[0].get("referee") or {}).get("class") == "RED"
        and (pairs[0].get("referee") or {}).get("mask") == "0110"
        and (pairs[0].get("spans") or {}).get("count") == 1
        and (pairs[0].get("spans") or {}).get("total_length") == 177,
        "compare_submissions: the pair rows do not match the sample")
    runner.expect(
        str(cs_payload.get("digest") or "").startswith("sha256:"),
        "compare_submissions: the digest is missing")
    files = cs_payload.get("handoff_files") or []
    runner.expect(
        [f.get("path") for f in files]
        == ["%s/handoff/cohort-receipt.json" % cs_payload.get("output_dir")],
        "compare_submissions: the handoff list does not name the "
        "receipt alone")
    runner.expect(
        "quick brown fox" not in json.dumps(cs_payload,
                                           ensure_ascii=False),
        "compare_submissions: the body text leaked into the reply")

    # the report side never reads back, the receipt is no text form
    refused_report = runner.request({
        "jsonrpc": "2.0", "id": 51, "method": "tools/call",
        "params": {"name": "read_handoff",
                   "arguments": {"path": "%s/local/cohort-report.html"
                                 % cs_payload.get("output_dir")}},
    })
    runner.expect(
        ((refused_report.get("result") or {}).get("structuredContent")
         or {}).get("code") == "read_not_allowed",
        "compare_submissions: the local report answers the readable "
        "word")
    refused_receipt = runner.request({
        "jsonrpc": "2.0", "id": 52, "method": "tools/call",
        "params": {"name": "read_handoff",
                   "arguments": {"path": "%s/handoff/cohort-receipt.json"
                                 % cs_payload.get("output_dir")}},
    })
    runner.expect(
        ((refused_receipt.get("result") or {}).get("structuredContent")
         or {}).get("code") == "unsupported_type",
        "compare_submissions: the receipt json answers the readable "
        "word")

    # the same input answers the same summary and pairs
    again = runner.request({
        "jsonrpc": "2.0", "id": 53, "method": "tools/call",
        "params": {"name": "compare_submissions",
                   "arguments": {"path": "cs"}},
    })
    again_payload = (again.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        again_payload.get("summary") == cs_payload.get("summary")
        and again_payload.get("pairs") == cs_payload.get("pairs"),
        "compare_submissions: the same input does not repeat the "
        "summary and the pairs")

    refused_key = runner.request({
        "jsonrpc": "2.0", "id": 54, "method": "tools/call",
        "params": {"name": "compare_submissions",
                   "arguments": {"path": "cs", "lang": "ja"}},
    })
    runner.expect(
        ((refused_key.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "compare_submissions: the unknown key does not answer with the "
        "closed word")

    missing = runner.request({
        "jsonrpc": "2.0", "id": 55, "method": "tools/call",
        "params": {"name": "compare_submissions",
                   "arguments": {"path": "no-such-folder"}},
    })
    runner.expect(
        ((missing.get("result") or {}).get("structuredContent")
         or {}).get("code") == "not_found",
        "compare_submissions: the missing folder does not answer with "
        "the closed word")

    runner.expect(
        _tree_digest(root) == before,
        "compare_submissions: the input folder changed")


# the answer words of the probe sample: three cells, ten one-word
# answers per file, the first observation following the declared
# reference A with one wobble in each cell, the second observation
# following the other reference's pattern (the first cell in its own
# order, one wobble in each of the other two, one pear of its own),
# A and B never show as answers
_PROBE_ANSWERS = {
    "obs": {
        "p01": ["seven", "seven", "seven", "seven", "seven", "three",
                "three", "three", "five", "five"],
        "p02": ["blue", "blue", "blue", "blue", "blue", "blue",
                "red", "red", "red", "red"],
        "p03": ["apple", "apple", "apple", "apple", "apple", "apple",
                "banana", "banana", "banana", "banana"],
    },
    "obs2": {
        "p01": ["three", "three", "three", "three", "three", "three",
                "seven", "seven", "five", "five"],
        "p02": ["red", "red", "red", "red", "red", "blue", "blue",
                "blue", "blue", "blue"],
        "p03": ["banana", "banana", "banana", "banana", "banana",
                "banana", "apple", "apple", "apple", "pear"],
    },
    "refA": {
        "p01": ["seven", "seven", "seven", "seven", "seven", "seven",
                "three", "three", "five", "five"],
        "p02": ["blue", "blue", "blue", "blue", "blue", "blue", "blue",
                "red", "red", "red"],
        "p03": ["apple", "apple", "apple", "apple", "apple", "banana",
                "banana", "banana", "banana", "banana"],
    },
    "refB": {
        "p01": ["three", "three", "three", "three", "three", "three",
                "seven", "seven", "five", "five"],
        "p02": ["red", "red", "red", "red", "red", "red", "blue",
                "blue", "blue", "blue"],
        "p03": ["banana", "banana", "banana", "banana", "banana",
                "banana", "banana", "apple", "apple", "apple"],
    },
}
_PROBE_ANSWER_WORDS = ("seven", "three", "five", "blue", "apple",
                       "green", "red", "banana", "pear")


def _build_probe_fixture(base: Path) -> Path:
    """The sample the distribution observation rides: four recordings
    under probe/, ten answers per cell, in the sample's fixed JSON
    layout (one-space indent, no trailing newline)."""
    root = base / "probe-root"
    probe = root / "probe"
    probe.mkdir(parents=True)
    collected = {"obs2": "2026-12-01"}
    for name, cells in _PROBE_ANSWERS.items():
        samples = []
        for cell in ("p01", "p02", "p03"):
            for index, answer in enumerate(cells[cell]):
                samples.append({"cell": cell, "sample": index,
                                "answer": answer})
        meta = {"label": name}
        if name in collected:
            meta["collected_on"] = collected[name]
        document = {
            "probe_obs_version": 1,
            "meta": meta,
            "samples": samples,
        }
        (probe / ("%s.json" % name)).write_text(
            json.dumps(document, ensure_ascii=True, indent=1),
            encoding="utf-8", newline="\n")
    return root


def _run_probe_checks(runner) -> None:
    """The distribution observation over the probe sample: the
    measured compare, stability, coverage and series answers, the exit
    codes, the closed words, the answer words staying out and the
    byte-identity of the recordings."""
    root = runner.spaces.roots[0]
    before = _tree_digest(root)
    refs = [{"name": "A", "path": "probe/refA.json"},
            {"name": "B", "path": "probe/refB.json"}]

    compared = runner.request({
        "jsonrpc": "2.0", "id": 60, "method": "tools/call",
        "params": {"name": "probe_observe",
                   "arguments": {"analysis": "compare",
                                 "observations": ["probe/obs.json"],
                                 "references": refs, "declare": "A",
                                 "min_samples": 5, "min_cells": 2,
                                 "top": 2}},
    })
    reply = (compared.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        list(reply.keys()) == ["analysis", "exit_code", "inputs",
                               "result"],
        "probe_observe: the reply keys do not ride in the ascending "
        "order")
    runner.expect(
        reply.get("analysis") == "compare" and reply.get("exit_code") == 0,
        "probe_observe: the compare exit does not match the sample")
    result = reply.get("result") or {}
    runner.expect(
        result.get("status") == "within_noise_allowance"
        and result.get("nearest") == "nearest_is_declared"
        and result.get("common_cells") == 3
        and result.get("s_obs") == "0.013012",
        "probe_observe: the compare answer does not match the sample")
    runner.expect(
        result.get("margin") == {"next": "B",
                                 "next_distance": "0.060126",
                                 "value": "+0.051529",
                                 "word": "declared_separated"},
        "probe_observe: the margin does not match the sample")
    runner.expect(
        result.get("references") == [
            {"name": "A", "distance": "0.008597", "s_ref": "0.021300",
             "rank": 1},
            {"name": "B", "distance": "0.060126", "s_ref": "0.011617",
             "rank": 2}],
        "probe_observe: the reference rows do not match the sample")
    per_cell = result.get("per_cell") or []
    runner.expect(
        [row["distances"]["A"] for row in per_cell]
        == ["0.010546", "0.007947", "0.007299"]
        and [row["distances"]["B"] for row in per_cell]
        == ["0.084675", "0.029049", "0.066654"],
        "probe_observe: the per-cell distances do not match the sample")
    runner.expect(
        [row["cell"] for row in (result.get("top_cells") or [])]
        == ["p01", "p02"]
        and [row["contribution"]
             for row in (result.get("top_cells") or [])]
        == ["0.003515", "0.002649"],
        "probe_observe: the top cells do not match the sample")
    runner.expect(
        len(reply.get("inputs") or []) == 3
        and all(len(row.get("sha256") or "") == 64
                for row in reply.get("inputs") or []),
        "probe_observe: the input checksums do not ride")

    too_few = runner.request({
        "jsonrpc": "2.0", "id": 61, "method": "tools/call",
        "params": {"name": "probe_observe",
                   "arguments": {"analysis": "stability",
                                 "observations": ["probe/obs.json"]}},
    })
    too_few_payload = (too_few.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        too_few_payload.get("exit_code") == 2
        and (too_few_payload.get("result") or {}).get("status")
        == "too_few_samples",
        "probe_observe: the default stability does not answer "
        "too_few_samples with the exit code")

    measured = runner.request({
        "jsonrpc": "2.0", "id": 62, "method": "tools/call",
        "params": {"name": "probe_observe",
                   "arguments": {"analysis": "stability",
                                 "observations": ["probe/obs.json"],
                                 "min_samples": 5, "min_cells": 2}},
    })
    measured_payload = (measured.get("result") or {}).get(
        "structuredContent") or {}
    measured_result = measured_payload.get("result") or {}
    runner.expect(
        measured_payload.get("exit_code") == 0
        and measured_result.get("noise") == "0.013012"
        and [row["noise"] for row in measured_result.get("per_cell") or []]
        == ["0.039036", "0.000000", "0.000000"],
        "probe_observe: the stability answer does not match the sample")

    coverage = runner.request({
        "jsonrpc": "2.0", "id": 63, "method": "tools/call",
        "params": {"name": "probe_observe",
                   "arguments": {"analysis": "coverage",
                                 "observations": ["probe/obs2.json"],
                                 "references": refs}},
    })
    coverage_payload = (coverage.get("result") or {}).get(
        "structuredContent") or {}
    coverage_rows = ((coverage_payload.get("result") or {})
                     .get("references") or [])
    runner.expect(
        coverage_payload.get("exit_code") == 0
        and len(coverage_rows) == 2
        and all(row.get("unseen_samples") == 1
                and row.get("unseen_share") == "0.033333"
                and [cell["cell"] for cell in row.get("per_cell") or []]
                == ["p03"]
                for row in coverage_rows),
        "probe_observe: the coverage answer does not match the sample")

    series = runner.request({
        "jsonrpc": "2.0", "id": 64, "method": "tools/call",
        "params": {"name": "probe_observe",
                   "arguments": {"analysis": "series",
                                 "observations": ["probe/obs.json",
                                                  "probe/obs2.json"],
                                 "references": refs, "declare": "A",
                                 "min_samples": 5, "min_cells": 2,
                                 "gaps": True}},
    })
    series_payload = (series.get("result") or {}).get(
        "structuredContent") or {}
    series_rows = ((series_payload.get("result") or {}).get("rows") or [])
    runner.expect(
        series_payload.get("exit_code") == 1
        and len(series_rows) == 2
        and [row.get("room") for row in series_rows]
        == ["+0.025715", "-0.011777"]
        and [row.get("room_change") for row in series_rows]
        == [None, "-0.037492"]
        and [row.get("distance") for row in series_rows]
        == ["0.008597", "0.084264"],
        "probe_observe: the series rows do not match the sample")

    # the answer words stay out of every reply, the wrong keys answer
    # with the closed word, and the recordings keep their bytes; the
    # words scan in the JSON string form (the bare letters would meet
    # declared, which every compare reply carries)
    for payload in (reply, too_few_payload, measured_payload,
                    coverage_payload, series_payload):
        raw = json.dumps(payload, ensure_ascii=False)
        runner.expect(
            not any(json.dumps(word) in raw
                    for word in _PROBE_ANSWER_WORDS),
            "probe_observe: an answer word leaked into a reply")
    wrong = runner.request({
        "jsonrpc": "2.0", "id": 65, "method": "tools/call",
        "params": {"name": "probe_observe",
                   "arguments": {"analysis": "stability",
                                 "observations": ["probe/obs.json"],
                                 "top": 2}},
    })
    runner.expect(
        ((wrong.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "probe_observe: the top cells on the stability form do not "
        "answer with the closed word")
    declared = runner.request({
        "jsonrpc": "2.0", "id": 66, "method": "tools/call",
        "params": {"name": "probe_observe",
                   "arguments": {"analysis": "compare",
                                 "observations": ["probe/obs.json"],
                                 "references": refs, "declare": "C"}},
    })
    declared_payload = ((declared.get("result") or {})
                        .get("structuredContent") or {})
    runner.expect(
        declared_payload.get("code") == "invalid_arguments"
        and declared_payload.get("detail")
        == "declared_not_in_references",
        "probe_observe: the declared name outside the references does "
        "not answer with the engine's word in the detail field")

    runner.expect(
        _tree_digest(root) == before,
        "probe_observe: the recordings changed")


def _build_pdf_fixture(base: Path) -> Path:
    """The sample the two page tools ride: one two-page blank PDF,
    one broken pdf-shaped file and one one-pixel png."""
    root = base / "pdf-root"
    root.mkdir()
    (root / "sample.pdf").write_bytes(_pdf_bytes([100, 110]))
    (root / "broken.pdf").write_bytes(b"this is not a pdf\n")
    (root / "tiny.png").write_bytes(_png_cover())
    return root


def _run_pdf_checks(runner) -> None:
    """The representatives of the two page tools: the split over the
    sample PDF, the refusal words, and the OCR tool's OS answer - the
    OS text recognition itself never runs here."""
    import sieve_tray_ocr

    root = runner.spaces.roots[0]
    before = _tree_digest(root)

    split = runner.request({
        "jsonrpc": "2.0", "id": 70, "method": "tools/call",
        "params": {"name": "rearrange_pdf",
                   "arguments": {"operation": "split",
                                 "path": "sample.pdf",
                                 "pages": "1-2"}},
    })
    split_payload = (split.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(split_payload.get("ok") is True
                  and split_payload.get("operation") == "split",
                  "rearrange_pdf: the split failed")
    split_files = split_payload.get("files") or []
    runner.expect(
        len(split_files) == 1
        and split_files[0].get("file") == "sample_001-002.pdf"
        and split_files[0].get("pages") == 2
        and len(str(split_files[0].get("sha256")) or "") == 64,
        "rearrange_pdf: the split file row does not match the sample")

    rotated = runner.request({
        "jsonrpc": "2.0", "id": 71, "method": "tools/call",
        "params": {"name": "rearrange_pdf",
                   "arguments": {"operation": "rotate",
                                 "path": "sample.pdf", "pages": "1",
                                 "angle": 90}},
    })
    rotated_payload = (rotated.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        rotated_payload.get("ok") is True
        and [f.get("file") for f in rotated_payload.get("files") or []]
        == ["sample_rotated.pdf"],
        "rearrange_pdf: the rotated name does not match the rule")

    no_angle = runner.request({
        "jsonrpc": "2.0", "id": 72, "method": "tools/call",
        "params": {"name": "rearrange_pdf",
                   "arguments": {"operation": "rotate",
                                 "path": "sample.pdf"}},
    })
    runner.expect(
        ((no_angle.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "rearrange_pdf: the rotate without the angle does not answer "
        "with the closed word")

    reversed_range = runner.request({
        "jsonrpc": "2.0", "id": 73, "method": "tools/call",
        "params": {"name": "rearrange_pdf",
                   "arguments": {"operation": "split",
                                 "path": "sample.pdf",
                                 "pages": "2-1"}},
    })
    reversed_payload = (reversed_range.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        reversed_payload.get("ok") is False
        and reversed_payload.get("error") == "range_syntax"
        and reversed_payload.get("operation") == "split",
        "rearrange_pdf: the reversed range does not answer with the "
        "engine's word")

    broken = runner.request({
        "jsonrpc": "2.0", "id": 74, "method": "tools/call",
        "params": {"name": "rearrange_pdf",
                   "arguments": {"operation": "split",
                                 "path": "broken.pdf", "pages": "1"}},
    })
    broken_payload = (broken.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        broken_payload.get("ok") is False
        and broken_payload.get("error") == "unreadable",
        "rearrange_pdf: the broken pdf does not answer with the "
        "engine's word")

    ocr = runner.request({
        "jsonrpc": "2.0", "id": 75, "method": "tools/call",
        "params": {"name": "ocr_pages",
                   "arguments": {"path": "sample.pdf", "pages": "1"}},
    })
    ocr_payload = (ocr.get("result") or {}).get(
        "structuredContent") or {}
    system = sieve_tray_ocr.current_system()
    if system == "Linux":
        runner.expect(
            ocr_payload.get("ok") is False
            and ocr_payload.get("error") == "os_unsupported"
            and ocr_payload.get("route") is None
            and ocr_payload.get("language") is None
            and bool(ocr_payload.get("system_version")),
            "ocr_pages: the system without a standard route does not "
            "answer with the engine's word and the refusal shape")
    else:
        route = sieve_tray_ocr.ocr_support(system)
        runner.expect(
            route in sieve_tray_ocr.ROUTE_WORDS
            and route == ("vision-swift" if system == "Darwin"
                          else "winrt"),
            "ocr_pages: the route word does not match the engine's "
            "constants")

    image_pages = runner.request({
        "jsonrpc": "2.0", "id": 76, "method": "tools/call",
        "params": {"name": "ocr_pages",
                   "arguments": {"path": "tiny.png", "pages": "1"}},
    })
    runner.expect(
        ((image_pages.get("result") or {}).get("structuredContent")
         or {}).get("code") == "invalid_arguments",
        "ocr_pages: the page ranges on an image do not answer with "
        "the closed word")

    runner.expect(
        _tree_digest(root) == before,
        "the page tools changed the originals")


def _build_mask_fixture(base: Path) -> Path:
    """The sample the folder masking and the table verification ride:
    the folder with the rule values (two notes, a sub folder with the
    name-match note, a binary file and a vault folder) and the small
    already-anonymized table with its config."""
    root = base / "mask-root"
    root.mkdir()
    notes = root / "notes"
    (notes / "sub").mkdir(parents=True)
    (notes / ".obsidian").mkdir()
    (notes / "a.txt").write_text("鈴木一郎です。連絡は 090-1234-5678 まで。\n",
                                 encoding="utf-8", newline="\n")
    (notes / "b.txt").write_text(
        "鈴木一郎さんへ。090-1234-5678 と 03-1234-5678。\n",
        encoding="utf-8", newline="\n")
    (notes / "sub" / "c.md").write_text("鈴木一郎の電話は 03-1234-5678。\n",
                                        encoding="utf-8", newline="\n")
    (notes / "sub" / "鈴木一郎の予定.md").write_text("予定表。\n",
                                                  encoding="utf-8",
                                                  newline="\n")
    (notes / "img.png").write_bytes(b"\x89PNG\r\n\x1a\nnot-an-image")
    (notes / ".obsidian" / "x.md").write_text("隠し\n", encoding="utf-8",
                                              newline="\n")
    (root / "people.csv").write_text(
        "group,flag\na,甲\na,乙\nb,甲\nb,乙\n", encoding="utf-8")
    (root / "crowd.json").write_text(
        "{\n"
        " \"k\": 2,\n"
        " \"l\": 1,\n"
        " \"columns\": {\n"
        "  \"group\": { \"role\": \"qi\", \"type\": \"exact\" },\n"
        "  \"flag\": { \"role\": \"sensitive\" }\n"
        " }\n"
        "}\n", encoding="utf-8")
    (root / "crowd-mismatch.json").write_text(
        "{\n"
        " \"k\": 2,\n"
        " \"columns\": {\n"
        "  \"group\": { \"role\": \"qi\", \"type\": \"exact\" },\n"
        "  \"flag\": { \"role\": \"sensitive\" },\n"
        "  \"age\": { \"role\": \"qi\", \"type\": \"exact\" }\n"
        " }\n"
        "}\n", encoding="utf-8")
    return root


def _run_mask_checks(runner) -> None:
    """The representatives of the folder masking and the table
    verification: the measured totals, the symbols, the byte-identity
    of the masked tree and of the untouched input, the engine's own
    refusal sentence and the closed words."""
    import sieve_tray

    root = runner.spaces.roots[0]
    before = _tree_digest(root)

    masked = runner.request({
        "jsonrpc": "2.0", "id": 80, "method": "tools/call",
        "params": {"name": "mask_folder",
                   "arguments": {"path": "notes",
                                 "rules": ["鈴木一郎:same-value",
                                           "builtin:phone-jp:same-value"]}},
    })
    payload = (masked.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        list(payload.keys()) == sorted(payload.keys())
        and set(payload.keys()) == {"files", "ok", "output_dir",
                                    "symbols", "tool", "totals",
                                    "docx"},
        "mask_folder: the reply keys do not ride in the ascending order")
    runner.expect(payload.get("ok") is True,
                  "mask_folder: the run failed")
    totals = payload.get("totals") or {}
    runner.expect(
        list(totals.keys()) == list(sieve_tray.MASK_FOLDER_TOTALS_ORDER),
        "mask_folder: the totals do not ride the engine's own order")
    runner.expect(
        [totals.get(key) for key in sieve_tray.MASK_FOLDER_TOTALS_ORDER]
        == [4, 7, 1, 1, 1],
        "mask_folder: the totals do not match the sample")
    file_rows = payload.get("files") or []
    runner.expect(
        all(set(row.keys()) == {"index", "redactions", "integrity"}
            for row in file_rows)
        and [row["redactions"] for row in file_rows] == [2, 3, 2, 0]
        and all(row["integrity"] is True for row in file_rows),
        "mask_folder: the per-file rows do not match the sample")
    symbol_rows = payload.get("symbols") or []
    runner.expect(
        [(row.get("symbol"), row.get("occurrences"), row.get("files"))
         for row in symbol_rows]
        == [("[REDACTED]1", 3, 3), ("[REDACTED]2", 2, 2),
            ("[REDACTED]3", 2, 2)],
        "mask_folder: the symbol rows do not match the sample")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect(
        not any(word in blob
                for word in ("鈴木", "090", "a.txt", "予定", "img.png")),
        "mask_folder: a path or a value leaked into the reply")

    out_dir = payload.get("output_dir")
    read = runner.request({
        "jsonrpc": "2.0", "id": 81, "method": "tools/call",
        "params": {"name": "read_handoff",
                   "arguments": {"path": "%s/handoff/a.txt" % out_dir}},
    })
    read_payload = (read.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        read_payload.get("content")
        == "[REDACTED]1です。連絡は [REDACTED]2 まで。\n",
        "mask_folder: the masked text does not read back")
    runner.expect(
        (root / "notes" / "sub" / "鈴木一郎の予定.md").read_bytes()
        == ((runner.spaces.out / out_dir / "handoff" / "sub")
            / "鈴木一郎の予定.md").read_bytes(),
        "mask_folder: the untouched note does not ride byte-identical")
    handoff = runner.spaces.out / out_dir / "handoff"
    runner.expect(
        not (handoff / "img.png").exists() and not (handoff / ".obsidian")
        .exists(),
        "mask_folder: the skipped files ride the output tree")

    second = runner.request({
        "jsonrpc": "2.0", "id": 82, "method": "tools/call",
        "params": {"name": "mask_folder",
                   "arguments": {"path": "notes",
                                 "rules": ["鈴木一郎:same-value",
                                           "builtin:phone-jp:same-value"],
                                 "name": "mask-again"}},
    })
    second_payload = (second.get("result") or {}).get("structuredContent") \
        or {}
    second_payload.pop("output_dir", None)
    first_payload = dict(payload)
    first_payload.pop("output_dir", None)
    runner.expect(second_payload == first_payload,
                  "mask_folder: the same input does not answer the same "
                  "reply")
    runner.expect(
        _tree_digest(runner.spaces.out / out_dir)
        == _tree_digest(runner.spaces.out / "mask-again"),
        "mask_folder: the two runs do not agree byte for byte")

    used = runner.request({
        "jsonrpc": "2.0", "id": 83, "method": "tools/call",
        "params": {"name": "mask_folder",
                   "arguments": {"path": "notes", "rules": [],
                                 "name": "mask-again"}},
    })
    runner.expect(
        ((used.get("result") or {}).get("structuredContent") or {})
        .get("code") == "invalid_arguments",
        "mask_folder: the used output name does not answer with the "
        "closed word")

    bad_rule = runner.request({
        "jsonrpc": "2.0", "id": 84, "method": "tools/call",
        "params": {"name": "mask_folder",
                   "arguments": {"path": "notes", "rules": ["foo"]}},
    })
    bad_payload = (bad_rule.get("result") or {}).get("structuredContent") \
        or {}
    detail = str(bad_payload.get("detail") or "")
    runner.expect(
        bad_payload.get("code") == "invalid_arguments" and detail,
        "mask_folder: the broken rule does not answer with the engine's "
        "own sentence")
    runner.expect(
        "/" not in detail and "\\" not in detail,
        "mask_folder: the refusal sentence carries a path")

    verified = runner.request({
        "jsonrpc": "2.0", "id": 85, "method": "tools/call",
        "params": {"name": "verify_anonymization",
                   "arguments": {"path": "people.csv",
                                 "config": "crowd.json"}},
    })
    verdict = (verified.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        list(verdict.keys()) == sorted(verdict.keys())
        and verdict.get("status") == "satisfied"
        and verdict.get("records") == 4
        and verdict.get("classes") == 2
        and verdict.get("smallest_class") == 2
        and verdict.get("unique_rows") == 0
        and verdict.get("rows_below_k") == 0
        and verdict.get("reasons") == [],
        "verify_anonymization: the satisfied sample does not answer the "
        "engine's findings")
    runner.expect(
        (verdict.get("sensitive") or [{}])[0].get("min_distinct") == 2,
        "verify_anonymization: the sensitive diversity is missing")
    runner.expect(
        not any(word in json.dumps(verdict, ensure_ascii=False)
                for word in ("甲", "乙")),
        "verify_anonymization: a cell value leaked into the reply")

    tight = runner.request({
        "jsonrpc": "2.0", "id": 86, "method": "tools/call",
        "params": {"name": "verify_anonymization",
                   "arguments": {"path": "people.csv", "config":
                                 "crowd.json", "k": 3}},
    })
    tight_payload = (tight.get("result") or {}).get("structuredContent") \
        or {}
    runner.expect(
        tight_payload.get("status") == "not_satisfied"
        and tight_payload.get("rows_below_k") == 4
        and tight_payload.get("classes_below_k") == 2
        and tight_payload.get("reasons") == ["k"],
        "verify_anonymization: the k override does not ride the engine's "
        "own judgment")

    mismatch = runner.request({
        "jsonrpc": "2.0", "id": 87, "method": "tools/call",
        "params": {"name": "verify_anonymization",
                   "arguments": {"path": "people.csv", "config":
                                 "crowd-mismatch.json"}},
    })
    mismatch_payload = (mismatch.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        mismatch_payload.get("code") == "invalid_arguments"
        and "age" in str(mismatch_payload.get("detail") or ""),
        "verify_anonymization: the mismatch does not answer with the "
        "engine's own sentence")

    runner.expect(
        _tree_digest(root) == before,
        "the masking and the verification changed the originals")


def _ooxml_bytes(entries: dict, overrides: list) -> bytes:
    """One minimal OOXML package: the content-types part plus the
    written parts, byte-stable (no clock, no generator marks)."""
    import zipfile
    import io
    parts = "".join(
        "<Override PartName=\"%s\" ContentType=\"%s\"/>" % (pn, ct)
        for pn, ct in overrides)
    types = ("<?xml version=\"1.0\" encoding=\"UTF-8\" "
             "standalone=\"yes\"?>"
             "<Types xmlns=\"http://schemas.openxmlformats.org/package/"
             "2006/content-types\">%s</Types>" % parts)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        for name, data in entries.items():
            z.writestr(name, data)
    return buf.getvalue()


_DOCX_OVERRIDES = [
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
     "package.relationships+xml"),
]


def _docx_bytes() -> bytes:
    """The Word sample: one visible paragraph, one comment (the anchor
    rides the body), one tracked insertion and two core properties -
    the comment text carries no marker the reply may never name."""
    document = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<w:document xmlns:w=\"http://schemas.openxmlformats.org/"
        "wordprocessingml/2006/main\"><w:body>"
        "<w:p><w:r><w:t>公開する本文です。</w:t></w:r>"
        "<w:commentRangeStart w:id=\"1\"/>"
        "<w:commentReference w:id=\"1\"/>"
        "<w:commentRangeEnd w:id=\"1\"/></w:p>"
        "<w:p><w:ins w:id=\"9\" w:author=\"Reviewer\""
        " w:date=\"2026-01-01T00:00:00Z\"><w:r><w:t>追加分。</w:t></w:r>"
        "</w:ins></w:p></w:body></w:document>")
    comments = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<w:comments xmlns:w=\"http://schemas.openxmlformats.org/"
        "wordprocessingml/2006/main\">"
        "<w:comment w:id=\"1\" w:author=\"Reviewer\""
        " w:date=\"2026-01-01T00:00:00Z\"><w:p><w:r>"
        "<w:t>ここを見直してください。</w:t></w:r></w:p></w:comment>"
        "</w:comments>")
    core = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<cp:coreProperties xmlns:cp=\"http://schemas.openxmlformats.org/"
        "package/2006/metadata/core-properties\" "
        "xmlns:dc=\"http://purl.org/dc/elements/1.1/\">"
        "<dc:title>計画書</dc:title><dc:creator>作成者</dc:creator>"
        "</cp:coreProperties>")
    rels = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<Relationships xmlns=\"http://schemas.openxmlformats.org/"
        "package/2006/relationships\"><Relationship Id=\"rId1\" "
        "Type=\"http://schemas.openxmlformats.org/officeDocument/2006/"
        "relationships/officeDocument\" Target=\"word/document.xml\"/>"
        "</Relationships>")
    doc_rels = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<Relationships xmlns=\"http://schemas.openxmlformats.org/"
        "package/2006/relationships\"><Relationship Id=\"rId10\" "
        "Type=\"http://schemas.openxmlformats.org/officeDocument/2006/"
        "relationships/comments\" Target=\"comments.xml\"/>"
        "</Relationships>")
    return _ooxml_bytes({
        "_rels/.rels": rels,
        "word/document.xml": document,
        "word/_rels/document.xml.rels": doc_rels,
        "word/comments.xml": comments,
        "docProps/core.xml": core,
    }, _DOCX_OVERRIDES)


_XLSX_OVERRIDES = [
    ("/xl/workbook.xml",
     "application/vnd.openxmlformats-officedocument."
     "spreadsheetml.sheet.main+xml"),
    ("/xl/worksheets/sheet1.xml",
     "application/vnd.openxmlformats-officedocument."
     "spreadsheetml.worksheet+xml"),
    ("/xl/worksheets/sheet2.xml",
     "application/vnd.openxmlformats-officedocument."
     "spreadsheetml.worksheet+xml"),
    ("/xl/comments1.xml",
     "application/vnd.openxmlformats-officedocument."
     "spreadsheetml.comments+xml"),
    ("/docProps/core.xml",
     "application/vnd.openxmlformats-officedocument."
     "package.core-properties+xml"),
    ("/_rels/.rels",
     "application/vnd.openxmlformats-officedocument."
     "package.relationships+xml"),
    ("/xl/_rels/workbook.xml.rels",
     "application/vnd.openxmlformats-officedocument."
     "package.relationships+xml"),
    ("/xl/worksheets/_rels/sheet1.xml.rels",
     "application/vnd.openxmlformats-officedocument."
     "package.relationships+xml"),
]


def _xlsx_bytes() -> bytes:
    """The workbook sample: one hidden sheet, one hidden row, one
    hidden column, one cell comment, one defined name and one core
    property - the cell values stay out of every reply."""
    workbook = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<workbook xmlns=\"http://schemas.openxmlformats.org/"
        "spreadsheetml/2006/main\" xmlns:r=\"http://schemas."
        "openxmlformats.org/officeDocument/2006/relationships\">"
        "<sheets><sheet name=\"表\" sheetId=\"1\" r:id=\"rId1\"/>"
        "<sheet name=\"裏\" sheetId=\"2\" state=\"hidden\" r:id=\"rId2\"/>"
        "</sheets><definedNames><definedName name=\"範囲\">表!$A$1:$A$2"
        "</definedName></definedNames></workbook>")
    sheet1 = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<worksheet xmlns=\"http://schemas.openxmlformats.org/"
        "spreadsheetml/2006/main\"><cols><col min=\"1\" max=\"1\" "
        "width=\"9\" hidden=\"1\" customWidth=\"1\"/></cols><sheetData>"
        "<row r=\"1\" hidden=\"1\"><c r=\"A1\" t=\"inlineStr\"><is><t>"
        "隠し行</t></is></c></row><row r=\"2\"><c r=\"A2\" "
        "t=\"inlineStr\"><is><t>見える行</t></is></c></row></sheetData>"
        "</worksheet>")
    sheet2 = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<worksheet xmlns=\"http://schemas.openxmlformats.org/"
        "spreadsheetml/2006/main\"><sheetData><row r=\"1\"><c r=\"A1\" "
        "t=\"inlineStr\"><is><t>裏の値</t></is></c></row></sheetData>"
        "</worksheet>")
    comments = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<comments xmlns=\"http://schemas.openxmlformats.org/"
        "spreadsheetml/2006/main\"><authors><author>Reviewer</author>"
        "</authors><commentList><comment ref=\"A2\" authorId=\"0\">"
        "<text><r><t>この行を確かめてください。</t></r></text></comment>"
        "</commentList></comments>")
    core = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<cp:coreProperties xmlns:cp=\"http://schemas.openxmlformats.org/"
        "package/2006/metadata/core-properties\" "
        "xmlns:dc=\"http://purl.org/dc/elements/1.1/\">"
        "<dc:title>台帳</dc:title></cp:coreProperties>")
    rels = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<Relationships xmlns=\"http://schemas.openxmlformats.org/"
        "package/2006/relationships\">"
        "<Relationship Id=\"rId1\" Type=\"http://schemas."
        "openxmlformats.org/officeDocument/2006/relationships/worksheet\""
        " Target=\"worksheets/sheet1.xml\"/>"
        "<Relationship Id=\"rId2\" Type=\"http://schemas."
        "openxmlformats.org/officeDocument/2006/relationships/worksheet\""
        " Target=\"worksheets/sheet2.xml\"/></Relationships>")
    sheet1_rels = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<Relationships xmlns=\"http://schemas.openxmlformats.org/"
        "package/2006/relationships\"><Relationship Id=\"rIdC\" "
        "Type=\"http://schemas.openxmlformats.org/officeDocument/2006/"
        "relationships/comments\" Target=\"../comments1.xml\"/>"
        "</Relationships>")
    root_rels = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<Relationships xmlns=\"http://schemas.openxmlformats.org/"
        "package/2006/relationships\"><Relationship Id=\"rIdW\" "
        "Type=\"http://schemas.openxmlformats.org/officeDocument/2006/"
        "relationships/officeDocument\" Target=\"xl/workbook.xml\"/>"
        "</Relationships>")
    return _ooxml_bytes({
        "_rels/.rels": root_rels,
        "xl/workbook.xml": workbook,
        "xl/_rels/workbook.xml.rels": rels,
        "xl/worksheets/sheet1.xml": sheet1,
        "xl/worksheets/_rels/sheet1.xml.rels": sheet1_rels,
        "xl/worksheets/sheet2.xml": sheet2,
        "xl/comments1.xml": comments,
        "docProps/core.xml": core,
    }, _XLSX_OVERRIDES)


_PPTX_OVERRIDES = [
    ("/ppt/presentation.xml",
     "application/vnd.openxmlformats-officedocument."
     "presentationml.presentation.main+xml"),
    ("/ppt/slides/slide1.xml",
     "application/vnd.openxmlformats-officedocument."
     "presentationml.slide+xml"),
    ("/ppt/slides/slide2.xml",
     "application/vnd.openxmlformats-officedocument."
     "presentationml.slide+xml"),
    ("/ppt/notesSlides/notesSlide1.xml",
     "application/vnd.openxmlformats-officedocument."
     "presentationml.notesSlide+xml"),
    ("/ppt/comments/comment1.xml",
     "application/vnd.openxmlformats-officedocument."
     "presentationml.comments+xml"),
    ("/docProps/core.xml",
     "application/vnd.openxmlformats-officedocument."
     "package.core-properties+xml"),
    ("/_rels/.rels",
     "application/vnd.openxmlformats-officedocument."
     "package.relationships+xml"),
    ("/ppt/_rels/presentation.xml.rels",
     "application/vnd.openxmlformats-officedocument."
     "package.relationships+xml"),
    ("/ppt/slides/_rels/slide1.xml.rels",
     "application/vnd.openxmlformats-officedocument."
     "package.relationships+xml"),
]


def _pptx_bytes() -> bytes:
    """The deck sample: one speaker note, one hidden slide, one slide
    comment and one core property - the slide texts stay out of every
    reply."""
    presentation = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<p:presentation xmlns:p=\"http://schemas.openxmlformats.org/"
        "presentationml/2006/main\" xmlns:r=\"http://schemas."
        "openxmlformats.org/officeDocument/2006/relationships\">"
        "<p:sldIdLst><p:sldId id=\"256\" r:id=\"rId1\"/>"
        "<p:sldId id=\"257\" r:id=\"rId2\"/></p:sldIdLst>"
        "</p:presentation>")
    slide1 = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<p:sld xmlns:p=\"http://schemas.openxmlformats.org/"
        "presentationml/2006/main\" xmlns:a=\"http://schemas."
        "openxmlformats.org/drawingml/2006/main\"><p:cSld><p:spTree>"
        "<p:sp><p:nvSpPr><p:cNvPr id=\"2\" name=\"表題\"/></p:nvSpPr>"
        "<p:txBody><a:p><a:r><a:t>表題のスライド</a:t></a:r></a:p>"
        "</p:txBody></p:sp></p:spTree></p:cSld></p:sld>")
    slide2 = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<p:sld xmlns:p=\"http://schemas.openxmlformats.org/"
        "presentationml/2006/main\" xmlns:a=\"http://schemas."
        "openxmlformats.org/drawingml/2006/main\" show=\"0\"><p:cSld>"
        "<p:spTree><p:sp><p:nvSpPr><p:cNvPr id=\"2\" name=\"内緒\"/>"
        "</p:nvSpPr><p:txBody><a:p><a:r><a:t>隠れたスライド</a:t></a:r>"
        "</a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>")
    notes1 = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<p:notes xmlns:p=\"http://schemas.openxmlformats.org/"
        "presentationml/2006/main\" xmlns:a=\"http://schemas."
        "openxmlformats.org/drawingml/2006/main\"><p:cSld><p:spTree>"
        "<p:sp><p:nvSpPr><p:cNvPr id=\"2\" name=\"ノート\"/></p:nvSpPr>"
        "<p:txBody><a:p><a:r><a:t>発表者のノートです。</a:t></a:r></a:p>"
        "</p:txBody></p:sp></p:spTree></p:cSld></p:notes>")
    comments = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<p:cmLst xmlns:p=\"http://schemas.openxmlformats.org/"
        "presentationml/2006/main\"><p:cm authorId=\"0\" "
        "dt=\"2026-01-01T00:00:00.000\" idx=\"1\"><p:text>直しておいて"
        "</p:text></p:cm></p:cmLst>")
    core = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<cp:coreProperties xmlns:cp=\"http://schemas.openxmlformats.org/"
        "package/2006/metadata/core-properties\" "
        "xmlns:dc=\"http://purl.org/dc/elements/1.1/\">"
        "<dc:title>発表資料</dc:title></cp:coreProperties>")
    pres_rels = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<Relationships xmlns=\"http://schemas.openxmlformats.org/"
        "package/2006/relationships\">"
        "<Relationship Id=\"rId1\" Type=\"http://schemas."
        "openxmlformats.org/officeDocument/2006/relationships/slide\""
        " Target=\"slides/slide1.xml\"/>"
        "<Relationship Id=\"rId2\" Type=\"http://schemas."
        "openxmlformats.org/officeDocument/2006/relationships/slide\""
        " Target=\"slides/slide2.xml\"/></Relationships>")
    slide1_rels = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<Relationships xmlns=\"http://schemas.openxmlformats.org/"
        "package/2006/relationships\">"
        "<Relationship Id=\"rIdN\" Type=\"http://schemas."
        "openxmlformats.org/officeDocument/2006/relationships/"
        "notesSlide\" Target=\"../notesSlides/notesSlide1.xml\"/>"
        "<Relationship Id=\"rIdC\" Type=\"http://schemas."
        "openxmlformats.org/officeDocument/2006/relationships/comments\""
        " Target=\"../comments/comment1.xml\"/></Relationships>")
    root_rels = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<Relationships xmlns=\"http://schemas.openxmlformats.org/"
        "package/2006/relationships\"><Relationship Id=\"rIdP\" "
        "Type=\"http://schemas.openxmlformats.org/officeDocument/2006/"
        "relationships/officeDocument\" Target=\"ppt/presentation.xml\"/>"
        "</Relationships>")
    return _ooxml_bytes({
        "_rels/.rels": root_rels,
        "ppt/presentation.xml": presentation,
        "ppt/_rels/presentation.xml.rels": pres_rels,
        "ppt/slides/slide1.xml": slide1,
        "ppt/slides/slide2.xml": slide2,
        "ppt/slides/_rels/slide1.xml.rels": slide1_rels,
        "ppt/notesSlides/notesSlide1.xml": notes1,
        "ppt/comments/comment1.xml": comments,
        "docProps/core.xml": core,
    }, _PPTX_OVERRIDES)


# the two versions the comparison rides (the same sentences the Tray's
# compare sample carries) and the confirmation record that marks the
# price sentence of the new version checked (the record's key is the
# sentence's own hash)
VERSION_V1 = (
    "本製品はすべての利用者に提供されます。\n"
    "料金は月額1000円です。\n"
    "返金は受け付けます。\n"
    "詳細は別紙を参照してください。\n")
VERSION_V2 = (
    "本製品はすべての利用者に提供されます。\n"
    "料金は月額1200円です。\n"
    "返金は受け付けません。\n"
    "詳細は別紙を参照してください。\n"
    "本製品は必ず動作します。\n")
VERSION_REVIEW = {
    "8b4d751a1f139f70f6cd5d6d928a23711fc9a4cf0aae28c1d2a4696a7f048423":
        {"status": "checked", "note": None},
}

# the published table and the external table the match rides (the
# same rows the guide's external-table sample carries) with the config
# the published table was produced with
LINK_PUBLIC = (
    "age,zip,sex,diagnosis\n"
    "20-24,15100**,F,cold\n"
    "20-24,15100**,F,flu\n"
    "30-34,16000**,M,none\n"
    "40-44,17000**,F,none\n")
LINK_EXTERNAL = (
    "name,age,zip,sex\n"
    "A,21,1510011,F\n"
    "B,22,1510012,F\n"
    "C,31,1600001,M\n"
    "D,70,9999999,M\n")
LINK_CONFIG = (
    "{\n"
    " \"k\": 5,\n"
    " \"columns\": {\n"
    "  \"age\": { \"role\": \"qi\", \"type\": \"numeric\", "
    "\"widths\": [5, 10, 20] },\n"
    "  \"zip\": { \"role\": \"qi\", \"type\": \"prefix\", "
    "\"length\": 4 },\n"
    "  \"sex\": { \"role\": \"qi\", \"type\": \"exact\" }\n"
    " }\n"
    "}\n")

# the property notes the two property readings and the edit ride, with
# the definition file the findings ride
PROPS_NOTES = {
    "a.md": "---\nstatus: draft\ntags: [x]\n---\n\n本文A\n",
    "b.md": "---\nstatus: published\nTags: [y]\n---\n\n本文B\n",
    "c.md": "---\nstatus: draft\n---\n\n本文C\n",
    "n1.md": (
        "---\ntitle: \"Plan: 2027\"   # keep\ntags: [a, b]\n"
        "draft: true\npriority: 3\ndue: 2027-01-15\naliases:\n"
        "  - alpha\n  - beta\nmeta:\n  x: 1\nnote: |\n  body line\n"
        "---\n\n# 本文\n\nテスト本文。\n"),
}
PROPS_SCHEMA = (
    "{\n"
    " \"schema\": 1,\n"
    " \"keys\": {\n"
    "  \"status\": { \"type\": \"string\", \"required\": true },\n"
    "  \"tags\": { \"type\": \"list\" },\n"
    "  \"priority\": { \"type\": \"number\" }\n"
    " }\n"
    "}\n")

# the operations the property edit rides (the engine's own shapes) and
# the head of the edited copy, line for line
PROPS_OPS = [
    {"op": "set", "key": "priority", "type": "number", "value": 4},
    {"op": "list_add", "key": "tags", "value": "c"},
    {"op": "list_add", "key": "aliases", "value": "gamma"},
    {"op": "remove", "key": "draft"},
    {"op": "rename_key", "key": "title", "new_key": "name"},
]
PROPS_EDITED_HEAD = [
    "---",
    "name: \"Plan: 2027\"   # keep",
    "tags: [a, b, c]",
    "priority: 4",
    "due: 2027-01-15",
]


def _diff_docx_bytes(paragraphs, tracked=False):
    """One minimal Word document for the comparison: one body paragraph
    per given text (the specials escaped the XML way), and a tracked
    deletion on request - the kind the engine's reader does not hand
    over."""
    def esc(text):
        return (text.replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;"))
    body = "".join(
        "<w:p><w:r><w:t xml:space=\"preserve\">%s</w:t></w:r></w:p>"
        % esc(text) for text in paragraphs)
    if tracked:
        body += ("<w:p><w:del w:id=\"1\" w:author=\"Reviewer\">"
                 "<w:r><w:delText xml:space=\"preserve\">消えた文。</"
                 "w:delText></w:r></w:del></w:p>")
    document = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<w:document xmlns:w=\"http://schemas.openxmlformats.org/"
        "wordprocessingml/2006/main\"><w:body>%s</w:body></w:document>"
        % body)
    rels = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<Relationships xmlns=\"http://schemas.openxmlformats.org/"
        "package/2006/relationships\"><Relationship Id=\"rId1\" "
        "Type=\"http://schemas.openxmlformats.org/officeDocument/2006/"
        "relationships/officeDocument\" Target=\"word/document.xml\"/>"
        "</Relationships>")
    return _ooxml_bytes({
        "_rels/.rels": rels,
        "word/document.xml": document,
    }, _DOCX_OVERRIDES)


def _build_version_fixture(base: Path) -> Path:
    """The sample the comparison, the match, the property tools, the
    office observation and the Word masking ride: the two versions
    (the text files and the Word documents of the same paragraphs), the
    two tables with the config, the property vault with the definition
    file and the three Office documents."""
    root = base / "version-root"
    root.mkdir()
    (root / "compare").mkdir()
    (root / "compare" / "v1.md").write_text(VERSION_V1, encoding="utf-8",
                                            newline="\n")
    (root / "compare" / "v2.md").write_text(VERSION_V2, encoding="utf-8",
                                            newline="\n")
    (root / "dv").mkdir()
    (root / "dv" / "o.docx").write_bytes(
        _diff_docx_bytes(VERSION_V1.splitlines()))
    (root / "dv" / "n.docx").write_bytes(
        _diff_docx_bytes(VERSION_V2.splitlines()))
    (root / "dv" / "old-del.docx").write_bytes(
        _diff_docx_bytes(VERSION_V1.splitlines(), tracked=True))
    (root / "bad.docx").write_bytes(b"this is not a zip archive\n")
    (root / "review.json").write_text(
        json.dumps(VERSION_REVIEW, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    (root / "public.csv").write_text(LINK_PUBLIC, encoding="utf-8",
                                     newline="\n")
    (root / "external.csv").write_text(LINK_EXTERNAL, encoding="utf-8",
                                       newline="\n")
    (root / "link-config.json").write_text(LINK_CONFIG, encoding="utf-8",
                                           newline="\n")
    for name, text in PROPS_NOTES.items():
        (root / "props" / name).parent.mkdir(parents=True, exist_ok=True)
        (root / "props" / name).write_text(text, encoding="utf-8",
                                           newline="\n")
    (root / "props" / "properties.json").write_text(
        PROPS_SCHEMA, encoding="utf-8", newline="\n")
    (root / "office").mkdir()
    (root / "office" / "memo.docx").write_bytes(_docx_bytes())
    (root / "office" / "ledger.xlsx").write_bytes(_xlsx_bytes())
    (root / "office" / "deck.pptx").write_bytes(_pptx_bytes())
    return root


def _run_version_checks(runner) -> None:
    """The representatives of the comparison, the match, the property
    readings and the edit, the office observation and the Word
    masking: the measured counts and words, the sentence texts and the
    cell values stay out of every reply, and the originals never
    change."""
    root = runner.spaces.roots[0]
    before = _tree_digest(root)

    diffed = runner.request({
        "jsonrpc": "2.0", "id": 100, "method": "tools/call",
        "params": {"name": "diff_versions",
                   "arguments": {"old": "compare/v1.md",
                                 "new": "compare/v2.md",
                                 "lang": "ja"}},
    })
    payload = (diffed.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        payload.get("ok") is True
        and payload.get("counts") == {"replaced": 2, "added": 1,
                                      "removed": 0, "moved": 0,
                                      "unchanged": 2},
        "diff_versions: the change counts do not match the sample")
    runner.expect(
        payload.get("tags", {}).get("NUMBER_CHANGED") == 1
        and payload.get("tags", {}).get("POLARITY_FLIPPED") == 1
        and payload.get("tags", {}).get("ADDED_SENTENCE") == 1
        and payload.get("tags", {}).get("DATE_CHANGED") == 0,
        "diff_versions: the tag counts do not match the sample")
    runner.expect(payload.get("pending") == 3,
                  "diff_versions: the items to confirm do not match")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect("料金" not in blob and "月額" not in blob,
                  "diff_versions: a sentence text entered the reply")
    out_rel = payload.get("output_dir")
    diff_doc = runner.spaces.out / out_rel / "handoff" / "diff.json"
    runner.expect(diff_doc.is_file(),
                  "diff_versions: the engine JSON is missing")
    runner.expect("料金" in diff_doc.read_text(encoding="utf-8"),
                  "diff_versions: the engine JSON lost the sentences")
    read = runner.request({
        "jsonrpc": "2.0", "id": 101, "method": "tools/call",
        "params": {"name": "read_handoff",
                   "arguments": {"path": "%s/handoff/diff.json" % out_rel}},
    })
    runner.expect((read.get("result") or {}).get("structuredContent")
                  is not None and (read.get("result") or {})
                  .get("structuredContent", {}).get("code") is not None,
                  "diff_versions: the JSON does not refuse the read")

    inherited = runner.request({
        "jsonrpc": "2.0", "id": 102, "method": "tools/call",
        "params": {"name": "diff_versions",
                   "arguments": {"old": "compare/v1.md",
                                 "new": "compare/v2.md",
                                 "lang": "ja",
                                 "review": "review.json"}},
    })
    payload = (inherited.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(payload.get("pending") == 2,
                  "diff_versions: the record does not carry the "
                  "checked sentence")
    runner.expect("html_path" not in payload and "skipped" not in payload,
                  "diff_versions: the text run grew a document key")

    # the Word documents of the same paragraphs answer the same counts,
    # the html report rides beside the JSON when asked, and the kinds
    # the reader does not hand over answer the closed words
    doc_diff = runner.request({
        "jsonrpc": "2.0", "id": 111, "method": "tools/call",
        "params": {"name": "diff_versions",
                   "arguments": {"old": "dv/o.docx", "new": "dv/n.docx",
                                 "lang": "ja", "html": True}},
    })
    payload = (doc_diff.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        payload.get("ok") is True
        and payload.get("counts") == {"replaced": 2, "added": 1,
                                      "removed": 0, "moved": 0,
                                      "unchanged": 2}
        and payload.get("pending") == 3,
        "diff_versions: the Word counts do not match the sample")
    runner.expect(
        payload.get("html_path") == "%s/handoff/diff.html"
        % payload.get("output_dir"),
        "diff_versions: the html path does not ride the asked run")
    runner.expect("skipped" not in payload,
                  "diff_versions: the clean Word answers a skip kind")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect("料金" not in blob,
                  "diff_versions: a Word run leaked a sentence text")
    html_read = runner.request({
        "jsonrpc": "2.0", "id": 112, "method": "tools/call",
        "params": {"name": "read_handoff",
                   "arguments": {"path": payload.get("html_path")}},
    })
    html_body = ((html_read.get("result") or {}).get("structuredContent")
                 or {}).get("content") or ""
    runner.expect("料金は月額1200円です。" in html_body
                  and "<script" not in html_body
                  and 'href="http' not in html_body,
                  "diff_versions: the html report does not read back")
    del_diff = runner.request({
        "jsonrpc": "2.0", "id": 113, "method": "tools/call",
        "params": {"name": "diff_versions",
                   "arguments": {"old": "dv/old-del.docx",
                                 "new": "dv/n.docx", "lang": "ja"}},
    })
    payload = (del_diff.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("skipped") == ["tracked_deletions"],
                  "diff_versions: the tracked deletion does not answer "
                  "its skip kind")
    runs_before = len([p for p in runner.spaces.out.iterdir()
                       if p.is_dir()])
    bad_doc = runner.request({
        "jsonrpc": "2.0", "id": 114, "method": "tools/call",
        "params": {"name": "diff_versions",
                   "arguments": {"old": "bad.docx", "new": "dv/n.docx",
                                 "lang": "ja"}},
    })
    payload = (bad_doc.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is False
                  and payload.get("code") == "invalid_arguments"
                  and payload.get("detail") == "not_zip",
                  "diff_versions: a non-archive Word does not answer "
                  "the closed word")
    runs_after = len([p for p in runner.spaces.out.iterdir()
                      if p.is_dir()])
    runner.expect(runs_before == runs_after,
                  "diff_versions: the refused run wrote a folder")

    matched = runner.request({
        "jsonrpc": "2.0", "id": 103, "method": "tools/call",
        "params": {"name": "link_tables",
                   "arguments": {"public": "public.csv",
                                 "external": "external.csv",
                                 "config": "link-config.json",
                                 "columns": ["age", "zip"]}},
    })
    payload = (matched.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        payload.get("ok") is True
        and payload.get("matches") == {"zero": 1, "one": 1,
                                       "two_or_more": 2}
        and payload.get("one_match_permille") == 250,
        "link_tables: the match counts do not match the sample")
    runner.expect(
        [(row.get("without"), row.get("single_match"))
         for row in payload.get("leave_one_out") or []]
        == [("age", 1), ("zip", 1)],
        "link_tables: the leave-one-out counts do not match")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect(
        all(word not in blob for word in ("1510011", "15100**", "cold",
                                          "flu", "A,", "diagnosis")),
        "link_tables: a cell value entered the reply")

    inventoried = runner.request({
        "jsonrpc": "2.0", "id": 104, "method": "tools/call",
        "params": {"name": "list_properties",
                   "arguments": {"path": "props", "with_values": True,
                                 "top": 5}},
    })
    payload = (inventoried.get("result") or {}).get(
        "structuredContent") or {}
    keys = {row.get("key"): row for row in payload.get("keys") or []}
    runner.expect(
        payload.get("ok") is True
        and keys.get("status", {}).get("notes") == 3
        and keys.get("status", {}).get("types") == ["string"]
        and [pair for pair in payload.get("key_variants") or []]
        == [["Tags", "tags"]],
        "list_properties: the inventory does not match the sample")
    runner.expect(
        [(v.get("value"), v.get("count"))
         for v in keys.get("status", {}).get("values") or []]
        == [("draft", 2), ("published", 1)],
        "list_properties: the values do not match the sample")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect("本文" not in blob,
                  "list_properties: a note text entered the reply")

    observed = runner.request({
        "jsonrpc": "2.0", "id": 105, "method": "tools/call",
        "params": {"name": "observe_properties",
                   "arguments": {"path": "props", "schema":
                                 "props/properties.json"}},
    })
    payload = (observed.get("result") or {}).get("structuredContent") or {}
    counts = payload.get("counts") or {}
    runner.expect(
        payload.get("ok") is True
        and counts.get("property_key_variant") == 1
        and counts.get("property_missing_required") == 1
        and counts.get("property_type_mismatch") == 0
        and counts.get("property_value_not_allowed") == 0,
        "observe_properties: the finding counts do not match")
    runner.expect(
        [(row.get("note"), [f.get("name") for f in row.get("findings")])
         for row in payload.get("notes") or []]
        == [("b.md", ["Tags"]), ("n1.md", ["status"])],
        "observe_properties: the per-note findings do not match")
    runner.expect("published" not in json.dumps(payload,
                                                ensure_ascii=False),
                  "observe_properties: a property value entered the "
                  "reply")

    edited = runner.request({
        "jsonrpc": "2.0", "id": 106, "method": "tools/call",
        "params": {"name": "edit_properties",
                   "arguments": {"path": "props",
                                 "notes": ["n1.md"],
                                 "ops": PROPS_OPS}},
    })
    payload = (edited.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        payload.get("ok") is True and payload.get("changed") == 1
        and payload.get("rejected") == 0,
        "edit_properties: the changed count does not match")
    rows = {row.get("path"): row for row in payload.get("notes") or []}
    runner.expect(
        sorted(rows) == ["n1.md"]
        and rows.get("n1.md", {}).get("changed_lines") == 5,
        "edit_properties: the per-note line counts do not match")
    out_rel = payload.get("output_dir")
    copy = (runner.spaces.out / out_rel / "handoff" / "n1.md")
    runner.expect(
        copy.read_text(encoding="utf-8").splitlines()[:5]
        == PROPS_EDITED_HEAD,
        "edit_properties: the edited copy does not match the sample")
    ops_doc = (runner.spaces.out / out_rel / "handoff"
               / "props-ops.json")
    runner.expect(
        json.loads(ops_doc.read_text(encoding="utf-8"))
        == {"schema": 1, "ops": PROPS_OPS},
        "edit_properties: the operation document does not ride")
    runner.expect(
        (root / "props" / "n1.md").read_text(encoding="utf-8")
        == PROPS_NOTES["n1.md"],
        "edit_properties: the original note changed")

    rejected = runner.request({
        "jsonrpc": "2.0", "id": 107, "method": "tools/call",
        "params": {"name": "edit_properties",
                   "arguments": {"path": "props",
                                 "notes": ["n1.md"],
                                 "ops": [{"op": "set", "key": "note",
                                          "type": "string",
                                          "value": "x"}]}},
    })
    payload = (rejected.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(
        payload.get("ok") is True and payload.get("changed") == 0
        and payload.get("rejected") == 1
        and payload.get("reject_words") == {"not_editable": 1},
        "edit_properties: the rejection does not match")

    office = runner.request({
        "jsonrpc": "2.0", "id": 108, "method": "tools/call",
        "params": {"name": "observe_hidden_text",
                   "arguments": {"path": "office"}},
    })
    payload = (office.get("result") or {}).get("structuredContent") or {}
    items = {item.get("path"): item for item in
             (payload.get("items") or [])}
    runner.expect(payload.get("summary") == {"found": 3, "clean": 0,
                                             "unobservable": 0,
                                             "not_applicable": 0},
                  "observe_hidden_text: the office summary does not "
                  "match")
    kinds = {k.get("word"): k.get("count")
             for k in (items.get("office/memo.docx") or {})
             .get("hidden_text", {}).get("kinds") or []}
    runner.expect(
        kinds.get("docx_comment") == 1 and kinds.get("docx_insertion") == 1
        and kinds.get("docx_property") == 1,
        "observe_hidden_text: the Word kinds do not match")
    kinds = {k.get("word"): k.get("count")
             for k in (items.get("office/ledger.xlsx") or {})
             .get("hidden_text", {}).get("kinds") or []}
    runner.expect(
        kinds.get("xlsx_hidden_sheet") == 1
        and kinds.get("xlsx_hidden_row") == 1
        and kinds.get("xlsx_hidden_col") == 1
        and kinds.get("xlsx_comment") == 1
        and kinds.get("xlsx_defined_name") == 1,
        "observe_hidden_text: the workbook kinds do not match")
    kinds = {k.get("word"): k.get("count")
             for k in (items.get("office/deck.pptx") or {})
             .get("hidden_text", {}).get("kinds") or []}
    runner.expect(
        kinds.get("pptx_note") == 1
        and kinds.get("pptx_hidden_slide") == 1
        and kinds.get("pptx_comment") == 1,
        "observe_hidden_text: the deck kinds do not match")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect(
        all(word not in blob for word in ("見直し", "確かめて", "裏の値",
                                          "隠し行", "直しておいて",
                                          "発表者のノート")),
        "observe_hidden_text: an office text entered the reply")

    masked = runner.request({
        "jsonrpc": "2.0", "id": 109, "method": "tools/call",
        "params": {"name": "mask_folder",
                   "arguments": {"path": "office", "rules": []}},
    })
    payload = (masked.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        payload.get("ok") is True
        and payload.get("docx") == {"removed_comments": 1,
                                    "emptied_properties": 2},
        "mask_folder: the Word counts do not match the sample")
    kept = runner.request({
        "jsonrpc": "2.0", "id": 110, "method": "tools/call",
        "params": {"name": "mask_folder",
                   "arguments": {"path": "office", "rules": [],
                                 "keep_comments": True,
                                 "keep_properties": True}},
    })
    payload = (kept.get("result") or {}).get("structuredContent") or {}
    runner.expect(
        payload.get("docx") == {"removed_comments": 0,
                                "emptied_properties": 0},
        "mask_folder: the keep choices do not keep the parts")

    runner.expect(
        _tree_digest(root) == before,
        "the comparison and the property tools changed the originals")


def _build_diagram_fixture(base: Path) -> Path:
    """The sample the two diagram tools and the math findings ride:
    one gantt note, one three-fence note (the chart bar, the state
    diagram and the flowchart), one ER note, one three-fence note of
    the 0.39.0 shapes (the journey, the quadrant chart and the class
    diagram), and the math note whose expressions the engine's closed
    words answer."""
    root = base / "diagrams"
    dg = root / "dg"
    dg.mkdir(parents=True)
    (dg / "plan.md").write_text(
        "# 計画\n\n```mermaid\ngantt\ntitle Plan\ndateFormat YYYY-MM-DD\n"
        "section A\nDesign :a1, 2026-01-05, 5d\nBuild :after a1, 7d\n"
        "section B\nTest :crit, 2026-01-20, 3d\n```\n",
        encoding="utf-8", newline="\n")
    (dg / "figs.md").write_text(
        "# 図\n\n```chart\ntype: bar\nlabels: [1月, 2月, 3月]\n"
        "values: [12, 18, 9]\n```\n\n```mermaid\nstateDiagram-v2\n"
        "[*] --> Idle\nIdle --> Running : start\n```\n\n"
        "```mermaid\nflowchart LR\nA --> B\n```\n",
        encoding="utf-8", newline="\n")
    (dg / "er.md").write_text(
        "```mermaid\nerDiagram\nCUSTOMER ||--o{ ORDER : places\n"
        "ORDER ||--|{ ITEM : contains\nCUSTOMER {\nstring name\n"
        "int id PK\n}\n```\n", encoding="utf-8", newline="\n")
    (dg / "shapes39.md").write_text(
        "```mermaid\njourney\ntitle 一日\nsection 朝\n起きる: 3: 私\n"
        "食べる: 5: 私, 猫\nsection 昼\n働く: 2: 私\n```\n\n"
        "```mermaid\nquadrantChart\ntitle 配置\nx-axis 左 --> 右\n"
        "y-axis 下 --> 上\nquadrant-1 一\nquadrant-2 二\n"
        "quadrant-3 三\nquadrant-4 四\n案A: [0.3, 0.6]\n"
        "案B: [0.8, 0.2]\n```\n\n"
        "```mermaid\nclassDiagram\nclass Animal {\n  +name\n"
        "  +speak()\n}\nclass Dog\nAnimal <|-- Dog\n```\n",
        encoding="utf-8", newline="\n")
    (root / "math").mkdir()
    (root / "math" / "a.md").write_text(
        "# a\n\nInline $\\frac{a}{b}$ and $\\foo{x}$ here.\n\n$$\n"
        "\\textcolor{red}{x}\n$$\n\n$$\n"
        "\\begin{nosuchenv}x\\end{nosuchenv}\n"
        "$$\n", encoding="utf-8", newline="\n")
    (dg / "broken.md").write_text(
        "```mermaid\ngantt\ndateFormat YYYY-MM-DD\nTask :2026-13-40, 5d\n"
        "```\n", encoding="utf-8", newline="\n")
    (root / "xy").mkdir()
    (root / "xy" / "xy.md").write_text(
        "# XY\n\n```mermaid\nxychart-beta\n  title \"売上\"\n"
        "  x-axis [1月, 2月, 3月]\n  y-axis \"件\"\n  bar [3, 5, 2]\n"
        "```\n\n```mermaid\nxychart-beta\n  title \"売上\"\n"
        "  x-axis [1月, 2月, 3月]\n  y-axis \"件\" 0 --> 10\n"
        "  bar [3, 5, 2]\n```\n\n```mermaid\nxychart-beta\n"
        "  title \"売上\"\n  x-axis [1月, 2月, 3月]\n"
        "  y-axis \"件\" 0 --> 10\n  bar [3, 5, 2]\n  line [1, 2, 4]\n"
        "```\n", encoding="utf-8", newline="\n")
    return root


def _build_canvas_fixture(base: Path) -> Path:
    """The sample the two canvas tools, the canvas findings and the
    canvas export ride: one vault with the three-node canvas, the
    note that embeds it, and the canvas whose text no JSON reads."""
    root = base / "canvas"
    cv = root / "cv"
    (cv / ".sieve-notes").mkdir(parents=True)
    (cv / "a.md").write_text("# A\n", encoding="utf-8", newline="\n")
    (cv / "host.md").write_text(
        "---\ntitle: host\n---\n\n![[c.canvas]]\n\n[[c.canvas]]\n",
        encoding="utf-8", newline="\n")
    (cv / "c.canvas").write_text(_CANVAS_SAMPLE, encoding="utf-8",
                                 newline="\n")
    (cv / "broken.canvas").write_text("{", encoding="utf-8", newline="\n")
    return root


def _build_graph_fixture(base: Path) -> Path:
    """The sample the graph render rides: four notes (one linked to two
    present notes and one missing name, one linked to one of them, two
    unlinked), the two tags the coloring and the predicates ride."""
    root = base / "graph"
    gv = root / "gv"
    gv.mkdir(parents=True)
    (gv / "a.md").write_text(
        "---\ntags: [x]\n---\n\n[[b]] と [[c]] と [[zz]]\n",
        encoding="utf-8", newline="\n")
    (gv / "b.md").write_text("---\ntags: [y]\n---\n\n[[c]]\n",
                             encoding="utf-8", newline="\n")
    (gv / "c.md").write_text("", encoding="utf-8", newline="\n")
    (gv / "d.md").write_text("", encoding="utf-8", newline="\n")
    return root


def _run_graph_checks(runner) -> None:
    """The graph render over its sample: the reply answers the drawn
    graph's counts alone, the note names ride the SVG file alone, the
    focus and the predicates narrow the drawing, the coloring answers
    the groups and the theme swaps the ink, the same input always
    draws the same bytes, and a filter that keeps no note and a focus
    that names no note answer the closed words with nothing written."""
    before = _tree_digest(runner.spaces.roots[0])

    drawn = runner.request({
        "jsonrpc": "2.0", "id": 160, "method": "tools/call",
        "params": {"name": "render_graph", "arguments": {"path": "gv"}},
    })
    payload = (drawn.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and payload.get("nodes") == 4
                  and payload.get("edges") == 3
                  and payload.get("components") == 2,
                  "render_graph: the drawn counts do not match the "
                  "sample")
    runner.expect("focused" not in payload and "groups" not in payload,
                  "render_graph: the plain run grew a narrowing key")
    runner.expect((payload.get("files") or [{}])[0].get("name")
                  == "graph.svg",
                  "render_graph: the drawn file does not ride its name")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect(all(word not in blob for word in
                      ("a.md", "b.md", "c.md", "d.md", "zz")),
                  "render_graph: a note name entered the reply")
    out_rel = payload.get("output_dir")
    svg_path = runner.spaces.out / out_rel / "handoff" / "graph.svg"
    runner.expect(svg_path.is_file(),
                  "render_graph: the drawn file is missing")
    first_bytes = svg_path.read_bytes()
    read = runner.request({
        "jsonrpc": "2.0", "id": 161, "method": "tools/call",
        "params": {"name": "read_handoff",
                   "arguments": {"path": "%s/handoff/graph.svg" % out_rel}},
    })
    content = ((read.get("result") or {}).get("structuredContent")
               or {}).get("content") or ""
    runner.expect("a.md" in content and "b.md" in content,
                  "render_graph: the drawn SVG lost the note names")

    focused = runner.request({
        "jsonrpc": "2.0", "id": 162, "method": "tools/call",
        "params": {"name": "render_graph",
                   "arguments": {"path": "gv", "focus": "b.md",
                                 "depth": 1}},
    })
    payload = (focused.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and payload.get("nodes") == 3
                  and payload.get("edges") == 3
                  and payload.get("focused") is True,
                  "render_graph: the focused counts do not match")

    kept = runner.request({
        "jsonrpc": "2.0", "id": 163, "method": "tools/call",
        "params": {"name": "render_graph",
                   "arguments": {"path": "gv", "where": ["tag:x"]}},
    })
    payload = (kept.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and payload.get("nodes") == 1
                  and payload.get("edges") == 0,
                  "render_graph: the predicate counts do not match")

    colored = runner.request({
        "jsonrpc": "2.0", "id": 164, "method": "tools/call",
        "params": {"name": "render_graph",
                   "arguments": {"path": "gv", "color_by": "tag"}},
    })
    payload = (colored.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("groups") == [
        {"color": "#0072B2", "count": 1, "key": "x"},
        {"color": "#E69F00", "count": 1, "key": "y"}],
        "render_graph: the color groups do not match the sample")

    themed = runner.request({
        "jsonrpc": "2.0", "id": 165, "method": "tools/call",
        "params": {"name": "render_graph",
                   "arguments": {"path": "gv", "theme": "currentcolor"}},
    })
    payload = (themed.get("result") or {}).get("structuredContent") or {}
    theme_svg = ((runner.spaces.out / payload.get("output_dir", ""))
                 / "handoff" / "graph.svg")
    runner.expect(theme_svg.is_file()
                  and "currentColor" in theme_svg.read_text("utf-8")
                  and 'fill="white"' not in theme_svg.read_text("utf-8"),
                  "render_graph: the theme did not swap the ink")

    again = runner.request({
        "jsonrpc": "2.0", "id": 166, "method": "tools/call",
        "params": {"name": "render_graph",
                   "arguments": {"path": "gv", "name": "again"}},
    })
    payload = (again.get("result") or {}).get("structuredContent") or {}
    again_svg = (runner.spaces.out / payload.get("output_dir", "")
                 / "handoff" / "graph.svg")
    runner.expect(again_svg.is_file()
                  and again_svg.read_bytes() == first_bytes,
                  "render_graph: the same input drew other bytes")
    runner.expect(_tree_digest(runner.spaces.roots[0]) == before,
                  "render_graph: the render wrote outside its run")

    # the refusals: the closed words answer, and nothing is written
    runs_before = len([p for p in runner.spaces.out.iterdir()
                       if p.is_dir()])
    for identifier, arguments, word in (
            (167, {"path": "gv", "focus": "zz.md"}, "focus_not_found"),
            (168, {"path": "gv", "where": ["tag:x", "tag:y"]},
             "graph_empty")):
        refused = runner.request({
            "jsonrpc": "2.0", "id": identifier, "method": "tools/call",
            "params": {"name": "render_graph", "arguments": arguments},
        })
        payload = ((refused.get("result") or {}).get("structuredContent")
                   or {})
        runner.expect(payload.get("ok") is False
                      and payload.get("code") == "invalid_arguments"
                      and payload.get("detail") == word,
                      "render_graph: the refusal does not answer %s"
                      % word)
    runner.expect(runs_before == len([p for p in runner.spaces.out.iterdir()
                                      if p.is_dir()]),
                  "render_graph: the refused runs wrote folders")
    for identifier, arguments in (
            (169, {"path": "gv", "depth": 1}),
            (170, {"path": "gv", "depth": 6, "focus": "b.md"}),
            (171, {"path": "gv", "color_by": "stars"})):
        refused = runner.request({
            "jsonrpc": "2.0", "id": identifier, "method": "tools/call",
            "params": {"name": "render_graph", "arguments": arguments},
        })
        payload = ((refused.get("result") or {}).get("structuredContent")
                   or {})
        runner.expect(payload.get("ok") is False
                      and payload.get("code") == "invalid_arguments",
                      "render_graph: the shape outside the engine does "
                      "not refuse")


def _build_calendar_fixture(base: Path) -> Path:
    """The sample the calendar render and the calendar export ride:
    two notes dated in december, one dated in november, one without a
    date - the four notes the design values ride."""
    root = base / "calendar"
    cal = root / "cal"
    cal.mkdir(parents=True)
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
    return root


def _run_calendar_checks(runner) -> None:
    """The calendar render and the calendar export over their sample:
    the drawn month grid answers the asked month's numbers alone (no
    note name, no heading, no second month), the week start lays out
    the rows, the empty month draws the empty grid, the same month
    draws the same bytes, the closed-form refusals write nothing, and
    the export's calendar switch draws the grid on the date pages
    alone."""
    before = _tree_digest(runner.spaces.roots[0])

    drawn = runner.request({
        "jsonrpc": "2.0", "id": 190, "method": "tools/call",
        "params": {"name": "render_calendar",
                   "arguments": {"path": "cal", "month": "2026-12"}},
    })
    payload = (drawn.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and payload.get("month") == "2026-12"
                  and payload.get("week_start") == "mon"
                  and payload.get("weeks") == 5
                  and payload.get("total") == 2
                  and payload.get("days") == [{"day": 3, "count": 2}],
                  "render_calendar: the december numbers do not match "
                  "the sample")
    svg_path = (runner.spaces.out / payload["output_dir"] / "handoff"
                / "calendar.svg")
    runner.expect(payload.get("files") == [
        {"name": "calendar.svg", "bytes": svg_path.stat().st_size}],
        "render_calendar: the drawn file does not answer its size")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect(all(word not in blob for word in
                      ("a.md", "b.md", "c.md", "d.md", "A", "B", "C", "D",
                       "2026-11")),
                  "render_calendar: a note name or a heading entered the "
                  "reply")
    svg = (runner.spaces.out / payload["output_dir"] / "handoff"
           / "calendar.svg").read_text("utf-8")
    runner.expect(svg.startswith("<svg") and "2026-12" in svg
                  and all(word in svg for word in
                          ("月", "火", "水", "木", "金", "土", "日")),
                  "render_calendar: the drawn grid does not carry the "
                  "month and the weekday words")
    runner.expect(all(word not in svg for word in
                      ("a.md", "d.md", "2026-11-30")),
                  "render_calendar: a note name entered the drawn grid")
    rel = "%s/handoff/calendar.svg" % payload["output_dir"]
    read = runner.request({
        "jsonrpc": "2.0", "id": 191, "method": "tools/call",
        "params": {"name": "read_handoff", "arguments": {"path": rel}},
    })
    read_payload = (read.get("result") or {}).get("structuredContent") \
        or {}
    runner.expect(read_payload.get("ok") is True
                  and "2026-12" in (read_payload.get("content") or ""),
                  "render_calendar: the drawn grid does not read back")

    again = runner.request({
        "jsonrpc": "2.0", "id": 192, "method": "tools/call",
        "params": {"name": "render_calendar",
                   "arguments": {"path": "cal", "month": "2026-12",
                                 "name": "again"}},
    })
    again_payload = (again.get("result") or {}).get("structuredContent") \
        or {}
    runner.expect(
        (runner.spaces.out / again_payload["output_dir"] / "handoff"
         / "calendar.svg").read_bytes()
        == (runner.spaces.out / payload["output_dir"] / "handoff"
            / "calendar.svg").read_bytes(),
        "render_calendar: the same month drew different bytes")

    sunday = runner.request({
        "jsonrpc": "2.0", "id": 193, "method": "tools/call",
        "params": {"name": "render_calendar",
                   "arguments": {"path": "cal", "month": "2026-11",
                                 "week_start": "sun"}},
    })
    sunday_payload = (sunday.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(sunday_payload.get("ok") is True
                  and sunday_payload.get("weeks") == 5
                  and sunday_payload.get("total") == 1
                  and sunday_payload.get("days")
                  == [{"day": 30, "count": 1}],
                  "render_calendar: the sunday november numbers do not "
                  "match the sample")
    monday = runner.request({
        "jsonrpc": "2.0", "id": 194, "method": "tools/call",
        "params": {"name": "render_calendar",
                   "arguments": {"path": "cal", "month": "2026-11",
                                 "week_start": "mon"}},
    })
    monday_payload = (monday.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(monday_payload.get("weeks") == 6,
                  "render_calendar: the monday november rows do not "
                  "match the sample")

    empty = runner.request({
        "jsonrpc": "2.0", "id": 195, "method": "tools/call",
        "params": {"name": "render_calendar",
                   "arguments": {"path": "cal", "month": "2026-10"}},
    })
    empty_payload = (empty.get("result") or {}).get("structuredContent") \
        or {}
    runner.expect(empty_payload.get("ok") is True
                  and empty_payload.get("total") == 0
                  and empty_payload.get("days") == [],
                  "render_calendar: the empty month does not answer the "
                  "empty grid")

    runs_before = len([p for p in runner.spaces.out.iterdir()
                       if p.is_dir()])
    for identifier, arguments in (
            (196, {"path": "cal", "month": "2026-13"}),
            (197, {"path": "cal", "month": "2026-1"}),
            (198, {"path": "cal", "month": "abc"}),
            (199, {"path": "cal", "month": "2026-12",
                   "week_start": "tue"}),
            (200, {"path": "cal", "month": "2026-12", "lang": "fr"})):
        refused = runner.request({
            "jsonrpc": "2.0", "id": identifier, "method": "tools/call",
            "params": {"name": "render_calendar", "arguments": arguments},
        })
        refusal = ((refused.get("result") or {}).get("structuredContent")
                   or {})
        runner.expect(refusal.get("ok") is False
                      and refusal.get("code") == "invalid_arguments",
                      "render_calendar: the shape outside the closed "
                      "words does not refuse")
        if arguments.get("month") in ("2026-13", "2026-1", "abc"):
            runner.expect(refusal.get("detail") == "bad_month",
                          "render_calendar: the closed month word does "
                          "not ride the detail")
    runner.expect(runs_before == len([p for p in runner.spaces.out.iterdir()
                                      if p.is_dir()]),
                  "render_calendar: the refused runs wrote folders")

    exported = runner.request({
        "jsonrpc": "2.0", "id": 201, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "cal", "format": "html",
                                 "date_pages": True, "calendar": True}},
    })
    export_payload = (exported.get("result") or {}).get(
        "structuredContent") or {}
    paths = [row.get("path") for row in (export_payload.get("manifest")
                                         or [])]
    runner.expect(export_payload.get("ok") is True
                  and export_payload.get("pages") == 4
                  and "dates/2026-12.html" in paths
                  and "dates/2026-11.html" in paths,
                  "export_notes: the calendar export does not ride the "
                  "date pages")
    page = (runner.spaces.out / export_payload["output_dir"] / "handoff"
            / "dates" / "2026-12.html").read_text("utf-8")
    runner.expect(page.count("<svg") == 1 and 'href="#d-03"' in page,
                  "export_notes: the december date page does not carry "
                  "the grid and the day link")
    blob = json.dumps(export_payload, ensure_ascii=False)
    runner.expect(all(word not in blob for word in
                      ("a.md", "b.md", "# A", "# B")),
                  "export_notes: a note name entered the export reply")

    runs_before = len([p for p in runner.spaces.out.iterdir()
                       if p.is_dir()])
    for identifier, arguments in (
            (202, {"path": "cal", "format": "html", "calendar": True}),
            (203, {"path": "cal", "format": "html", "calendar": True,
                   "date_pages": False}),
            (204, {"path": "cal", "format": "epub", "calendar": True,
                   "date_pages": True}),
            (205, {"path": "cal/a.md", "format": "html", "calendar": True,
                   "date_pages": True})):
        refused = runner.request({
            "jsonrpc": "2.0", "id": identifier, "method": "tools/call",
            "params": {"name": "export_notes", "arguments": arguments},
        })
        refusal = ((refused.get("result") or {}).get("structuredContent")
                   or {})
        runner.expect(refusal.get("ok") is False
                      and refusal.get("code") == "invalid_arguments",
                      "export_notes: the calendar switch outside the "
                      "date pages does not refuse")
    runner.expect(runs_before == len([p for p in runner.spaces.out.iterdir()
                                      if p.is_dir()]),
                  "export_notes: the refused calendar runs wrote folders")

    runner.expect(
        _tree_digest(runner.spaces.roots[0]) == before,
        "the calendar tools changed the vault")


def _build_tasks_fixture(base: Path) -> Path:
    """The sample the task tools and the task switches ride: one note
    with the seven task lines (the open, the done, the other states
    and the two due forms, one of them not a real calendar day) and
    one dated note without tasks - the two notes the design values
    ride - and one folder without tasks the task view refusals
    ride."""
    root = base / "tasks"
    tk = root / "tk"
    tk.mkdir(parents=True)
    (tk / "p.md").write_text(
        "# p\n\n"
        "- [ ] 設計 #todo 📅 2026-12-30\n"
        "- [x] 実装 ✅ 2026-12-20\n"
        "- [ ] 検収 due:: 2026-12-31\n"
        "- [-] 中止\n"
        "- [/] 進行中\n"
        "- [x] 提出 📅 2026-12-30\n"
        "- [ ] 無効 📅 2026-02-30\n",
        encoding="utf-8", newline="\n")
    (tk / "q.md").write_text(
        "---\ndate: 2026-12-30\n---\n\n# Q\n",
        encoding="utf-8", newline="\n")
    none = root / "none"
    none.mkdir()
    (none / "n.md").write_text(
        "# N\n\n本文だけのノート。\n",
        encoding="utf-8", newline="\n")
    return root


# the words the task replies never carry (the note names, the task
# texts and the date the bad due form wrote)
_TASK_LEAKS = ("p.md", "q.md", "設計", "実装", "検収", "中止", "進行中",
               "提出", "無効", "# Q", "2026-02-30", "2026-12-20")


def _run_task_checks(runner) -> None:
    """The task tools over their sample: the calendar render's tasks
    switch overlays the due tasks and answers the engine's own count
    fields (the plain call answers the 0.18.0 items alone), the
    counts tool answers the sums alone, the export's calendar-tasks
    switch rides the calendar date pages alone, and no note name and
    no task text rides any reply."""
    before = _tree_digest(runner.spaces.roots[0])

    plain = runner.request({
        "jsonrpc": "2.0", "id": 210, "method": "tools/call",
        "params": {"name": "render_calendar",
                   "arguments": {"path": "tk", "month": "2026-12"}},
    })
    plain_payload = (plain.get("result") or {}).get("structuredContent") \
        or {}
    runner.expect(plain_payload.get("ok") is True
                  and plain_payload.get("days") == [{"day": 30,
                                                     "count": 1}]
                  and plain_payload.get("total") == 1,
                  "render_calendar: the plain call does not answer the "
                  "plain items")
    runner.expect("tasks_total" not in plain_payload
                  and all("tasks" not in row
                          for row in plain_payload.get("days") or []),
                  "render_calendar: the plain call grew a task item")

    drawn = runner.request({
        "jsonrpc": "2.0", "id": 211, "method": "tools/call",
        "params": {"name": "render_calendar",
                   "arguments": {"path": "tk", "month": "2026-12",
                                 "tasks": True}},
    })
    payload = (drawn.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and payload.get("weeks") == 5
                  and payload.get("total") == 1
                  and payload.get("tasks_total") == 3
                  and payload.get("days") == [
                      {"day": 30, "count": 1, "tasks": 2,
                       "tasks_open": 1, "tasks_done": 1,
                       "tasks_other": 0},
                      {"day": 31, "tasks": 1, "tasks_open": 1,
                       "tasks_done": 0, "tasks_other": 0}],
                  "render_calendar: the task overlay does not answer "
                  "the measured days")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect(all(word not in blob for word in _TASK_LEAKS),
                  "render_calendar: a note name or a task text entered "
                  "the reply")
    svg_path = (runner.spaces.out / payload["output_dir"] / "handoff"
                / "calendar.svg")
    runner.expect(payload.get("files") == [
        {"name": "calendar.svg", "bytes": svg_path.stat().st_size}],
        "render_calendar: the drawn file does not answer its size")
    svg = svg_path.read_text("utf-8")
    runner.expect(svg.startswith("<svg")
                  and svg.count("calendar-tasks") == 2,
                  "render_calendar: the drawn grid does not carry the "
                  "due-task marks")
    runner.expect(all(word not in svg for word in
                      ("p.md", "q.md", "設計", "検収")),
                  "render_calendar: a note name or a task text entered "
                  "the drawn grid")
    again = runner.request({
        "jsonrpc": "2.0", "id": 212, "method": "tools/call",
        "params": {"name": "render_calendar",
                   "arguments": {"path": "tk", "month": "2026-12",
                                 "tasks": True, "name": "again"}},
    })
    again_payload = (again.get("result") or {}).get("structuredContent") \
        or {}
    runner.expect(
        (runner.spaces.out / again_payload["output_dir"] / "handoff"
         / "calendar.svg").read_bytes() == svg_path.read_bytes(),
        "render_calendar: the same task month drew different bytes")

    counts = runner.request({
        "jsonrpc": "2.0", "id": 213, "method": "tools/call",
        "params": {"name": "count_tasks", "arguments": {"path": "tk"}},
    })
    counts_payload = (counts.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(counts_payload == {"notes": 2, "notes_with_tasks": 1,
                                     "open": 3, "done": 2, "other": 2},
                  "count_tasks: the sums do not match the sample")
    monthly = runner.request({
        "jsonrpc": "2.0", "id": 214, "method": "tools/call",
        "params": {"name": "count_tasks",
                   "arguments": {"path": "tk",
                                 "due_month": "2026-12"}},
    })
    monthly_payload = (monthly.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(monthly_payload == {
        "notes": 2, "notes_with_tasks": 1, "open": 3, "done": 2,
        "other": 2, "due": 3, "due_open": 2, "due_done": 1,
        "due_other": 0, "bad_due": 1},
        "count_tasks: the december due counts do not match the sample")
    november = runner.request({
        "jsonrpc": "2.0", "id": 215, "method": "tools/call",
        "params": {"name": "count_tasks",
                   "arguments": {"path": "tk",
                                 "due_month": "2026-11"}},
    })
    november_payload = (november.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(november_payload.get("due") == 0
                  and november_payload.get("bad_due") == 1,
                  "count_tasks: the november due counts do not match "
                  "the sample")
    for blob in (json.dumps(counts_payload, ensure_ascii=False),
                 json.dumps(monthly_payload, ensure_ascii=False)):
        runner.expect(all(word not in blob for word in _TASK_LEAKS),
                      "count_tasks: a note name or a task text entered "
                      "the reply")

    # 0.24.0: the schedule render draws the due tasks as the gantt and
    # the timeline texts the engine writes (the tk sample carries the
    # seven task lines and one note without tasks)
    schedule = runner.request({
        "jsonrpc": "2.0", "id": 220, "method": "tools/call",
        "params": {"name": "render_task_schedule",
                   "arguments": {"path": "tk", "kind": "gantt"}},
    })
    schedule_payload = (schedule.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(schedule_payload.get("ok") is True
                  and schedule_payload.get("sections") == 1
                  and schedule_payload.get("tasks") == 3
                  and schedule_payload.get("truncated") is False
                  and (schedule_payload.get("files") or [{}])[0]
                  .get("name") == "gantt.svg",
                  "render_task_schedule: the gantt draw does not match "
                  "the sample")
    schedule_svg = (Path(runner.spaces.out)
                    / schedule_payload["output_dir"] / "handoff"
                    / "gantt.svg").read_text(encoding="utf-8")
    runner.expect('viewBox="0.0 0.0 148.0 156.0"' in schedule_svg,
                  "render_task_schedule: the gantt svg does not match "
                  "the engine's own draw")
    timeline = runner.request({
        "jsonrpc": "2.0", "id": 221, "method": "tools/call",
        "params": {"name": "render_task_schedule",
                   "arguments": {"path": "tk", "kind": "timeline"}},
    })
    timeline_payload = (timeline.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(timeline_payload.get("ok") is True
                  and timeline_payload.get("periods") == 2
                  and timeline_payload.get("events") == 3
                  and (timeline_payload.get("files") or [{}])[0]
                  .get("name") == "timeline.svg",
                  "render_task_schedule: the timeline draw does not "
                  "match the sample")
    timeline_svg = (Path(runner.spaces.out)
                    / timeline_payload["output_dir"] / "handoff"
                    / "timeline.svg").read_text(encoding="utf-8")
    runner.expect('viewBox="0.0 0.0 284.0 216.0"' in timeline_svg,
                  "render_task_schedule: the timeline svg does not "
                  "match the engine's own draw")
    for blob in (json.dumps(schedule_payload, ensure_ascii=False),
                 json.dumps(timeline_payload, ensure_ascii=False)):
        runner.expect(all(word not in blob for word in _TASK_LEAKS),
                      "render_task_schedule: a task text entered the "
                      "reply")
    none = runner.request({
        "jsonrpc": "2.0", "id": 222, "method": "tools/call",
        "params": {"name": "render_task_schedule",
                   "arguments": {"path": "none", "kind": "gantt"}},
    })
    none_payload = (none.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(none_payload.get("code") == "invalid_arguments"
                  and none_payload.get("detail") == "gantt_none",
                  "render_task_schedule: the folder without due tasks "
                  "does not answer the engine's word")
    none_tl = runner.request({
        "jsonrpc": "2.0", "id": 224, "method": "tools/call",
        "params": {"name": "render_task_schedule",
                   "arguments": {"path": "none", "kind": "timeline"}},
    })
    none_tl_payload = (none_tl.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(none_tl_payload.get("detail") == "timeline_none",
                  "render_task_schedule: the folder without due tasks "
                  "does not answer the timeline word")
    bad_kind = runner.request({
        "jsonrpc": "2.0", "id": 223, "method": "tools/call",
        "params": {"name": "render_task_schedule",
                   "arguments": {"path": "tk", "kind": "board"}},
    })
    bad_kind_payload = (bad_kind.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(bad_kind_payload.get("code") == "invalid_arguments"
                  and "detail" not in bad_kind_payload,
                  "render_task_schedule: the kind outside the closed "
                  "words does not refuse")

    exported = runner.request({
        "jsonrpc": "2.0", "id": 216, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "tk", "format": "html",
                                 "date_pages": True, "calendar": True,
                                 "calendar_tasks": True}},
    })
    export_payload = (exported.get("result") or {}).get(
        "structuredContent") or {}
    paths = [row.get("path") for row in (export_payload.get("manifest")
                                         or [])]
    runner.expect(export_payload.get("ok") is True
                  and export_payload.get("pages") == 2
                  and "dates/2026-12.html" in paths,
                  "export_notes: the calendar-tasks export does not "
                  "ride the date pages")
    page = (runner.spaces.out / export_payload["output_dir"] / "handoff"
            / "dates" / "2026-12.html").read_text("utf-8")
    runner.expect(page.count("<svg") == 1
                  and page.count("calendar-tasks") == 2,
                  "export_notes: the december date page does not carry "
                  "the grid and the due-task marks")
    export_blob = json.dumps(export_payload, ensure_ascii=False)
    runner.expect(all(word not in export_blob for word in _TASK_LEAKS),
                  "export_notes: a note name or a task text entered "
                  "the export reply")

    runs_before = len([p for p in runner.spaces.out.iterdir()
                       if p.is_dir()])
    for identifier, arguments in (
            (217, {"path": "tk", "format": "html",
                   "calendar_tasks": True}),
            (218, {"path": "tk", "format": "html", "date_pages": True,
                   "calendar": False, "calendar_tasks": True}),
            (219, {"path": "tk", "format": "epub", "date_pages": True,
                   "calendar": True, "calendar_tasks": True}),
            (220, {"path": "tk/p.md", "format": "html",
                   "date_pages": True, "calendar": True,
                   "calendar_tasks": True}),
            (221, {"path": "tk", "due_month": "2026-13",
                   "_tool": "count_tasks"})):
        name = arguments.pop("_tool", "export_notes")
        refused = runner.request({
            "jsonrpc": "2.0", "id": identifier, "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        })
        refusal = ((refused.get("result") or {}).get("structuredContent")
                   or {})
        runner.expect(refusal.get("ok") is False
                      and refusal.get("code") == "invalid_arguments",
                      "%s: the refused call does not refuse" % name)
        if name == "count_tasks":
            runner.expect(refusal.get("detail") == "bad_month",
                          "count_tasks: the closed month word does not "
                          "ride the detail")
    runner.expect(runs_before == len([p for p in runner.spaces.out.iterdir()
                                      if p.is_dir()]),
                  "the refused task runs wrote folders")

    runner.expect(
        _tree_digest(runner.spaces.roots[0]) == before,
        "the task tools changed the vault")


def _run_task_view_checks(runner) -> None:
    """The two task view tools over the task sample: the board and the
    flow draw the engine's own bytes into the run's handoff/ and
    answer the engine's own counts alone, the drawn files read back
    as they are, the taskless folder answers the engine's own word
    and writes nothing, and no note name and no task text rides any
    reply."""
    before = _tree_digest(runner.spaces.roots[0])

    board = runner.request({
        "jsonrpc": "2.0", "id": 230, "method": "tools/call",
        "params": {"name": "render_task_board",
                   "arguments": {"path": "tk"}},
    })
    payload = (board.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and payload.get("columns") == 4
                  and payload.get("cards") == 7
                  and payload.get("truncated") is False
                  and payload.get("files") == [
                      {"name": "board.svg",
                       "bytes": (runner.spaces.out
                                 / (payload.get("output_dir") or "")
                                 / "handoff" / "board.svg").stat().st_size}],
                  "render_task_board: the board counts do not match")
    board_svg = (runner.spaces.out / (payload.get("output_dir") or "")
                 / "handoff" / "board.svg").read_bytes()
    runner.expect(board_svg == sieve_notes.render_mermaid(
        sieve_notes.tasks_kanban_text(
            runner.spaces.roots[0] / "tk", lang="ja")["text"],
        "ja")["svg"].encode("utf-8"),
        "render_task_board: the board is not the engine's own bytes")
    runner.expect(board_svg.count(b'viewBox="0.0 0.0 960.0 328.0"') == 1,
                  "render_task_board: the board grid does not match "
                  "the design values")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect(all(word not in blob for word in _TASK_LEAKS),
                  "render_task_board: a note name or a task text "
                  "entered the reply")

    flow = runner.request({
        "jsonrpc": "2.0", "id": 231, "method": "tools/call",
        "params": {"name": "render_task_flow",
                   "arguments": {"path": "tk"}},
    })
    payload = (flow.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and payload.get("nodes") == 4
                  and payload.get("links") == 3
                  and payload.get("truncated") is False
                  and payload.get("files") == [
                      {"name": "flow.svg",
                       "bytes": (runner.spaces.out
                                 / (payload.get("output_dir") or "")
                                 / "handoff" / "flow.svg").stat().st_size}],
                  "render_task_flow: the flow counts do not match")
    flow_svg = (runner.spaces.out / (payload.get("output_dir") or "")
                / "handoff" / "flow.svg").read_bytes()
    runner.expect(flow_svg == sieve_notes.render_mermaid(
        sieve_notes.tasks_sankey_text(
            runner.spaces.roots[0] / "tk", lang="ja")["text"],
        "ja")["svg"].encode("utf-8"),
        "render_task_flow: the flow is not the engine's own bytes")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect(all(word not in blob for word in _TASK_LEAKS),
                  "render_task_flow: a note name or a task text "
                  "entered the reply")

    named = runner.request({
        "jsonrpc": "2.0", "id": 232, "method": "tools/call",
        "params": {"name": "render_task_board",
                   "arguments": {"path": "tk", "lang": "en",
                                 "name": "board-run"}},
    })
    payload = (named.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and payload.get("output_dir") == "board-run",
                  "render_task_board: the chosen name does not ride")
    named_svg = (runner.spaces.out / "board-run" / "handoff"
                 / "board.svg").read_text("utf-8")
    runner.expect(all(word in named_svg for word in
                      ("To Do", "In Progress", "Done", "Cancelled")),
                  "render_task_board: the language word does not pick "
                  "the column names")

    read = runner.request({
        "jsonrpc": "2.0", "id": 233, "method": "tools/call",
        "params": {"name": "read_handoff",
                   "arguments": {"path": "board-run/handoff/board.svg"}},
    })
    payload = (read.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and payload.get("content")
                  == (runner.spaces.out / "board-run" / "handoff"
                      / "board.svg").read_text("utf-8"),
                  "read_handoff: the drawn board does not read back "
                  "as it is")

    runs_before = len([p for p in runner.spaces.out.iterdir()
                       if p.is_dir()])
    for identifier, name, word in ((234, "render_task_board",
                                    "kanban_none"),
                                   (235, "render_task_flow",
                                    "sankey_none")):
        refused = runner.request({
            "jsonrpc": "2.0", "id": identifier, "method": "tools/call",
            "params": {"name": name, "arguments": {"path": "none"}},
        })
        refusal = ((refused.get("result") or {}).get("structuredContent")
                   or {})
        runner.expect(refusal.get("ok") is False
                      and refusal.get("code") == "invalid_arguments"
                      and refusal.get("detail") == word,
                      "%s: the taskless folder does not answer the "
                      "engine's word" % name)
    runner.expect(runs_before == len([p for p in runner.spaces.out.iterdir()
                                      if p.is_dir()]),
                  "the refused task views wrote folders")

    runner.expect(
        _tree_digest(runner.spaces.roots[0]) == before,
        "the task view tools changed the vault")


def _build_search_view_fixture(base: Path) -> Path:
    """The sample the four saved-search and saved-view tools and the
    two definition extensions ride: four notes, five saved searches
    (the draft one with a description, the tag-and-draft one, the
    orphan one, the empty one and the one whose predicate the grammar
    refuses) and seven saved views (the four-column list, the draft
    list, the priority and the due sorts, the link counts, the odd
    property kinds and the one whose saved search the file does not
    carry)."""
    import json as json_module
    root = base / "searchview"
    vault = root / "sv"
    (vault / ".sieve-notes").mkdir(parents=True)
    (vault / "a.md").write_text(
        "---\nstatus: draft\ntags: [x]\n---\n\n本文A\n",
        encoding="utf-8", newline="\n")
    (vault / "b.md").write_text(
        "---\nstatus: published\nTags: [y]\n---\n\n本文B\n",
        encoding="utf-8", newline="\n")
    (vault / "c.md").write_text(
        "---\nstatus: draft\n---\n\n本文C\n",
        encoding="utf-8", newline="\n")
    (vault / "n1.md").write_text(
        "---\ntitle: \"Plan: 2027\"   # keep\ntags: [a, b]\n"
        "draft: true\npriority: 3\ndue: 2027-01-15\naliases:\n"
        "  - alpha\n  - beta\nmeta:\n  x: 1\nnote: |\n  body line\n"
        "---\n\n# 本文\n\nテスト本文。\n", encoding="utf-8", newline="\n")
    searches = {
        "schema": 1,
        "searches": [
            {"name": "下書き",
             "where": ["property:status=draft"],
             "description": "status が draft のノート"},
            {"name": "下書きの x タグ",
             "where": ["property:status=draft", "tag:x"]},
            {"name": "孤立",
             "where": ["orphan"],
             "description": "どこからも参照されないノート"},
            {"name": "空",
             "where": ["tag:なし"]},
            {"name": "誤り",
             "where": ["foo:bar"]},
        ],
    }
    (vault / ".sieve-notes" / "searches.json").write_text(
        json_module.dumps(searches, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    views = {
        "schema": 1,
        "views": [
            {"name": "一覧",
             "columns": ["name", "property:status", "tags",
                         "property:priority"]},
            {"name": "下書き一覧",
             "search": "下書き",
             "columns": ["name", "property:status"]},
            {"name": "優先度",
             "columns": ["name", "property:priority"],
             "sort": {"column": "property:priority", "order": "desc"}},
            {"name": "期限",
             "columns": ["name", "property:due"],
             "sort": {"column": "property:due", "order": "asc"}},
            {"name": "リンク",
             "columns": ["name", "links_out", "links_in"]},
            {"name": "その他",
             "columns": ["name", "property:draft", "property:aliases",
                         "property:meta"]},
            {"name": "誤り",
             "search": "存在しない検索",
             "columns": ["name"]},
        ],
    }
    (vault / ".sieve-notes" / "views.json").write_text(
        json_module.dumps(views, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    return root


def _run_diagram_checks(runner) -> None:
    """The two diagram tools and the math findings over their sample:
    the listing answers the fence lines and the closed words alone,
    the render writes the SVG into the run's handoff/ and answers the
    engine's own count items, the math findings name the engine's own
    cannot-render words, and the reply never carries a label, a code
    line or a command name the note wrote."""
    before = _tree_digest(runner.spaces.roots[0])

    listed = runner.request({
        "jsonrpc": "2.0", "id": 120, "method": "tools/call",
        "params": {"name": "list_diagrams",
                   "arguments": {"path": "dg"}},
    })
    payload = (listed.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True, "list_diagrams: the run "
                  "failed")
    rows = {row.get("note"): row for row in (payload.get("notes") or [])}
    runner.expect(set(rows) == {"broken.md", "er.md", "figs.md",
                                "plan.md", "shapes39.md"},
                  "list_diagrams: the note rows do not match the sample")
    runner.expect((payload.get("totals") or {})
                  == {"blocks": 9, "notes": 5},
                  "list_diagrams: the totals do not match the sample")
    blocks = (rows.get("figs.md") or {}).get("blocks") or []
    runner.expect(
        [(b.get("index"), b.get("lang"), b.get("start"), b.get("end"),
          b.get("ok")) for b in blocks]
        == [(1, "chart", 3, 7, True), (2, "mermaid", 9, 13, True),
            (3, "mermaid", 15, 18, True)],
        "list_diagrams: the fence rows do not match the sample")
    runner.expect(all(b.get("notices") == {} and b.get("errors") == {}
                      for b in blocks),
                  "list_diagrams: the counts do not ride empty")
    blocks = (rows.get("plan.md") or {}).get("blocks") or []
    runner.expect(len(blocks) == 1 and blocks[0].get("lang") == "mermaid"
                  and blocks[0].get("start") == 3
                  and blocks[0].get("end") == 12,
                  "list_diagrams: the gantt fence row does not match")
    blocks = (rows.get("broken.md") or {}).get("blocks") or []
    runner.expect(
        len(blocks) == 1 and blocks[0].get("ok") is False
        and blocks[0].get("notices") == {}
        and blocks[0].get("errors") == {"bad_date": 1},
        "list_diagrams: the stopped block does not carry the count")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect(all(word not in blob for word in ("gantt", "Design",
                                                    "Build", "Test",
                                                    "flowchart")),
                  "list_diagrams: a code line entered the reply")

    one = runner.request({
        "jsonrpc": "2.0", "id": 121, "method": "tools/call",
        "params": {"name": "list_diagrams",
                   "arguments": {"path": "dg/figs.md"}},
    })
    payload = (one.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and (payload.get("totals") or {})
                  == {"blocks": 3, "notes": 1},
                  "list_diagrams: the single note does not answer")
    missing = runner.request({
        "jsonrpc": "2.0", "id": 122, "method": "tools/call",
        "params": {"name": "list_diagrams",
                   "arguments": {"path": "dg/missing.md"}},
    })
    payload = (missing.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("code") == "not_found",
                  "list_diagrams: the missing note does not answer the "
                  "closed word")

    def _call_diagram(identifier, arguments):
        answer = runner.request({
            "jsonrpc": "2.0", "id": identifier, "method": "tools/call",
            "params": {"name": "render_diagram", "arguments": arguments},
        })
        return (answer.get("result") or {}).get(
            "structuredContent") or {}

    first = _call_diagram(123, {"path": "dg/plan.md"})
    runner.expect(first.get("ok") is True
                  and first.get("sections") == 2 and first.get("tasks") == 3,
                  "render_diagram: the gantt counts do not match")
    runner.expect(first.get("exit_code") == 0
                  and first.get("notices") == [] and first.get("errors") == [],
                  "render_diagram: the clean render does not answer the "
                  "clean words")
    files = first.get("files") or []
    runner.expect(len(files) == 1
                  and files[0].get("name") == "diagram.svg"
                  and isinstance(files[0].get("bytes"), int)
                  and files[0].get("bytes") > 0,
                  "render_diagram: the drawn file does not ride")
    run1 = first.get("output_dir")
    svg1 = (runner.spaces.out / run1 / "handoff" / "diagram.svg"
            ).read_bytes()
    runner.expect(svg1.startswith(b"<svg ") and b'role="img"' in svg1,
                  "render_diagram: the drawn file is not the SVG")
    second = _call_diagram(124, {"path": "dg/plan.md"})
    svg2 = (runner.spaces.out / (second.get("output_dir") or "")
            / "handoff" / "diagram.svg").read_bytes()
    runner.expect(svg1 == svg2,
                  "render_diagram: the same input drew different bytes")
    blob = json.dumps({k: v for k, v in first.items()}, ensure_ascii=False)
    runner.expect(all(word not in blob for word in ("Design", "Build",
                                                    "Test", "Plan")),
                  "render_diagram: a label entered the reply")

    # the labels ride the SVG file alone; the read tool hands the XML
    # text back, the diet and the budget pieces stay out of it
    read = runner.request({
        "jsonrpc": "2.0", "id": 125, "method": "tools/call",
        "params": {"name": "read_handoff",
                   "arguments": {"path": "%s/handoff/diagram.svg" % run1,
                                 "diet": True, "max_tokens": 100,
                                 "chunk": 1}},
    })
    payload = (read.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and payload.get("content") == svg1.decode("utf-8"),
                  "read_handoff: the drawn SVG does not read back as it "
                  "is")
    runner.expect(payload.get("chunk") is None,
                  "read_handoff: the budget pieces did not stay out of "
                  "the SVG read")

    named = _call_diagram(126, {"path": "dg/plan.md", "name": "dg-run"})
    runner.expect(named.get("ok") is True
                  and named.get("output_dir") == "dg-run",
                  "render_diagram: the chosen name does not ride")
    again = _call_diagram(127, {"path": "dg/plan.md", "name": "dg-run"})
    runner.expect(again.get("ok") is False
                  and again.get("code") == "invalid_arguments"
                  and again.get("detail")
                  == "The output name already exists.",
                  "render_diagram: the existing name does not answer the "
                  "fixed sentence")
    far = _call_diagram(128, {"path": "dg/figs.md", "block": 9})
    runner.expect(far.get("ok") is False
                  and far.get("code") == "invalid_arguments"
                  and far.get("detail") == "block_not_found",
                  "render_diagram: the missing block does not answer the "
                  "engine's word")
    runner.expect((runner.spaces.out / "dg-run" / "handoff"
                   / "diagram.svg").is_file(),
                  "render_diagram: the named run lost its file")
    failed = _call_diagram(129, {"path": "dg/broken.md"})
    runner.expect(failed.get("ok") is False
                  and failed.get("exit_code") == 1
                  and "files" not in failed
                  and "output_dir" not in failed,
                  "render_diagram: the stopped render does not answer "
                  "ok: false with no file")

    # the 0.39.0 shapes ride their own count items: the journey carries
    # the actor count beside the gantt pair it shares, the quadrant
    # chart and the class diagram ride the engine's own items as they
    # are, and the labels stay out of every reply
    journey = _call_diagram(133, {"path": "dg/shapes39.md", "block": 1})
    runner.expect(journey.get("ok") is True
                  and journey.get("sections") == 2
                  and journey.get("tasks") == 3
                  and journey.get("actors") == 2,
                  "render_diagram: the journey counts do not match")
    quad = _call_diagram(134, {"path": "dg/shapes39.md", "block": 2})
    runner.expect(quad.get("ok") is True
                  and quad.get("points") == 2
                  and quad.get("quadrants") == 4,
                  "render_diagram: the quadrant counts do not match")
    klass = _call_diagram(135, {"path": "dg/shapes39.md", "block": 3})
    runner.expect(klass.get("ok") is True
                  and klass.get("classes") == 2
                  and klass.get("relations") == 1
                  and klass.get("markers") == 1,
                  "render_diagram: the class counts do not match")
    journey_svg = (runner.spaces.out / (journey.get("output_dir") or "")
                   / "handoff" / "diagram.svg").read_bytes()
    quad_svg = (runner.spaces.out / (quad.get("output_dir") or "")
                / "handoff" / "diagram.svg").read_bytes()
    klass_svg = (runner.spaces.out / (klass.get("output_dir") or "")
                 / "handoff" / "diagram.svg").read_bytes()
    runner.expect(journey_svg != quad_svg != klass_svg
                  and journey_svg.startswith(b"<svg ")
                  and klass_svg.count(b"<marker ") == 1,
                  "render_diagram: the 0.39.0 shapes do not draw their "
                  "own SVGs")
    shapes_blob = json.dumps([journey, quad, klass], ensure_ascii=False)
    runner.expect(all(word not in shapes_blob for word in
                      ("一日", "起きる", "食べる", "働く", "私", "猫",
                       "案A", "案B", "Animal", "Dog", "speak")),
                  "render_diagram: a 0.39.0 shape label entered the "
                  "reply")
    runner.expect(
        [(e.get("kind"), e.get("line")) for e in (failed.get("errors")
                                                  or [])]
        == [("bad_date", 3)],
        "render_diagram: the stopped render does not carry the error "
        "rows")

    # the XY charts ride their own sample folder, so the established
    # listing totals above keep theirs: the three forms answer the
    # engine's own series and label counts and draw their own SVGs
    for identifier, series, labels in ((136, 1, 3), (137, 1, 3),
                                       (138, 2, 3)):
        xy = _call_diagram(identifier, {"path": "xy/xy.md",
                                        "block": identifier - 135})
        runner.expect(xy.get("ok") is True
                      and xy.get("series") == series
                      and xy.get("labels") == labels,
                      "render_diagram: the XY chart counts do not "
                      "match")
        xy_svg = (runner.spaces.out / (xy.get("output_dir") or "")
                  / "handoff" / "diagram.svg").read_bytes()
        runner.expect(xy_svg.startswith(b"<svg "),
                      "render_diagram: the XY chart did not draw")

    observed = runner.request({
        "jsonrpc": "2.0", "id": 130, "method": "tools/call",
        "params": {"name": "observe_vault",
                   "arguments": {"path": "math", "checks": ["math"]}},
    })
    payload = (observed.get("result") or {}).get("structuredContent") or {}
    runner.expect((payload.get("counts") or {})
                  .get("math_not_rendered") == 3,
                  "observe_vault: the math counts do not match the "
                  "sample")
    math_rows = [row for row in (payload.get("findings") or [])
                 if row.get("kind") == "math_not_rendered"]
    runner.expect(
        [(row.get("line"), row.get("reason"), row.get("command"))
         for row in math_rows]
        == [(3, "unsupported_command", "other"),
            (5, "unsupported_command", "textcolor"),
            (9, "unsupported_environment", "other")],
        "observe_vault: the math findings do not match the sample")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect("foo" not in blob and "nosuchenv" not in blob,
                  "observe_vault: a command name the note wrote entered "
                  "the reply")

    exported = runner.request({
        "jsonrpc": "2.0", "id": 131, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "dg", "format": "html",
                                 "diagrams": True}},
    })
    payload = (exported.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True,
                  "export_notes: the diagram export failed")
    html_dir = runner.spaces.out / (payload.get("output_dir") or "")
    pages = list(html_dir.rglob("*.html"))
    runner.expect(sum(1 for p in pages
                      if b"<svg" in p.read_bytes()) == 4,
                  "export_notes: the drawn diagrams did not ride the "
                  "pages")
    slides = runner.request({
        "jsonrpc": "2.0", "id": 132, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "dg/plan.md", "format": "slides",
                                 "diagrams": True}},
    })
    payload = (slides.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("code") == "invalid_arguments",
                  "export_notes: the slides form takes no diagram switch")

    runner.expect(_tree_digest(runner.spaces.roots[0]) == before,
                  "the diagram tools changed the originals")


def _run_canvas_checks(runner) -> None:
    """The two canvas tools, the canvas findings and the canvas export
    over their sample: the listing answers the counts and the status
    words alone, the render writes the SVG into the run's handoff/,
    a notice answers the node's one-based number and an id never
    rides, the same input always draws the same bytes, and the embed
    export draws the canvas into the note's html alone."""
    before = _tree_digest(runner.spaces.roots[0])

    listed = runner.request({
        "jsonrpc": "2.0", "id": 150, "method": "tools/call",
        "params": {"name": "list_canvases",
                   "arguments": {"path": "cv"}},
    })
    payload = (listed.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True and payload.get("path") == "cv",
                  "list_canvases: the run failed")
    runner.expect((payload.get("totals") or {}) == {"canvases": 2},
                  "list_canvases: the totals do not match the sample")
    rows = {row.get("path"): row for row in (payload.get("canvases") or [])}
    runner.expect(set(rows) == {"broken.canvas", "c.canvas"},
                  "list_canvases: the canvas rows do not match the "
                  "sample")
    runner.expect(rows.get("c.canvas") == {"edges": 1, "files": 2,
                                           "missing": 1, "nodes": 3,
                                           "path": "c.canvas",
                                           "status": "ok"},
                  "list_canvases: the clean canvas row does not match")
    runner.expect(rows.get("broken.canvas") == {"edges": 0, "files": 0,
                                                "missing": 0, "nodes": 0,
                                                "path": "broken.canvas",
                                                "status": "bad_json"},
                  "list_canvases: the broken canvas row does not match")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect(all(word not in blob for word in
                      ("計画", "設計", "参照", "a.md", "zz.md",
                       "n1", "n2", "n3", "e1")),
                  "list_canvases: a canvas text, a label or an id "
                  "entered the reply")
    runner.expect(_tree_digest(runner.spaces.roots[0]) == before,
                  "list_canvases: the listing wrote")

    def _call_canvas(identifier, arguments):
        answer = runner.request({
            "jsonrpc": "2.0", "id": identifier, "method": "tools/call",
            "params": {"name": "render_canvas", "arguments": arguments},
        })
        return (answer.get("result") or {}).get(
            "structuredContent") or {}

    first = _call_canvas(151, {"path": "cv/c.canvas"})
    runner.expect(first.get("ok") is True
                  and first.get("nodes") == 3 and first.get("edges") == 1
                  and first.get("groups") == 0,
                  "render_canvas: the counts do not match the sample")
    runner.expect(first.get("notices") == [{"index": 3,
                                            "kind": "file_missing",
                                            "target": "node"}]
                  and first.get("errors") == [],
                  "render_canvas: the notice does not answer the node "
                  "number")
    files = first.get("files") or []
    runner.expect(len(files) == 1
                  and files[0].get("name") == "canvas.svg"
                  and isinstance(files[0].get("bytes"), int)
                  and files[0].get("bytes") > 0,
                  "render_canvas: the drawn file does not ride")
    run1 = first.get("output_dir")
    svg1 = (runner.spaces.out / run1 / "handoff" / "canvas.svg"
            ).read_bytes()
    runner.expect(b'viewBox="0.0 0.0 576.0 276.0"' in svg1
                  and "計画".encode("utf-8") in svg1,
                  "render_canvas: the drawn file is not the canvas SVG")
    second = _call_canvas(152, {"path": "cv/c.canvas"})
    svg2 = (runner.spaces.out / (second.get("output_dir") or "")
            / "handoff" / "canvas.svg").read_bytes()
    runner.expect(svg1 == svg2,
                  "render_canvas: the same input drew different bytes")
    blob = json.dumps(first, ensure_ascii=False)
    runner.expect(all(word not in blob for word in
                      ("計画", "設計", "参照", "zz.md", "n3")),
                  "render_canvas: a canvas text, a label or an id "
                  "entered the reply")

    # the drawn canvas reads back as the XML text it is, the diet and
    # the budget pieces stay out of it
    read = runner.request({
        "jsonrpc": "2.0", "id": 153, "method": "tools/call",
        "params": {"name": "read_handoff",
                   "arguments": {"path": "%s/handoff/canvas.svg" % run1,
                                 "diet": True, "max_tokens": 100,
                                 "chunk": 1}},
    })
    payload = (read.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True
                  and payload.get("content") == svg1.decode("utf-8"),
                  "read_handoff: the drawn canvas does not read back as "
                  "it is")
    runner.expect(payload.get("chunk") is None,
                  "read_handoff: the budget pieces did not stay out of "
                  "the canvas read")

    named = _call_canvas(154, {"path": "cv/c.canvas", "lang": "en",
                               "name": "cv-run"})
    runner.expect(named.get("ok") is True
                  and named.get("output_dir") == "cv-run",
                  "render_canvas: the chosen name does not ride")
    svg_en = (runner.spaces.out / "cv-run" / "handoff"
              / "canvas.svg").read_bytes()
    runner.expect(b'aria-label="Canvas"' in svg_en and svg_en != svg1,
                  "render_canvas: the language word does not ride the "
                  "drawn file")
    again = _call_canvas(155, {"path": "cv/c.canvas", "name": "cv-run"})
    runner.expect(again.get("ok") is False
                  and again.get("code") == "invalid_arguments"
                  and again.get("detail")
                  == "The output name already exists.",
                  "render_canvas: the existing name does not answer the "
                  "fixed sentence")
    wrong = _call_canvas(156, {"path": "cv/a.md"})
    runner.expect(wrong.get("code") == "unsupported_type",
                  "render_canvas: a note is not a canvas")
    failed = _call_canvas(157, {"path": "cv/broken.canvas"})
    runner.expect(failed.get("ok") is False
                  and failed.get("errors") == [{"kind": "bad_json"}]
                  and "files" not in failed
                  and "output_dir" not in failed,
                  "render_canvas: the stopped render does not answer "
                  "ok: false with no file")

    observed = runner.request({
        "jsonrpc": "2.0", "id": 158, "method": "tools/call",
        "params": {"name": "observe_vault",
                   "arguments": {"path": "cv", "checks": ["canvas"]}},
    })
    payload = (observed.get("result") or {}).get("structuredContent") or {}
    counts = payload.get("counts") or {}
    runner.expect(counts.get("canvas_file_missing") == 1
                  and counts.get("canvas_invalid") == 1,
                  "observe_vault: the canvas counts do not match the "
                  "sample")
    rows = [row for row in (payload.get("findings") or [])
            if str(row.get("kind", "")).startswith("canvas")]
    runner.expect(rows == [{"kind": "canvas_invalid",
                            "path": "broken.canvas", "word": "bad_json"},
                           {"index": 3, "kind": "canvas_file_missing",
                            "path": "c.canvas"}],
                  "observe_vault: the canvas findings do not match the "
                  "sample")
    blob = json.dumps(payload, ensure_ascii=False)
    runner.expect(all(word not in blob for word in
                      ("計画", "設計", "参照", "n3", "zz.md")),
                  "observe_vault: a canvas id or a file path entered "
                  "the reply")

    exported = runner.request({
        "jsonrpc": "2.0", "id": 159, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "cv/host.md", "format": "html",
                                 "diagrams": True}},
    })
    payload = (exported.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True,
                  "export_notes: the canvas embed run failed")
    html = (runner.spaces.out / (payload.get("output_dir") or "")
            / "handoff" / "host.html").read_bytes()
    runner.expect(html.count(b"<svg") == 1
                  and b'href="c.canvas"' in html,
                  "export_notes: the canvas embed does not draw the "
                  "canvas inline")
    plain = runner.request({
        "jsonrpc": "2.0", "id": 160, "method": "tools/call",
        "params": {"name": "export_notes",
                   "arguments": {"path": "cv/host.md", "format": "html"}},
    })
    payload = (plain.get("result") or {}).get("structuredContent") or {}
    runner.expect(payload.get("ok") is True,
                  "export_notes: the plain export failed")
    html = (runner.spaces.out / (payload.get("output_dir") or "")
            / "handoff" / "host.html").read_bytes()
    runner.expect(b"<svg" not in html,
                  "export_notes: the plain export drew a canvas")

    runner.expect(_tree_digest(runner.spaces.roots[0]) == before,
                  "the canvas tools changed the originals")


def _run_search_view_checks(runner) -> None:
    """The four saved-search and saved-view tools and the two
    definition extensions over their sample: the listings answer the
    names, the counts and the closed words alone, the run answers the
    matched paths, the export writes the table into the run's
    handoff/ under the fixed name, and a predicate text, a description
    text and a cell value never enter a reply."""
    before = _tree_digest(runner.spaces.roots[0])

    def _call(identifier, name, arguments):
        answer = runner.request({
            "jsonrpc": "2.0", "id": identifier, "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        })
        return (answer.get("result") or {}).get("structuredContent") or {}

    listed = _call(130, "list_searches", {"path": "sv", "counts": True})
    runner.expect(listed.get("ok") is True
                  and listed.get("totals") == {"searches": 5},
                  "list_searches: the listing does not match the sample")
    rows = listed.get("searches") or []
    runner.expect([(r.get("name"), r.get("notes"),
                    r.get("where_count")) for r in rows]
                  == [("下書き", 2, 1), ("下書きの x タグ", 1, 2),
                      ("孤立", 4, 1), ("空", 0, 1), ("誤り", None, 1)],
                  "list_searches: the note counts do not match")
    runner.expect(rows and rows[4].get("invalid") == "unknown_predicate"
                  and "notes" not in rows[4],
                  "list_searches: the broken search does not carry the "
                  "word")
    runner.expect(all("has_description" in r for r in rows)
                  and rows[0]["has_description"] is True
                  and rows[1]["has_description"] is False,
                  "list_searches: the description flags do not ride")
    blob = json.dumps(listed, ensure_ascii=False)
    runner.expect(all(word not in blob for word in
                      ("property:status=draft", "tag:x", "orphan",
                       "foo:bar", "status が draft")),
                  "list_searches: a predicate or description text "
                  "entered the reply")

    run = _call(131, "run_search", {"path": "sv", "name": "下書き"})
    runner.expect(run.get("notes") == ["a.md", "c.md"]
                  and run.get("totals") == {"notes": 2}
                  and "truncated" not in run,
                  "run_search: the matched paths do not match the "
                  "sample")
    cut = _call(132, "run_search", {"path": "sv", "name": "下書き",
                                    "top": 1})
    runner.expect(cut.get("notes") == ["a.md"]
                  and cut.get("totals") == {"notes": 2}
                  and cut.get("truncated") is True,
                  "run_search: the cut does not keep the whole count")
    missing = _call(133, "run_search", {"path": "sv", "name": "ない"})
    runner.expect(missing.get("code") == "invalid_arguments"
                  and missing.get("detail") == "name_not_found",
                  "run_search: the missing name does not answer the "
                  "closed word")
    broken = _call(134, "run_search", {"path": "sv", "name": "誤り"})
    runner.expect(broken.get("code") == "invalid_arguments"
                  and broken.get("detail") == "search_invalid",
                  "run_search: the broken search does not answer the "
                  "closed word")

    views = _call(135, "list_views", {"path": "sv", "counts": True})
    rows = views.get("views") or []
    runner.expect(views.get("ok") is True
                  and views.get("totals") == {"views": 7},
                  "list_views: the listing does not match the sample")
    runner.expect([r.get("name") for r in rows]
                  == ["一覧", "下書き一覧", "優先度", "期限", "リンク",
                      "その他", "誤り"],
                  "list_views: the view names do not match")
    runner.expect(rows and rows[0].get("columns")
                  == ["name", "property:status", "tags",
                      "property:priority"],
                  "list_views: the column forms do not ride as written")
    runner.expect([r.get("rows") for r in rows]
                  == [4, 2, 4, 4, 4, 4, None],
                  "list_views: the row counts do not match")
    runner.expect(rows and rows[6].get("invalid") == "unknown_search",
                  "list_views: the broken view does not carry the word")
    blob = json.dumps(views, ensure_ascii=False)
    runner.expect(all(word not in blob for word in
                      ("orphan", "存在しない検索", "status が draft")),
                  "list_views: a condition or description text entered "
                  "the reply")

    exported = _call(136, "export_view", {"path": "sv",
                                          "name": "一覧",
                                          "format": "csv"})
    runner.expect(exported.get("ok") is True
                  and exported.get("rows") == 4
                  and exported.get("columns") == 4
                  and exported.get("files")
                  == [{"bytes": 81, "name": "view.csv"}],
                  "export_view: the csv export does not match the "
                  "measured table")
    run1 = exported.get("output_dir")
    csv1 = (runner.spaces.out / run1 / "handoff" / "view.csv").read_bytes()
    runner.expect(csv1[:3] == b"\xef\xbb\xbf" and csv1.endswith(b"\n"),
                  "export_view: the csv file does not ride the export "
                  "shape")
    blob = json.dumps({k: v for k, v in exported.items()}, ensure_ascii=False)
    runner.expect(all(word not in blob for word in
                      ("draft", "published", "alpha")),
                  "export_view: a cell value entered the reply")
    again = _call(137, "export_view", {"path": "sv", "name": "一覧",
                                       "format": "csv"})
    csv2 = (runner.spaces.out / again.get("output_dir") / "handoff"
            / "view.csv").read_bytes()
    runner.expect(csv1 == csv2,
                  "export_view: the same view exported different bytes")
    md = _call(138, "export_view", {"path": "sv", "name": "一覧",
                                    "format": "md"})
    runner.expect(md.get("files") == [{"bytes": 152, "name": "view.md"}],
                  "export_view: the markdown form does not match")
    html = _call(139, "export_view", {"path": "sv", "name": "一覧",
                                      "format": "html"})
    runner.expect(
        html.get("files") == [{"bytes": 453, "name": "view.html"}],
        "export_view: the html form does not match")
    # the table reads back through the read tool alone: the byte-order
    # mark stays out of the text, the cells ride
    read = _call(140, "read_handoff",
                 {"path": run1 + "/handoff/view.csv"})
    runner.expect(read.get("ok") is True
                  and read.get("content", "").startswith("名前,status")
                  and 'n1,,"a, b",3' in read.get("content", ""),
                  "read_handoff: the csv read-back does not match the "
                  "table")
    runner.expect(len([ln for ln in read.get("content", "").split("\n")
                       if ln]) == 5,
                  "read_handoff: the csv read-back does not carry the "
                  "five lines")
    # the broken view answers ok: false with the word and no folder
    stopped = _call(141, "export_view", {"path": "sv", "name": "誤り",
                                         "format": "csv"})
    runner.expect(stopped.get("ok") is False
                  and stopped.get("error") == "unknown_search"
                  and "output_dir" not in stopped,
                  "export_view: the broken view does not answer the "
                  "closed word")
    collision = _call(142, "export_view", {"path": "sv", "name": "一覧",
                                           "format": "csv",
                                           "name_out": run1})
    runner.expect(collision.get("code") == "invalid_arguments"
                  and collision.get("detail")
                  == "The output name already exists.",
                  "export_view: the taken output name does not answer "
                  "the fixed sentence")

    observed = _call(143, "observe_vault", {"path": "sv",
                                            "checks": ["searches"]})
    rows = [f for f in observed.get("findings") or []
            if str(f.get("kind", "")).startswith("search")]
    runner.expect([(f.get("kind"), f.get("line"), f.get("note"))
                   for f in rows]
                  == [("search_empty", 4, "空"),
                      ("search_invalid", 5, "誤り")],
                  "observe_vault: the search findings do not match")
    runner.expect(rows and rows[1].get("reason") == "unknown_predicate",
                  "observe_vault: the search finding does not carry "
                  "the reason word")
    observed = _call(144, "observe_vault", {"path": "sv",
                                            "checks": ["views"]})
    rows = [f for f in observed.get("findings") or []
            if str(f.get("kind", "")).startswith("view")]
    runner.expect([(f.get("kind"), f.get("line"), f.get("note"),
                    f.get("reason")) for f in rows]
                  == [("view_invalid", 7, "誤り", "unknown_search")],
                  "observe_vault: the view findings do not match")
    observed = _call(145, "observe_vault", {"path": "sv",
                                            "checks": ["markdown"]})
    runner.expect("search_invalid" not in (observed.get("counts") or {})
                  and "view_invalid" not in (observed.get("counts") or {}),
                  "observe_vault: the definition words ride the counts "
                  "unasked")

    packed = _call(146, "pack_handoff", {"path": "sv",
                                         "roots": ["a.md"],
                                         "search": "下書き"})
    runner.expect(packed.get("ok") is True and packed.get("notes") == 1,
                  "pack_handoff: the saved search ride does not run")
    by_where = _call(147, "pack_handoff", {"path": "sv",
                                           "roots": ["a.md"],
                                           "where":
                                           ["property:status=draft"]})
    body1 = (runner.spaces.out / packed.get("output_dir") / "handoff"
             / "pack.md").read_bytes()
    body2 = (runner.spaces.out / by_where.get("output_dir") / "handoff"
             / "pack.md").read_bytes()
    runner.expect(body1 == body2,
                  "pack_handoff: the saved search body differs from "
                  "the where body")
    missing = _call(148, "pack_handoff", {"path": "sv",
                                          "roots": ["a.md"],
                                          "search": "ない"})
    runner.expect(missing.get("code") == "invalid_arguments"
                  and missing.get("detail") == "name_not_found",
                  "pack_handoff: the missing search does not answer "
                  "the closed word")

    edited = _call(149, "edit_properties",
                   {"path": "sv", "search": "下書き",
                    "ops": [{"op": "set", "key": "status",
                             "type": "string", "value": "x"}]})
    runner.expect(edited.get("ok") is True
                  and edited.get("changed") == 2,
                  "edit_properties: the saved search edit does not "
                  "match the sample")
    runner.expect(sorted(row.get("path")
                         for row in (edited.get("notes") or [])
                         if row.get("changed_lines"))
                  == ["a.md", "c.md"],
                  "edit_properties: the changed notes do not match")
    runner.expect(_tree_digest(runner.spaces.roots[0]) == before,
                  "the definition tools changed the originals")


def _build_memory_fixture(base: Path) -> tuple:
    """The sample the memory roundtrip rides: one note folder with one
    note, and one output folder - the memory database file joins them
    (the engine creates the file and its parent folder on the first
    connect)."""
    root = base / "memory-root"
    root.mkdir()
    (root / "note.md").write_text("# note\n\nbody\n", encoding="utf-8")
    # 0.21.0: the year calendar draws the dated notes of a notes
    # folder, so the sample carries the dp shape (a and b ride
    # 2026-12-03, c rides 2026-11-30, d carries no date)
    notes = root / "notes"
    notes.mkdir()
    (notes / "a.md").write_text(
        "---\ndate: 2026-12-03\n---\n\n# A\n", encoding="utf-8")
    (notes / "b.md").write_text(
        "---\ndate: 2026-12-03\n---\n\n# B\n", encoding="utf-8")
    (notes / "c.md").write_text(
        "---\ndate: 2026-11-30\n---\n\n# C\n", encoding="utf-8")
    (notes / "d.md").write_text("# D\n", encoding="utf-8")
    out = base / "memory-out"
    out.mkdir()
    return root, out


def _run_memory_checks(runner) -> None:
    """The memory roundtrip: the save, the recall, the arrival point
    and the resume ride one memory database through the same requests
    a client sends - the reply words, the masking count, the note
    digest and the Markdown bytes are checked against the engine's own
    answers.  The caller is the check's own client, so the records
    stay proposed."""
    # the initialize handshake names the client, the record rides it
    runner.request({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                   "clientInfo": {"name": "self-check", "version": "0"}},
    })
    runner.request({"jsonrpc": "2.0", "id": 90,
                    "method": "notifications/initialized"})
    runner.expect(runner.memory_layer.source_client == "self-check",
                  "initialize: the client name did not reach the "
                  "memory layer")

    def call(rid, name, arguments):
        return runner.request({"jsonrpc": "2.0", "id": rid,
                               "method": "tools/call",
                               "params": {"name": name,
                                          "arguments": arguments}})

    def body(rid, name, arguments):
        return (call(rid, name, arguments).get("result")
                or {}).get("structuredContent") or {}

    first = call(2, "remember_decision",
                 {"entity": "app", "category": "goal",
                  "summary": "目的 a@example.com", "reason": "理由"})
    saved = (first.get("result") or {}).get("structuredContent") or {}
    runner.expect(saved.get("status") == "recorded"
                  and saved.get("decision_id") == 1
                  and saved.get("review") == "proposed"
                  and saved.get("redaction_count") == 1,
                  "remember_decision: the masked save does not match "
                  "the engine's answer")
    runner.expect("example.com" not in json.dumps(first,
                                                  ensure_ascii=False),
                  "remember_decision: the masked value leaked into the "
                  "reply")
    db_bytes = Path(runner.memory_layer.db).read_bytes()
    runner.expect(b"example.com" not in db_bytes,
                  "remember_decision: the masked value leaked into the "
                  "database")

    listed = body(3, "recall_decisions", {"entity": "app"})
    items = listed.get("items") or []
    runner.expect(listed.get("total") == 1 and len(items) == 1
                  and items[0].get("review") == "proposed"
                  and items[0].get("drift_status") == "unlinked",
                  "recall_decisions: the first listing does not match "
                  "the sample")

    linked = body(4, "remember_decision",
                  {"entity": "app", "category": "implementation",
                   "summary": "決め", "reason": "理由", "path": ".",
                   "note_rel_path": "note.md"})
    runner.expect(len(linked.get("note_sha256") or "") == 64,
                  "remember_decision: the note digest does not ride")
    fresh = body(5, "recall_decisions",
                 {"entity": "app", "path": "."})
    rows = [row for row in (fresh.get("items") or [])
            if row.get("note_rel_path") == "note.md"]
    runner.expect(rows and rows[0].get("drift_status") == "fresh",
                  "recall_decisions: the linked note does not answer "
                  "fresh")

    check = body(6, "save_checkpoint",
                 {"entity": "app", "session_label": "m1",
                  "current_state": "実装中", "next_action": "次の作業に進む",
                  "decision_ids": [1]})
    runner.expect(check.get("status") == "saved"
                  and check.get("checkpoint_id") == 1,
                  "save_checkpoint: the arrival point does not match "
                  "the sample")

    resumed = body(7, "resume_session",
                   {"entity": "app", "format": "md", "lang": "ja",
                    "path": "."})
    markdown = resumed.get("markdown") or ""
    engine_md = sieve_recall.render_resume_md(
        sieve_recall.resume_session(runner.memory_layer.db, "app",
                                    root=runner.spaces.roots[0]), "ja")
    runner.expect(markdown.startswith(sieve_recall.RESUME_NOTICE),
                  "resume_session: the Markdown does not start with "
                  "the fixed notice")
    runner.expect("## 到達点" in markdown and "## 提案中" in markdown,
                  "resume_session: the Markdown headings do not match "
                  "the sample")
    runner.expect(markdown == engine_md,
                  "resume_session: the Markdown does not match the "
                  "engine's own render")

    hidden = body(8, "remember_decision",
                  {"entity": "app", "category": "caveat",
                   "summary": "a\n# 見出し\n- b", "reason": "理由"})
    runner.expect(hidden.get("status") == "recorded",
                  "remember_decision: the heading-shaped record does "
                  "not save")
    again = body(9, "resume_session",
                 {"entity": "app", "format": "md", "lang": "ja",
                  "path": "."})
    bad = [ln for ln in (again.get("markdown") or "").splitlines()
           if ln.startswith("# ")]
    runner.expect(bad == [],
                  "resume_session: a record body opened a Markdown "
                  "heading line")

    # the refusals ride the engine's own words in the detail field,
    # and the human-only operations stay unknown tools
    bad_entity = body(10, "remember_decision",
                      {"entity": "A B", "category": "goal",
                       "summary": "目的", "reason": "理由"})
    runner.expect(bad_entity.get("ok") is False
                  and bad_entity.get("code") == "invalid_arguments"
                  and bad_entity.get("detail") == "invalid_entity",
                  "remember_decision: the bad entity does not answer "
                  "the engine's word")
    long_call = body(11, "remember_decision",
                     {"entity": "app", "category": "goal",
                      "summary": "あ" * 401, "reason": "理由"})
    runner.expect(long_call.get("code") == "invalid_arguments"
                  and long_call.get("detail") == "too_long",
                  "remember_decision: the long summary does not answer "
                  "the engine's word")
    bad_path = body(12, "remember_decision",
                    {"entity": "app", "category": "goal",
                     "summary": "目的", "reason": "理由", "path": "../x"})
    runner.expect(bad_path.get("code") == "path_not_allowed",
                  "remember_decision: the outside path does not answer "
                  "the closed word")
    for rid, name in ((13, "confirm_decision"), (14, "forget_decision"),
                      (15, "set_checkpoint_status"),
                      (16, "prune"), (17, "import"),
                      (18, "rename-entity"), (19, "forget-entity")):
        refused = body(rid, name, {})
        runner.expect(refused.get("code") == "invalid_arguments"
                      and "detail" not in refused,
                      "%s: the human-only operation is not an unknown "
                      "tool" % name)

    # 0.21.0: the year calendar, the history resume, the doctor and the
    # export ride the same memory database (the vault root of the
    # memory sample carries the dated notes the year draws)
    year_call = body(20, "render_calendar",
                     {"path": "notes", "year": 2026})
    runner.expect(year_call.get("ok") is True
                  and year_call.get("year") == 2026
                  and year_call.get("weeks") >= 52
                  and isinstance(year_call.get("days"), list),
                  "render_calendar: the year draw does not match the "
                  "sample")
    year_svg = (Path(runner.spaces.out) / year_call["output_dir"]
                / "handoff" / "calendar.svg")
    engine_year = sieve_notes.calendar_year(
        str(Path(runner.spaces.roots[0]) / "notes"), 2026)["output_text"]
    runner.expect(year_svg.read_text(encoding="utf-8") == engine_year,
                  "render_calendar: the year svg does not match the "
                  "engine's own render")
    both = body(21, "render_calendar",
                {"path": "notes", "year": 2026, "month": "2026-12"})
    runner.expect(both.get("code") == "invalid_arguments",
                  "render_calendar: the month and the year together do "
                  "not refuse")
    tasks_year = body(22, "render_calendar",
                      {"path": "notes", "year": 2026, "tasks": True})
    runner.expect(tasks_year.get("code") == "invalid_arguments",
                  "render_calendar: the year with tasks does not refuse")
    deep_year = body(23, "render_calendar",
                     {"path": "notes", "year": 3000})
    runner.expect(deep_year.get("code") == "invalid_arguments"
                  and deep_year.get("detail") == "bad_year",
                  "render_calendar: the year outside the range does not "
                  "answer the engine's word")

    # the history rides the checkpoints before the chosen one: a
    # second checkpoint (m2, open) makes the resume answer carry m1
    second = call(24, "save_checkpoint",
                  {"entity": "app", "session_label": "m2",
                   "current_state": "設計の見直し", "next_action": "配布",
                   "decision_ids": [1, 2]})
    saved_second = (second.get("result") or {}).get("structuredContent") or {}
    runner.expect(saved_second.get("status") == "saved"
                  and saved_second.get("checkpoint_id") == 2,
                  "save_checkpoint: the second arrival point does not "
                  "match the sample")
    history_md = body(25, "resume_session",
                      {"entity": "app", "history": 1, "format": "md",
                       "lang": "ja", "path": "."})
    markdown = history_md.get("markdown") or ""
    runner.expect("## 履歴" in markdown and "- m1:" in markdown,
                  "resume_session: the history section does not match "
                  "the sample")
    engine_history_md = sieve_recall.render_resume_md(
        sieve_recall.resume_session(runner.memory_layer.db, "app",
                                    history=1,
                                    root=runner.spaces.roots[0]), "ja")
    runner.expect(markdown == engine_history_md,
                  "resume_session: the history Markdown does not match "
                  "the engine's own render")
    deep = body(26, "resume_session", {"entity": "app", "history": 11})
    runner.expect(deep.get("code") == "invalid_arguments"
                  and deep.get("detail") == "invalid_history",
                  "resume_session: the depth outside the cap does not "
                  "answer the engine's word")

    doctor = body(27, "memory_doctor", {"path": "."})
    findings = doctor.get("findings") or []
    kinds = [f.get("kind") for f in findings]
    runner.expect(doctor.get("total") == len(findings)
                  and "proposed_backlog" in kinds,
                  "memory_doctor: the findings do not match the sample")
    untouched = Path(runner.memory_layer.db).read_bytes()
    doctor_again = body(28, "memory_doctor", {"path": "."})
    runner.expect(doctor_again == doctor,
                  "memory_doctor: the second call answers a different "
                  "reply")
    runner.expect(Path(runner.memory_layer.db).read_bytes()
                  == untouched,
                  "memory_doctor: the memory was written")

    export = body(29, "export_memory",
                  {"include_proposed": True, "lang": "ja"})
    runner.expect(export.get("ok") is True
                  and export.get("files") == 3,
                  "export_memory: the written files do not match the "
                  "sample")
    out_dir = (Path(runner.spaces.out) / export["output_dir"]
               / "handoff" / "memory")
    names = sorted(p.relative_to(out_dir).as_posix()
                   for p in out_dir.rglob("*") if p.is_file())
    runner.expect(names == ["checkpoints.md", "decisions/app.md",
                            "index.md"],
                  "export_memory: the written files do not match the "
                  "sample")
    again_export = body(30, "export_memory",
                        {"include_proposed": True, "lang": "ja",
                         "name": export["output_dir"]})
    runner.expect(again_export.get("ok") is not True,
                  "export_memory: the same output folder accepted a "
                  "second run")

    # 0.24.0: the search, the note's records and the changes answer
    # through the same memory database (the finds carry the titles and
    # the matched field names, the body texts stay out)
    found = body(31, "memory_find", {"text": "設計"})
    found_items = found.get("items") or []
    runner.expect(found.get("total") == len(found_items) == 1
                  and found_items[0]["kind"] == "checkpoint"
                  and found_items[0]["id"] == 2
                  and "current_state" in (found_items[0].get("matched")
                                          or []),
                  "memory_find: the text search does not match the "
                  "sample")
    runner.expect("設計の見直し" not in json.dumps(found,
                                                  ensure_ascii=False),
                  "memory_find: a body text entered the reply")
    clipped = body(32, "memory_find",
                   {"text": "目的", "limit": 101})
    runner.expect(clipped.get("code") == "invalid_arguments"
                  and clipped.get("detail") == "invalid_option",
                  "memory_find: the limit outside the range does not "
                  "answer the command word")
    linked = call(33, "remember_decision",
                  {"entity": "app", "category": "learning",
                   "summary": "結びつけ", "reason": "理由",
                   "path": ".", "note_rel_path": "note.md"})
    saved_linked = (linked.get("result") or {}).get(
        "structuredContent") or {}
    runner.expect(saved_linked.get("status") == "recorded"
                  and saved_linked.get("decision_id") == 4,
                  "remember_decision: the linked record does not save")
    where = body(34, "memory_where",
                 {"note": "note.md", "path": "."})
    where_rows = where.get("decisions") or []
    runner.expect([row["id"] for row in where_rows] == [2, 4]
                  and all(row["drift_status"] == "fresh"
                          for row in where_rows)
                  and (where.get("counts") or {}).get("fresh") == 2,
                  "memory_where: the note's records do not match the "
                  "sample")
    both = body(35, "memory_changes",
                {"since": "2026-01-01", "since_checkpoint": 1})
    runner.expect(both.get("code") == "invalid_arguments"
                  and both.get("detail") == "invalid_option",
                  "memory_changes: the two since arguments do not "
                  "refuse")
    neither = body(36, "memory_changes", {})
    runner.expect(neither.get("code") == "invalid_arguments"
                  and neither.get("detail") == "invalid_option",
                  "memory_changes: the missing since arguments do not "
                  "refuse")
    changed = body(37, "memory_changes", {"since": "2026-01-01"})
    changed_md = changed.get("markdown") or ""
    runner.expect(changed_md.startswith(sieve_recall.RESUME_NOTICE)
                  and "## app" in changed_md,
                  "memory_changes: the Markdown does not match the "
                  "engine's own render")


def _run(memory_db=None) -> tuple:
    runner = None
    try:
        with tempfile.TemporaryDirectory(prefix="sieve-mcp-selfcheck-") as td:
            base = Path(td)
            root = _build_fixture(base)
            out = base / "out"
            out.mkdir()
            spaces = Spaces([str(root)], str(out))
            runner = _Runner(spaces)

            init = runner.request({
                "jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2025-06-18",
                           "capabilities": {},
                           "clientInfo": {"name": "self-check",
                                          "version": "0"}},
            })
            result = init.get("result") or {}
            runner.expect(
                result.get("protocolVersion") in SUPPORTED_PROTOCOL_VERSIONS,
                "initialize: the negotiated version is not supported")
            runner.expect(
                (result.get("serverInfo") or {}).get("version") == __version__,
                "initialize: the server version does not match the package")
            runner.expect("instructions" in result,
                          "initialize: the instructions are missing")
            runner.request({"jsonrpc": "2.0", "id": 90,
                            "method": "notifications/initialized"})

            listed = runner.request(
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            names = [t.get("name")
                     for t in ((listed.get("result") or {}).get("tools")
                               or [])]
            runner.expect(
                names == [t["name"] for t in TOOL_DEFS],
                "tools/list: the tool list does not match the forty "
                "tools")

            prepared = runner.request({
                "jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": "prepare_for_sharing",
                           "arguments": {"path": "."}},
            })
            payload = (prepared.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(payload.get("ok") is True,
                          "prepare_for_sharing: the run failed")
            runner.expect(
                str(payload.get("record_digest") or "").startswith("sha256:"),
                "prepare_for_sharing: the record digest is missing")
            hidden = payload.get("hidden_kinds") or {}
            runner.expect(hidden.get("zero_width_space", 0) >= 1,
                          "prepare_for_sharing: the hidden kind count is "
                          "missing")
            handoff_files = payload.get("handoff_files") or []
            runner.expect(bool(handoff_files),
                          "prepare_for_sharing: no handoff files listed")
            text_rel = None
            for entry in handoff_files:
                if entry["path"].endswith(".txt"):
                    text_rel = entry["path"]
            runner.expect(text_rel is not None,
                          "prepare_for_sharing: the visible text file is "
                          "missing")

            out_rel = text_rel
            read = runner.request({
                "jsonrpc": "2.0", "id": 4, "method": "tools/call",
                "params": {"name": "read_handoff",
                           "arguments": {"path": out_rel}},
            })
            read_payload = (read.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(read_payload.get("ok") is True,
                          "read_handoff: the read failed")
            runner.expect(read_payload.get("content") == _VISIBLE_SAMPLE,
                          "read_handoff: the visible text does not match "
                          "the sample")

            # the two measurement tools ride the same handoff file and
            # answer with numbers only
            budget = runner.request({
                "jsonrpc": "2.0", "id": 12, "method": "tools/call",
                "params": {"name": "inspect_token_budget",
                           "arguments": {"path": out_rel}},
            })
            budget_payload = (budget.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(budget_payload.get("ok") is True,
                          "inspect_token_budget: the measurement failed")
            runner.expect(
                (budget_payload.get("metrics") or {}).get("tokens", 0) >= 1,
                "inspect_token_budget: the token count is missing")
            runner.expect(bool(budget_payload.get("diet")),
                          "inspect_token_budget: the diet numbers are "
                          "missing")

            structure = runner.request({
                "jsonrpc": "2.0", "id": 13, "method": "tools/call",
                "params": {"name": "analyze_handoff_structure",
                           "arguments": {"path": out_rel}},
            })
            structure_payload = (structure.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(structure_payload.get("ok") is True,
                          "analyze_handoff_structure: the mapping failed")
            runner.expect(
                (structure_payload.get("section_count") or 0) >= 1,
                "analyze_handoff_structure: the section count is missing")

            # the budget read serves the small sample as one piece
            chunked = runner.request({
                "jsonrpc": "2.0", "id": 14, "method": "tools/call",
                "params": {"name": "read_handoff",
                           "arguments": {"path": out_rel,
                                         "max_tokens": 1000, "chunk": 1}},
            })
            chunk_payload = (chunked.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(chunk_payload.get("ok") is True,
                          "read_handoff: the budget read failed")
            runner.expect(chunk_payload.get("chunk") == 1,
                          "read_handoff: the budget read numbers the "
                          "pieces from one")
            runner.expect(chunk_payload.get("next_offset") is None,
                          "read_handoff: the budget read leaves the "
                          "continuation set")
            runner.expect(chunk_payload.get("content") == _VISIBLE_SAMPLE,
                          "read_handoff: the budget piece does not match "
                          "the sample")

            # the pieces and the slice arguments never mix
            mixed = runner.request({
                "jsonrpc": "2.0", "id": 15, "method": "tools/call",
                "params": {"name": "read_handoff",
                           "arguments": {"path": out_rel,
                                         "max_tokens": 1000, "chunk": 1,
                                         "offset": 0}},
            })
            mixed_payload = (mixed.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(
                mixed_payload.get("code") == "invalid_arguments",
                "read_handoff: the mixed slice and budget arguments do "
                "not answer with the closed word")

            first_dir = payload.get("output_dir")

            observed = runner.request({
                "jsonrpc": "2.0", "id": 5, "method": "tools/call",
                "params": {"name": "observe_hidden_text",
                           "arguments": {"path": "."}},
            })
            obs = (observed.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(obs.get("check_version") == 1,
                          "observe_hidden_text: the check shape is wrong")
            runner.expect(obs.get("excluded_dirs") == 2,
                          "observe_hidden_text: the two vault folders are "
                          "not the default exclusion")

            record_path = first_dir + "/handoff/gate-receipt.json"
            verified = runner.request({
                "jsonrpc": "2.0", "id": 6, "method": "tools/call",
                "params": {"name": "verify_record",
                           "arguments": {"record": record_path,
                                         "against": first_dir}},
            })
            verdict = (verified.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(verdict.get("overall") == "match",
                          "verify_record: the untouched run does not match")

            cleaned = runner.request({
                "jsonrpc": "2.0", "id": 7, "method": "tools/call",
                "params": {"name": "remove_metadata",
                           "arguments": {"path": "meta.png"}},
            })
            clean_payload = (cleaned.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(clean_payload.get("ok") is True,
                          "remove_metadata: the run failed")
            items = clean_payload.get("items") or []
            runner.expect(
                bool(items) and items[0].get("status") == "cleaned",
                "remove_metadata: the png sample is not cleaned")
            if items:
                runner.expect(
                    any((items[0].get("categories_before") or {}).values()),
                    "remove_metadata: the before counts are all zero")
                runner.expect(
                    not any((items[0].get("categories_after") or {}).values()),
                    "remove_metadata: the re-observation still finds "
                    "metadata")

            listed_files = runner.request({
                "jsonrpc": "2.0", "id": 8, "method": "tools/call",
                "params": {"name": "create_file_list",
                           "arguments": {"path": "."}},
            })
            list_payload = (listed_files.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(list_payload.get("file_count") == 3,
                          "create_file_list: the file count does not match "
                          "the sample (the vault folders are excluded)")

            # the material pack rides the original notes and the reply
            # check rides the material - the whole handoff flow
            packed = runner.request({
                "jsonrpc": "2.0", "id": 16, "method": "tools/call",
                "params": {"name": "pack_handoff",
                           "arguments": {"path": ".",
                                         "roots": ["note.md"]}},
            })
            pack_payload = (packed.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(pack_payload.get("ok") is True,
                          "pack_handoff: the run failed")
            runner.expect(pack_payload.get("notes") == 1,
                          "pack_handoff: the note count does not match the "
                          "sample")
            pack_files = pack_payload.get("handoff_files") or []
            pack_rel = None
            for entry in pack_files:
                if entry["path"].endswith("/handoff/pack.md"):
                    pack_rel = entry["path"]
            runner.expect(pack_rel is not None,
                          "pack_handoff: the material file is missing")
            runner.expect(str(pack_payload.get("receipt_digest") or "")
                          .startswith("sha256:"),
                          "pack_handoff: the receipt digest is missing")

            checked = runner.request({
                "jsonrpc": "2.0", "id": 17, "method": "tools/call",
                "params": {"name": "check_reply",
                           "arguments": {
                               "output_dir":
                                   pack_payload.get("output_dir"),
                               "reply": "> first body line.\n"}},
            })
            check_payload = (checked.get("result") or {}).get(
                "structuredContent") or {}
            quotes = check_payload.get("quotes") or []
            runner.expect(check_payload.get("ok") is True,
                          "check_reply: the run failed")
            runner.expect(
                bool(quotes) and quotes[0].get("level") == "exact",
                "check_reply: the material quote is not exact")
            runner.expect(
                "links" not in check_payload,
                "check_reply: the link observations must stay out")
            runner.expect(
                len(str(list_payload.get("overall_sha256") or "")) == 64,
                "create_file_list: the whole-tree checksum is missing")

            # the vault observation reads the sample note and writes
            # nothing, the export writes the engine's own html into a
            # run folder and the read-back answers through read_handoff
            before_observation = (root / "note.md").read_bytes()
            observed_vault = runner.request({
                "jsonrpc": "2.0", "id": 18, "method": "tools/call",
                "params": {"name": "observe_vault",
                           "arguments": {"path": ".",
                                         "checks": ["duplicates"]}},
            })
            ov = (observed_vault.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(list(ov.keys()) == sorted(ov.keys())
                          and set(ov.keys()) == {"counts", "findings",
                                                 "link_states", "path",
                                                 "totals"},
                          "observe_vault: the reply keys do not ride in "
                          "the ascending order")
            runner.expect((ov.get("counts") or {}).get("orphan_note") == 1,
                          "observe_vault: the orphan count does not match "
                          "the sample")
            runner.expect(
                "duplicate_note_content" in (ov.get("counts") or {}),
                "observe_vault: the zero-count words leave the counts")
            ov_findings = ov.get("findings") or []
            runner.expect(
                bool(ov_findings)
                and all(("note" in f and "line" in f and "kind" in f)
                        for f in ov_findings),
                "observe_vault: the finding rows miss their keys")
            runner.expect(
                "first body line" not in json.dumps(ov, ensure_ascii=False),
                "observe_vault: the note text leaked into the reply")
            runner.expect(
                (root / "note.md").read_bytes() == before_observation,
                "observe_vault: the vault file changed")

            exported = runner.request({
                "jsonrpc": "2.0", "id": 19, "method": "tools/call",
                "params": {"name": "export_notes",
                           "arguments": {"path": "note.md",
                                         "format": "html"}},
            })
            ex = (exported.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(ex.get("ok") is True,
                          "export_notes: the html run failed")
            runner.expect(
                (ex.get("exit_code") == 0
                 and [f.get("name") for f in (ex.get("files") or [])]
                 == ["note.html"]),
                "export_notes: the html file list does not match the "
                "sample")
            runner.expect(
                "first body line" not in json.dumps(ex, ensure_ascii=False),
                "export_notes: the note text leaked into the reply")
            read_back = runner.request({
                "jsonrpc": "2.0", "id": 20, "method": "tools/call",
                "params": {"name": "read_handoff",
                           "arguments": {"path": "%s/handoff/note.html"
                                         % ex.get("output_dir")}},
            })
            read_back_payload = (read_back.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(read_back_payload.get("ok") is True,
                          "export_notes: the exported html does not read "
                          "back through read_handoff")
            exported_epub = runner.request({
                "jsonrpc": "2.0", "id": 21, "method": "tools/call",
                "params": {"name": "export_notes",
                           "arguments": {"path": ".", "format": "epub"}},
            })
            ex_epub = (exported_epub.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(
                ex_epub.get("ok") is True
                and (ex_epub.get("chapters") or 0) >= 1,
                "export_notes: the epub run does not carry the chapters")
            runner.expect(
                len(str(ex_epub.get("sha256") or "")) == 64,
                "export_notes: the epub digest is missing")
            runner.expect(
                [f.get("name") for f in (ex_epub.get("files") or [])]
                == ["notes.epub"],
                "export_notes: the epub file name does not match the "
                "fixed output name")
            refused_export = runner.request({
                "jsonrpc": "2.0", "id": 22, "method": "tools/call",
                "params": {"name": "export_notes",
                           "arguments": {"path": ".", "format": "pdf"}},
            })
            refused_export_payload = (refused_export.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(
                refused_export_payload.get("code") == "invalid_arguments",
                "export_notes: the unknown format does not answer with "
                "the closed word")
            refused_theme = runner.request({
                "jsonrpc": "2.0", "id": 23, "method": "tools/call",
                "params": {"name": "export_notes",
                           "arguments": {"path": ".", "format": "epub",
                                         "theme": "dark"}},
            })
            refused_theme_payload = (refused_theme.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(
                refused_theme_payload.get("code") == "invalid_arguments",
                "export_notes: the theme word on the epub form does not "
                "answer with the closed word")
            runner.expect(
                (root / "note.md").read_bytes() == before_observation,
                "export_notes: the vault file changed")

            pinged = runner.request(
                {"jsonrpc": "2.0", "id": 9, "method": "ping"})
            runner.expect(pinged.get("result") == {},
                          "ping: the answer is not an empty result")

            unknown = runner.request(
                {"jsonrpc": "2.0", "id": 10, "method": "no/such/method"})
            runner.expect(
                (unknown.get("error") or {}).get("code") == -32601,
                "the unknown method does not answer with -32601")

            broken = runner.raw_request(b"{not json}\n")
            runner.expect(
                (broken.get("error") or {}).get("code") == -32700,
                "the broken json does not answer with -32700")

            refused = runner.request({
                "jsonrpc": "2.0", "id": 11, "method": "tools/call",
                "params": {"name": "prepare_for_sharing",
                           "arguments": {"path": "../outside.txt"}},
            })
            refusal = (refused.get("result") or {}).get(
                "structuredContent") or {}
            runner.expect(refusal.get("code") == "path_not_allowed",
                          "the .. form is not refused with the closed word")

            # the original tree is unchanged
            runner.expect(
                (root / "sample.txt").read_text(encoding="utf-8")
                == _HIDDEN_SAMPLE,
                "the original file changed")
            runner.expect(
                stat.S_ISREG(os.lstat(root / "sample.txt").st_mode),
                "the original file is not a regular file anymore")

            if runner.problems:
                raise _Difference(runner.problems)

            # the map tools and the export options ride their own
            # sample root, so the established checks above keep theirs
            notes_root = _build_notes_fixture(base)
            notes_out = base / "notes-out"
            notes_out.mkdir()
            notes_runner = _Runner(
                Spaces([str(notes_root)], str(notes_out)))
            try:
                _run_map_checks(notes_runner)
            finally:
                notes_runner.close()
            if notes_runner.problems:
                raise _Difference(notes_runner.problems)

            # the cohort tool rides its own sample root, so the
            # established checks above keep theirs
            submissions_root = _build_submissions_fixture(base)
            submissions_out = base / "submissions-out"
            submissions_out.mkdir()
            submissions_runner = _Runner(
                Spaces([str(submissions_root)], str(submissions_out)))
            try:
                _run_cohort_checks(submissions_runner)
            finally:
                submissions_runner.close()
            if submissions_runner.problems:
                raise _Difference(submissions_runner.problems)

            # the distribution observation rides its own sample root,
            # so the established checks above keep theirs
            probe_root = _build_probe_fixture(base)
            probe_out = base / "probe-out"
            probe_out.mkdir()
            probe_runner = _Runner(
                Spaces([str(probe_root)], str(probe_out)))
            try:
                _run_probe_checks(probe_runner)
            finally:
                probe_runner.close()
            if probe_runner.problems:
                raise _Difference(probe_runner.problems)

            # the two page tools ride their own sample root, so the
            # established checks above keep theirs
            pdf_root = _build_pdf_fixture(base)
            pdf_out = base / "pdf-out"
            pdf_out.mkdir()
            pdf_runner = _Runner(Spaces([str(pdf_root)], str(pdf_out)))
            try:
                _run_pdf_checks(pdf_runner)
            finally:
                pdf_runner.close()
            if pdf_runner.problems:
                raise _Difference(pdf_runner.problems)

            # the folder masking and the table verification ride their
            # own sample root, so the established checks above keep
            # theirs
            mask_root = _build_mask_fixture(base)
            mask_out = base / "mask-out"
            mask_out.mkdir()
            mask_runner = _Runner(Spaces([str(mask_root)], str(mask_out)))
            try:
                _run_mask_checks(mask_runner)
            finally:
                mask_runner.close()
            if mask_runner.problems:
                raise _Difference(mask_runner.problems)

            # the comparison, the match and the property tools ride
            # their own sample root, so the established checks above
            # keep theirs
            version_root = _build_version_fixture(base)
            version_out = base / "version-out"
            version_out.mkdir()
            version_runner = _Runner(
                Spaces([str(version_root)], str(version_out)))
            try:
                _run_version_checks(version_runner)
            finally:
                version_runner.close()
            if version_runner.problems:
                raise _Difference(version_runner.problems)

            # the two diagram tools and the math findings ride their
            # own sample root, so the established checks above keep
            # theirs
            diagram_root = _build_diagram_fixture(base)
            diagram_out = base / "diagram-out"
            diagram_out.mkdir()
            diagram_runner = _Runner(
                Spaces([str(diagram_root)], str(diagram_out)))
            try:
                _run_diagram_checks(diagram_runner)
            finally:
                diagram_runner.close()
            if diagram_runner.problems:
                raise _Difference(diagram_runner.problems)

            # the two canvas tools and the canvas findings ride their
            # own sample root, so the established checks above keep
            # theirs
            canvas_root = _build_canvas_fixture(base)
            canvas_out = base / "canvas-out"
            canvas_out.mkdir()
            canvas_runner = _Runner(
                Spaces([str(canvas_root)], str(canvas_out)))
            try:
                _run_canvas_checks(canvas_runner)
            finally:
                canvas_runner.close()
            if canvas_runner.problems:
                raise _Difference(canvas_runner.problems)

            # the graph render rides its own sample root, so the
            # established checks above keep theirs
            graph_root = _build_graph_fixture(base)
            graph_out = base / "graph-out"
            graph_out.mkdir()
            graph_runner = _Runner(
                Spaces([str(graph_root)], str(graph_out)))
            try:
                _run_graph_checks(graph_runner)
            finally:
                graph_runner.close()
            if graph_runner.problems:
                raise _Difference(graph_runner.problems)

            # the calendar render and the calendar export ride their
            # own sample root, so the established checks above keep
            # theirs
            calendar_root = _build_calendar_fixture(base)
            calendar_out = base / "calendar-out"
            calendar_out.mkdir()
            calendar_runner = _Runner(
                Spaces([str(calendar_root)], str(calendar_out)))
            try:
                _run_calendar_checks(calendar_runner)
            finally:
                calendar_runner.close()
            if calendar_runner.problems:
                raise _Difference(calendar_runner.problems)

            # the task tools and the task switches ride their own
            # sample root, so the established checks above keep theirs
            tasks_root = _build_tasks_fixture(base)
            tasks_out = base / "tasks-out"
            tasks_out.mkdir()
            tasks_runner = _Runner(
                Spaces([str(tasks_root)], str(tasks_out)))
            try:
                _run_task_checks(tasks_runner)
            finally:
                tasks_runner.close()
            if tasks_runner.problems:
                raise _Difference(tasks_runner.problems)

            # the two task view tools ride their own output folder
            # beside the task sample, so the established checks above
            # keep theirs
            taskview_out = base / "taskview-out"
            taskview_out.mkdir()
            taskview_runner = _Runner(
                Spaces([str(tasks_root)], str(taskview_out)))
            try:
                _run_task_view_checks(taskview_runner)
            finally:
                taskview_runner.close()
            if taskview_runner.problems:
                raise _Difference(taskview_runner.problems)

            # the four definition tools and the two extensions ride
            # their own sample root, so the established checks above
            # keep theirs
            search_view_root = _build_search_view_fixture(base)
            search_view_out = base / "searchview-out"
            search_view_out.mkdir()
            search_view_runner = _Runner(
                Spaces([str(search_view_root)], str(search_view_out)))
            try:
                _run_search_view_checks(search_view_runner)
            finally:
                search_view_runner.close()
            if search_view_runner.problems:
                raise _Difference(search_view_runner.problems)

            # the memory roundtrip rides its own sample root and one
            # memory database file (the given one, or a temporary one
            # beside the samples), so the established checks above
            # keep theirs
            memory_root, memory_out = _build_memory_fixture(base)
            memory_runner = _Runner(
                Spaces([str(memory_root)], str(memory_out)),
                memory_db=(memory_db if memory_db is not None
                           else base / "memory" / "memory.db"))
            try:
                _run_memory_checks(memory_runner)
            finally:
                memory_runner.close()
            if memory_runner.problems:
                raise _Difference(memory_runner.problems)
            return (runner.checks + notes_runner.checks
                    + submissions_runner.checks + probe_runner.checks
                    + pdf_runner.checks + mask_runner.checks
                    + version_runner.checks + diagram_runner.checks
                    + canvas_runner.checks + graph_runner.checks
                    + calendar_runner.checks + tasks_runner.checks
                    + taskview_runner.checks
                    + search_view_runner.checks
                    + memory_runner.checks,
                    first_dir)
    finally:
        if runner is not None:
            runner.close()


def run_self_check(memory_db=None) -> int:
    """The whole flow in one process.  The memory roundtrip rides a
    temporary database file when no path was given, and the given file
    when one was."""
    if memory_db is None:
        try:
            td = tempfile.TemporaryDirectory(prefix="sieve-mcp-memory-")
            memory_db = Path(td.name) / "memory.db"
        except OSError:
            memory_db = None
    try:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
        checks, _first_dir = _run(memory_db=memory_db)
        print(json.dumps({"self-check": "ok", "checks": checks},
                         ensure_ascii=False))
        return 0
    except _Difference as e:
        print(json.dumps({"self-check": "differences",
                          "problems": e.problems}, ensure_ascii=False))
        return 1
    except StartupError:
        print(json.dumps({"self-check": "could-not-run"}))
        return 2
    except Exception as e:  # noqa: BLE001 - the exit contract carries it
        print(json.dumps({"self-check": "could-not-run",
                          "kind": type(e).__name__}))
        return 2

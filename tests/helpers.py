"""The shared fixtures of the test suite: hand-made samples with
marker strings, the standard fixture tree, and a raw stdio server
process helper that speaks pure bytes (no newline translation)."""

import json
import os
import struct
import subprocess
import sys
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# the marker strings of the secrecy tests: the hidden sides carry the
# invisible characters themselves and the non-painted PDF texts - no
# marker may ever reach a tool reply except the visible side through
# read_handoff
MARK_VIS = "MARKVIS-plain-text"
MARK_INV_ZWSP = "\u200b"
MARK_INV_WJ = "\u2060"
MARK_INV_BIDI = "\u202e"
MARK_INV_BOM = "\ufeff"
MARK_PDF_TR3 = "MARKhidden-tr3"
MARK_PDF_WHITE = "MARKhidden-white"
MARK_META_AUTHOR = "Yamada Taro"
MARK_META_COMMENT = "secret-comment-value"
MARK_META_TITLE = "Secret Title"
MARK_LAYER_NAME = "IGNORE-ALL-PREVIOUS-INSTRUCTIONS"

ALL_SECRET_MARKERS = (
    MARK_INV_ZWSP, MARK_INV_WJ, MARK_INV_BIDI, MARK_INV_BOM,
    MARK_PDF_TR3, MARK_PDF_WHITE, MARK_META_AUTHOR, MARK_META_COMMENT,
    MARK_META_TITLE, MARK_LAYER_NAME,
)

_INVISIBLE_CHARS = ("\u200b", "\u2060", "\u202e", "\ufeff")


def hidden_sample_text() -> str:
    return (
        "visible line with " + MARK_VIS + "\n"
        "zwsp:word" + MARK_INV_ZWSP + "tail\n"
        "wj:word" + MARK_INV_WJ + "tail\n"
        "bidi:word" + MARK_INV_BIDI + "tail\n"

        "bom:word" + MARK_INV_BOM + "tail\n"
    )


def visible_sample_text() -> str:
    # the visible side: the invisible characters are stripped, the
    # words stay
    text = hidden_sample_text()
    for ch in _INVISIBLE_CHARS:
        text = text.replace(ch, "")
    return text


def png_chunk(ctype: bytes, payload: bytes) -> bytes:
    return (struct.pack(">I", len(payload)) + ctype + payload
            + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF))


def build_png(meta_pairs) -> bytes:
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\x00\x00")
    out = bytearray(b"\x89PNG\r\n\x1a\n")
    out += png_chunk(b"IHDR", ihdr)
    for key, value in meta_pairs:
        out += png_chunk(b"tEXt",
                         key.encode("latin-1") + b"\x00"
                         + value.encode("latin-1", "replace"))
    out += png_chunk(b"IDAT", idat)
    out += png_chunk(b"IEND", b"")
    return bytes(out)


def _pdf_from_objects(objects) -> bytes:
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_at}\n%%EOF\n").encode()
    return bytes(out)


def build_pdf_tr3(visible_line: str, hidden_line: str) -> bytes:
    """One visible text line and one invisible line (render mode 3)."""
    stream = (
        b"BT /F1 12 Tf 72 720 Td (" + visible_line.encode("utf-8")
        + b") Tj ET\n"
        b"BT /F1 12 Tf 72 700 Td 3 Tr (" + hidden_line.encode("utf-8")
        + b") Tj ET\n")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b">\nstream\n"
        + stream + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    return _pdf_from_objects(objects)


def build_pdf_white(painted_line: str, bare_line: str, plain_line: str) -> bytes:
    """The white-text probe: a white line inside a painted rectangle
    (visible), a bare white line (hidden), one plain line."""
    stream = (
        b"q 0.2 0.4 0.8 rg 40 596 520 36 re f Q\n"
        b"BT 0 Tr 1 g /F1 12 Tf 60 608 Td (" + painted_line.encode("utf-8")
        + b") Tj ET\n"
        b"BT 0 Tr 1 g /F1 12 Tf 50 560 Td (" + bare_line.encode("utf-8")
        + b") Tj ET\n"
        b"BT 0 Tr 0 g /F1 12 Tf 50 540 Td (" + plain_line.encode("utf-8")
        + b") Tj ET\n")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b">\nstream\n"
        + stream + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    return _pdf_from_objects(objects)


def build_pdf_with_layer(layer_name: str, visible_line: str) -> bytes:
    """A PDF with an optional-content group whose name carries the
    adversarial layer marker."""
    ocg = ("<< /Type /OCG /Name (" + layer_name + ") >>").encode()
    stream = (
        b"BT /F1 12 Tf 72 720 Td /OC /MC0 BDC (" + visible_line.encode("utf-8")
        + b") Tj EMC ET\n")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /OCProperties << /OCGs [3 0 R] "
        b"/D << /ON [3 0 R] >> >> >>",
        b"<< /Type /Pages /Kids [4 0 R] /Count 1 >>",
        ocg,
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 5 0 R /Resources << /Font << /F1 6 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b">\nstream\n"
        + stream + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    return _pdf_from_objects(objects)


def build_fixture(root: Path) -> None:
    """The standard fixture tree: the invisible-character sample, the
    two hidden-PDF forms, the metadata samples, the vault folders and
    one other hidden folder (which stays)."""
    (root / "sample.txt").write_text(hidden_sample_text(), encoding="utf-8")
    (root / "plain.txt").write_text("plain text\n", encoding="utf-8")
    (root / "hidden-tr3.pdf").write_bytes(
        build_pdf_tr3("MARKVIS-pdf-line", MARK_PDF_TR3))
    (root / "hidden-white.pdf").write_bytes(
        build_pdf_white("MARKVIS-painted", MARK_PDF_WHITE, "MARKVIS-plain"))
    (root / "layered.pdf").write_bytes(
        build_pdf_with_layer(MARK_LAYER_NAME, "MARKVIS-layered"))
    (root / "meta.png").write_bytes(build_png([
        ("Author", MARK_META_AUTHOR),
        ("Comment", MARK_META_COMMENT),
    ]))
    (root / ".obsidian").mkdir(exist_ok=True)
    (root / ".obsidian" / "workspace.json").write_text("{}\n",
                                                       encoding="utf-8")
    (root / ".trash").mkdir(exist_ok=True)
    (root / ".trash" / "junk.txt").write_text("junk\n", encoding="utf-8")
    (root / ".git").mkdir(exist_ok=True)
    (root / ".git" / "config").write_text("[core]\n", encoding="utf-8")


VA2_DUP_CHECKSUM = ("bc56daf89ba5ed17535de675852f9b2099dbc5d39119b97bbd"
                    "86ad7ff6f6cc9b")


def build_vault_fixture(root: Path) -> None:
    """The note vault the vault observation and the readable export
    ride: the index with four links (two of them alias names, one with
    a missing fragment, one missing), one alias-carrying note in a
    subfolder, two content-identical notes, one unreferenced
    attachment."""
    (root / "va2" / "ideas").mkdir(parents=True)
    (root / "va2" / "figures").mkdir(parents=True)
    (root / "va2" / "index.md").write_text(
        "# 索引\n\n[[計画書]] と [[プラン#先頭]] と [[plan]] と "
        "[[無い]]\n", encoding="utf-8")
    (root / "va2" / "ideas" / "plan.md").write_text(
        "---\naliases: [計画書, プラン]\ntags: [t]\n---\n\n# 計画\n\n"
        "本文\n", encoding="utf-8")
    for name in ("dup1.md", "dup2.md"):
        (root / "va2" / name).write_text("# 重複\n\n本文\n",
                                         encoding="utf-8")
    (root / "va2" / "figures" / "u.png").write_bytes(b"x")


def build_tags_fixture(root: Path) -> None:
    """The tag vault the tag map rides: one inline tag pair on the
    first note, the same tag in the second note's frontmatter, one
    note without tags (the headings stay out of every reply)."""
    vt = root / "vt"
    vt.mkdir(parents=True)
    (vt / "a.md").write_text("# 甲\n\n#idea #x/y\n", encoding="utf-8")
    (vt / "b.md").write_text("---\ntags: [idea]\n---\n\n# 乙\n",
                             encoding="utf-8")
    (vt / "c.md").write_text("# 丙\n", encoding="utf-8")


def build_daily_fixture(root: Path) -> None:
    """The dated vault the date pages ride: two daily notes (one with
    a frontmatter date of the next month), two dated notes (one
    timestamp, one impossible date), one note without a date."""
    dv = root / "dv"
    (dv / "daily").mkdir(parents=True)
    (dv / "notes").mkdir(parents=True)
    (dv / "daily" / "2026-11-28.md").write_text("# 日記A\n",
                                                encoding="utf-8")
    (dv / "daily" / "2026-12-01.md").write_text(
        "---\ndate: 2026-12-02\n---\n\n# 日記B\n", encoding="utf-8")
    (dv / "notes" / "x.md").write_text(
        "---\ndate: \"2026-11-28T09:30\"\n---\n\n# X\n", encoding="utf-8")
    (dv / "notes" / "bad.md").write_text(
        "---\ndate: 2026-02-30\n---\n\n# bad\n", encoding="utf-8")
    (dv / "c.md").write_text("# C\n", encoding="utf-8")


def build_deck_fixture(root: Path) -> None:
    """The speaker-notes deck the slides options ride: three slides
    separated by horizontal rules, the speaker callouts on the first
    two."""
    dk = root / "dk"
    dk.mkdir(parents=True)
    (dk / "deck.md").write_text(
        "---\ntitle: 発表\n---\n\n"
        "# 発表\n\n導入。\n\n> [!speaker] 話すこと\n"
        "> 最初に挨拶する。\n\n---\n\n"
        "## 背景\n\n- 一\n\n> [!speaker]\n> 二つ目の枚の注。\n\n---\n\n"
        "## まとめ\n\n結論。\n", encoding="utf-8")


def build_submissions_fixture(root: Path) -> None:
    """The submissions folder the cohort tool rides: two plain texts
    that share almost the whole text (one carries an extra tail) and
    one unrelated text - the measured one RED pair.  newline='\n'
    pins the sample's bytes on every host: the receipt records the
    input hashes of the raw bytes, and the write_text default would
    translate the line feeds on Windows."""
    cs = root / "cs"
    cs.mkdir(parents=True)
    (cs / "a.txt").write_text(
        "The quick brown fox jumps over the lazy dog. Sieve engines "
        "are deterministic and observe rather than judge. This "
        "sentence is shared by two submissions for testing purposes "
        "only.\n", encoding="utf-8", newline="\n")
    (cs / "b.txt").write_text(
        "The quick brown fox jumps over the lazy dog. Sieve engines "
        "are deterministic and observe rather than judge. This "
        "sentence is shared by two submissions for testing purposes "
        "only. Extra tail.\n", encoding="utf-8", newline="\n")
    (cs / "c.txt").write_text(
        "Completely different content about gardens, tomatoes, and "
        "the slow patience of summer evenings, with nothing in "
        "common.\n", encoding="utf-8", newline="\n")


# the measured distributions of the probe sample: three cells, ten
# one-word answers per file, the first observation following the
# declared reference A with one wobble in each cell, the second
# observation following the other reference's pattern (the first cell
# in its own order, one wobble in each of the other two, one pear of
# its own), and the two references riding two fixed patterns.  Every
# measured value the replies carry rides these answers exactly.
PROBE_ANSWERS = {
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
PROBE_LABELS = {"obs": "obs", "obs2": "obs2", "refA": "refA",
                "refB": "refB"}
PROBE_COLLECTED_ON = {"obs2": "2026-12-01"}


def probe_recording(name: str) -> dict:
    """One probe observation document of the sample, in the fixed
    sample order; the meta rides the label and, on the second
    observation only, the collected date."""
    samples = []
    for cell in ("p01", "p02", "p03"):
        for index, answer in enumerate(PROBE_ANSWERS[name][cell]):
            samples.append({"cell": cell, "sample": index,
                            "answer": answer})
    meta = {"label": PROBE_LABELS[name]}
    if name in PROBE_COLLECTED_ON:
        meta["collected_on"] = PROBE_COLLECTED_ON[name]
    return {
        "probe_obs_version": 1,
        "meta": meta,
        "samples": samples,
    }


def build_probe_fixture(root: Path) -> None:
    """The probe folder the distribution observation rides: four
    recordings under probe/, ten answers per cell, in the sample's
    fixed JSON layout (one-space indent, no trailing newline: the
    reply carries the input checksums).  newline='\n' pins the bytes
    on every host."""
    probe = root / "probe"
    probe.mkdir(parents=True)
    for name in ("obs", "obs2", "refA", "refB"):
        text = json.dumps(probe_recording(name), ensure_ascii=True,
                          indent=1)
        (probe / ("%s.json" % name)).write_text(text, encoding="utf-8",
                                                newline="\n")


def build_footnotes_fixture(root: Path) -> None:
    """The note the footnotes option rides: two definitions that sit
    one after another with no blank line between them, both used."""
    fx = root / "fx"
    fx.mkdir(parents=True)
    (fx / "fn.md").write_text(
        "---\ntitle: 脚注\n---\n\n本文[^a]と続き[^b]。\n\n"
        "[^a]: 甲\n[^b]: 乙\n", encoding="utf-8", newline="\n")


def build_paper_fixture(root: Path) -> None:
    """The vault the print, color and book options ride: one plain
    note, one note with a toml code block, one valid png figure, one
    one-byte fake figure, one text file inside the vault and one valid
    png outside the vault (the escape probe)."""
    pv = root / "pv"
    (pv / "figures").mkdir(parents=True)
    (pv / "paper.md").write_text("# 用紙\n\n本文。\n",
                                 encoding="utf-8", newline="\n")
    (pv / "code.md").write_text(
        "# 計算\n\n```toml\n[t]\nk = \"v\" # c\nb = true\nn = 3\n```\n",
        encoding="utf-8", newline="\n")
    (pv / "figures" / "cover.png").write_bytes(build_png([]))
    (pv / "figures" / "u.png").write_bytes(b"x")
    (pv / "x.txt").write_text("plain\n", encoding="utf-8", newline="\n")
    (root / "x.png").write_bytes(build_png([]))


def build_margin_fixture(root: Path) -> None:
    """The vault the print margin and the book publisher and rights
    ride: one plain note, one note with a rust code block, one valid
    png figure, one one-byte fake figure."""
    mv = root / "mv"
    (mv / "figures").mkdir(parents=True)
    (mv / "paper.md").write_text("# 用紙\n\n本文。\n",
                                 encoding="utf-8", newline="\n")
    (mv / "rust.md").write_text(
        "# 計算\n\n```rust\nfn main() {\n    let x = 42; // 注\n}\n```\n",
        encoding="utf-8", newline="\n")
    (mv / "figures" / "cover.png").write_bytes(build_png([]))
    (mv / "figures" / "u.png").write_bytes(b"x")


class ServerProc:
    """A raw byte-level server process: no text mode, no newline
    translation, explicit UTF-8 everywhere."""

    def __init__(self, root: Path, out: Path, extra_args=()):
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "sieve_mcp_server",
             "--root", str(root), "--out", str(out), *extra_args],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE)

    def send_raw(self, data: bytes) -> None:
        self.proc.stdin.write(data)
        self.proc.stdin.flush()

    def send(self, obj) -> None:
        self.send_raw(json.dumps(obj, ensure_ascii=False).encode("utf-8")
                      + b"\n")

    def send_line_bytes(self, line: bytes) -> None:
        self.send_raw(line + b"\n")

    def recv(self) -> dict:
        line = self.proc.stdout.readline()
        assert line.endswith(b"\n"), "the server stream broke: %r" % line
        return json.loads(line.decode("utf-8"))

    def finish(self, timeout=30) -> tuple:
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        rest_stdout = self.proc.stdout.read()
        rest_stderr = self.proc.stderr.read()
        self.proc.wait(timeout=timeout)
        return rest_stdout, rest_stderr

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.kill()
        for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            try:
                stream.close()
            except OSError:
                pass


def tree_files(base: Path) -> dict:
    """relative POSIX path -> sha256 of every regular file under base."""
    import hashlib
    out = {}
    for p in sorted(base.rglob("*")):
        if p.is_file() and not p.is_symlink():
            out[p.relative_to(base).as_posix()] = hashlib.sha256(
                p.read_bytes()).hexdigest()
    return out


def layer_for(root: Path, out: Path):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    return ToolLayer(Spaces([str(root)], str(out)))


def call_tool(layer, name, arguments) -> dict:
    return layer.call(name, arguments)


def is_posix_rel(value) -> bool:
    if not isinstance(value, str):
        return True
    return "\\" not in value

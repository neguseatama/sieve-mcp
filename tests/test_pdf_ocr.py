"""The 0.10.0 additions: the PDF page operations and the OS text
recognition.

The split, the merge and the rotate ride the engine's own naming and
rows over hand-made sample PDFs: one file per written range with the
pages' own widths, the written order, the written pages alone, the
engine's refusal words, and the same input repeating itself byte for
byte.  The OCR tool answers os_unsupported on the system without a
standard route and never writes anything; on the systems with a
standard route the recognition reads the sample's own characters from
an image-only PDF - the text stays in the output file and out of the
reply.  The originals keep their bytes."""

import json
import platform
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

from helpers import layer_for

IS_LINUX = platform.system() == "Linux"
IS_MACOS = platform.system() == "Darwin"
IS_WINDOWS = platform.system() == "Windows"

# the OCR sample: the image-only PDF's page carries these characters
# and nothing else (a hand-drawn block face, no text layer)
OCR_SAMPLE_TEXT = "SIEVE 2026"
OCR_STEM = "ocr-sample"


# --- the hand-made samples ----------------------------------------------

def _make_pdf(path: Path, widths, height=200) -> None:
    """A blank-page PDF: one page per written width (points), no dates,
    no document id - the bytes never carry a clock."""
    bodies = []
    count = len(widths)
    kids = " ".join("%d 0 R" % i for i in range(3, 3 + count))
    bodies.append("<< /Type /Catalog /Pages 2 0 R >>")
    bodies.append("<< /Type /Pages /Kids [%s] /Count %d >>"
                  % (kids, count))
    for width in widths:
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
    path.write_bytes(bytes(out))


# the 5x7 block face of the sample characters (1 = ink)
_GLYPHS = {
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "6": ("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}
_CELL = 18          # one grid cell of the block face, in pixels
_BOLD = 2           # every ink cell grows to a 2x2 block
_GAP = 20           # the space between two characters, in pixels
_PAGE_W, _PAGE_H = 1275, 1650   # the sample page at 150 dpi


def _glyph_pixels(text):
    """The sample text as one RGB pixel buffer (white ground, black
    ink), rendered from the block face with the fixed cell and gap."""
    cell, gap = _CELL, _GAP
    advances = []
    for ch in text:
        glyph = _GLYPHS[ch]
        width = len(glyph[0]) * cell + (_BOLD - 1) * cell
        advances.append(width if ch != " " else width // 2)
    total = sum(advances) + gap * (len(text) - 1)
    x0 = (_PAGE_W - total) // 2
    height = 7 * cell + (_BOLD - 1) * cell
    y0 = (_PAGE_H - height) // 2
    rows = [[255] * (_PAGE_W * 3) for _ in range(_PAGE_H)]
    x = x0
    for ch, advance in zip(text, advances):
        glyph = _GLYPHS[ch]
        for gy, line in enumerate(glyph):
            for gx, bit in enumerate(line):
                if bit != "1":
                    continue
                for dy in range(_BOLD):
                    for dx in range(_BOLD):
                        px = x + gx * cell + dx * cell
                        py = y0 + gy * cell + dy * cell
                        for wy in range(cell):
                            row = rows[py + wy]
                            for wx in range(cell):
                                base = (px + wx) * 3
                                row[base] = 0
                                row[base + 1] = 0
                                row[base + 2] = 0
        x += advance + gap
    return rows


def _png_bytes_of(rows) -> bytes:
    """The pixel buffer as one RGB png (filter 0 per scan line)."""
    ihdr = struct.pack(">IIBBBBB", _PAGE_W, _PAGE_H, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    idat = zlib.compress(raw, 6)
    chunk = lambda kind, payload: (struct.pack(">I", len(payload))
                                   + kind + payload
                                   + struct.pack(
                                       ">I", zlib.crc32(kind + payload)
                                       & 0xFFFFFFFF))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def _image_only_pdf_bytes(rows) -> bytes:
    """The pixel buffer as one image-only PDF page (612x792 points, the
    image filling the page, no text, no dates)."""
    raw = b"".join(bytes(row) for row in rows)
    image_stream = zlib.compress(raw, 6)
    content = b"q 612 0 0 792 0 0 cm /im0 Do Q"
    bodies = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]"
         b" /Resources << /XObject << /im0 5 0 R >> >> /Contents 4 0 R >>"),
        b"<< /Length %d >>\nstream\n" % len(content) + content
        + b"\nendstream",
        (b"<< /Type /XObject /Subtype /Image /Width %d /Height %d"
         b" /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter"
         b" /FlateDecode /Length %d >>\nstream\n" % (_PAGE_W, _PAGE_H,
                                                     len(image_stream))
         + image_stream + b"\nendstream"),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, body in enumerate(bodies, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % index + body + b"\nendobj\n"
    xref_at = len(out)
    out += b"xref\n0 %d\n" % (len(bodies) + 1)
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += (b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n"
            b"%%%%EOF\n" % (len(bodies) + 1, xref_at))
    return bytes(out)


@pytest.fixture
def pdf_root(tmp_path):
    """The roots of the page tools: the wide-page samples (a: five
    pages at 100..140 points, b: three pages at 300..320), the
    encrypted sample and the broken file."""
    from pypdf import PdfReader, PdfWriter
    root = tmp_path / "root"
    root.mkdir()
    _make_pdf(root / "a.pdf", [100, 110, 120, 130, 140])
    _make_pdf(root / "b.pdf", [300, 310, 320])
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=200)
    writer.encrypt(user_password="secret", algorithm="RC4-128")
    with open(root / "locked.pdf", "wb") as fh:
        writer.write(fh)
    (root / "broken.pdf").write_bytes(b"this is not a pdf\n")
    return root


@pytest.fixture
def out_dir(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    return out


def _payload(reply):
    return (reply.get("result") or {}).get("structuredContent") or {}


def _widths_of(path: Path):
    """The page widths of one PDF in the engine's own reading, in the
    pages' order."""
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    return [float(page.mediabox.width) for page in reader.pages]


def _rotations_of(path: Path):
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    return [int(page.rotation) for page in reader.pages]


# --- rearrange_pdf: the three operations --------------------------------

def test_rpd100_the_split_writes_one_file_per_written_range(pdf_root,
                                                            out_dir):
    layer = layer_for(pdf_root, out_dir)
    reply = layer.call("rearrange_pdf",
                       {"operation": "split", "path": "a.pdf",
                        "pages": "1-2,3-5"})
    assert reply["ok"] is True and reply["operation"] == "split"
    handoff = out_dir / reply["output_dir"] / "handoff"
    assert [f["file"] for f in reply["files"]] == ["a_001-002.pdf",
                                                   "a_003-005.pdf"]
    assert [f["pages"] for f in reply["files"]] == [2, 3]
    assert _widths_of(handoff / "a_001-002.pdf") == [100.0, 110.0]
    assert _widths_of(handoff / "a_003-005.pdf") == [120.0, 130.0, 140.0]


def test_rpd100_the_merge_joins_in_the_written_order(pdf_root, out_dir):
    layer = layer_for(pdf_root, out_dir)
    reply = layer.call("rearrange_pdf",
                       {"operation": "merge", "paths": ["a.pdf", "b.pdf"]})
    handoff = out_dir / reply["output_dir"] / "handoff"
    assert reply["ok"] is True and reply["operation"] == "merge"
    assert [(f["file"], f["pages"]) for f in reply["files"]] == [
        ("merged.pdf", 8)]
    assert _widths_of(handoff / "merged.pdf") == [
        100.0, 110.0, 120.0, 130.0, 140.0, 300.0, 310.0, 320.0]


def test_rpd100_the_rotate_turns_only_the_written_pages(pdf_root,
                                                        out_dir):
    layer = layer_for(pdf_root, out_dir)
    reply = layer.call("rearrange_pdf",
                       {"operation": "rotate", "path": "a.pdf",
                        "pages": "2", "angle": 90})
    handoff = out_dir / reply["output_dir"] / "handoff"
    assert reply["ok"] is True and reply["operation"] == "rotate"
    assert [(f["file"], f["pages"]) for f in reply["files"]] == [
        ("a_rotated.pdf", 5)]
    assert _rotations_of(handoff / "a_rotated.pdf") == [0, 90, 0, 0, 0]


def test_rpd100_the_refusals_ride_the_engine_words(pdf_root, out_dir):
    layer = layer_for(pdf_root, out_dir)
    encrypted = layer.call("rearrange_pdf",
                           {"operation": "split", "path": "locked.pdf",
                            "pages": "1"})
    assert encrypted["ok"] is False
    assert encrypted["error"] == "encrypted"
    assert encrypted["operation"] == "split"
    broken = layer.call("rearrange_pdf",
                        {"operation": "merge", "paths": ["broken.pdf"]})
    assert broken["ok"] is False and broken["error"] == "unreadable"
    reversed_range = layer.call("rearrange_pdf",
                                {"operation": "split", "path": "a.pdf",
                                 "pages": "3-1"})
    assert reversed_range["ok"] is False
    assert reversed_range["error"] == "range_syntax"
    unreadable_word = layer.call("rearrange_pdf",
                                 {"operation": "rotate",
                                  "path": "a.pdf", "pages": "x",
                                  "angle": 90})
    assert unreadable_word["ok"] is False
    assert unreadable_word["error"] == "range_syntax"
    out_of_bounds = layer.call("rearrange_pdf",
                               {"operation": "rotate", "path": "a.pdf",
                                "pages": "9", "angle": 90})
    assert out_of_bounds["ok"] is False
    assert out_of_bounds["error"] == "range_out_of_bounds"
    missing = layer.call("rearrange_pdf",
                         {"operation": "split", "path": "a.pdf"})
    assert missing["ok"] is False and missing["error"] == "range_empty"


def test_rpd100_the_wrong_combinations_refuse(pdf_root, out_dir):
    layer = layer_for(pdf_root, out_dir)
    wrong = [
        {"operation": "merge", "path": "a.pdf"},
        {"operation": "rotate", "path": "a.pdf"},
        {"operation": "rotate", "path": "a.pdf", "angle": 45},
        {"operation": "rotate", "angle": 90, "pages": "1"},
        {"operation": "split", "path": "a.pdf", "paths": ["a.pdf"]},
        {"operation": "split", "pages": "1"},
        {"operation": "fold", "path": "a.pdf"},
        {"operation": "split", "path": "a.pdf", "pages": "1", "junk": 1},
        {"operation": "merge", "paths": []},
        {"operation": "merge", "paths": ["a.pdf", ""]},
        {"operation": "split", "path": "a.pdf", "pages": 1},
        {"operation": "split", "path": "a.pdf", "pages": "1",
         "angle": 90},
    ]
    for args in wrong:
        with pytest.raises(Exception) as excinfo:
            layer.call("rearrange_pdf", args)
        assert getattr(excinfo.value, "code", "") == "invalid_arguments", \
            args
    # the path words ride the existing conventions
    with pytest.raises(Exception) as excinfo:
        layer.call("rearrange_pdf",
                   {"operation": "split", "path": "missing.pdf",
                    "pages": "1"})
    assert excinfo.value.code == "not_found"
    with pytest.raises(Exception) as excinfo:
        layer.call("rearrange_pdf",
                   {"operation": "merge",
                    "paths": ["a.pdf", "missing.pdf"]})
    assert excinfo.value.code == "not_found"


def test_rpd100_the_same_input_repeats_itself(pdf_root, out_dir):
    layer = layer_for(pdf_root, out_dir)
    first = layer.call("rearrange_pdf",
                       {"operation": "split", "path": "a.pdf",
                        "pages": "1-2,3-5"})
    second = layer.call("rearrange_pdf",
                        {"operation": "split", "path": "a.pdf",
                         "pages": "1-2,3-5"})
    assert [f["sha256"] for f in first["files"]] == \
        [f["sha256"] for f in second["files"]]


def test_rpd100_the_originals_keep_their_bytes(pdf_root, out_dir):
    layer = layer_for(pdf_root, out_dir)
    before = {p.name: p.read_bytes() for p in sorted(pdf_root.iterdir())}
    layer.call("rearrange_pdf",
               {"operation": "split", "path": "a.pdf", "pages": "1-5"})
    layer.call("rearrange_pdf",
               {"operation": "merge", "paths": ["a.pdf", "b.pdf"]})
    layer.call("rearrange_pdf",
               {"operation": "rotate", "path": "a.pdf", "angle": 270})
    after = {p.name: p.read_bytes() for p in sorted(pdf_root.iterdir())}
    assert before == after


def test_rpd100_the_out_of_root_paths_refuse(pdf_root, out_dir):
    layer = layer_for(pdf_root, out_dir)
    with pytest.raises(Exception) as excinfo:
        layer.call("rearrange_pdf",
                   {"operation": "split", "path": "../a.pdf",
                    "pages": "1"})
    assert excinfo.value.code == "path_not_allowed"


def test_rpd100_the_numbered_names_replace_the_file_names(pdf_root,
                                                          out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    layer = ToolLayer(Spaces([str(pdf_root)], str(out_dir),
                             numbered_names=True))
    reply = layer.call("rearrange_pdf",
                       {"operation": "split", "path": "a.pdf",
                        "pages": "1-2,3-5"})
    assert [f["file"] for f in reply["files"]] == ["0001.pdf", "0002.pdf"]
    run_dir = out_dir / reply["output_dir"]
    mapping = json.loads((run_dir / "local" / "names.json").read_text(
        encoding="utf-8"))
    assert mapping["names"] == {"0001.pdf": "a_001-002.pdf",
                                "0002.pdf": "a_003-005.pdf"}


def test_rpd100_the_used_output_name_answers_invalid_arguments(
        pdf_root, out_dir):
    # the runs never overwrite: an already used output folder name is
    # answered with the closed invalid-arguments word (the engine's
    # own exists word never rides the MCP flow)
    layer = layer_for(pdf_root, out_dir)
    first = layer.call("rearrange_pdf",
                       {"operation": "split", "path": "a.pdf",
                        "pages": "1", "name": "run"})
    assert first["ok"] is True and first["output_dir"] == "run"
    with pytest.raises(Exception) as excinfo:
        layer.call("rearrange_pdf",
                   {"operation": "split", "path": "a.pdf",
                    "pages": "2", "name": "run"})
    assert excinfo.value.code == "invalid_arguments"


# --- ocr_pages ------------------------------------------------------------

def test_ocp100_the_wrong_combinations_refuse(pdf_root, out_dir):
    layer = layer_for(pdf_root, out_dir)
    wrong = [
        {"path": "a.pdf"},                       # a pdf without pages
        {"path": "a.pdf", "pages": "  "},        # a blank range
        {"path": "a.pdf", "pages": "9"},         # out of bounds
        {"path": "a.pdf", "pages": "2-1"},       # reversed
        {"path": "a.pdf", "pages": "1", "junk": 1},  # an unknown key
        {"path": "a.pdf", "pages": "1", "language": "  "},
    ]
    for args in wrong:
        with pytest.raises(Exception) as excinfo:
            layer.call("ocr_pages", args)
        assert excinfo.value.code == "invalid_arguments", args
    # the engine's own input words ride the refusal
    encrypted = layer.call("ocr_pages",
                           {"path": "locked.pdf", "pages": "1"})
    assert encrypted["ok"] is False
    assert encrypted["error"] == "encrypted"
    assert encrypted["route"] is None and encrypted["language"] is None
    assert encrypted["tool"] == "ocr_pages"
    broken = layer.call("ocr_pages",
                        {"path": "broken.pdf", "pages": "1"})
    assert broken["ok"] is False and broken["error"] == "unreadable"
    # the image never takes the page ranges
    rows = _glyph_pixels(OCR_SAMPLE_TEXT)
    (pdf_root / "flat.png").write_bytes(_png_bytes_of(rows))
    with pytest.raises(Exception) as excinfo:
        layer.call("ocr_pages", {"path": "flat.png", "pages": "1"})
    assert excinfo.value.code == "invalid_arguments"


def test_ocp100_the_system_without_a_route_answers_os_unsupported(
        pdf_root, out_dir):
    if not IS_LINUX:
        pytest.skip("the standard route exists on this system")
    layer = layer_for(pdf_root, out_dir)
    before = sorted(p.name for p in out_dir.iterdir())
    a_bytes = (pdf_root / "a.pdf").read_bytes()
    reply = layer.call("ocr_pages",
                       {"path": "a.pdf", "pages": "1"})
    assert reply["ok"] is False and reply["error"] == "os_unsupported"
    assert reply["route"] is None and reply["language"] is None
    assert reply["system_version"] == "Linux"
    assert reply["tool"] == "ocr_pages"
    # nothing was written and the original keeps its bytes
    assert sorted(p.name for p in out_dir.iterdir()) == before
    assert (pdf_root / "a.pdf").read_bytes() == a_bytes


@pytest.mark.skipif(IS_LINUX, reason="no standard route on Linux")
def test_ocp100_the_sample_recognizes_on_the_standard_routes(pdf_root,
                                                             out_dir):
    layer = layer_for(pdf_root, out_dir)
    rows = _glyph_pixels(OCR_SAMPLE_TEXT)
    (pdf_root / (OCR_STEM + ".pdf")).write_bytes(
        _image_only_pdf_bytes(rows))
    reply = layer.call("ocr_pages",
                       {"path": OCR_STEM + ".pdf", "pages": "1",
                        "language": "en-US"})
    raw = json.dumps(reply, ensure_ascii=False)
    assert reply["ok"] is True and reply["tool"] == "ocr_pages"
    if IS_MACOS:
        assert reply["route"] in ("vision-swift", "vision-jxa")
        assert reply["system_version"].startswith("macOS ")
    else:
        assert reply["route"] == "winrt"
        assert reply["system_version"].startswith("Windows ")
    assert reply["language"] == "en-US"
    files = reply["files"]
    assert len(files) == 1
    row = files[0]
    assert row["page"] == 1 and row["chars"] == 11
    assert row["file"] == OCR_STEM + "_p001.txt"
    assert len(row["sha256"]) == 64
    # the recognized text never rides the reply
    assert "SIEVE" not in raw and "2026" not in raw
    # the output file carries the sample's own characters and reads
    # back through read_handoff
    run_dir = out_dir / reply["output_dir"]
    text = (run_dir / "handoff" / row["file"]).read_text(
        encoding="utf-8")
    assert text.strip() == OCR_SAMPLE_TEXT
    read_back = layer.call("read_handoff",
                           {"path": "%s/handoff/%s" % (reply["output_dir"],
                                                       row["file"])})
    assert read_back["content"].strip() == OCR_SAMPLE_TEXT


@pytest.mark.skipif(not IS_WINDOWS, reason="the Windows language pick")
def test_ocp100_the_missing_language_lists_the_available(pdf_root,
                                                         out_dir):
    layer = layer_for(pdf_root, out_dir)
    rows = _glyph_pixels(OCR_SAMPLE_TEXT)
    (pdf_root / (OCR_STEM + ".pdf")).write_bytes(
        _image_only_pdf_bytes(rows))
    reply = layer.call("ocr_pages",
                       {"path": OCR_STEM + ".pdf", "pages": "1",
                        "language": "ja"})
    if reply.get("ok") is False:
        # the runner carries no Japanese recognizer: the closed word
        # and the tags the OS itself listed
        assert reply["error"] == "language_missing"
        assert reply["language"] is None
        assert isinstance(reply.get("available"), list)
        assert "SIEVE" not in json.dumps(reply, ensure_ascii=False)
    else:
        # the runner carries Japanese: the recognition itself answers
        assert reply["language"].lower().startswith("ja")
        assert reply["files"][0]["chars"] >= 1


@pytest.mark.skipif(not IS_WINDOWS, reason="the Windows default pick")
def test_ocp100_the_omitted_language_rides_the_os_default(pdf_root,
                                                          out_dir):
    layer = layer_for(pdf_root, out_dir)
    rows = _glyph_pixels(OCR_SAMPLE_TEXT)
    (pdf_root / (OCR_STEM + ".pdf")).write_bytes(
        _image_only_pdf_bytes(rows))
    reply = layer.call("ocr_pages",
                       {"path": OCR_STEM + ".pdf", "pages": "1"})
    assert reply["ok"] is True
    assert isinstance(reply["language"], str) and reply["language"]
    assert reply["files"][0]["chars"] == 11
    assert "SIEVE" not in json.dumps(reply, ensure_ascii=False)

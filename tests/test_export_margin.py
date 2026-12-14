"""The 0.9.0 addition: the print margin and the book publisher and
rights of the readable export.

The margin word rides the html exports as the engine's own @page rule
after the paper rule (the engine refuses it on the other forms), the
publisher and the rights ride the book's metadata, the cover reply
carries the engine's page flag beside the path and the bytes, the
omitted options answer the same bytes and the same reply keys as
before, the wrong words and the wrong forms refuse with the closed
word, and the original notes keep their bytes."""

import zipfile

import pytest

import sieve_notes

import sieve_mcp_server.tools as mcp_tools

from helpers import build_margin_fixture, build_png, layer_for, tree_files
from sieve_mcp_server.errors import ToolError


@pytest.fixture
def mv_dir(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_margin_fixture(root)
    return root


def _read_html(out_dir, reply, name="paper.html"):
    return (out_dir / reply["output_dir"] / "handoff" / name).read_text(
        encoding="utf-8")


def test_mar090_the_print_margin_rides_after_the_paper_rule(mv_dir,
                                                            out_dir):
    layer = layer_for(mv_dir, out_dir)
    reply = layer.call("export_notes", {"path": "mv/paper.md",
                                        "format": "html",
                                        "theme": "print", "paper": "a4",
                                        "margin": "wide"})
    assert reply["ok"] is True
    assert [f["name"] for f in reply["files"]] == ["paper.html"]
    html = _read_html(out_dir, reply)
    assert html.count("@page{margin:18mm}") == 1
    assert html.count("@page{size:A4}") == 1
    assert html.count("@page{margin:25mm}") == 1
    assert html.index("@page{margin:18mm}") \
        < html.index("@page{size:A4}") \
        < html.index("@page{margin:25mm}")


def test_mar090_the_margin_rides_alone(mv_dir, out_dir):
    layer = layer_for(mv_dir, out_dir)
    reply = layer.call("export_notes", {"path": "mv/paper.md",
                                        "format": "html",
                                        "margin": "narrow"})
    assert reply["ok"] is True
    html = _read_html(out_dir, reply)
    assert html.count("@page{margin:10mm}") == 1
    assert html.count("@page{") == 1


def test_mar090_the_folder_form_rides_the_margin(mv_dir, out_dir):
    layer = layer_for(mv_dir, out_dir)
    reply = layer.call("export_notes", {"path": "mv", "format": "html",
                                        "theme": "print", "paper": "a4",
                                        "margin": "wide"})
    assert reply["ok"] is True
    html = _read_html(out_dir, reply)
    assert html.count("@page{margin:18mm}") == 1
    assert html.count("@page{size:A4}") == 1
    assert html.count("@page{margin:25mm}") == 1
    assert html.index("@page{margin:18mm}") \
        < html.index("@page{size:A4}") \
        < html.index("@page{margin:25mm}")


def test_mar090_the_publisher_and_the_rights_ride_the_book(mv_dir,
                                                           out_dir):
    layer = layer_for(mv_dir, out_dir)
    reply = layer.call("export_notes", {"path": "mv", "format": "epub",
                                        "author": "著者名",
                                        "description": "説明",
                                        "cover": "figures/cover.png",
                                        "publisher": "出版者",
                                        "rights": "権利"})
    assert reply["ok"] is True
    assert reply["cover"] == {"path": "figures/cover.png",
                              "bytes": len(build_png([])),
                              "page": True}
    # the book texts stay inside the book - the reply carries numbers
    assert "author" not in reply and "description" not in reply
    assert "publisher" not in reply and "rights" not in reply
    book = out_dir / reply["output_dir"] / "handoff" / "notes.epub"
    with zipfile.ZipFile(book) as zf:
        assert zf.namelist()[:5] == ["mimetype", "META-INF/container.xml",
                                     "OEBPS/content.opf",
                                     "OEBPS/cover.png",
                                     "OEBPS/cover.xhtml"]
        opf = zf.read("OEBPS/content.opf").decode("utf-8")
        nav = zf.read("OEBPS/nav.xhtml").decode("utf-8")
        cover_page = zf.read("OEBPS/cover.xhtml").decode("utf-8")
    assert "<dc:publisher>出版者</dc:publisher>" in opf
    assert "<dc:rights>権利</dc:rights>" in opf
    assert [opf.index(t) for t in ("<dc:creator>", "<dc:publisher>",
                                   "<dc:description>", "<dc:rights>",
                                   "<dc:language>")] == sorted(
        opf.index(t) for t in ("<dc:creator>", "<dc:publisher>",
                               "<dc:description>", "<dc:rights>",
                               "<dc:language>"))
    spine_at = opf.index("<spine")
    assert 'idref="cover-page"' in opf[spine_at:spine_at + 300]
    assert 'epub:type="cover"' in nav
    assert "max-width:100%" in cover_page
    assert "max-height:100vh" in cover_page


def test_mar090_the_same_book_answers_the_same_digest(mv_dir, out_dir):
    layer = layer_for(mv_dir, out_dir)
    args = {"path": "mv", "format": "epub", "author": "著者名",
            "description": "説明", "cover": "figures/cover.png",
            "publisher": "出版者", "rights": "権利"}
    first = layer.call("export_notes", dict(args))
    second = layer.call("export_notes", dict(args))
    assert first["ok"] is True and second["ok"] is True
    assert first["sha256"] == second["sha256"]
    assert len(first["sha256"]) == 64


def test_mar090_the_omitted_options_answer_the_old_shape(mv_dir,
                                                         out_dir):
    layer = layer_for(mv_dir, out_dir)
    plain = layer.call("export_notes", {"path": "mv/paper.md",
                                        "format": "html"})
    assert plain["ok"] is True
    margin = layer.call("export_notes", {"path": "mv/paper.md",
                                         "format": "html",
                                         "margin": "wide"})
    assert margin["ok"] is True
    # the margin option rides no reply key - the reply keys stay the
    # established ones
    assert set(margin.keys()) == set(plain.keys())
    plain_html = _read_html(out_dir, plain)
    assert plain_html.count("@page{") == 0
    book = layer.call("export_notes", {"path": "mv", "format": "epub",
                                       "author": "著者名",
                                       "description": "説明"})
    assert book["ok"] is True
    assert "cover" not in book
    book_path = (out_dir / book["output_dir"] / "handoff"
                 / "notes.epub")
    with zipfile.ZipFile(book_path) as zf:
        names = zf.namelist()
        opf = zf.read("OEBPS/content.opf").decode("utf-8")
    assert "OEBPS/cover.xhtml" not in names
    assert "<dc:publisher>" not in opf
    assert "<dc:rights>" not in opf


def test_mar090_the_rust_block_answers_the_measured_counts(mv_dir,
                                                           out_dir):
    layer = layer_for(mv_dir, out_dir)
    reply = layer.call("export_notes", {"path": "mv/rust.md",
                                        "format": "html",
                                        "highlight": "syntax"})
    assert reply["ok"] is True
    assert reply["highlight"] == {"blocks": 1, "languages": {"rust": 1},
                                  "plain": 0}


def test_mar090_the_margin_word_rides_the_engine_list():
    assert set(sieve_notes.EXPORT_MARGIN) == {"narrow", "normal", "wide"}
    # the tool reads the engine's own constant at call time - no copy
    # of the word list rides the server module
    assert not hasattr(mcp_tools, "EXPORT_MARGIN")


def test_mar090_the_wrong_words_and_forms_refuse(mv_dir, out_dir):
    layer = layer_for(mv_dir, out_dir)
    refuses = [
        {"path": "mv/paper.md", "format": "html", "margin": "tight"},
        {"path": "mv/paper.md", "format": "html", "margin": "bogus"},
        {"path": "mv/paper.md", "format": "epub", "margin": "wide"},
        {"path": "mv/paper.md", "format": "slides", "margin": "wide"},
        {"path": "mv/paper.md", "format": "epub", "margin": "tight"},
        {"path": "mv", "format": "html", "publisher": "出版者"},
        {"path": "mv/paper.md", "format": "slides", "rights": "権利"},
        {"path": "mv", "format": "epub", "publisher": ""},
        {"path": "mv", "format": "epub", "rights": ""},
        {"path": "mv", "format": "epub", "publisher": "  "},
    ]
    for args in refuses:
        with pytest.raises(ToolError) as excinfo:
            layer.call("export_notes", args)
        assert excinfo.value.code == "invalid_arguments", args
    # the null word rides as the omitted option (the established
    # reading of the optional arguments)
    reply = layer.call("export_notes", {"path": "mv/paper.md",
                                        "format": "html",
                                        "margin": None,
                                        "publisher": None,
                                        "rights": None})
    assert reply["ok"] is True
    assert _read_html(out_dir, reply).count("@page{margin:10mm}") == 0
    book = layer.call("export_notes", {"path": "mv", "format": "epub",
                                       "publisher": None,
                                       "rights": None})
    assert book["ok"] is True
    assert "cover" not in book


def test_mar090_the_notes_keep_their_bytes(mv_dir, out_dir):
    layer = layer_for(mv_dir, out_dir)
    before = tree_files(mv_dir)
    layer.call("export_notes", {"path": "mv/paper.md", "format": "html",
                                "theme": "print", "paper": "a4",
                                "margin": "wide"})
    layer.call("export_notes", {"path": "mv", "format": "epub",
                                "author": "著者名",
                                "description": "説明",
                                "cover": "figures/cover.png",
                                "publisher": "出版者",
                                "rights": "権利"})
    layer.call("export_notes", {"path": "mv/rust.md", "format": "html",
                                "highlight": "syntax"})
    assert tree_files(mv_dir) == before

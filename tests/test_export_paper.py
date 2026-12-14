"""The 0.8.0 addition: the print paper, the orientation, the syntax
color and the epub book options of the readable export.

The page rules ride the produced html in the engine's own words, the
reply carries the engine's highlight counts and cover numbers, the
omitted options answer the same bytes and the same reply keys as
before, the wrong words and the wrong forms refuse with the closed
word, and the original notes keep their bytes."""

import zipfile

import pytest

import sieve_notes

import sieve_mcp_server.tools as mcp_tools

from helpers import build_paper_fixture, layer_for, tree_files
from sieve_mcp_server.errors import ToolError

CODE_BLOCK = '[t]\nk = "v" # c\nb = true\nn = 3'


@pytest.fixture
def pv_dir(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_paper_fixture(root)
    return root


def test_pap080_the_print_paper_rides_the_page_rules(pv_dir, out_dir):
    layer = layer_for(pv_dir, out_dir)
    reply = layer.call("export_notes", {"path": "pv/paper.md",
                                        "format": "html",
                                        "theme": "print", "paper": "a4",
                                        "orientation": "landscape"})
    assert reply["ok"] is True
    assert [f["name"] for f in reply["files"]] == ["paper.html"]
    html = (out_dir / reply["output_dir"] / "handoff"
            / "paper.html").read_text(encoding="utf-8")
    assert html.count("@page{margin:18mm}") == 1
    assert html.count("@page{size:A4 landscape}") == 1


def test_pap080_the_letter_paper_rides_alone(pv_dir, out_dir):
    layer = layer_for(pv_dir, out_dir)
    reply = layer.call("export_notes", {"path": "pv/paper.md",
                                        "format": "html",
                                        "paper": "letter"})
    assert reply["ok"] is True
    html = (out_dir / reply["output_dir"] / "handoff"
            / "paper.html").read_text(encoding="utf-8")
    assert html.count("@page{size:letter}") == 1
    assert html.count("@page{margin:") == 0


def test_pap080_the_folder_form_rides_the_same_rules(pv_dir, out_dir):
    layer = layer_for(pv_dir, out_dir)
    reply = layer.call("export_notes", {"path": "pv", "format": "html",
                                        "paper": "a5",
                                        "orientation": "portrait"})
    assert reply["ok"] is True
    html = (out_dir / reply["output_dir"] / "handoff"
            / "paper.html").read_text(encoding="utf-8")
    assert html.count("@page{size:A5 portrait}") == 1


def test_pap080_the_omitted_options_answer_the_old_bytes(pv_dir, out_dir):
    layer = layer_for(pv_dir, out_dir)
    plain = layer.call("export_notes", {"path": "pv/paper.md",
                                        "format": "html"})
    assert plain["ok"] is True
    for key in ("highlight", "cover"):
        assert key not in plain
    none_word = layer.call("export_notes", {"path": "pv/paper.md",
                                            "format": "html",
                                            "highlight": "none"})
    assert none_word["ok"] is True
    assert "highlight" not in none_word
    run_plain = out_dir / plain["output_dir"] / "handoff" / "paper.html"
    run_none = out_dir / none_word["output_dir"] / "handoff" / "paper.html"
    assert run_plain.read_bytes() == run_none.read_bytes()
    assert "@page{" not in run_plain.read_text(encoding="utf-8")


def test_pap080_the_highlight_counts_ride_the_reply(pv_dir, out_dir):
    layer = layer_for(pv_dir, out_dir)
    reply = layer.call("export_notes", {"path": "pv/code.md",
                                        "format": "html",
                                        "highlight": "syntax"})
    assert reply["ok"] is True
    assert reply["highlight"] == {"blocks": 1, "languages": {"toml": 1},
                                  "plain": 0}
    slides = layer.call("export_notes", {"path": "pv/code.md",
                                         "format": "slides",
                                         "highlight": "syntax"})
    assert slides["ok"] is True
    assert slides["highlight"] == {"blocks": 1, "languages": {"toml": 1},
                                   "plain": 0}
    plain = layer.call("export_notes", {"path": "pv/code.md",
                                        "format": "html"})
    assert plain["ok"] is True
    assert "highlight" not in plain


def test_pap080_the_color_languages_match_the_engine_list():
    assert {"python", "json", "javascript", "shell", "yaml", "css",
            "typescript", "sql", "html", "toml", "rust", "go",
            "java", "c"} == set(sieve_notes.HIGHLIGHT_LANGUAGES)
    # the tool reads the engine's own constant at call time - no copy
    # of the language list rides the server module
    assert not hasattr(mcp_tools, "HIGHLIGHT_LANGUAGES")


def test_pap080_the_cover_and_the_book_options_ride_the_reply(
        pv_dir, out_dir):
    from helpers import build_png
    layer = layer_for(pv_dir, out_dir)
    args = {"path": "pv", "format": "epub", "author": "著者名",
            "description": "説明", "cover": "figures/cover.png"}
    first = layer.call("export_notes", dict(args))
    second = layer.call("export_notes", dict(args))
    assert first["ok"] is True and second["ok"] is True
    assert first["cover"] == {"path": "figures/cover.png",
                              "bytes": len(build_png([])),
                              "page": True}
    assert first["sha256"] == second["sha256"]
    assert len(first["sha256"]) == 64
    # the book texts stay inside the book - the reply carries numbers
    assert "author" not in first and "description" not in first
    book = out_dir / first["output_dir"] / "handoff" / "notes.epub"
    with zipfile.ZipFile(book) as zf:
        assert zf.namelist()[:4] == ["mimetype", "META-INF/container.xml",
                                     "OEBPS/content.opf",
                                     "OEBPS/cover.png"]
        opf = zf.read("OEBPS/content.opf").decode("utf-8")
    assert "<dc:creator>著者名</dc:creator>" in opf
    assert "<dc:description>説明</dc:description>" in opf
    assert '<meta name="cover" content="cover-image"/>' in opf
    assert 'properties="cover-image"' in opf


def test_pap080_the_wrong_words_and_forms_refuse(pv_dir, out_dir):
    layer = layer_for(pv_dir, out_dir)
    refuses = [
        {"path": "pv/paper.md", "format": "html", "paper": "a3"},
        {"path": "pv/paper.md", "format": "html", "paper": "bogus"},
        {"path": "pv/paper.md", "format": "html",
         "orientation": "diagonal"},
        {"path": "pv/paper.md", "format": "epub", "paper": "a4"},
        {"path": "pv/paper.md", "format": "slides", "paper": "a4"},
        {"path": "pv/code.md", "format": "html", "highlight": "bogus"},
        {"path": "pv/code.md", "format": "epub", "highlight": "syntax"},
        {"path": "pv/paper.md", "format": "html", "author": "著者名"},
        {"path": "pv/paper.md", "format": "slides",
         "description": "説明"},
        {"path": "pv", "format": "html", "cover": "figures/cover.png"},
        {"path": "pv", "format": "epub", "author": ""},
        {"path": "pv", "format": "epub", "cover": "figures/u.png"},
        {"path": "pv", "format": "epub", "cover": "x.txt"},
        {"path": "pv", "format": "epub", "cover": "../x.png"},
        {"path": "pv", "format": "epub", "cover": "figures/missing.png"},
    ]
    for args in refuses:
        with pytest.raises(ToolError) as excinfo:
            layer.call("export_notes", args)
        assert excinfo.value.code == "invalid_arguments", args
    # the null word rides as the omitted option (the established
    # reading of the optional arguments)
    reply = layer.call("export_notes", {"path": "pv/paper.md",
                                        "format": "html",
                                        "paper": None,
                                        "orientation": None,
                                        "highlight": None})
    assert reply["ok"] is True
    assert "highlight" not in reply


def test_pap080_the_notes_keep_their_bytes(pv_dir, out_dir):
    layer = layer_for(pv_dir, out_dir)
    before = tree_files(pv_dir)
    layer.call("export_notes", {"path": "pv/paper.md", "format": "html",
                                "theme": "print", "paper": "a4",
                                "orientation": "landscape"})
    layer.call("export_notes", {"path": "pv/code.md", "format": "html",
                                "highlight": "syntax"})
    layer.call("export_notes", {"path": "pv", "format": "epub",
                                "author": "著者名",
                                "description": "説明",
                                "cover": "figures/cover.png"})
    assert tree_files(pv_dir) == before

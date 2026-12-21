"""The 0.7.0 addition: the footnotes option of the readable export.

The consecutive footnote definitions of the sample render as two
footnotes, the reply carries the engine's own three counts, the
omitted option answers the engine's render word (the counts ride),
the raw word keeps the definitions with no counts, the wrong word
refuses with the closed one, the option rides all three export
forms, and the original note keeps its bytes."""

import pytest

from helpers import build_footnotes_fixture, layer_for, tree_files


@pytest.fixture
def fn_dir(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_footnotes_fixture(root)
    return root


def test_fnx070_the_render_answers_the_measured_counts(fn_dir, out_dir):
    layer = layer_for(fn_dir, out_dir)
    reply = layer.call("export_notes", {"path": "fx/fn.md",
                                        "format": "html",
                                        "footnotes": "render"})
    assert reply["ok"] is True
    assert reply["exit_code"] == 0
    assert reply["footnotes"] == {"rendered": 2, "undefined": 0,
                                  "unused": 0}
    assert [f["name"] for f in reply["files"]] == ["fn.html"]


def test_fnx070_the_omitted_option_answers_the_render_word(
        fn_dir, out_dir):
    layer = layer_for(fn_dir, out_dir)
    omitted = layer.call("export_notes", {"path": "fx/fn.md",
                                          "format": "html"})
    render = layer.call("export_notes", {"path": "fx/fn.md",
                                         "format": "html",
                                         "footnotes": "render"})
    assert omitted["ok"] is True
    assert omitted["footnotes"] == {"rendered": 2, "undefined": 0,
                                    "unused": 0}
    omitted_html = (out_dir / omitted["output_dir"] / "handoff"
                    / "fn.html").read_bytes()
    render_html = (out_dir / render["output_dir"] / "handoff"
                   / "fn.html").read_bytes()
    assert omitted_html == render_html
    assert b'<section class="footnotes">' in omitted_html


def test_fnx070_the_raw_word_rides_no_counts(fn_dir, out_dir):
    layer = layer_for(fn_dir, out_dir)
    render = layer.call("export_notes", {"path": "fx/fn.md",
                                         "format": "html",
                                         "footnotes": "render"})
    raw = layer.call("export_notes", {"path": "fx/fn.md",
                                      "format": "html",
                                      "footnotes": "raw"})
    assert "footnotes" not in raw
    run_raw = out_dir / raw["output_dir"] / "handoff" / "fn.html"
    run_render = (out_dir / render["output_dir"] / "handoff"
                  / "fn.html")
    raw_html = run_raw.read_bytes()
    # the raw word keeps the source definitions in the body and the
    # render word draws the footnotes section
    assert b"[^a]" in raw_html
    assert b'<section class="footnotes">' not in raw_html
    assert b'<section class="footnotes">' in run_render.read_bytes()


def test_fnx070_the_option_rides_all_three_forms(fn_dir, out_dir):
    layer = layer_for(fn_dir, out_dir)
    vault_html = layer.call("export_notes", {"path": "fx",
                                             "format": "html",
                                             "footnotes": "render"})
    assert vault_html["footnotes"] == {"rendered": 2, "undefined": 0,
                                       "unused": 0}
    slides = layer.call("export_notes", {"path": "fx/fn.md",
                                         "format": "slides",
                                         "footnotes": "render"})
    assert slides["footnotes"] == {"rendered": 2, "undefined": 0,
                                   "unused": 0}
    epub = layer.call("export_notes", {"path": "fx", "format": "epub",
                                       "footnotes": "render"})
    assert epub["footnotes"] == {"rendered": 2, "undefined": 0,
                                 "unused": 0}
    assert [f["name"] for f in epub["files"]] == ["notes.epub"]


def test_fnx070_the_wrong_word_refuses(fn_dir, out_dir):
    from sieve_mcp_server.errors import ToolError
    layer = layer_for(fn_dir, out_dir)
    for value in ("renderx", "html", 7, True):
        with pytest.raises(ToolError) as excinfo:
            layer.call("export_notes", {"path": "fx/fn.md",
                                        "format": "html",
                                        "footnotes": value})
        assert excinfo.value.code == "invalid_arguments", value
    # the null word rides as the omitted option (the established
    # reading of the optional arguments)
    reply = layer.call("export_notes", {"path": "fx/fn.md",
                                        "format": "html",
                                        "footnotes": None})
    assert reply["ok"] is True
    assert reply["footnotes"] == {"rendered": 2, "undefined": 0,
                                  "unused": 0}


def test_fnx070_the_note_keeps_its_bytes(fn_dir, out_dir):
    layer = layer_for(fn_dir, out_dir)
    before = tree_files(fn_dir)
    layer.call("export_notes", {"path": "fx/fn.md", "format": "html",
                                "footnotes": "render"})
    layer.call("export_notes", {"path": "fx", "format": "epub",
                                "footnotes": "render"})
    assert tree_files(fn_dir) == before


def test_fnx070_the_definitions_stay_consecutive(fn_dir, out_dir):
    """The sample's two definitions sit one after another with no blank
    line: they still answer two rendered footnotes (the engine fix the
    option floor carries)."""
    layer = layer_for(fn_dir, out_dir)
    note = fn_dir / "fx" / "fn.md"
    text = note.read_text(encoding="utf-8")
    assert "[^a]: 甲\n[^b]: 乙\n" in text
    reply = layer.call("export_notes", {"path": "fx/fn.md",
                                        "format": "html",
                                        "footnotes": "render"})
    assert reply["footnotes"]["rendered"] == 2

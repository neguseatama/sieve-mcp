"""The 0.5.0 additions: the three map tools (the tags, the attachments
and the connections of a note folder) and the export options the notes
engine carries.

The measured values of the sample vaults ride the reply shapes: the
tag rows and the per-note table, the attachment digests and duplicate
groups, the graph totals and components, the tag pages and the date
pages, the split speaker notes, and the closed vocabulary every wrong
word meets."""

import json

import pytest

from helpers import (VA2_DUP_CHECKSUM, build_daily_fixture,
                     build_deck_fixture, build_tags_fixture,
                     build_vault_fixture, layer_for, tree_files)

VA_ATT_SHA256 = ("2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db"
                 "02258717921a4881")
DECK_NOTES_SHA256 = ("0f2b4f4147200dc02766a0cd559455cf"
                     "078cf8fa46e128678ed8b5a2ca0416dd")

# the bodies, the headings and the link names of the sample vaults: no
# reply but the read-back may carry them
VA_TEXT_MARKS = ("索引", "計画", "重複", "本文", "無い", "プラン",
                 "計画書", "甲", "乙", "丙")


@pytest.fixture
def vault_dir(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_vault_fixture(root)
    build_tags_fixture(root)
    build_daily_fixture(root)
    build_deck_fixture(root)
    return root


# --- the tag map --------------------------------------------------------

def test_mct32_the_tag_map_answers_the_measured_rows(vault_dir, out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("list_vault_tags", {"path": "vt"})
    assert list(reply.keys()) == ["path", "tags", "totals"]
    assert reply["path"] == "vt"
    assert reply["totals"] == {"excluded_dirs": 0, "frontmatter_ignored": 0,
                               "notes": 3, "notes_with_tags": 2,
                               "tag_occurrences": 3, "tag_variants": 0,
                               "tags_distinct": 2}
    assert reply["tags"] == [
        {"name": "idea", "notes": 2, "occurrences": 2,
         "inline": 1, "frontmatter": 1},
        {"name": "x/y", "notes": 1, "occurrences": 1,
         "inline": 1, "frontmatter": 0},
    ]


def test_mct32_the_tag_map_rides_the_per_note_table_on_the_ask(
        vault_dir, out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("list_vault_tags", {"path": "vt",
                                           "with_notes": True})
    assert list(reply.keys()) == ["note_tags", "path", "tags", "totals"]
    assert reply["note_tags"] == [
        {"path": "a.md", "tags": [{"name": "idea", "occurrences": 1},
                                  {"name": "x/y", "occurrences": 1}]},
        {"path": "b.md", "tags": [{"name": "idea", "occurrences": 1}]},
        {"path": "c.md", "tags": []},
    ]
    without = layer.call("list_vault_tags", {"path": "vt"})
    assert "note_tags" not in without


# --- the attachment map -------------------------------------------------

def test_mct32_the_attachment_map_answers_the_measured_rows(vault_dir,
                                                            out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("list_vault_attachments", {"path": "va2"})
    assert list(reply.keys()) == ["attachments", "duplicates", "path",
                                  "totals"]
    assert reply["path"] == "va2"
    assert reply["totals"] == {"attachments": 1, "referenced": 0,
                               "unreferenced": 1, "bytes": 1,
                               "duplicate_groups": 0,
                               "duplicate_files": 0}
    assert reply["attachments"] == [
        {"path": "figures/u.png", "bytes": 1, "sha256": VA_ATT_SHA256,
         "referenced_by": 0, "state": "unreferenced"},
    ]
    assert reply["duplicates"] == []


def test_mct32_the_attachment_map_names_the_duplicate_groups(vault_dir,
                                                             out_dir):
    layer = layer_for(vault_dir, out_dir)
    (vault_dir / "va2" / "figures" / "v.png").write_bytes(b"x")
    reply = layer.call("list_vault_attachments", {"path": "va2"})
    assert reply["totals"]["attachments"] == 2
    assert reply["totals"]["duplicate_groups"] == 1
    assert reply["totals"]["duplicate_files"] == 2
    assert reply["duplicates"] == [["figures/u.png", "figures/v.png"]]


# --- the graph map ------------------------------------------------------

def test_mct32_the_graph_map_answers_the_measured_shapes(vault_dir,
                                                         out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("map_vault_graph", {"path": "va2",
                                           "view": "links"})
    assert list(reply.keys()) == ["components", "cycles", "isolated",
                                  "path", "totals", "view"]
    assert reply["view"] == "links"
    assert reply["totals"] == {"nodes": 4, "edges": 1,
                               "links_outside_scope": 0,
                               "components": 3, "cycles": 0,
                               "isolated": 2}
    assert reply["components"] == [
        {"id": "c1", "size": 2, "paths": ["ideas/plan.md", "index.md"]},
        {"id": "c2", "size": 1, "paths": ["dup1.md"]},
        {"id": "c3", "size": 1, "paths": ["dup2.md"]},
    ]
    assert reply["isolated"] == ["dup1.md", "dup2.md"]
    assert reply["cycles"] == []
    bare = layer.call("map_vault_graph", {"path": "vt", "view": "links"})
    assert bare["totals"] == {"nodes": 3, "edges": 0,
                              "links_outside_scope": 0,
                              "components": 3, "cycles": 0,
                              "isolated": 3}
    assert bare["isolated"] == ["a.md", "b.md", "c.md"]


def test_mct32_the_graph_map_carries_no_node_or_edge_lists(vault_dir,
                                                           out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("map_vault_graph", {"path": "va2",
                                           "view": "links"})
    raw = json.dumps(reply, ensure_ascii=False)
    assert "nodes" not in reply and "edges" not in reply
    assert "output_text" not in reply
    for mark in ("<svg", "<circle", "<!DOCTYPE"):
        assert mark not in raw, mark
    folders = layer.call("map_vault_graph", {"path": "va2",
                                             "view": "folders"})
    assert list(folders.keys()) == ["path", "totals", "view"]
    assert set(folders["totals"]) == {"nodes", "edges",
                                      "links_outside_scope"}
    tree = layer.call("map_vault_graph", {"path": "va2", "view": "tree"})
    assert list(tree.keys()) == ["path", "totals", "view"]


def test_mct32_the_graph_map_rides_the_alias_names(vault_dir, out_dir):
    layer = layer_for(vault_dir, out_dir)
    plain = layer.call("map_vault_graph", {"path": "va2",
                                           "view": "links"})
    resolved = layer.call("map_vault_graph", {"path": "va2",
                                              "view": "links",
                                              "aliases": True})
    assert resolved["view"] == "links"
    # with the alias names the two broken links resolve, so the edge
    # count stays one pair and the component holds both notes
    assert resolved["totals"]["components"] \
        == plain["totals"]["components"]


# --- the closed words ---------------------------------------------------

def test_mct32_the_wrong_map_words_and_types_refuse(vault_dir, out_dir):
    from sieve_mcp_server.errors import ToolError
    layer = layer_for(vault_dir, out_dir)
    for name, over in (
            ("map_vault_graph", {"view": "bogus"}),
            ("map_vault_graph", {"view": "links", "unknown": 1}),
            ("map_vault_graph", {"view": 1}),
            ("map_vault_graph", {"view": "links", "aliases": "yes"}),
            ("list_vault_tags", {"with_notes": "yes"}),
            ("list_vault_tags", {"unknown": True}),
    ):
        args = {"path": "va2"}
        args.update(over)
        with pytest.raises(ToolError) as excinfo:
            layer.call(name, args)
        assert excinfo.value.code == "invalid_arguments", (name, over)
    # the map tools read a folder: a note path answers the kind word
    for name, args in (
            ("list_vault_tags", {"path": "va2/ideas/plan.md"}),
            ("list_vault_attachments", {"path": "va2/ideas/plan.md"}),
            ("map_vault_graph", {"path": "va2/ideas/plan.md",
                                 "view": "links"}),
    ):
        with pytest.raises(ToolError) as excinfo:
            layer.call(name, args)
        assert excinfo.value.code == "not_a_regular_file"


def test_mct32_the_view_words_ride_the_engine_constant(vault_dir,
                                                      out_dir,
                                                      monkeypatch):
    import sieve_notes
    layer = layer_for(vault_dir, out_dir)
    monkeypatch.setattr(
        sieve_notes, "GRAPH_VIEWS",
        sieve_notes.GRAPH_VIEWS + ("future_view",))
    reply = layer.call("map_vault_graph", {"path": "va2",
                                           "view": "future_view"})
    assert reply["view"] == "future_view"
    assert "totals" in reply


def test_mct32_the_maps_write_nothing_and_keep_the_vault(vault_dir,
                                                         out_dir):
    layer = layer_for(vault_dir, out_dir)
    before_vault = tree_files(vault_dir)
    before_out = tree_files(out_dir)
    layer.call("list_vault_tags", {"path": "vt", "with_notes": True})
    layer.call("list_vault_attachments", {"path": "va2"})
    layer.call("map_vault_graph", {"path": "va2", "view": "links"})
    layer.call("map_vault_graph", {"path": "va2", "view": "folders"})
    layer.call("map_vault_graph", {"path": "va2", "view": "tree"})
    assert tree_files(vault_dir) == before_vault
    assert tree_files(out_dir) == before_out


def test_mct32_the_map_replies_carry_no_note_text(vault_dir, out_dir):
    layer = layer_for(vault_dir, out_dir)
    replies = [
        layer.call("list_vault_tags", {"path": "vt", "with_notes": True}),
        layer.call("list_vault_tags", {"path": "va2", "with_notes": True}),
        layer.call("list_vault_attachments", {"path": "va2"}),
        layer.call("map_vault_graph", {"path": "va2", "view": "links"}),
    ]
    for reply in replies:
        raw = json.dumps(reply, ensure_ascii=False)
        for mark in VA_TEXT_MARKS:
            assert mark not in raw, mark


# --- the truncation -----------------------------------------------------

def test_mct32_the_tag_map_cuts_the_lists_at_two_hundred(vault_dir,
                                                         out_dir):
    for i in range(201):
        (vault_dir / "vt" / ("many%03d.md" % i)).write_text(
            "# many\n\n#tag%03d\n" % i, encoding="utf-8")
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("list_vault_tags", {"path": "vt",
                                           "with_notes": True})
    assert len(reply["tags"]) == 200
    assert len(reply["note_tags"]) == 200
    assert reply.get("truncated") is True
    assert reply["totals"]["tags_distinct"] == 203


def test_mct32_the_attachment_map_cuts_the_lists_at_two_hundred(
        vault_dir, out_dir):
    (vault_dir / "va2" / "figures").mkdir(exist_ok=True)
    for i in range(201):
        (vault_dir / "va2" / "figures" / ("pic%03d.png" % i)) \
            .write_bytes(b"x")
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("list_vault_attachments", {"path": "va2"})
    assert len(reply["attachments"]) == 200
    assert reply.get("truncated") is True
    assert reply["totals"]["attachments"] == 202


def test_mct32_the_graph_map_cuts_the_lists_at_two_hundred(vault_dir,
                                                           out_dir):
    for i in range(201):
        (vault_dir / "va2" / ("lone%03d.md" % i)).write_text(
            "# lone %03d\n" % i, encoding="utf-8")
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("map_vault_graph", {"path": "va2",
                                           "view": "links"})
    assert len(reply["isolated"]) == 200
    assert reply.get("truncated") is True
    # 201 lone notes join the two content-identical ones
    assert reply["totals"]["isolated"] == 203


# --- the numbered names -------------------------------------------------

def numbered_layer(root_dir, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    return ToolLayer(Spaces([str(root_dir)], str(out_dir),
                            numbered_names=True))


def test_mct32_the_numbered_maps_carry_no_original_names(vault_dir,
                                                         out_dir):
    layer = numbered_layer(vault_dir, out_dir)
    before_out = tree_files(out_dir)
    tags = layer.call("list_vault_tags", {"path": "va2",
                                          "with_notes": True})
    atts = layer.call("list_vault_attachments", {"path": "va2"})
    graph = layer.call("map_vault_graph", {"path": "va2",
                                           "view": "links"})
    for reply in (tags, atts, graph):
        raw = json.dumps(reply, ensure_ascii=False)
        for original in ("dup1", "dup2", "plan", "index", "u.png",
                         "figures", "ideas"):
            assert original not in raw, original
    # the tag names ride as they are in every mode
    assert all(t["name"] in ("idea", "t", "x/y")
               for t in tags["tags"])
    numbers = [row["path"] for row in tags["note_tags"]]
    assert numbers == ["0001", "0002", "0003", "0004"]
    assert atts["attachments"][0]["path"] == "0001"
    assert graph["isolated"] == ["0001", "0002"]
    assert graph["components"][0]["paths"] == ["0003", "0004"]
    # the write-free tools keep no mapping table anywhere
    assert tree_files(out_dir) == before_out
    assert not list(out_dir.rglob("names.json"))


def test_mct32_the_numbered_export_numbers_the_companion_notes_file(
        vault_dir, out_dir):
    layer = numbered_layer(vault_dir, out_dir)
    reply = layer.call("export_notes", {"path": "dk/deck.md",
                                        "format": "slides",
                                        "speaker_notes": "split"})
    raw = json.dumps(reply, ensure_ascii=False)
    for original in ("deck", "notes.html", "slides.html"):
        assert original not in raw, original
    names = [f["name"] for f in reply["files"]]
    assert names == ["0001.html", "0002.html"]
    # the slides file and the companion notes file ride the numbered
    # forms, the mapping table keeps both under the run's local/ only
    run = reply["output_dir"]
    assert reply["path"] == "0002.html"
    assert reply["notes_path"] == "0001.html"
    assert not (out_dir / run / "handoff" / "names.json").exists()
    mapping = out_dir / run / "local" / "names.json"
    assert mapping.is_file()
    doc = json.loads(mapping.read_text(encoding="utf-8"))
    assert doc["names"] == {"0001.html": "deck.notes.html",
                            "0002.html": "deck.slides.html"}


# --- the export options -------------------------------------------------

def test_mct32_the_tag_and_date_pages_ride_the_folder_export(vault_dir,
                                                             out_dir):
    layer = layer_for(vault_dir, out_dir)
    before = tree_files(vault_dir)
    tagged = layer.call("export_notes", {"path": "vt", "format": "html",
                                         "tag_pages": True})
    assert tagged["ok"] is True
    assert tagged["tag_pages"] == 2
    names = [f["name"] for f in tagged["files"]]
    assert "tags/index.html" in names
    assert "tags/idea.html" in names
    assert "tags/x/y.html" in names
    read = layer.call("read_handoff",
                      {"path": "%s/handoff/tags/index.html"
                       % tagged["output_dir"]})
    assert read["ok"] is True
    dated = layer.call("export_notes", {"path": "dv", "format": "html",
                                        "date_pages": True})
    assert dated["ok"] is True
    assert dated["date_pages"] == 2
    names = [f["name"] for f in dated["files"]]
    assert "dates/index.html" in names
    assert "dates/2026-11.html" in names
    assert "dates/2026-12.html" in names
    assert tree_files(vault_dir) == before


def test_mct32_the_split_speaker_notes_ride_the_reply(vault_dir,
                                                      out_dir):
    layer = layer_for(vault_dir, out_dir)
    before = tree_files(vault_dir)
    reply = layer.call("export_notes", {"path": "dk/deck.md",
                                        "format": "slides",
                                        "speaker_notes": "split"})
    assert reply["ok"] is True
    assert reply["slides"] == 3
    assert reply["speaker_notes"] == {"slides_with_notes": 2,
                                      "notes": 2}
    assert reply["notes_path"] == "deck.notes.html"
    assert reply["notes_sha256"] == DECK_NOTES_SHA256
    names = [f["name"] for f in reply["files"]]
    assert names == ["deck.notes.html", "deck.slides.html"]
    read = layer.call("read_handoff",
                      {"path": "%s/handoff/deck.notes.html"
                       % reply["output_dir"]})
    assert read["ok"] is True
    hidden = layer.call("export_notes", {"path": "dk/deck.md",
                                         "format": "slides",
                                         "speaker_notes": "hide"})
    assert hidden["ok"] is True
    assert "notes_path" not in hidden
    assert "notes_sha256" not in hidden
    # the counts ride the split and the hide runs, the default keep
    # keeps the notes in the slides file and carries no counts
    kept = layer.call("export_notes", {"path": "dk/deck.md",
                                       "format": "slides"})
    assert "speaker_notes" not in kept
    assert [f["name"] for f in kept["files"]] == ["deck.slides.html"]
    assert tree_files(vault_dir) == before


def test_mct32_the_wrong_export_option_combinations_refuse(vault_dir,
                                                           out_dir):
    from sieve_mcp_server.errors import ToolError
    layer = layer_for(vault_dir, out_dir)
    for args in (
            {"path": "va2", "format": "html", "speaker_notes": "split"},
            {"path": "va2", "format": "epub", "speaker_notes": "split"},
            {"path": "va2", "format": "epub", "tag_pages": True},
            {"path": "va2", "format": "epub", "date_pages": True},
            {"path": "va2", "format": "slides", "tag_pages": True},
            {"path": "va2/ideas/plan.md", "format": "html",
             "tag_pages": True},
            {"path": "va2/ideas/plan.md", "format": "html",
             "date_pages": True},
            {"path": "va2/ideas/plan.md", "format": "html",
             "tag_pages": False},
            {"path": "va2", "format": "html", "tag_pages": 1},
            {"path": "va2", "format": "html", "speaker_notes": "bogus"},
            {"path": "va2", "format": "slides",
             "speaker_notes": 1},
    ):
        with pytest.raises(ToolError) as excinfo:
            layer.call("export_notes", args)
        assert excinfo.value.code == "invalid_arguments"


def test_mct32_the_speaker_words_ride_the_engine_constant(vault_dir,
                                                          out_dir,
                                                          monkeypatch):
    import sieve_notes
    layer = layer_for(vault_dir, out_dir)
    monkeypatch.setattr(
        sieve_notes, "EXPORT_SLIDES_SPEAKER_NOTES",
        sieve_notes.EXPORT_SLIDES_SPEAKER_NOTES + ("future_word",))
    reply = layer.call("export_notes", {"path": "dk/deck.md",
                                        "format": "slides",
                                        "speaker_notes": "future_word"})
    assert reply["ok"] is True


def test_mct32_the_default_export_answers_the_040_shapes(vault_dir,
                                                         out_dir):
    # without the new options the reply carries the same keys the
    # 0.4.0 export answered (the backward byte-match rides the
    # subprocess suite)
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("export_notes", {"path": "va2", "format": "html"})
    assert reply["command"] == "export-site"
    assert reply["pages"] == 4
    assert "tag_pages" not in reply and "date_pages" not in reply
    slides = layer.call("export_notes",
                        {"path": "va2/ideas/plan.md", "format": "slides"})
    assert "speaker_notes" not in slides \
        or slides["speaker_notes"] == {"slides_with_notes": 0,
                                       "notes": 0}
    assert "notes_path" not in slides and "notes_sha256" not in slides

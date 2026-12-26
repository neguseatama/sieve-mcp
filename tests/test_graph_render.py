"""The graph render: the link graph of a note folder draws as a
deterministic SVG into the run's handoff/ alone, the reply carries the
drawn graph's counts alone (the note names ride the SVG file alone),
the focus and the filters narrow the drawing, and the refusals answer
the engine's own closed words with nothing written."""

import json

import pytest

from helpers import graph_vault, layer_for, tree_files


@pytest.fixture
def graph_root(tmp_path):
    root = tmp_path / "groot"
    root.mkdir()
    graph_vault(root)
    return root


def test_rg100_the_plain_run_answers_the_measured_counts(
        graph_root, out_dir):
    before = tree_files(graph_root)
    layer = layer_for(graph_root, out_dir)
    payload = layer.call("render_graph", {"path": "gv"})
    assert payload["ok"] is True
    assert payload["nodes"] == 4
    assert payload["edges"] == 3
    assert payload["components"] == 2
    assert "focused" not in payload and "groups" not in payload
    assert payload["files"][0]["name"] == "graph.svg"
    assert (out_dir / payload["output_dir"] / "handoff"
            / "graph.svg").is_file()
    # the originals stay untouched
    assert tree_files(graph_root) == before


def test_rg100_the_reply_never_names_a_note(graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    payload = layer.call("render_graph", {"path": "gv", "color_by": "tag",
                                          "focus": "b.md", "depth": 1})
    blob = json.dumps(payload, ensure_ascii=False)
    for word in ("a.md", "b.md", "c.md", "d.md", "zz"):
        assert word not in blob
    # the groups carry the tag names, not the note names
    assert payload["groups"] == [
        {"color": "#0072B2", "count": 1, "key": "x"},
        {"color": "#E69F00", "count": 1, "key": "y"}]


def test_rg100_the_note_names_ride_the_svg_alone(graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    payload = layer.call("render_graph", {"path": "gv"})
    rel = "%s/handoff/graph.svg" % payload["output_dir"]
    read = layer.call("read_handoff", {"path": rel})
    assert "a.md" in read["content"] and "b.md" in read["content"]


def test_rg100_the_focus_narrows_the_neighborhood(graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    payload = layer.call("render_graph", {"path": "gv", "focus": "b.md",
                                          "depth": 1})
    assert payload["nodes"] == 3
    assert payload["edges"] == 3
    assert payload["focused"] is True


def test_rg100_the_predicates_narrow_the_drawing(graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    kept = layer.call("render_graph", {"path": "gv", "where": ["tag:x"]})
    assert kept["nodes"] == 1 and kept["edges"] == 0
    with pytest.raises(Exception) as e:
        layer.call("render_graph", {"path": "gv",
                                    "where": ["tag:x", "tag:y"]})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "graph_empty"
    # the refused run wrote nothing
    runs = [p for p in out_dir.iterdir() if p.is_dir()]
    assert len(runs) == 1


def test_rg100_the_saved_search_narrows_the_drawing(graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    (graph_root / "gv" / ".sieve-notes").mkdir()
    (graph_root / "gv" / ".sieve-notes" / "searches.json").write_text(
        json.dumps({"schema": 1, "searches": [
            {"name": "xのみ", "where": ["tag:x"]}]},
            ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    payload = layer.call("render_graph", {"path": "gv",
                                          "search": "xのみ"})
    assert payload["nodes"] == 1 and payload["edges"] == 0


def test_rg100_the_theme_swaps_the_ink(graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    plain = layer.call("render_graph", {"path": "gv"})
    themed = layer.call("render_graph", {"path": "gv",
                                         "theme": "currentcolor"})
    plain_svg = (out_dir / plain["output_dir"] / "handoff"
                 / "graph.svg").read_text("utf-8")
    themed_svg = (out_dir / themed["output_dir"] / "handoff"
                  / "graph.svg").read_text("utf-8")
    assert "currentColor" in themed_svg
    assert 'fill="white"' not in themed_svg
    assert 'fill="white"' in plain_svg


def test_rg100_the_orphan_marks_ride_the_drawing(graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    plain = layer.call("render_graph", {"path": "gv"})
    marked = layer.call("render_graph", {"path": "gv",
                                         "mark_orphans": True})
    plain_svg = (out_dir / plain["output_dir"] / "handoff"
                 / "graph.svg").read_text("utf-8")
    marked_svg = (out_dir / marked["output_dir"] / "handoff"
                  / "graph.svg").read_text("utf-8")
    assert marked_svg != plain_svg


def test_rg100_the_same_input_draws_the_same_bytes(graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    first = layer.call("render_graph", {"path": "gv"})
    second = layer.call("render_graph", {"path": "gv", "name": "again"})
    one = (out_dir / first["output_dir"] / "handoff" / "graph.svg"
           ).read_bytes()
    two = (out_dir / second["output_dir"] / "handoff" / "graph.svg"
           ).read_bytes()
    assert one == two


def test_rg100_the_refusals_answer_the_closed_words(graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    runs = len([p for p in out_dir.iterdir() if p.is_dir()])
    with pytest.raises(Exception) as e:
        layer.call("render_graph", {"path": "gv", "focus": "zz.md"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "focus_not_found"
    assert len([p for p in out_dir.iterdir() if p.is_dir()]) == runs


def test_rg100_the_shapes_outside_the_engine_refuse(
        graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    cases = [
        {"path": "gv", "depth": 1},
        {"path": "gv", "depth": 6, "focus": "b.md"},
        {"path": "gv", "color_by": "stars"},
        {"path": "gv", "theme": "dark"},
    ]
    for args in cases:
        with pytest.raises(Exception) as e:
            layer.call("render_graph", args)
        assert e.value.code == "invalid_arguments", (args, e.value.code)


def test_rg100_the_missing_folder_refuses(graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("render_graph", {"path": "missing"})
    assert e.value.code == "not_found"


def test_rg100_the_out_of_root_paths_refuse(graph_root, out_dir):
    layer = layer_for(graph_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("render_graph", {"path": "../gv"})
    assert e.value.code == "path_not_allowed"


def test_rg100_the_declared_arguments_are_the_accepted_ones(
        graph_root, out_dir):
    from sieve_mcp_server import protocol
    schema = protocol._TOOL_SCHEMAS["render_graph"]
    assert set(schema["properties"]) == {
        "path", "focus", "depth", "search", "where", "color_by",
        "theme", "mark_orphans", "aliases", "name"}
    assert schema["required"] == ["path"]
    assert schema["additionalProperties"] is False


def test_rg100_the_numbered_names_map_the_drawn_file(tmp_path, out_dir):
    from helpers import build_fixture
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    root = tmp_path / "nroot"
    root.mkdir()
    build_fixture(root)
    graph_vault(root)
    layer = ToolLayer(Spaces([str(root)], str(out_dir),
                             numbered_names=True))
    payload = layer.call("render_graph", {"path": "gv"})
    assert payload["files"][0]["name"] == "0001.svg"
    run = out_dir / payload["output_dir"]
    assert (run / "handoff" / "0001.svg").is_file()
    mapping = json.loads(
        (run / "local" / "names.json").read_text(encoding="utf-8"))
    assert mapping["names"] == {"0001.svg": "graph.svg"}
    assert mapping["tool"] == "render_graph"
    raw = json.dumps(payload, ensure_ascii=False)
    assert "graph.svg" not in raw
    # the numbered copy reads back through the numbered name
    read = layer.call("read_handoff",
                      {"path": "%s/handoff/0001.svg"
                       % payload["output_dir"]})
    assert "a.md" in read["content"]

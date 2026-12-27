"""The site-graph switches of the folder html export over the measured
sample: the backlinks section, the neighborhood figure, the whole-site
graph page and the figure coloring ride the engine's own flags, the
reply carries the engine's return numbers and words with the graph
page's manifest row alone - the note bodies, the broken-link names and
the tag names stay out of every reply, the broken combinations answer
the closed word before any run, and the calls without the switches
answer the 0.16.0 bytes."""

import json

import pytest

from helpers import layer_for, tree_files


def numbered_layer(root_dir, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    return ToolLayer(Spaces([str(root_dir)], str(out_dir),
                            numbered_names=True))

# the measured sample: the four notes the readable-site design values
# ride (the bytes pin the manifest digest below)
SITE_FILES = {
    "a.md": "---\ntags: [x]\n---\n\n# A\n\n[[b]] [[c]] [[zz]]\n",
    "b.md": "---\ntags: [y]\n---\n\n# B\n\n[[c]]\n",
    "c.md": "# C\n",
    "d.md": "# D\n",
}

FULL_FLAGS = {"backlinks": True, "local_graph": True, "local_depth": 1,
              "graph_page": True, "graph_color": "tag"}

# the reply keys the engine's own carried numbers ride beside: the
# fixed seats of the export reply
_EXPORT_REPLY_FIXED = ("ok", "tool", "output_dir", "files")

# the design digest of the full-flag site: the engine's own manifest
# digest over the produced files
DESIGN_MANIFEST_SHA256 = \
    "763bf9b20bf781c35ea282c2d699a84598b556a68f1bd034bb53d060fcfbb87c"

_LEAKS = ("zz", "# A", "# B", "# C", "# D", "[[b]]", "[[c]]",
          "tags: [x]", "tags: [y]", "site/", "site\\")

REFUSALS = [
    ({"path": "site", "format": "html", "graph_color": "tag"},
     "the color word alone"),
    ({"path": "site", "format": "html", "local_depth": 1},
     "the depth alone"),
    ({"path": "site", "format": "html", "graph_color": "bright"},
     "the unknown color word"),
    ({"path": "site", "format": "html", "local_graph": True,
      "local_depth": 0}, "the depth under one"),
    ({"path": "site", "format": "html", "local_graph": True,
      "local_depth": 4}, "the depth over three"),
    ({"path": "site/a.md", "format": "html", "backlinks": True},
     "the backlinks on the single note"),
    ({"path": "site/a.md", "format": "html", "graph_page": True},
     "the graph page on the single note"),
    ({"path": "site", "format": "epub", "graph_page": True},
     "the graph page on the epub"),
    ({"path": "site", "format": "slides", "graph_page": True},
     "the graph page on the slides"),
    ({"path": "site/c.md", "format": "html", "local_depth": 1},
     "the depth on the single note"),
]


@pytest.fixture
def site_root(tmp_path):
    root = tmp_path / "root"
    site = root / "site"
    site.mkdir(parents=True)
    for name, body in SITE_FILES.items():
        (site / name).write_text(body, encoding="utf-8", newline="\n")
    return root


def test_sg100_the_full_flags_answer_the_measured_values(
        site_root, out_dir):
    layer = layer_for(site_root, out_dir)
    payload = layer.call("export_notes",
                         {"path": "site", "format": "html", **FULL_FLAGS})
    assert payload["ok"] is True
    assert payload["tool"] == "export_notes"
    assert payload["pages"] == 4
    assert payload["exit_code"] == 0
    assert [row["path"] for row in payload["manifest"]] == \
        ["a.html", "b.html", "c.html", "d.html", "graph.html",
         "sitemap.html"]
    assert payload["manifest_sha256"] == DESIGN_MANIFEST_SHA256
    assert [row["name"] for row in payload["files"]] == \
        ["a.html", "b.html", "c.html", "d.html", "graph.html",
         "sitemap.html"]
    run = out_dir / payload["output_dir"]
    graph = (run / "handoff" / "graph.html").read_bytes()
    assert b"<svg" in graph
    # the colored figures carry their legend; the plain coloring
    # carries none
    plain = layer.call("export_notes",
                       {"path": "site", "format": "html",
                        "graph_page": True})
    plain_graph = (out_dir / plain["output_dir"] / "handoff"
                   / "graph.html").read_bytes()
    assert plain_graph != graph


def test_sg100_no_note_text_or_tag_name_enters_the_reply(
        site_root, out_dir):
    layer = layer_for(site_root, out_dir)
    payload = layer.call("export_notes",
                         {"path": "site", "format": "html", **FULL_FLAGS})
    blob = json.dumps(payload, ensure_ascii=False)
    assert all(word not in blob for word in _LEAKS)
    # the drawn pages carry the note text; the reply carries the
    # manifest rows alone
    single = layer.call("export_notes",
                        {"path": "site", "format": "html"})
    blob = json.dumps(single, ensure_ascii=False)
    assert all(word not in blob for word in _LEAKS)


def test_sg100_the_plain_export_stays_the_plain_export(
        site_root, out_dir):
    layer = layer_for(site_root, out_dir)
    payload = layer.call("export_notes", {"path": "site",
                                          "format": "html"})
    assert payload["ok"] is True
    assert payload["pages"] == 4
    assert [row["path"] for row in payload["manifest"]] == \
        ["a.html", "b.html", "c.html", "d.html", "sitemap.html"]
    run = out_dir / payload["output_dir"]
    html = (run / "handoff" / "a.html").read_text(encoding="utf-8")
    assert 'class="backlinks"' not in html
    assert 'class="local-graph"' not in html
    assert "graph.html" not in html


def test_sg110_the_flags_shape_the_pages(site_root, out_dir):
    layer = layer_for(site_root, out_dir)
    payload = layer.call("export_notes",
                         {"path": "site", "format": "html",
                          "backlinks": True, "local_graph": True,
                          "local_depth": 1})
    run = out_dir / payload["output_dir"]
    page = (run / "handoff" / "b.html").read_text(encoding="utf-8")
    assert 'class="backlinks"' in page
    assert 'class="local-graph"' in page
    # the neighborhood of the center alone carries no figure
    lonely = (run / "handoff" / "d.html").read_text(encoding="utf-8")
    assert 'class="local-graph"' not in lonely
    # the color word rides beside the local graph alone (the graph
    # page is off here)
    colored = layer.call("export_notes",
                         {"path": "site", "format": "html",
                          "local_graph": True, "graph_color": "tag"})
    assert colored["ok"] is True


def test_sg110_the_refusals_ride_the_closed_words(site_root, out_dir):
    layer = layer_for(site_root, out_dir)
    before = tree_files(out_dir)
    for arguments, _label in REFUSALS:
        with pytest.raises(Exception) as e:
            layer.call("export_notes", arguments)
        assert e.value.code == "invalid_arguments", (arguments,
                                                     e.value.code)
    assert tree_files(out_dir) == before


def test_sg110_the_numbered_names_ride_the_graph_page(
        site_root, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    layer = numbered_layer(site_root, out)
    payload = layer.call("export_notes",
                         {"path": "site", "format": "html",
                          "graph_page": True})
    assert payload["ok"] is True
    names = [row["name"] for row in payload["files"]]
    assert "notes.epub" not in names
    # the produced html pages number themselves; the mapping answers
    # the produced name to the final name
    mapping_file = (out / payload["output_dir"] / "local"
                    / "names.json")
    import json as _json
    doc = _json.loads(mapping_file.read_text(encoding="utf-8"))
    mapping = doc["names"]
    assert sorted(mapping) == sorted(
        n for n in names if n.endswith(".html"))
    manifest_paths = [row["path"] for row in payload["manifest"]]
    assert sorted(manifest_paths) == sorted(names)
    graph_name = [numbered for numbered, produced in mapping.items()
                  if produced == "graph.html"]
    assert len(graph_name) == 1
    run = out / payload["output_dir"]
    graph = (run / "handoff" / graph_name[0]).read_bytes()
    assert b"<svg" in graph

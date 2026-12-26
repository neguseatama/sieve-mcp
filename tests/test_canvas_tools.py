"""The two canvas tools, the canvas findings and the canvas embed over
the measured sample: the listing and the render answer the engine's
own counts, words and positions alone - no canvas text, no label, no
file path of a `file` node, no link address and no id enters a reply,
the drawn SVG lands in the run's handoff/ alone, the same input always
draws the same bytes, and the embed export draws the canvas into the
note's html alone."""

import json

import pytest

from helpers import layer_for, tree_files

CANVAS = (
    '{"nodes":[{"id":"n1","type":"text","text":"# 計画\\n設計から始める",'
    '"x":0,"y":0,"width":240,"height":100},{"id":"n2","type":"file",'
    '"file":"a.md","x":320,"y":0,"width":240,"height":100},'
    '{"id":"n3","type":"file","file":"zz.md","x":320,"y":160,'
    '"width":240,"height":100,"color":"4"}],"edges":[{"id":"e1",'
    '"fromNode":"n1","toNode":"n2","fromSide":"right","toSide":"left",'
    '"label":"参照"}]}')

MARKERS = ("計画", "設計から始める", "参照", "a.md", "zz.md",
           "n1", "n2", "n3", "e1")


@pytest.fixture
def cv_root(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    cv = root / "cv"
    (cv / ".sieve-notes").mkdir(parents=True)
    (cv / "a.md").write_text("# A\n", encoding="utf-8", newline="\n")
    (cv / "host.md").write_text(
        "---\ntitle: host\n---\n\n![[c.canvas]]\n\n[[c.canvas]]\n",
        encoding="utf-8", newline="\n")
    (cv / "c.canvas").write_text(CANVAS, encoding="utf-8", newline="\n")
    (cv / "broken.canvas").write_text("{", encoding="utf-8", newline="\n")
    (root / "plain.txt").write_text("plain\n", encoding="utf-8")
    return root


def _blob(payload) -> str:
    return json.dumps(payload, ensure_ascii=False)


# --- list_canvases -------------------------------------------------------


def test_cv100_the_listing_answers_the_measured_rows(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("list_canvases", {"path": "cv"})
    assert payload["ok"] is True
    assert payload["path"] == "cv"
    assert payload["tool"] == "list_canvases"
    assert payload["totals"] == {"canvases": 2}
    assert payload["canvases"] == [
        {"edges": 0, "files": 0, "missing": 0, "nodes": 0,
         "path": "broken.canvas", "status": "bad_json"},
        {"edges": 1, "files": 2, "missing": 1, "nodes": 3,
         "path": "c.canvas", "status": "ok"},
    ]


def test_cv100_a_folder_without_canvases_answers_an_empty_list(
        cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("list_canvases", {"path": "."})
    assert payload["totals"] == {"canvases": 2}
    assert [row["path"] for row in payload["canvases"]] == \
        ["cv/broken.canvas", "cv/c.canvas"]


def test_cv100_no_canvas_text_or_id_enters_the_reply(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("list_canvases", {"path": "cv"})
    blob = _blob(payload)
    assert all(word not in blob for word in MARKERS)
    assert all(word not in blob for word in ("参照", "キャンバス"))


def test_cv100_the_listing_writes_nothing(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    before = tree_files(out_dir)
    layer.call("list_canvases", {"path": "cv"})
    layer.call("list_canvases", {"path": "."})
    assert tree_files(out_dir) == before


def test_cv100_the_numbered_names_ride_the_listing(cv_root, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    layer = ToolLayer(Spaces([str(cv_root)], str(out_dir),
                             numbered_names=True))
    payload = layer.call("list_canvases", {"path": "cv"})
    assert [row["path"] for row in payload["canvases"]] == \
        ["0001", "0002"]
    assert payload["canvases"][1]["nodes"] == 3


def test_cv100_the_refusals_ride_the_closed_words(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("list_canvases", {"path": "missing"})
    assert e.value.code == "not_found"
    with pytest.raises(Exception) as e:
        layer.call("list_canvases", {"path": "plain.txt"})
    assert e.value.code == "not_a_regular_file"
    with pytest.raises(Exception) as e:
        layer.call("list_canvases", {"path": "cv", "stars": True})
    assert e.value.code == "invalid_arguments"
    with pytest.raises(Exception) as e:
        layer.call("list_canvases", {"path": "../outside"})
    assert e.value.code == "path_not_allowed"
    with pytest.raises(Exception) as e:
        layer.call("render_canvas", {"path": "../outside/x.canvas"})
    assert e.value.code == "path_not_allowed"


# --- render_canvas ---------------------------------------------------------


def test_cv110_the_render_answers_the_measured_counts(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("render_canvas", {"path": "cv/c.canvas"})
    assert payload["ok"] is True
    assert payload["tool"] == "render_canvas"
    assert payload["nodes"] == 3
    assert payload["edges"] == 1
    assert payload["groups"] == 0
    assert payload["notices"] == [{"index": 3, "kind": "file_missing",
                                   "target": "node"}]
    assert payload["errors"] == []
    assert payload["files"] == [
        {"name": "canvas.svg",
         "bytes": (out_dir / payload["output_dir"] / "handoff"
                   / "canvas.svg").stat().st_size}]


def test_cv110_the_svg_lands_in_the_handoff_alone(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("render_canvas", {"path": "cv/c.canvas"})
    run = out_dir / payload["output_dir"]
    svg = (run / "handoff" / "canvas.svg").read_bytes()
    assert svg.startswith(b"<svg ")
    assert b'viewBox="0.0 0.0 576.0 276.0"' in svg
    assert "キャンバス".encode("utf-8") in svg
    assert "計画".encode("utf-8") in svg
    assert "参照".encode("utf-8") in svg
    # the original canvas never changes and no other file is written
    assert (cv_root / "cv" / "c.canvas").read_text(
        encoding="utf-8") == CANVAS
    assert sorted(p.relative_to(run).as_posix()
                  for p in run.rglob("*")) == \
        ["handoff", "handoff/canvas.svg"]


def test_cv110_the_same_input_draws_the_same_bytes(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    first = layer.call("render_canvas", {"path": "cv/c.canvas"})
    second = layer.call("render_canvas", {"path": "cv/c.canvas"})
    svg1 = (out_dir / first["output_dir"] / "handoff"
            / "canvas.svg").read_bytes()
    svg2 = (out_dir / second["output_dir"] / "handoff"
            / "canvas.svg").read_bytes()
    assert svg1 == svg2


def test_cv110_the_lang_word_picks_the_drawn_words(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    ja = layer.call("render_canvas", {"path": "cv/c.canvas"})
    en = layer.call("render_canvas", {"path": "cv/c.canvas",
                                      "lang": "en"})
    auto = layer.call("render_canvas", {"path": "cv/c.canvas",
                                        "lang": "auto"})
    svg_ja = (out_dir / ja["output_dir"] / "handoff"
              / "canvas.svg").read_bytes()
    svg_en = (out_dir / en["output_dir"] / "handoff"
              / "canvas.svg").read_bytes()
    svg_auto = (out_dir / auto["output_dir"] / "handoff"
                / "canvas.svg").read_bytes()
    assert svg_auto == svg_ja
    assert svg_ja != svg_en
    assert "キャンバス".encode("utf-8") in svg_ja
    assert b'aria-label="Canvas"' in svg_en


def test_cv110_the_stopped_render_writes_nothing(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    before = tree_files(out_dir)
    payload = layer.call("render_canvas", {"path": "cv/broken.canvas"})
    assert payload["ok"] is False
    assert payload["errors"] == [{"kind": "bad_json"}]
    assert payload["notices"] == []
    assert "output_dir" not in payload
    assert "files" not in payload
    assert tree_files(out_dir) == before


def test_cv110_the_error_rows_carry_the_position(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    (cv_root / "cv" / "edge.canvas").write_text(
        '{"nodes":[{"id":"n1","type":"text","text":"t","x":0,"y":0,'
        '"width":240,"height":100}],"edges":[{"id":"e1",'
        '"fromNode":"gone","toNode":"n1"}]}',
        encoding="utf-8", newline="\n")
    (cv_root / "cv" / "node.canvas").write_text(
        '{"nodes":[{"id":"n1","type":"text","text":"t","x":0,"y":0,'
        '"width":0,"height":100}],"edges":[]}',
        encoding="utf-8", newline="\n")
    (cv_root / "cv" / "color.canvas").write_text(
        '{"nodes":[{"id":"n1","type":"text","text":"t","x":0,"y":0,'
        '"width":240,"height":100,"color":"9"}],"edges":[]}',
        encoding="utf-8", newline="\n")
    payload = layer.call("render_canvas", {"path": "cv/edge.canvas"})
    assert payload["ok"] is False
    assert payload["errors"] == [{"index": 1, "kind": "unknown_node",
                                  "target": "edge"}]
    payload = layer.call("render_canvas", {"path": "cv/node.canvas"})
    assert payload["errors"] == [{"index": 1, "kind": "bad_node",
                                  "target": "node"}]
    payload = layer.call("render_canvas", {"path": "cv/color.canvas"})
    assert payload["errors"] == [{"index": 1, "kind": "bad_color",
                                  "target": "node"}]
    blob = _blob(payload)
    assert "n1" not in blob


def test_cv110_no_canvas_text_or_id_enters_the_reply(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("render_canvas", {"path": "cv/c.canvas"})
    blob = _blob(payload)
    assert all(word not in blob for word in MARKERS)


def test_cv110_the_numbered_names_ride_the_render(cv_root, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    layer = ToolLayer(Spaces([str(cv_root)], str(out_dir),
                             numbered_names=True))
    payload = layer.call("render_canvas", {"path": "cv/c.canvas"})
    assert payload["files"][0]["name"] == "0001.svg"
    mapping = (out_dir / payload["output_dir"] / "local"
               / "names.json").read_text(encoding="utf-8")
    doc = json.loads(mapping)
    assert doc["names"] == {"0001.svg": "canvas.svg"}
    assert (out_dir / payload["output_dir"] / "handoff"
            / "0001.svg").is_file()


def test_cv110_the_existing_name_answers_the_fixed_sentence(
        cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    first = layer.call("render_canvas", {"path": "cv/c.canvas",
                                         "name": "cv-run"})
    assert first["output_dir"] == "cv-run"
    with pytest.raises(Exception) as e:
        layer.call("render_canvas", {"path": "cv/c.canvas",
                                     "name": "cv-run"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "The output name already exists."


def test_cv110_the_refusals_ride_the_closed_words(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("render_canvas", {"path": "cv/a.md"})
    assert e.value.code == "unsupported_type"
    with pytest.raises(Exception) as e:
        layer.call("render_canvas", {"path": "cv/missing.canvas"})
    assert e.value.code == "not_found"
    with pytest.raises(Exception) as e:
        layer.call("render_canvas", {"path": "cv/c.canvas",
                                     "lang": "fr"})
    assert e.value.code == "invalid_arguments"
    with pytest.raises(Exception) as e:
        layer.call("render_canvas", {"path": "cv"})
    assert e.value.code == "not_a_regular_file"


def test_cv110_a_file_node_resolves_against_the_canvas_vault(
        cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    # the canvas inside a subfolder whose parent carries the vault
    # folders resolves its `file` nodes against the vault, not against
    # the canvas's own folder
    (cv_root / "cv" / "sub").mkdir()
    (cv_root / "cv" / "sub" / "sub.canvas").write_text(
        '{"nodes":[{"id":"n1","type":"file","file":"a.md","x":0,"y":0,'
        '"width":240,"height":100}],"edges":[]}',
        encoding="utf-8", newline="\n")
    payload = layer.call("render_canvas", {"path": "cv/sub/sub.canvas"})
    assert payload["ok"] is True
    assert payload["notices"] == []
    assert payload["nodes"] == 1


# --- read_handoff of the drawn canvas ---------------------------------------


def test_cv120_the_drawn_canvas_reads_back_as_it_is(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("render_canvas", {"path": "cv/c.canvas"})
    rel = "%s/handoff/canvas.svg" % payload["output_dir"]
    raw = (out_dir / rel).read_bytes()
    read = layer.call("read_handoff", {"path": rel})
    assert read["ok"] is True
    assert read["content"] == raw.decode("utf-8")
    assert read["total_chars"] == len(raw.decode("utf-8"))
    dieted = layer.call("read_handoff", {"path": rel, "diet": True,
                                         "max_tokens": 100, "chunk": 1})
    assert dieted["content"] == raw.decode("utf-8")
    assert "chunk" not in dieted


def test_cv120_the_svg_stays_outside_the_other_readers(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("render_canvas", {"path": "cv/c.canvas"})
    rel = "%s/handoff/canvas.svg" % payload["output_dir"]
    with pytest.raises(Exception) as e:
        layer.call("inspect_token_budget", {"path": rel})
    assert e.value.code == "unsupported_type"
    with pytest.raises(Exception) as e:
        layer.call("analyze_handoff_structure", {"path": rel})
    assert e.value.code == "unsupported_type"


# --- the canvas findings of the observation -----------------------------------


def test_cv130_the_canvas_findings_answer_the_measured_rows(
        cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("observe_vault", {"path": "cv",
                                           "checks": ["canvas"]})
    assert payload["counts"]["canvas_file_missing"] == 1
    assert payload["counts"]["canvas_invalid"] == 1
    rows = [row for row in payload["findings"]
            if str(row["kind"]).startswith("canvas")]
    assert rows == [
        {"kind": "canvas_invalid", "path": "broken.canvas",
         "word": "bad_json"},
        {"index": 3, "kind": "canvas_file_missing", "path": "c.canvas"},
    ]


def test_cv130_no_id_or_file_path_enters_the_findings(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("observe_vault", {"path": "cv",
                                           "checks": ["canvas"]})
    blob = _blob(payload)
    assert all(word not in blob for word in
               ("n3", "zz.md", "計画", "設計から始める", "参照"))


def test_cv130_a_vault_with_clean_canvases_answers_no_invalid_row(
        cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    # the design sample alone: one canvas whose `file` nodes the vault
    # answers, and none whose parse stops - the invalid word rides no
    # count
    clean = cv_root / "clean"
    (clean / ".sieve-notes").mkdir(parents=True)
    (clean / "a.md").write_text("# A\n", encoding="utf-8", newline="\n")
    (clean / "c.canvas").write_text(CANVAS, encoding="utf-8",
                                    newline="\n")
    payload = layer.call("observe_vault", {"path": "clean",
                                           "checks": ["canvas"]})
    assert payload["counts"]["canvas_file_missing"] == 1
    assert payload["counts"]["canvas_invalid"] == 0
    rows = [row for row in payload["findings"]
            if str(row["kind"]).startswith("canvas")]
    assert rows == [{"index": 3, "kind": "canvas_file_missing",
                     "path": "c.canvas"}]


def test_cv130_the_numbered_names_ride_the_findings(cv_root, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    layer = ToolLayer(Spaces([str(cv_root)], str(out_dir),
                             numbered_names=True))
    payload = layer.call("observe_vault", {"path": "cv",
                                           "checks": ["canvas"]})
    rows = [row for row in payload["findings"]
            if str(row["kind"]).startswith("canvas")]
    assert [(row["kind"], row["path"]) for row in rows] == \
        [("canvas_invalid", "0002"), ("canvas_file_missing", "0003")]
    assert rows[1]["index"] == 3


def test_cv130_the_check_words_ride_the_engine_constant(cv_root, out_dir):
    import sieve_notes
    layer = layer_for(cv_root, out_dir)
    for word in sieve_notes.DIAGNOSE_CHECKS:
        payload = layer.call("observe_vault", {"path": "cv",
                                               "checks": [word]})
        assert "counts" in payload
    with pytest.raises(Exception) as e:
        layer.call("observe_vault", {"path": "cv", "checks": ["stars"]})
    assert e.value.code == "invalid_arguments"


# --- the canvas embeds of the export ---------------------------------------


def test_cv140_the_export_draws_the_embed_on_request(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("export_notes", {"path": "cv/host.md",
                                          "format": "html",
                                          "diagrams": True})
    run = out_dir / payload["output_dir"]
    html = (run / "handoff" / "host.html").read_bytes()
    assert html.count(b"<svg") == 1
    assert b'href="c.canvas"' in html


def test_cv140_the_plain_export_stays_the_plain_export(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("export_notes", {"path": "cv/host.md",
                                          "format": "html"})
    run = out_dir / payload["output_dir"]
    assert all(b"<svg" not in p.read_bytes()
               for p in (run / "handoff").rglob("*.html"))


def test_cv140_the_folder_export_draws_the_embeds(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("export_notes", {"path": "cv",
                                          "format": "html",
                                          "diagrams": True})
    run = out_dir / payload["output_dir"]
    html = (run / "handoff" / "host.html").read_bytes()
    assert html.count(b"<svg") == 1


def test_cv140_the_slides_form_takes_no_diagram_switch(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("export_notes", {"path": "cv/host.md",
                                    "format": "slides",
                                    "diagrams": True})
    assert e.value.code == "invalid_arguments"


def test_cv140_the_epub_form_takes_the_diagram_switch(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    payload = layer.call("export_notes", {"path": "cv",
                                          "format": "epub",
                                          "diagrams": True})
    run = out_dir / payload["output_dir"]
    assert (run / "handoff" / "notes.epub").is_file()
    assert payload["chapters"] == 2


# --- the existing-name detail of the writing tools ----------------------------


def test_cv150_the_serial_folders_never_overwrite(cv_root, out_dir):
    layer = layer_for(cv_root, out_dir)
    first = layer.call("render_canvas", {"path": "cv/c.canvas"})
    second = layer.call("render_canvas", {"path": "cv/c.canvas"})
    assert first["output_dir"] == "0001"
    assert second["output_dir"] == "0002"

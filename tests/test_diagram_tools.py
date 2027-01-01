"""The two diagram tools and the math findings over the measured
sample: the listing and the render answer the engine's own numbers,
words and fence lines alone - no code line, no label, no cell value
and no command name the note wrote enters a reply, the drawn SVG
lands in the run's handoff/ alone, and the same input always draws
the same bytes."""

import json

import pytest

from helpers import layer_for, tree_files

GANTT_NOTE = (
    "# 計画\n\n```mermaid\ngantt\ntitle Plan\ndateFormat YYYY-MM-DD\n"
    "section A\nDesign :a1, 2026-01-05, 5d\nBuild :after a1, 7d\n"
    "section B\nTest :crit, 2026-01-20, 3d\n```\n")

FIGS_NOTE = (
    "# 図\n\n```chart\ntype: bar\nlabels: [1月, 2月, 3月]\n"
    "values: [12, 18, 9]\n```\n\n```mermaid\nstateDiagram-v2\n"
    "[*] --> Idle\nIdle --> Running : start\n```\n\n"
    "```mermaid\nflowchart LR\nA --> B\n```\n")

ER_NOTE = (
    "```mermaid\nerDiagram\nCUSTOMER ||--o{ ORDER : places\n"
    "ORDER ||--|{ ITEM : contains\nCUSTOMER {\nstring name\n"
    "int id PK\n}\n```\n")

MATH_NOTE = (
    "# a\n\nInline $\\frac{a}{b}$ and $\\foo{x}$ here.\n\n$$\n"
    "\\textcolor{red}{x}\n$$\n\n$$\n"
    "\\begin{nosuchenv}x\\end{nosuchenv}\n"
    "$$\n")

GANTT_MARKERS = ("Design", "Build", "Test", "Plan", "a1")
FIGS_MARKERS = ("1月", "2月", "3月", "Idle", "Running", "flowchart")
ER_MARKERS = ("CUSTOMER", "ORDER", "ITEM", "places", "contains")
MATH_MARKERS = ("foo", "nosuchenv", "frac")


@pytest.fixture
def dg_root(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    dg = root / "dg"
    dg.mkdir()
    (dg / "plan.md").write_text(GANTT_NOTE, encoding="utf-8",
                                newline="\n")
    (dg / "figs.md").write_text(FIGS_NOTE, encoding="utf-8",
                                newline="\n")
    (dg / "er.md").write_text(ER_NOTE, encoding="utf-8", newline="\n")
    (dg / "sd.md").write_text(
        "```mermaid\nstateDiagram-v2\n[*] --> Idle\n"
        "Idle --> Running : start\nRunning --> Idle : stop\n"
        "Running --> [*]\n```\n", encoding="utf-8", newline="\n")
    math = root / "math"
    math.mkdir()
    (math / "a.md").write_text(MATH_NOTE, encoding="utf-8",
                               newline="\n")
    (root / "plain.txt").write_text("plain\n", encoding="utf-8")
    return root


def _blob(payload) -> str:
    return json.dumps(payload, ensure_ascii=False)


# --- list_diagrams -------------------------------------------------------


def test_dg100_the_listing_answers_the_measured_fences(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("list_diagrams", {"path": "dg"})
    assert payload["ok"] is True
    assert payload["path"] == "dg"
    assert payload["tool"] == "list_diagrams"
    assert payload["totals"] == {"blocks": 6, "notes": 4}
    rows = {row["note"]: row for row in payload["notes"]}
    assert set(rows) == {"er.md", "figs.md", "plan.md", "sd.md"}
    blocks = rows["figs.md"]["blocks"]
    assert [(b["index"], b["lang"], b["start"], b["end"], b["ok"])
            for b in blocks] == [
        (1, "chart", 3, 7, True),
        (2, "mermaid", 9, 13, True),
        (3, "mermaid", 15, 18, True)]
    assert all(b["notices"] == {} and b["errors"] == {} for b in blocks)
    blocks = rows["sd.md"]["blocks"]
    assert [(b["index"], b["lang"], b["start"], b["end"], b["ok"])
            for b in blocks] == [(1, "mermaid", 1, 7, True)]


def test_dg100_the_counts_ride_the_closed_words(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "broken.md").write_text(
        "```mermaid\ngantt\ndateFormat YYYY-MM-DD\nTask :2026-13-40, 5d\n"
        "```\n\n```mermaid\nstateDiagram-v2\n[*] --> Idle\n"
        "note right of Idle : hi\n```\n", encoding="utf-8", newline="\n")
    payload = layer.call("list_diagrams", {"path": "dg"})
    assert payload["totals"] == {"blocks": 8, "notes": 5}
    rows = {row["note"]: row for row in payload["notes"]}
    blocks = rows["broken.md"]["blocks"]
    assert [(b["index"], b["lang"], b["start"], b["end"], b["ok"])
            for b in blocks] == [
        (1, "mermaid", 1, 5, False),
        (2, "mermaid", 7, 11, True)]
    assert blocks[0]["errors"] == {"bad_date": 1}
    assert blocks[0]["notices"] == {}
    assert blocks[1]["ok"] is True
    assert blocks[1]["notices"] == {"unsupported_directive": 1}
    assert blocks[1]["errors"] == {}


def test_dg100_the_single_note_answers_alone(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("list_diagrams", {"path": "dg/plan.md"})
    assert payload["path"] == "dg/plan.md"
    assert payload["totals"] == {"blocks": 1, "notes": 1}
    assert payload["notes"] == [
        {"blocks": [{"end": 12, "errors": {}, "index": 1,
                     "lang": "mermaid", "notices": {}, "ok": True,
                     "start": 3}],
         "note": "dg/plan.md"}]


def test_dg100_the_note_without_fences_answers_an_empty_list(
        dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "quiet.md").write_text("# 静\n\n本文\n",
                                             encoding="utf-8",
                                             newline="\n")
    payload = layer.call("list_diagrams", {"path": "dg/quiet.md"})
    assert payload["totals"] == {"blocks": 0, "notes": 1}
    assert payload["notes"][0]["blocks"] == []


def test_dg100_the_carried_lists_cut_at_the_map_cap(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    fences = "\n\n".join(
        "```mermaid\nflowchart LR\nN%d --> M%d\n```" % (i, i)
        for i in range(201))
    (dg_root / "dg" / "many.md").write_text("# 多\n\n" + fences + "\n",
                                            encoding="utf-8",
                                            newline="\n")
    payload = layer.call("list_diagrams", {"path": "dg/many.md"})
    assert payload["truncated"] is True
    assert payload["totals"] == {"blocks": 201, "notes": 1}
    assert len(payload["notes"][0]["blocks"]) == 200
    assert payload["notes"][0]["blocks"][0]["index"] == 1


def test_dg100_the_refusals_ride_the_closed_words(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("list_diagrams", {"path": "dg/missing.md"})
    assert e.value.code == "not_found"
    with pytest.raises(Exception) as e:
        layer.call("list_diagrams", {"path": "plain.txt"})
    assert e.value.code == "unsupported_type"
    with pytest.raises(Exception) as e:
        layer.call("list_diagrams", {"path": "dg", "stars": True})
    assert e.value.code == "invalid_arguments"


def test_dg100_no_code_line_or_label_enters_the_reply(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("list_diagrams", {"path": "dg"})
    blob = _blob(payload)
    assert all(word not in blob for word in
               GANTT_MARKERS + FIGS_MARKERS + ER_MARKERS
               + ("gantt", "erDiagram"))
    assert all(word not in blob for word in ("dateFormat", "2026-01-05"))


def test_dg100_the_listing_writes_nothing(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    before = tree_files(out_dir)
    layer.call("list_diagrams", {"path": "dg"})
    layer.call("list_diagrams", {"path": "dg/figs.md"})
    assert tree_files(out_dir) == before


def test_dg100_the_numbered_names_ride_the_listing(dg_root, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    layer = ToolLayer(Spaces([str(dg_root)], str(out_dir),
                             numbered_names=True))
    payload = layer.call("list_diagrams", {"path": "dg"})
    assert [row["note"] for row in payload["notes"]] == \
        ["0001", "0002", "0003", "0004"]


# --- render_diagram --------------------------------------------------------


def test_dg110_the_render_answers_the_measured_counts(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("render_diagram", {"path": "dg/plan.md"})
    assert payload["ok"] is True
    assert payload["tool"] == "render_diagram"
    assert payload["sections"] == 2
    assert payload["tasks"] == 3
    assert payload["exit_code"] == 0
    assert payload["notices"] == []
    assert payload["errors"] == []
    assert payload["files"] == [
        {"name": "diagram.svg",
         "bytes": (out_dir / payload["output_dir"] / "handoff"
                   / "diagram.svg").stat().st_size}]


def test_dg110_the_svg_lands_in_the_handoff_alone(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("render_diagram", {"path": "dg/plan.md"})
    run = out_dir / payload["output_dir"]
    svg = (run / "handoff" / "diagram.svg").read_bytes()
    assert svg.startswith(b"<svg ")
    assert b'role="img"' in svg
    assert b"Design" in svg and b"Test" in svg
    # the original note never changes and no other file is written
    assert (dg_root / "dg" / "plan.md").read_text(
        encoding="utf-8") == GANTT_NOTE
    assert sorted(p.relative_to(run).as_posix()
                  for p in run.rglob("*")) == \
        ["handoff", "handoff/diagram.svg"]


def test_dg110_the_same_input_draws_the_same_bytes(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    first = layer.call("render_diagram", {"path": "dg/plan.md"})
    second = layer.call("render_diagram", {"path": "dg/plan.md"})
    svg1 = (out_dir / first["output_dir"] / "handoff"
            / "diagram.svg").read_bytes()
    svg2 = (out_dir / second["output_dir"] / "handoff"
            / "diagram.svg").read_bytes()
    assert svg1 == svg2


def test_dg110_the_design_values_ride_every_shape(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("render_diagram", {"path": "dg/figs.md",
                                            "block": 1})
    assert payload["series"] == 1 and payload["points"] == 3
    payload = layer.call("render_diagram", {"path": "dg/sd.md"})
    assert payload["nodes"] == 4 and payload["edges"] == 4
    payload = layer.call("render_diagram", {"path": "dg/figs.md",
                                            "block": 2})
    assert payload["nodes"] == 3 and payload["edges"] == 2
    payload = layer.call("render_diagram", {"path": "dg/figs.md",
                                            "block": 3})
    assert payload["nodes"] == 2 and payload["edges"] == 1
    payload = layer.call("render_diagram", {"path": "dg/er.md"})
    assert payload["entities"] == 3 and payload["relations"] == 2


def test_dg110_the_lang_word_picks_the_drawn_words(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    ja = layer.call("render_diagram", {"path": "dg/er.md",
                                       "lang": "ja"})
    en = layer.call("render_diagram", {"path": "dg/er.md",
                                       "lang": "en"})
    auto = layer.call("render_diagram", {"path": "dg/er.md",
                                         "lang": "auto"})
    svg_ja = (out_dir / ja["output_dir"] / "handoff"
              / "diagram.svg").read_bytes()
    svg_en = (out_dir / en["output_dir"] / "handoff"
              / "diagram.svg").read_bytes()
    svg_auto = (out_dir / auto["output_dir"] / "handoff"
                / "diagram.svg").read_bytes()
    assert svg_auto == svg_ja
    assert svg_ja != svg_en
    assert "ER図".encode("utf-8") in svg_ja
    assert b"ER diagram" in svg_en


def test_dg110_the_notices_draw_and_ride(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "noisy.md").write_text(
        "```mermaid\nstateDiagram-v2\n[*] --> Idle\nIdle --> [*]\n"
        "note right of Idle : hi\n```\n", encoding="utf-8", newline="\n")
    payload = layer.call("render_diagram", {"path": "dg/noisy.md"})
    assert payload["ok"] is True
    assert payload["exit_code"] == 1
    assert payload["notices"] == [{"kind": "unsupported_directive",
                                   "line": 4}]
    assert payload["errors"] == []
    assert (out_dir / payload["output_dir"] / "handoff"
            / "diagram.svg").is_file()
    assert "hi" not in _blob(payload)


def test_dg110_the_stopped_render_writes_nothing(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "broken.md").write_text(
        "```mermaid\ngantt\ndateFormat YYYY-MM-DD\nTask :2026-13-40, 5d\n"
        "```\n", encoding="utf-8", newline="\n")
    before = tree_files(out_dir)
    payload = layer.call("render_diagram", {"path": "dg/broken.md"})
    assert payload["ok"] is False
    assert payload["exit_code"] == 1
    assert payload["errors"] == [{"kind": "bad_date", "line": 3}]
    assert "output_dir" not in payload
    assert "files" not in payload
    assert tree_files(out_dir) == before


def test_dg110_the_block_number_rides_the_listing_count(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "code.md").write_text(
        "# 静\n\n```python\nprint(1)\n```\n", encoding="utf-8",
        newline="\n")
    with pytest.raises(Exception) as e:
        layer.call("render_diagram", {"path": "dg/figs.md", "block": 9})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "block_not_found"
    # a fence that is neither mermaid nor chart is no diagram block
    with pytest.raises(Exception) as e:
        layer.call("render_diagram", {"path": "dg/code.md"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "block_not_found"


def test_dg110_the_bare_code_file_rides_the_first_line(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "bare.txt").write_text(
        "type: bar\nlabels: [a, b]\nvalues: [1, 2]\n",
        encoding="utf-8", newline="\n")
    payload = layer.call("render_diagram", {"path": "bare.txt"})
    assert payload["ok"] is True
    assert payload["series"] == 1 and payload["points"] == 2
    (dg_root / "bare2.txt").write_text(
        "flowchart LR\nA --> B\n", encoding="utf-8", newline="\n")
    payload = layer.call("render_diagram", {"path": "bare2.txt"})
    assert payload["ok"] is True
    assert payload["nodes"] == 2 and payload["edges"] == 1


def test_dg110_the_refusals_ride_the_closed_words(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("render_diagram", {"path": "dg"})
    assert e.value.code == "not_a_regular_file"
    with pytest.raises(Exception) as e:
        layer.call("render_diagram", {"path": "dg/missing.md"})
    assert e.value.code == "not_found"
    with pytest.raises(Exception) as e:
        layer.call("render_diagram", {"path": "dg/plan.md",
                                      "lang": "fr"})
    assert e.value.code == "invalid_arguments"
    with pytest.raises(Exception) as e:
        layer.call("render_diagram", {"path": "dg/plan.md", "block": 0})
    assert e.value.code == "invalid_arguments"


def test_dg110_the_existing_name_answers_the_fixed_sentence(
        dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    first = layer.call("render_diagram", {"path": "dg/plan.md",
                                          "name": "dg-run"})
    assert first["output_dir"] == "dg-run"
    with pytest.raises(Exception) as e:
        layer.call("render_diagram", {"path": "dg/plan.md",
                                      "name": "dg-run"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "The output name already exists."


def test_dg110_no_label_or_code_line_enters_the_reply(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("render_diagram", {"path": "dg/plan.md"})
    blob = _blob(payload)
    assert all(word not in blob for word in GANTT_MARKERS)
    payload = layer.call("render_diagram", {"path": "dg/figs.md",
                                            "block": 1})
    blob = _blob(payload)
    assert all(word not in blob for word in FIGS_MARKERS[:3])
    assert "12" not in blob.replace('"bytes": ', "|")


def test_dg110_the_numbered_names_ride_the_render(dg_root, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    layer = ToolLayer(Spaces([str(dg_root)], str(out_dir),
                             numbered_names=True))
    payload = layer.call("render_diagram", {"path": "dg/plan.md"})
    assert payload["files"][0]["name"] == "0001.svg"
    mapping = (out_dir / payload["output_dir"] / "local"
               / "names.json").read_text(encoding="utf-8")
    doc = json.loads(mapping)
    assert doc["names"] == {"0001.svg": "diagram.svg"}
    assert (out_dir / payload["output_dir"] / "handoff"
            / "0001.svg").is_file()


# --- read_handoff of the drawn SVG -----------------------------------------


def test_dg120_the_drawn_svg_reads_back_as_it_is(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("render_diagram", {"path": "dg/plan.md"})
    rel = "%s/handoff/diagram.svg" % payload["output_dir"]
    raw = (out_dir / rel).read_bytes()
    read = layer.call("read_handoff", {"path": rel})
    assert read["ok"] is True
    assert read["content"] == raw.decode("utf-8")
    assert read["total_chars"] == len(raw.decode("utf-8"))
    dieted = layer.call("read_handoff", {"path": rel, "diet": True,
                                         "max_tokens": 100, "chunk": 1})
    assert dieted["content"] == raw.decode("utf-8")
    assert "chunk" not in dieted


def test_dg120_the_svg_stays_outside_the_other_readers(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("render_diagram", {"path": "dg/plan.md"})
    rel = "%s/handoff/diagram.svg" % payload["output_dir"]
    with pytest.raises(Exception) as e:
        layer.call("inspect_token_budget", {"path": rel})
    assert e.value.code == "unsupported_type"
    with pytest.raises(Exception) as e:
        layer.call("analyze_handoff_structure", {"path": rel})
    assert e.value.code == "unsupported_type"


# --- the math findings of the observation -----------------------------------


def test_dg130_the_math_findings_answer_the_measured_rows(
        dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("observe_vault", {"path": "math",
                                           "checks": ["math"]})
    assert payload["counts"]["math_not_rendered"] == 3
    rows = [row for row in payload["findings"]
            if row["kind"] == "math_not_rendered"]
    assert [(row["line"], row["reason"], row["command"])
            for row in rows] == [
        (3, "unsupported_command", "other"),
        (5, "unsupported_command", "textcolor"),
        (9, "unsupported_environment", "other")]


def test_dg130_no_command_name_the_note_wrote_enters_the_reply(
        dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("observe_vault", {"path": "math",
                                           "checks": ["math"]})
    blob = _blob(payload)
    assert all(word not in blob for word in MATH_MARKERS)


def test_dg130_the_check_words_ride_the_engine_constant(dg_root, out_dir):
    import sieve_notes
    layer = layer_for(dg_root, out_dir)
    for word in sieve_notes.DIAGNOSE_CHECKS:
        payload = layer.call("observe_vault", {"path": "math",
                                               "checks": [word]})
        assert "counts" in payload
    with pytest.raises(Exception) as e:
        layer.call("observe_vault", {"path": "math", "checks": ["stars"]})
    assert e.value.code == "invalid_arguments"


# --- the diagrams switch of the export ---------------------------------------


def test_dg140_the_export_draws_the_fences_on_request(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("export_notes", {"path": "dg",
                                          "format": "html",
                                          "diagrams": True})
    run = out_dir / payload["output_dir"]
    svgs = [p.relative_to(run / "handoff").as_posix()
            for p in (run / "handoff").rglob("*.html")
            if b"<svg" in p.read_bytes()]
    assert sorted(svgs) == ["er.html", "figs.html", "plan.html",
                            "sd.html"]


def test_dg140_the_plain_export_stays_the_plain_export(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("export_notes", {"path": "dg",
                                          "format": "html"})
    run = out_dir / payload["output_dir"]
    assert all(b"<svg" not in p.read_bytes()
               for p in (run / "handoff").rglob("*.html"))


def test_dg140_the_slides_form_takes_no_diagram_switch(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("export_notes", {"path": "dg/plan.md",
                                    "format": "slides",
                                    "diagrams": True})
    assert e.value.code == "invalid_arguments"


def test_dg140_the_epub_form_takes_the_diagram_switch(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    payload = layer.call("export_notes", {"path": "dg",
                                          "format": "epub",
                                          "diagrams": True})
    run = out_dir / payload["output_dir"]
    assert (run / "handoff" / "notes.epub").is_file()
    assert payload["chapters"] == 4


# --- the existing-name detail of the writing tools ----------------------------


def test_dg150_the_existing_name_answers_the_fixed_sentence_everywhere(
        dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    first = layer.call("prepare_for_sharing", {"path": "plain.txt",
                                               "name": "twice"})
    assert first["output_dir"] == "twice"
    for name, args in (
            ("prepare_for_sharing", {"path": "plain.txt", "name": "twice"}),
            ("export_notes", {"path": "dg/plan.md", "format": "html",
                              "name": "twice"}),
            ("render_diagram", {"path": "dg/plan.md", "name": "twice"})):
        with pytest.raises(Exception) as e:
            layer.call(name, args)
        assert e.value.code == "invalid_arguments", name
        assert e.value.detail == "The output name already exists.", name


def test_dg150_the_serial_folders_never_overwrite(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    first = layer.call("prepare_for_sharing", {"path": "plain.txt"})
    second = layer.call("prepare_for_sharing", {"path": "plain.txt"})
    assert first["output_dir"] == "0001"
    assert second["output_dir"] == "0002"


# --- the sequence, mind map and timeline shapes -----------------------------


def test_dg160_the_newer_shapes_ride_their_own_count_items(
        dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "shapes.md").write_text(
        "```mermaid\nsequenceDiagram\nparticipant A\nparticipant B\n"
        "A->>B: hello\nB->>A: hi\n```\n\n"
        "```mermaid\nmindmap\nroot(計画)\n  保存\n  検索\n    全文\n"
        "  出力\n```\n\n"
        "```mermaid\ntimeline\ntitle 歴史\n2020 : 事件A\n"
        "2021 : 事件B : 事件C\n```\n",
        encoding="utf-8", newline="\n")
    payload = layer.call("render_diagram", {"path": "dg/shapes.md",
                                            "block": 1})
    assert payload["participants"] == 2 and payload["messages"] == 2
    payload = layer.call("render_diagram", {"path": "dg/shapes.md",
                                            "block": 2})
    assert payload["nodes"] == 5 and payload["depth"] == 3
    assert payload["notices"] == [{"kind": "unsupported_shape",
                                   "line": 2}]
    payload = layer.call("render_diagram", {"path": "dg/shapes.md",
                                            "block": 3})
    assert payload["sections"] == 0 and payload["periods"] == 2
    assert payload["events"] == 3


def test_dg160_the_newer_shapes_list_with_the_other_fences(
        dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "shapes.md").write_text(
        "```mermaid\nsequenceDiagram\nparticipant A\nparticipant B\n"
        "A->>B: hello\n```\n\n"
        "```mermaid\nmindmap\nroot(計画)\n  保存\n```\n\n"
        "```mermaid\ntimeline\ntitle 歴史\n2020 : 事件A\n```\n",
        encoding="utf-8", newline="\n")
    payload = layer.call("list_diagrams", {"path": "dg/shapes.md"})
    assert payload["totals"] == {"blocks": 3, "notes": 1}
    blocks = payload["notes"][0]["blocks"]
    assert [(b["index"], b["lang"], b["ok"]) for b in blocks] == \
        [(1, "mermaid", True), (2, "mermaid", True),
         (3, "mermaid", True)]


def test_dg160_no_shape_label_enters_the_render_reply(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "shapes.md").write_text(
        "```mermaid\nsequenceDiagram\nparticipant 客\nparticipant 店\n"
        "客->>店: 注文\n```\n\n"
        "```mermaid\nmindmap\nroot(計画)\n  保存\n```\n",
        encoding="utf-8", newline="\n")
    payload = layer.call("render_diagram", {"path": "dg/shapes.md"})
    blob = _blob(payload)
    assert all(word not in blob for word in ("客", "店", "注文", "計画",
                                             "保存"))


# --- the 0.39.0 shapes: the journey, the quadrant chart and the class
# diagram, with the drawing walk over every kind the editor ships
# -----------------------------------------------------------------------

JOURNEY_CODE = ("journey\n  title 一日\n  section 朝\n"
                "    起きる: 3: 私\n    食べる: 5: 私, 猫\n"
                "  section 昼\n    働く: 2: 私")
QUADRANT_CODE = ("quadrantChart\n  title 配置\n  x-axis 左 --> 右\n"
                 "  y-axis 下 --> 上\n  quadrant-1 一\n  quadrant-2 二\n"
                 "  quadrant-3 三\n  quadrant-4 四\n"
                 "  案A: [0.3, 0.6]\n  案B: [0.8, 0.2]")
CLASS_CODE = ("classDiagram\n  class Animal {\n    +name\n"
              "    +speak()\n  }\n  class Dog\n  Animal <|-- Dog")

# the reply keys the count items never ride: the fixed seats of the
# render reply
_REPLY_FIXED_KEYS = frozenset((
    "ok", "tool", "errors", "exit_code", "notices",
    "files", "output_dir",
))


CANVAS_SAMPLE = (
    '{"nodes":[{"id":"n1","type":"text","text":"# 計画\\n設計から始める",'
    '"x":0,"y":0,"width":240,"height":100},{"id":"n2","type":"file",'
    '"file":"a.md","x":320,"y":0,"width":240,"height":100}],'
    '"edges":[{"id":"e1","fromNode":"n1","toNode":"n2",'
    '"fromSide":"right","toSide":"left","label":"参照"}]}')

# the two fence bodies this server carries itself: the packet and the
# block diagrams draw whatever insert menu the installed editor ships,
# so the completeness walk never depends on its version
PACKET_BODY = ("```mermaid\npacket-beta\n  title 通信の形式\n"
               "  0-15: \"送信元ポート\"\n  16-31: \"宛先ポート\"\n"
               "  32-63: \"シーケンス番号\"\n```")
BLOCK_BODY = ("```mermaid\nblock-beta\n  columns 3\n"
              "  a[\"入力\"] b[\"処理\"] c[\"出力\"]\n"
              "  d[\"保存\"]:3\n```")
RADAR_BODY = ("```mermaid\nradar-beta\n  title 能力\n"
              "  axis a[\"速さ\"], b[\"力\"], c[\"技\"]\n"
              "  curve x[\"A\"]{3, 4, 5}\n  curve y[\"B\"]{5, 3, 2}\n"
              "  max 5\n```")
SERVER_BODIES = (("packet", PACKET_BODY), ("block", BLOCK_BODY),
                 ("radar", RADAR_BODY))


@pytest.fixture
def kinds_root(tmp_path):
    """One note per kind the editor's insert menu ships, each body
    riding the fence it carries (the kinds after the XY chart included
    as they arrive), the two notes whose fences this server carries
    itself, and one `.canvas` file beside them."""
    import sieve_tray_editor
    root = tmp_path / "root"
    dg = root / "kinds"
    dg.mkdir(parents=True)
    bodies = sieve_tray_editor.DIAGRAM_INSERT_BODIES
    for kind in sorted(bodies):
        (dg / ("%s.md" % kind)).write_text(bodies[kind]["ja"] + "\n",
                                           encoding="utf-8",
                                           newline="\n")
    for name, body in SERVER_BODIES:
        (dg / ("%s.md" % name)).write_text(body + "\n",
                                           encoding="utf-8",
                                           newline="\n")
    cv = root / "cv"
    cv.mkdir()
    (cv / "a.md").write_text("# A\n", encoding="utf-8", newline="\n")
    (cv / "c.canvas").write_text(CANVAS_SAMPLE, encoding="utf-8",
                                 newline="\n")
    return root


def _draw_and_compare_cli(layer, kinds_root, out_dir, name):
    """One draw and the byte comparison against the engine CLI's own
    render of the same block."""
    import subprocess
    import sys
    payload = layer.call("render_diagram",
                         {"path": "kinds/%s.md" % name})
    assert payload["ok"] is True, (name, payload)
    assert payload["errors"] == [], (name, payload)
    assert payload["files"] == [
        {"name": "diagram.svg",
         "bytes": (out_dir / payload["output_dir"] / "handoff"
                   / "diagram.svg").stat().st_size}], (name, payload)
    drawn = (out_dir / payload["output_dir"] / "handoff"
             / "diagram.svg").read_bytes()
    dest = out_dir / ("cli-%s.svg" % name)
    if dest.exists():
        dest.unlink()
    proc = subprocess.run(
        [sys.executable, "-m", "sieve_notes", "diagram",
         str(kinds_root / "kinds" / ("%s.md" % name)),
         "--block", "1", "-o", str(dest)],
        capture_output=True, timeout=600)
    assert proc.returncode == 0, (name, proc.stderr)
    assert dest.read_bytes() == drawn, name


def test_dg190_every_shipped_kind_draws_the_cli_bytes(kinds_root,
                                                      out_dir):
    """The completeness walk: the fixture holds one note per kind the
    editor's insert menu ships, the two notes whose fences this server
    carries itself, and one canvas; every draw answers ok with no
    engine error and the drawn file, and every fence draw answers byte
    for byte the engine CLI's own render of the same block.  A kind
    the editor gains turns this walk red until it draws."""
    import sieve_tray_editor
    layer = layer_for(kinds_root, out_dir)
    kinds = sorted(sieve_tray_editor.DIAGRAM_INSERT_BODIES)
    assert len(kinds) >= 14
    for kind in kinds:
        _draw_and_compare_cli(layer, kinds_root, out_dir, kind)
    for name, _body in SERVER_BODIES:
        _draw_and_compare_cli(layer, kinds_root, out_dir, name)
    payload = layer.call("render_canvas", {"path": "cv/c.canvas"})
    assert payload["ok"] is True, payload
    assert payload["errors"] == [], payload
    assert payload["files"][0]["name"] == "canvas.svg"


def test_dg200_the_server_bodies_draw_without_the_editor_list(
        kinds_root, out_dir, monkeypatch):
    """The packet, the block and the radar fences ride this server's
    own fixture: the draws answer byte for byte the engine CLI even
    when the installed editor's insert list carries none of them, so
    the three kinds never wait for the editor's own release."""
    import sieve_tray_editor
    monkeypatch.setattr(sieve_tray_editor, "DIAGRAM_INSERT_BODIES", {})
    layer = layer_for(kinds_root, out_dir)
    for name, _body in SERVER_BODIES:
        _draw_and_compare_cli(layer, kinds_root, out_dir, name)


# --- the XY chart --------------------------------------------------------

XY_NOTE = (
    "# XY グラフ\n\n## 棒だけ・範囲なし\n\n```mermaid\nxychart-beta\n"
    "  title \"売上\"\n  x-axis [1月, 2月, 3月]\n  y-axis \"件\"\n"
    "  bar [3, 5, 2]\n```\n\n## 棒だけ・範囲あり\n\n```mermaid\n"
    "xychart-beta\n  title \"売上\"\n  x-axis [1月, 2月, 3月]\n"
    "  y-axis \"件\" 0 --> 10\n  bar [3, 5, 2]\n```\n\n"
    "## 棒＋折れ線\n\n```mermaid\nxychart-beta\n  title \"売上\"\n"
    "  x-axis [1月, 2月, 3月]\n  y-axis \"件\" 0 --> 10\n"
    "  bar [3, 5, 2]\n  line [1, 2, 4]\n```\n")

XY_COUNTS = ((1, 3), (1, 3), (2, 3))


def test_dg190_the_xy_chart_answers_the_measured_counts(dg_root,
                                                        out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "xy.md").write_text(XY_NOTE, encoding="utf-8",
                                          newline="\n")
    for block, (series, labels) in enumerate(XY_COUNTS, start=1):
        payload = layer.call("render_diagram",
                             {"path": "dg/xy.md", "block": block})
        assert payload["ok"] is True, (block, payload)
        assert payload["exit_code"] == 0 and payload["errors"] == [], \
            (block, payload)
        assert payload["series"] == series and payload["labels"] == \
            labels, (block, payload)
        assert payload["files"] == [
            {"name": "diagram.svg",
             "bytes": (out_dir / payload["output_dir"] / "handoff"
                       / "diagram.svg").stat().st_size}], (block, payload)
        drawn = (out_dir / payload["output_dir"] / "handoff"
                 / "diagram.svg").read_bytes()
        dest = out_dir / ("cli-xy-%d.svg" % block)
        import subprocess
        import sys
        proc = subprocess.run(
            [sys.executable, "-m", "sieve_notes", "diagram",
             str(dg_root / "dg" / "xy.md"), "--block", str(block),
             "-o", str(dest)], capture_output=True, timeout=600)
        assert proc.returncode == 0, (block, proc.stderr)
        assert dest.read_bytes() == drawn, block


def test_dg170_the_journey_answers_the_measured_counts(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "journey.md").write_text(
        "```mermaid\n%s\n```\n" % JOURNEY_CODE,
        encoding="utf-8", newline="\n")
    payload = layer.call("render_diagram", {"path": "dg/journey.md"})
    assert payload["ok"] is True
    assert payload["sections"] == 2 and payload["tasks"] == 3
    assert payload["actors"] == 2
    assert payload["exit_code"] == 0 and payload["errors"] == []
    assert payload["files"] == [
        {"name": "diagram.svg",
         "bytes": (out_dir / payload["output_dir"] / "handoff"
                   / "diagram.svg").stat().st_size}]
    svg = (out_dir / payload["output_dir"] / "handoff"
           / "diagram.svg").read_bytes()
    assert "一日".encode("utf-8") in svg
    blob = _blob(payload)
    assert all(word not in blob for word in
               ("一日", "朝", "昼", "起きる", "食べる", "働く",
                "私", "猫"))


def test_dg170_the_quadrant_answers_the_measured_counts(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "quad.md").write_text(
        "```mermaid\n%s\n```\n" % QUADRANT_CODE,
        encoding="utf-8", newline="\n")
    payload = layer.call("render_diagram", {"path": "dg/quad.md"})
    assert payload["ok"] is True
    assert payload["points"] == 2 and payload["quadrants"] == 4
    assert payload["exit_code"] == 0 and payload["errors"] == []
    svg = (out_dir / payload["output_dir"] / "handoff"
           / "diagram.svg").read_bytes()
    # the y axis rides inverted onto the SVG plane: the point whose
    # coordinate sits higher answers a smaller cy
    import re
    rows = re.findall(r'<circle[^>]*cy="([0-9.]+)"', svg.decode("utf-8"))
    assert len(rows) >= 2 and float(rows[0]) < float(rows[-1])
    blob = _blob(payload)
    assert all(word not in blob for word in
               ("配置", "案A", "案B", "左", "右", "上", "下",
                "一", "二", "三", "四"))


def test_dg170_the_class_reply_carries_the_marker_count(
        dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "class.md").write_text(
        "```mermaid\n%s\n```\n" % CLASS_CODE,
        encoding="utf-8", newline="\n")
    payload = layer.call("render_diagram", {"path": "dg/class.md"})
    assert payload["ok"] is True
    assert payload["classes"] == 2 and payload["relations"] == 1
    assert payload["markers"] == 1
    svg = (out_dir / payload["output_dir"] / "handoff"
           / "diagram.svg").read_bytes()
    assert svg.count(b"<marker ") == payload["markers"]
    blob = _blob(payload)
    assert all(word not in blob for word in
               ("Animal", "Dog", "speak", "+name"))


def test_dg170_the_new_shapes_draw_the_same_bytes_twice(
        dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "shapes39.md").write_text(
        "```mermaid\n%s\n```\n\n```mermaid\n%s\n```\n\n"
        "```mermaid\n%s\n```\n"
        % (JOURNEY_CODE, QUADRANT_CODE, CLASS_CODE),
        encoding="utf-8", newline="\n")
    first = layer.call("render_diagram", {"path": "dg/shapes39.md",
                                          "block": 1})
    second = layer.call("render_diagram", {"path": "dg/shapes39.md",
                                           "block": 1})
    svg1 = (out_dir / first["output_dir"] / "handoff"
            / "diagram.svg").read_bytes()
    svg2 = (out_dir / second["output_dir"] / "handoff"
            / "diagram.svg").read_bytes()
    assert svg1 == svg2
    assert list(k for k in first if k not in _REPLY_FIXED_KEYS) == \
        list(k for k in second if k not in _REPLY_FIXED_KEYS)
    payload = layer.call("render_diagram", {"path": "dg/shapes39.md",
                                            "block": 2})
    assert payload["points"] == 2 and payload["quadrants"] == 4
    payload = layer.call("render_diagram", {"path": "dg/shapes39.md",
                                            "block": 3})
    assert payload["classes"] == 2 and payload["relations"] == 1
    assert payload["markers"] == 1


def test_dg170_the_new_shapes_list_with_the_other_fences(
        dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "shapes39.md").write_text(
        "```mermaid\n%s\n```\n\n```mermaid\n%s\n```\n\n"
        "```mermaid\n%s\n```\n"
        % (JOURNEY_CODE, QUADRANT_CODE, CLASS_CODE),
        encoding="utf-8", newline="\n")
    payload = layer.call("list_diagrams", {"path": "dg/shapes39.md"})
    assert payload["totals"] == {"blocks": 3, "notes": 1}
    blocks = payload["notes"][0]["blocks"]
    assert [(b["index"], b["lang"], b["ok"]) for b in blocks] == \
        [(1, "mermaid", True), (2, "mermaid", True),
         (3, "mermaid", True)]


# --- the 0.40.0 shape: the quadrant chart without the axis lines ----------


def test_dg180_the_axisless_quadrant_answers_the_measured_counts(
        dg_root, out_dir):
    """The quadrant chart draws without the axis lines: the one point
    rides the open tail of the count items under the engine's own
    names (the completeness rule every shape rides), and the reply
    carries the label alone in the SVG file."""
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "quad40.md").write_text(
        "```mermaid\nquadrantChart\n  Point A: [0.3, 0.6]\n```\n",
        encoding="utf-8", newline="\n")
    payload = layer.call("render_diagram", {"path": "dg/quad40.md"})
    assert payload["ok"] is True
    assert payload["exit_code"] == 0
    assert payload["notices"] == [] and payload["errors"] == []
    counts = {k: v for k, v in payload.items()
              if k not in _REPLY_FIXED_KEYS}
    assert counts == {"points": 1, "quadrants": 0}
    svg = (out_dir / payload["output_dir"] / "handoff"
           / "diagram.svg").read_bytes()
    assert svg.startswith(b"<svg")
    blob = _blob(payload)
    assert all(word not in blob for word in ("Point A", "quadrantChart"))


def test_dg170_the_stopped_new_shape_writes_nothing(dg_root, out_dir):
    layer = layer_for(dg_root, out_dir)
    (dg_root / "dg" / "broken39.md").write_text(
        "```mermaid\njourney\n働く: 9: 私\n```\n",
        encoding="utf-8", newline="\n")
    before = tree_files(out_dir)
    payload = layer.call("render_diagram", {"path": "dg/broken39.md"})
    assert payload["ok"] is False
    assert payload["errors"] == [{"kind": "bad_score", "line": 2}]
    assert "output_dir" not in payload and "files" not in payload
    assert tree_files(out_dir) == before
    (dg_root / "dg" / "broken40.md").write_text(
        "```mermaid\nquadrantChart\n案: [1.5, 0.2]\n```\n",
        encoding="utf-8", newline="\n")
    payload = layer.call("render_diagram", {"path": "dg/broken40.md"})
    assert payload["ok"] is False
    assert payload["errors"] == [{"kind": "point_out_of_range",
                                  "line": 2}]

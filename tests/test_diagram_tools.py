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

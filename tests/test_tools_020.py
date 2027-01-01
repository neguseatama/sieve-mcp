"""MC-T22 .. MC-T28: the 0.2.0 additions - the redaction counts on the
prepare reply, the two no-text measurement tools (the token budget and
the handoff structure), the budget and the diet reads on read_handoff,
and the closed vocabulary of every new reply.

The fixtures ride the Sieve Notes wikilink vault (tests/fixtures/
wikilink) placed under 0001/handoff/, the shape the chapter of the
request names for the measurement checks."""

import json

import pytest

from helpers import REPO_ROOT, layer_for

WIKILINK = REPO_ROOT / "tests" / "fixtures" / "wikilink"

DIET_SAMPLE = "\uff21\uff22\uff23\uff11\uff12\uff13  test\n\n\n\nb \n"
DIETED = "ABC123 test\n\nb\n"

# the secrecy markers the new replies must never carry (the readable
# content field of read_handoff stays the one exception)
MARK_HEAD = "SECRETHEAD-word"
MARK_WORD = "SECRETWORD-token"


def _without_content(payload):
    """The reply JSON with the readable slice aside - the closed fields
    alone, the ones the secrecy rules watch."""
    rest = {k: v for k, v in payload.items() if k != "content"}
    return json.dumps(rest, ensure_ascii=False)


def _place_wikilink(out_dir):
    handoff = out_dir / "0001" / "handoff"
    handoff.mkdir(parents=True)
    for name in ("index.md", "plan.md", "daily.md"):
        (handoff / name).write_bytes((WIKILINK / name).read_bytes())
    return handoff


def _place_diet(out_dir):
    handoff = out_dir / "0001" / "handoff"
    handoff.mkdir(parents=True)
    (handoff / "x.md").write_text(DIET_SAMPLE, encoding="utf-8", newline="\n")
    return handoff


def _place_secret(out_dir):
    handoff = out_dir / "0001" / "handoff"
    handoff.mkdir(parents=True)
    (handoff / "secret.md").write_text(
        "# " + MARK_HEAD + "\n\nbody with " + MARK_WORD + "\n",
        encoding="utf-8")
    (handoff / "secret.html").write_text(
        "<p>" + MARK_WORD + "</p>\n", encoding="utf-8")
    (handoff / "junk.json").write_text("{}\n", encoding="utf-8")
    return handoff


# --- MC-T22: the redaction counts -------------------------------------

def test_mct22_the_prepare_reply_carries_the_redaction_counts(root_dir,
                                                              out_dir):
    (root_dir / "pii.txt").write_text(
        "mail: taro.yamada@example.com\n"
        "tel: 090-1234-5678\n"
        "zip: 100-0001\n"
        "second mail: hanako.suzuki@example.co.jp\n",
        encoding="utf-8")
    layer = layer_for(root_dir, out_dir)
    prepared = layer.call("prepare_for_sharing", {"path": "pii.txt"})
    assert prepared["ok"] is True
    red = prepared["redactions"]
    assert red["total"] >= 1
    assert sum(red["by_mode"].values()) == red["total"]
    assert list(red["by_mode"].keys()) == sorted(red["by_mode"].keys())
    # the replaced values and the originals never reach the reply
    raw = json.dumps(prepared, ensure_ascii=False)
    for replaced in ("taro.yamada@example.com",
                     "hanako.suzuki@example.co.jp", "090-1234-5678",
                     "100-0001"):
        assert replaced not in raw, replaced
    for it in prepared["items"]:
        assert isinstance(it["redact_spans"], int)
    counted = [it for it in prepared["items"] if it["redact_spans"] >= 1]
    assert counted and counted[0]["redact_spans"] == red["total"]


def test_mct22_the_zero_case_keeps_the_empty_counts(root_dir, out_dir):
    layer = layer_for(root_dir, out_dir)
    prepared = layer.call("prepare_for_sharing", {"path": "plain.txt"})
    assert prepared["redactions"] == {"total": 0, "by_mode": {}}
    for it in prepared["items"]:
        assert it["redact_spans"] == 0


def test_mct22_the_existing_fields_and_the_digest_stay_unmoved(root_dir,
                                                               out_dir):
    (root_dir / "pii.txt").write_text(
        "mail: taro.yamada@example.com\n",
        encoding="utf-8")
    layer = layer_for(root_dir, out_dir)
    prepared = layer.call("prepare_for_sharing", {"path": "pii.txt"})
    # the 0.1.1 fields keep their names; the counts ride beside them
    assert set(prepared.keys()) == {
        "ok", "tool", "output_dir", "items", "hidden_kinds", "redactions",
        "handoff_files", "record_digest"}
    for it in prepared["items"]:
        assert set(it.keys()) <= {"path", "status", "reason",
                                  "redact_spans"}
        assert {"path", "status", "redact_spans"} <= set(it.keys())
    # the digest rides the engine receipt untouched: the reply value
    # equals the digest the receipt itself carries on the disk
    record = out_dir / prepared["output_dir"] / "handoff" / \
        "gate-receipt.json"
    obj = json.loads(record.read_text(encoding="utf-8"))
    assert prepared["record_digest"] == obj["digest"]
    assert prepared["record_digest"].startswith("sha256:")


# --- MC-T23: inspect_token_budget --------------------------------------

def test_mct23_the_budget_reports_the_numbers_only(root_dir, out_dir):
    _place_wikilink(out_dir)
    layer = layer_for(root_dir, out_dir)
    target = out_dir / "0001" / "handoff" / "index.md"
    before = target.read_bytes()
    reply = layer.call("inspect_token_budget",
                       {"path": "0001/handoff/index.md"})
    assert reply["ok"] is True
    assert reply["path"] == "0001/handoff/index.md"
    assert reply["metrics"] == {"bytes": 363, "chars": 245, "lines": 18,
                                "tokens": 129}
    assert "chunks" not in reply
    # the call writes nothing: the file stays byte-identical
    assert target.read_bytes() == before


def test_mct23_the_chunks_ride_the_max_tokens(root_dir, out_dir):
    _place_wikilink(out_dir)
    layer = layer_for(root_dir, out_dir)
    rel = "0001/handoff/index.md"
    reply = layer.call("inspect_token_budget",
                       {"path": rel, "max_tokens": 100})
    assert reply["chunks"] == {"count": 2, "oversize_count": 0,
                               "tokens": [79, 50]}
    reply = layer.call("inspect_token_budget",
                       {"path": rel, "max_tokens": 60})
    assert reply["chunks"] == {"count": 3, "oversize_count": 1,
                               "tokens": [63, 45, 22]}
    reply = layer.call("inspect_token_budget",
                       {"path": rel, "max_tokens": 30})
    assert reply["chunks"] == {"count": 4, "oversize_count": 1,
                               "tokens": [63, 16, 29, 22]}


def test_mct23_the_diet_numbers_ride_the_notes_diet(root_dir, out_dir):
    _place_diet(out_dir)
    layer = layer_for(root_dir, out_dir)
    reply = layer.call("inspect_token_budget", {"path": "0001/handoff/x.md"})
    assert reply["metrics"]["tokens"] == 13
    diet = reply["diet"]
    assert diet["tokens"] == 4
    assert diet["saved_tokens"] == 9
    assert diet["saved_percent"] == 69
    for word in ("fullwidth_alnum", "trailing_space", "blank_runs",
                 "space_runs"):
        assert diet["applied"].get(word, 0) >= 1
    assert list(diet["applied"].keys()) == sorted(diet["applied"].keys())
    raw = (out_dir / "0001" / "handoff" / "x.md").read_bytes()
    assert raw == DIET_SAMPLE.encode("utf-8")


def test_mct23_the_budget_arguments_stay_closed(root_dir, out_dir):
    _place_wikilink(out_dir)
    layer = layer_for(root_dir, out_dir)
    rel = "0001/handoff/index.md"
    from sieve_mcp_server.errors import ToolError
    for bad in ({"path": rel, "max_tokens": 0},
                {"path": rel, "max_tokens": -1},
                {"path": rel, "max_tokens": True},
                {"path": rel, "bogus": 1}):
        with pytest.raises(ToolError) as e:
            layer.call("inspect_token_budget", bad)
        assert e.value.code == "invalid_arguments", bad


# --- MC-T24: analyze_handoff_structure ---------------------------------

def test_mct24_the_structure_of_index(root_dir, out_dir):
    _place_wikilink(out_dir)
    layer = layer_for(root_dir, out_dir)
    reply = layer.call("analyze_handoff_structure",
                       {"path": "0001/handoff/index.md"})
    assert reply["ok"] is True
    assert reply["blocks"] == {"callout": 1, "comment": 1, "heading": 1,
                               "list_item": 7, "paragraph": 1}
    assert reply["headings"] == {"by_level": {"1": 1}, "count": 1,
                                 "max_level": 1}
    assert reply["section_count"] == 1
    sections = reply["sections"]
    assert len(sections) == 1
    assert sections[0]["index"] == 1
    assert sections[0]["level"] == 1
    assert sections[0]["tokens"] == 129
    assert "preamble" not in sections[0]


def test_mct24_the_structure_of_plan(root_dir, out_dir):
    _place_wikilink(out_dir)
    layer = layer_for(root_dir, out_dir)
    reply = layer.call("analyze_handoff_structure",
                       {"path": "0001/handoff/plan.md"})
    assert reply["blocks"] == {"heading": 2, "list_item": 2,
                               "paragraph": 1}
    assert reply["headings"]["by_level"] == {"1": 1, "2": 1}
    assert reply["headings"]["max_level"] == 2
    assert reply["section_count"] == 2
    s0, s1 = reply["sections"]
    assert s0["level"] == 1 and s0["lines"] == 2 and s0["tokens"] == 4
    assert s0["sha256"] == ("5a41d70142bdd64f1d44de1de5051d6b0f9d89ea211"
                            "20c5bcb6371fbadbf345f")
    assert s1["level"] == 2 and s1["lines"] == 6 and s1["tokens"] == 39
    assert s1["sha256"] == ("4d38d86aebd9e062f6eada872f0721ddb87262fc802"
                            "e8e6782e148a505382a9e")


def test_mct24_the_structure_of_daily(root_dir, out_dir):
    _place_wikilink(out_dir)
    layer = layer_for(root_dir, out_dir)
    reply = layer.call("analyze_handoff_structure",
                       {"path": "0001/handoff/daily.md"})
    assert reply["blocks"] == {"code": 1, "frontmatter": 1, "heading": 1,
                               "paragraph": 1}
    sections = reply["sections"]
    assert sections[0]["preamble"] is True
    assert sections[0]["level"] == 0
    assert sections[0]["lines"] == 5
    assert sections[1]["level"] == 1
    assert reply["section_count"] == 2


def test_mct24_the_split_rebuilds_the_file(root_dir, out_dir):
    _place_wikilink(out_dir)
    from sieve_mcp_server.tools import split_sections
    for name in ("index.md", "plan.md", "daily.md"):
        text = (WIKILINK / name).read_text(encoding="utf-8")
        parts = split_sections(text)
        assert "".join(p["text"] for p in parts) == text, name


def test_mct24_the_sections_cut_at_two_hundred(root_dir, out_dir):
    handoff = out_dir / "0001" / "handoff"
    handoff.mkdir(parents=True)
    lines = []
    for i in range(1, 202):
        lines.append("# 見出し %d" % i)
        lines.append("")
        lines.append("本文 %d" % i)
        lines.append("")
    (handoff / "wide.md").write_text("\n".join(lines) + "\n",
                                     encoding="utf-8")
    layer = layer_for(root_dir, out_dir)
    reply = layer.call("analyze_handoff_structure",
                       {"path": "0001/handoff/wide.md"})
    assert reply["section_count"] == 201
    assert len(reply["sections"]) == 200
    assert reply["truncated"] is True
    assert reply["sections"][0]["index"] == 1
    assert reply["sections"][-1]["index"] == 200


# --- MC-T25: the chunk reads -------------------------------------------

def test_mct25_the_chunk_read_serves_the_pieces(root_dir, out_dir):
    _place_wikilink(out_dir)
    layer = layer_for(root_dir, out_dir)
    rel = "0001/handoff/index.md"
    first = layer.call("read_handoff", {"path": rel, "max_tokens": 100,
                                        "chunk": 1})
    assert first["ok"] is True
    assert first["chunk"] == 1
    assert first["chunk_count"] == 2
    assert first["chunk_tokens"] == 79
    assert first["oversize"] is False
    assert first["next_offset"] is None
    second = layer.call("read_handoff", {"path": rel, "max_tokens": 100,
                                         "chunk": 2})
    assert second["chunk_tokens"] == 50
    assert second["next_offset"] is None
    raw = (out_dir / "0001" / "handoff" / "index.md").read_bytes()
    joined = (first["content"] + second["content"]).encode("utf-8")
    assert joined == raw


def test_mct25_the_oversize_piece_is_named_not_cut(root_dir, out_dir):
    _place_wikilink(out_dir)
    layer = layer_for(root_dir, out_dir)
    reply = layer.call("read_handoff",
                       {"path": "0001/handoff/index.md",
                        "max_tokens": 60, "chunk": 1})
    assert reply["chunk_tokens"] == 63
    assert reply["oversize"] is True
    assert reply["chunk_count"] == 3
    assert reply["next_offset"] is None


def test_mct25_the_out_of_range_and_the_pairs_are_refused(root_dir,
                                                          out_dir):
    _place_wikilink(out_dir)
    layer = layer_for(root_dir, out_dir)
    rel = "0001/handoff/index.md"
    from sieve_mcp_server.errors import ToolError
    cases = [
        {"path": rel, "max_tokens": 100, "chunk": 3},
        {"path": rel, "chunk": 1},
        {"path": rel, "max_tokens": 100},
        {"path": rel, "max_tokens": 100, "chunk": 1, "offset": 0},
        {"path": rel, "max_tokens": 100, "chunk": 1, "limit": 5},
        {"path": rel, "max_tokens": 100, "chunk": 0},
        {"path": rel, "max_tokens": 0, "chunk": 1},
        {"path": rel, "max_tokens": True, "chunk": 1},
        {"path": rel, "max_tokens": 100, "chunk": True},
    ]
    for bad in cases:
        with pytest.raises(ToolError) as e:
            layer.call("read_handoff", bad)
        assert e.value.code == "invalid_arguments", bad


def test_mct25_the_oversized_piece_is_refused_not_cut(root_dir, out_dir):
    _place_wikilink(out_dir)
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    spaces = Spaces([str(root_dir)], str(out_dir), max_read_chars=50)
    layer = ToolLayer(spaces)
    from sieve_mcp_server.errors import ToolError
    with pytest.raises(ToolError) as e:
        layer.call("read_handoff", {"path": "0001/handoff/index.md",
                                    "max_tokens": 60, "chunk": 1})
    assert e.value.code == "invalid_arguments"


# --- MC-T26: the diet reads --------------------------------------------

def test_mct26_the_diet_read_rides_the_dieted_text(root_dir, out_dir):
    _place_diet(out_dir)
    layer = layer_for(root_dir, out_dir)
    rel = "0001/handoff/x.md"
    reply = layer.call("read_handoff", {"path": rel, "diet": True})
    assert reply["content"] == DIETED
    assert reply["total_chars"] == 15
    assert reply["next_offset"] is None
    plain = layer.call("read_handoff", {"path": rel})
    assert plain["content"] == DIET_SAMPLE
    assert plain["total_chars"] == 19


def test_mct26_the_diet_read_rides_the_slices_and_the_chunks(root_dir,
                                                             out_dir):
    _place_diet(out_dir)
    layer = layer_for(root_dir, out_dir)
    rel = "0001/handoff/x.md"
    head = layer.call("read_handoff", {"path": rel, "diet": True,
                                       "offset": 0, "limit": 4})
    assert head["content"] == DIETED[:4]
    assert head["total_chars"] == 15
    assert head["next_offset"] == 4
    chunked = layer.call("read_handoff", {"path": rel, "diet": True,
                                          "max_tokens": 3, "chunk": 1})
    assert chunked["content"] == DIETED[:13]
    assert chunked["chunk_tokens"] == 4
    assert chunked["oversize"] is True
    second = layer.call("read_handoff", {"path": rel, "diet": True,
                                         "max_tokens": 3, "chunk": 2})
    assert second["content"] == DIETED[13:]
    assert (chunked["content"] + second["content"]) == DIETED
    raw = (out_dir / "0001" / "handoff" / "x.md").read_bytes()
    assert raw == DIET_SAMPLE.encode("utf-8")


# --- MC-T27: the closed replies ----------------------------------------

def test_mct27_the_new_tools_stay_text_free(root_dir, out_dir):
    _place_secret(out_dir)
    layer = layer_for(root_dir, out_dir)
    rel = "0001/handoff/secret.md"
    budget = layer.call("inspect_token_budget", {"path": rel})
    structure = layer.call("analyze_handoff_structure", {"path": rel})
    chunked = layer.call("read_handoff", {"path": rel, "max_tokens": 5,
                                          "chunk": 1})
    dieted = layer.call("read_handoff", {"path": rel, "diet": True})
    # the measurement tools carry no text at all; the read replies
    # carry the slice alone (the closed fields stay text-free)
    for name, payload, raw in (
            ("inspect_token_budget", budget,
             json.dumps(budget, ensure_ascii=False)),
            ("analyze_handoff_structure", structure,
             json.dumps(structure, ensure_ascii=False)),
            ("read_handoff chunk", chunked, _without_content(chunked)),
            ("read_handoff diet", dieted, _without_content(dieted))):
        assert MARK_HEAD not in raw, name
        assert MARK_WORD not in raw, name
    # the readable slices stay the one place the text rides
    plain = layer.call("read_handoff", {"path": rel})
    assert MARK_WORD in plain["content"]


def test_mct27_the_numbered_flag_keeps_the_names_out(root_dir, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    handoff = out_dir / "0001" / "handoff"
    handoff.mkdir(parents=True)
    (handoff / "0001.md").write_text(
        "# " + MARK_HEAD + "\n\n" + MARK_WORD + "\n", encoding="utf-8")
    spaces = Spaces([str(root_dir)], str(out_dir), numbered_names=True)
    layer = ToolLayer(spaces)
    rel = "0001/handoff/0001.md"
    cases = (
        ("inspect_token_budget", {"path": rel}),
        ("inspect_token_budget", {"path": rel, "max_tokens": 5}),
        ("analyze_handoff_structure", {"path": rel}),
        ("read_handoff", {"path": rel, "max_tokens": 5, "chunk": 1}),
        ("read_handoff", {"path": rel, "diet": True}),
    )
    for name, args in cases:
        payload = layer.call(name, args)
        raw = _without_content(payload)
        for original in ("index.md", "plan.md", "daily.md", "x.md",
                         "secret.md"):
            assert original not in raw, (name, original)
        assert MARK_HEAD not in raw and MARK_WORD not in raw, name


def test_mct27_the_errors_stay_the_fixed_sentences(root_dir, out_dir):
    _place_secret(out_dir)
    # an existing file outside every handoff folder rides the same
    # refusal the readable-area rule names
    local = out_dir / "0001" / "local"
    local.mkdir(parents=True)
    (local / "keep.txt").write_text("keep\n", encoding="utf-8")
    layer = layer_for(root_dir, out_dir)
    from sieve_mcp_server.errors import MESSAGES, ToolError
    cases = [
        ("inspect_token_budget", {"path": "0001/handoff/missing.md"},
         "not_found"),
        ("inspect_token_budget", {"path": "0001/handoff/junk.json"},
         "unsupported_type"),
        ("inspect_token_budget", {"path": "0001/local/keep.txt"},
         "read_not_allowed"),
        ("inspect_token_budget", {"path": "0001/handoff"},
         "not_a_regular_file"),
        ("analyze_handoff_structure", {"path": "0001/handoff/missing.md"},
         "not_found"),
        ("analyze_handoff_structure", {"path": "0001/handoff/secret.html"},
         "unsupported_type"),
        ("analyze_handoff_structure", {"path": "0001/handoff/junk.json"},
         "unsupported_type"),
    ]
    for name, args, code in cases:
        with pytest.raises(ToolError) as e:
            layer.call(name, args)
        assert e.value.code == code, (name, args)
        assert e.value.message == MESSAGES[code], name


# --- MC-T28: the registry of the tools ---------------------------------

def test_mct28_the_registry_carries_the_thirty_nine_tools():
    from sieve_mcp_server.protocol import TOOL_DEFS
    names = [t["name"] for t in TOOL_DEFS]
    assert names == ["prepare_for_sharing", "read_handoff",
                     "observe_hidden_text", "verify_record",
                     "remove_metadata", "create_file_list",
                     "inspect_token_budget", "analyze_handoff_structure",
                     "pack_handoff", "check_reply",
                     "observe_vault", "export_notes",
                     "list_vault_tags", "list_vault_attachments",
                     "map_vault_graph", "compare_submissions",
                     "probe_observe", "rearrange_pdf", "ocr_pages",
                     "mask_folder", "verify_anonymization",
                     "diff_versions", "link_tables",
                     "list_properties", "observe_properties",
                     "edit_properties",
                     "list_diagrams", "render_diagram",
                     "list_canvases", "render_canvas",
                     "list_searches", "run_search", "list_views",
                     "export_view", "render_graph",
                     "render_calendar", "count_tasks",
                     "render_task_board", "render_task_flow",
                     "render_task_schedule"]


def test_mct28_the_checks_description_names_the_engine_words():
    """The vault observation's checks sentence is built from the
    engine's own check names, read when the server starts - every
    word the engine publishes rides the description (canvas included)."""
    import sieve_notes

    from sieve_mcp_server import protocol
    description = protocol._TOOL_SCHEMAS["observe_vault"]["properties"][
        "checks"]["description"]
    assert description.startswith("The engine's diagnose checks: ")
    for word in sieve_notes.DIAGNOSE_CHECKS:
        assert word in description, word
    assert "canvas" in description


def test_mct28_the_new_schemas_are_closed_and_the_old_ones_unmoved():
    from sieve_mcp_server.protocol import TOOL_DEFS
    by_name = {t["name"]: t for t in TOOL_DEFS}
    budget = by_name["inspect_token_budget"]["inputSchema"]
    assert budget["required"] == ["path"]
    assert budget["additionalProperties"] is False
    assert set(budget["properties"]) == {"path", "max_tokens"}
    structure = by_name["analyze_handoff_structure"]["inputSchema"]
    assert structure["required"] == ["path"]
    assert structure["additionalProperties"] is False
    assert set(structure["properties"]) == {"path"}
    read = by_name["read_handoff"]["inputSchema"]
    assert set(read["properties"]) == {"path", "offset", "limit", "chunk",
                                       "max_tokens", "diet"}
    assert set(read["required"]) == {"path"}
    tags = by_name["list_vault_tags"]["inputSchema"]
    assert tags["required"] == ["path"]
    assert tags["additionalProperties"] is False
    assert set(tags["properties"]) == {"path", "with_notes"}
    atts = by_name["list_vault_attachments"]["inputSchema"]
    assert atts["required"] == ["path"]
    assert atts["additionalProperties"] is False
    assert set(atts["properties"]) == {"path"}
    graph = by_name["map_vault_graph"]["inputSchema"]
    assert graph["required"] == ["path", "view"]
    assert graph["additionalProperties"] is False
    assert set(graph["properties"]) == {"path", "view", "aliases"}
    export = by_name["export_notes"]["inputSchema"]
    assert set(export["properties"]) == {"path", "format", "aliases",
                                         "theme", "math", "embeds",
                                         "toc", "tag_pages",
                                         "date_pages",
                                         "speaker_notes", "footnotes",
                                         "name",
                                         "highlight", "paper",
                                         "orientation", "margin",
                                         "author", "description",
                                         "cover", "publisher",
                                         "rights", "diagrams",
                                         "backlinks", "local_graph",
                                         "local_depth", "graph_page",
                                         "graph_color", "calendar",
                                         "calendar_tasks"}
    listing = by_name["list_diagrams"]["inputSchema"]
    assert listing["required"] == ["path"]
    assert listing["additionalProperties"] is False
    assert set(listing["properties"]) == {"path"}
    render = by_name["render_diagram"]["inputSchema"]
    assert render["required"] == ["path"]
    assert render["additionalProperties"] is False
    assert set(render["properties"]) == {"path", "block", "lang",
                                         "name"}
    calendar = by_name["render_calendar"]["inputSchema"]
    # 0.21.0: exactly one of the month and the year rides
    assert calendar["required"] == ["path"]
    assert calendar["additionalProperties"] is False
    assert set(calendar["properties"]) == {"path", "month", "year",
                                           "week_start", "lang", "tasks",
                                           "aliases", "name"}
    tasks = by_name["count_tasks"]["inputSchema"]
    assert tasks["required"] == ["path"]
    assert tasks["additionalProperties"] is False
    assert set(tasks["properties"]) == {"path", "due_month", "aliases"}
    # the old tool shapes keep their argument sets
    assert set(by_name["prepare_for_sharing"]["inputSchema"]
               ["properties"]) == {"path", "name", "same_value"}
    assert set(by_name["observe_hidden_text"]["inputSchema"]
               ["properties"]) == {"path", "only_hidden"}
    assert set(by_name["verify_record"]["inputSchema"]
               ["properties"]) == {"record", "against"}
    assert set(by_name["remove_metadata"]["inputSchema"]
               ["properties"]) == {"path", "name"}
    assert set(by_name["create_file_list"]["inputSchema"]
               ["properties"]) == {"path", "name"}
    for tool in TOOL_DEFS:
        assert tool["description"]
        assert tool["inputSchema"]["type"] == "object"

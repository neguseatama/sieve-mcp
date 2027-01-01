"""The two task view tools over the measured sample: the task items
of a note folder draw as the kanban board and the flow diagram SVGs
into a fresh output folder's `handoff/`, the drawn bytes answer the
engine's own renders, and the reply carries the counts, the truncated
flag and the file names alone - no note name and no card text rides
any reply, and a folder without tasks answers the engine's own word
and writes nothing."""

import json

import pytest

from helpers import layer_for, tree_files

TK_NOTE = (
    "# p\n\n"
    "- [ ] 設計 #todo 📅 2026-12-30\n"
    "- [x] 実装 ✅ 2026-12-20\n"
    "- [ ] 検収 due:: 2026-12-31\n"
    "- [-] 中止\n"
    "- [/] 進行中\n"
    "- [x] 提出 📅 2026-12-30\n"
    "- [ ] 無効 📅 2026-02-30\n")

NONE_NOTE = "# n\n\n本文だけのノート。\n"


@pytest.fixture
def tv_root(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    tk = root / "tk"
    tk.mkdir()
    (tk / "p.md").write_text(TK_NOTE, encoding="utf-8", newline="\n")
    (tk / "q.md").write_text(
        "---\ndate: 2026-12-30\n---\n\n# Q\n",
        encoding="utf-8", newline="\n")
    none = root / "none"
    none.mkdir()
    (none / "n.md").write_text(NONE_NOTE, encoding="utf-8",
                               newline="\n")
    return root


# --- render_task_board ---------------------------------------------------


def test_tv100_the_board_answers_the_measured_counts(tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    payload = layer.call("render_task_board", {"path": "tk"})
    assert payload["ok"] is True
    assert payload["columns"] == 4 and payload["cards"] == 7
    assert payload["truncated"] is False
    assert payload["notices"] == [] and payload["errors"] == []
    assert payload["exit_code"] == 0
    assert payload["files"] == [
        {"name": "board.svg",
         "bytes": (out_dir / payload["output_dir"] / "handoff"
                   / "board.svg").stat().st_size}]
    svg = (out_dir / payload["output_dir"] / "handoff"
           / "board.svg").read_bytes()
    assert b'viewBox="0.0 0.0 960.0 328.0"' in svg


def test_tv100_the_board_draws_the_engine_bytes(tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    payload = layer.call("render_task_board", {"path": "tk"})
    import sieve_notes
    drawn = sieve_notes.render_mermaid(
        sieve_notes.tasks_kanban_text(str(tv_root / "tk"),
                                      lang="ja")["text"],
        "ja")["svg"]
    assert (out_dir / payload["output_dir"] / "handoff"
            / "board.svg").read_bytes() == drawn.encode("utf-8")


def test_tv100_the_lang_word_picks_the_drawn_words(tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    payload = layer.call("render_task_board",
                         {"path": "tk", "lang": "en"})
    svg = (out_dir / payload["output_dir"] / "handoff"
           / "board.svg").read_bytes().decode("utf-8")
    assert all(word in svg
               for word in ("To Do", "In Progress", "Done",
                            "Cancelled"))
    payload = layer.call("render_task_board",
                         {"path": "tk", "lang": "ja"})
    svg = (out_dir / payload["output_dir"] / "handoff"
           / "board.svg").read_bytes().decode("utf-8")
    assert all(word in svg
               for word in ("未着手", "進行中", "完了", "中止"))


def test_tv100_no_note_name_or_card_text_enters_the_reply(
        tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    payload = layer.call("render_task_board", {"path": "tk"})
    blob = json.dumps(payload, ensure_ascii=False)
    assert all(word not in blob
               for word in ("p.md", "q.md", "設計", "実装", "検収",
                            "中止", "進行中", "提出", "無効"))


def test_tv100_the_same_board_draws_the_same_bytes(tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    first = layer.call("render_task_board", {"path": "tk"})
    second = layer.call("render_task_board", {"path": "tk"})
    assert first["files"][0]["bytes"] == second["files"][0]["bytes"]
    assert (out_dir / first["output_dir"] / "handoff" / "board.svg"
            ).read_bytes() == (out_dir / second["output_dir"]
                               / "handoff" / "board.svg").read_bytes()


def test_tv100_the_taskless_folder_refuses_and_writes_nothing(
        tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    before = tree_files(out_dir)
    with pytest.raises(Exception) as e:
        layer.call("render_task_board", {"path": "none"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "kanban_none"
    import sieve_notes
    assert "kanban_none" in sieve_notes.KANBAN_ERROR_WORDS
    assert tree_files(out_dir) == before


def test_tv100_the_out_of_root_paths_refuse(tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("render_task_board", {"path": "../tk"})
    assert e.value.code == "path_not_allowed"
    with pytest.raises(Exception) as e:
        layer.call("render_task_board", {"path": "missing"})
    assert e.value.code == "not_found"


def test_tv100_the_declared_arguments_are_the_accepted_ones(
        tv_root, out_dir):
    from sieve_mcp_server import protocol
    schema = protocol._TOOL_SCHEMAS["render_task_board"]
    assert set(schema["properties"]) == {"path", "lang", "name"}
    assert schema["required"] == ["path"]
    assert schema["additionalProperties"] is False


def test_tv100_the_existing_name_answers_the_fixed_sentence(
        tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    first = layer.call("render_task_board", {"path": "tk"})
    with pytest.raises(Exception) as e:
        layer.call("render_task_board",
                   {"path": "tk", "name": first["output_dir"]})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "The output name already exists."


def test_tv100_the_numbered_names_ride_the_board(tv_root, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    layer = ToolLayer(Spaces([str(tv_root)], str(out_dir),
                             numbered_names=True))
    payload = layer.call("render_task_board", {"path": "tk"})
    assert payload["files"][0]["name"] == "0001.svg"
    mapping = (out_dir / payload["output_dir"] / "local"
               / "names.json").read_text(encoding="utf-8")
    doc = json.loads(mapping)
    assert doc["names"] == {"0001.svg": "board.svg"}
    assert (out_dir / payload["output_dir"] / "handoff"
            / "0001.svg").is_file()


def test_tv100_the_drawn_board_reads_back_as_it_is(tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    payload = layer.call("render_task_board", {"path": "tk"})
    rel = "%s/handoff/board.svg" % payload["output_dir"]
    raw = (out_dir / rel).read_bytes()
    read = layer.call("read_handoff", {"path": rel})
    assert read["ok"] is True
    assert read["content"] == raw.decode("utf-8")


# --- render_task_flow ------------------------------------------------------


def test_tv100_the_flow_answers_the_measured_counts(tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    payload = layer.call("render_task_flow", {"path": "tk"})
    assert payload["ok"] is True
    assert payload["nodes"] == 4 and payload["links"] == 3
    assert payload["truncated"] is False
    assert payload["notices"] == [] and payload["errors"] == []
    assert payload["files"] == [
        {"name": "flow.svg",
         "bytes": (out_dir / payload["output_dir"] / "handoff"
                   / "flow.svg").stat().st_size}]
    svg = (out_dir / payload["output_dir"] / "handoff"
           / "flow.svg").read_bytes()
    assert b'viewBox="0.0 0.0 294.0 176.0"' in svg


def test_tv100_the_flow_draws_the_engine_bytes(tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    payload = layer.call("render_task_flow", {"path": "tk"})
    import sieve_notes
    drawn = sieve_notes.render_mermaid(
        sieve_notes.tasks_sankey_text(str(tv_root / "tk"),
                                      lang="ja")["text"],
        "ja")["svg"]
    assert (out_dir / payload["output_dir"] / "handoff"
            / "flow.svg").read_bytes() == drawn.encode("utf-8")


def test_tv100_no_note_name_or_flow_text_enters_the_reply(
        tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    payload = layer.call("render_task_flow", {"path": "tk"})
    blob = json.dumps(payload, ensure_ascii=False)
    assert all(word not in blob
               for word in ("p.md", "q.md", "未着手", "完了", "その他"))


def test_tv100_the_taskless_flow_refuses_and_writes_nothing(
        tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    before = tree_files(out_dir)
    with pytest.raises(Exception) as e:
        layer.call("render_task_flow", {"path": "none"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "sankey_none"
    import sieve_notes
    assert "sankey_none" in sieve_notes.SANKEY_ERROR_WORDS
    assert tree_files(out_dir) == before


def test_tv100_the_flow_declared_arguments_are_the_accepted_ones(
        tv_root, out_dir):
    from sieve_mcp_server import protocol
    schema = protocol._TOOL_SCHEMAS["render_task_flow"]
    assert set(schema["properties"]) == {"path", "lang", "name"}
    assert schema["required"] == ["path"]
    assert schema["additionalProperties"] is False


def test_tv100_the_numbered_names_ride_the_flow(tv_root, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    layer = ToolLayer(Spaces([str(tv_root)], str(out_dir),
                             numbered_names=True))
    payload = layer.call("render_task_flow", {"path": "tk"})
    assert payload["files"][0]["name"] == "0001.svg"
    mapping = (out_dir / payload["output_dir"] / "local"
               / "names.json").read_text(encoding="utf-8")
    doc = json.loads(mapping)
    assert doc["names"] == {"0001.svg": "flow.svg"}


def test_tv100_the_drawn_flow_reads_back_as_it_is(tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    payload = layer.call("render_task_flow", {"path": "tk"})
    rel = "%s/handoff/flow.svg" % payload["output_dir"]
    raw = (out_dir / rel).read_bytes()
    read = layer.call("read_handoff", {"path": rel})
    assert read["ok"] is True
    assert read["content"] == raw.decode("utf-8")


# --- the closed tool names ---------------------------------------------------


def test_tv100_the_tool_names_ride_the_public_constant():
    from sieve_mcp_server.tools import TASK_VIEW_TOOL_NAMES
    assert TASK_VIEW_TOOL_NAMES == ("render_task_board",
                                    "render_task_flow",
                                    "render_task_schedule")
    from sieve_mcp_server import protocol
    listed = [t["name"] for t in protocol.TOOL_DEFS]
    assert listed[-3:] == list(TASK_VIEW_TOOL_NAMES)


# --- the schedule render (0.24.0) ----------------------------------------


def test_tv110_the_schedule_answers_the_measured_counts(tv_root, out_dir):
    layer = layer_for(tv_root, out_dir)
    gantt = layer.call("render_task_schedule",
                       {"path": "tk", "kind": "gantt"})
    assert gantt["ok"] is True
    assert gantt["sections"] == 1 and gantt["tasks"] == 3
    assert gantt["truncated"] is False
    assert gantt["files"] == [{"name": "gantt.svg",
                               "bytes": (out_dir / gantt["output_dir"]
                                         / "handoff" / "gantt.svg")
                                         .stat().st_size}]
    timeline = layer.call("render_task_schedule",
                          {"path": "tk", "kind": "timeline"})
    assert timeline["ok"] is True
    assert timeline["periods"] == 2 and timeline["events"] == 3
    assert timeline["files"][0]["name"] == "timeline.svg"


def test_tv110_the_schedule_draws_the_engine_bytes(tv_root, out_dir):
    import sieve_notes
    layer = layer_for(tv_root, out_dir)
    for kind, text_fn in (("gantt", sieve_notes.tasks_gantt_text),
                          ("timeline",
                           sieve_notes.tasks_timeline_text)):
        payload = layer.call("render_task_schedule",
                             {"path": "tk", "kind": kind})
        text = text_fn(tv_root / "tk")
        drawn = sieve_notes.render_mermaid(text["text"], "ja")
        svg = (out_dir / payload["output_dir"] / "handoff"
               / ("%s.svg" % kind)).read_bytes()
        assert svg == drawn["svg"].encode("utf-8"), kind


def test_tv110_the_taskless_folder_refuses_and_writes_nothing(
        tv_root, out_dir):
    from sieve_mcp_server import protocol
    layer = layer_for(tv_root, out_dir)
    for kind, word in (("gantt", "gantt_none"),
                       ("timeline", "timeline_none")):
        payload = protocol.tool_call_payload(
            layer, "render_task_schedule",
            {"path": "none", "kind": kind})
        assert payload.get("code") == "invalid_arguments", kind
        assert payload.get("detail") == word, kind
    assert list(out_dir.iterdir()) == []
    # the kind outside the closed words refuses without a detail
    payload = protocol.tool_call_payload(
        layer, "render_task_schedule", {"path": "tk", "kind": "board"})
    assert payload.get("code") == "invalid_arguments"
    assert "detail" not in payload


def test_tv110_no_task_text_enters_the_schedule_reply(tv_root, out_dir):
    import sieve_notes
    layer = layer_for(tv_root, out_dir)
    for kind in ("gantt", "timeline"):
        payload = layer.call("render_task_schedule",
                             {"path": "tk", "kind": kind})
        blob = json.dumps(payload, ensure_ascii=False)
        for word in ("設計", "検収", "進行中", "p.md", "q.md"):
            assert word not in blob, (kind, word)

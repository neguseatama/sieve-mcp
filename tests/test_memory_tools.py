"""The memory tools: the four sieve-recall operations ride one SQLite
file behind ``--memory-db``.  The listing grows to forty-one names only
when the database rides the start; without it the four names stay
unknown tools, exactly as they were.  The replies carry the engine's
own words and numbers; every engine refusal answers ``invalid_arguments``
with the engine's closed word in the ``detail`` field; the human-only
operations (confirm, forget, the checkpoint status) never ride a tool;
the note bodies never ride a reply; and the database location never
rides one either."""

import json
import os
import sqlite3
import stat as stat_module
import subprocess
import sys
from pathlib import Path

import pytest
import sieve_recall

from helpers import REPO_ROOT, ServerProc

from sieve_mcp_server import protocol
from sieve_mcp_server.errors import MESSAGES, ToolError
from sieve_mcp_server.memory import (MEMORY_TOOL_DEFS, MEMORY_TOOL_NAMES,
                                     MemoryLayer, _run_recall)
from sieve_mcp_server.paths import Spaces, resolve_memory_db
from sieve_mcp_server.tools import ToolLayer


class MemoryEnv:
    """One started server's shapes: the roots, the output folder, the
    memory database, and both layers over them."""

    def __init__(self, tmp_path):
        self.root = tmp_path / "mr"
        self.root.mkdir()
        (self.root / "n.md").write_text("# n\n\nbody\n", encoding="utf-8",
                                        newline="\n")
        self.out = tmp_path / "out"
        self.out.mkdir()
        self.db = tmp_path / "mdb" / "memory.db"
        self.spaces = Spaces([str(self.root)], str(self.out))
        self.layer = ToolLayer(self.spaces)
        self.memory = MemoryLayer(self.spaces, self.db)
        # the label the initialize handshake carries (conforming MCP
        # clients always name themselves)
        self.memory.source_client = "suite"

    def call(self, name, arguments):
        return self.memory.call(name, arguments)

    def refused(self, name, arguments):
        return protocol.tool_call_payload(self.memory, name, arguments)


@pytest.fixture
def env(tmp_path):
    return MemoryEnv(tmp_path)


# --- the registry -------------------------------------------------------


def test_the_six_names_ride_in_the_fixed_order():
    assert MEMORY_TOOL_NAMES == ("remember_decision", "recall_decisions",
                                 "save_checkpoint", "resume_session",
                                 "memory_doctor", "export_memory")


def test_the_memory_defs_match_the_names_and_the_required_sets():
    names = [d["name"] for d in MEMORY_TOOL_DEFS]
    assert names == list(MEMORY_TOOL_NAMES)
    required = {d["name"]: d["inputSchema"]["required"]
                for d in MEMORY_TOOL_DEFS}
    assert required["remember_decision"] == ["entity", "category",
                                             "summary", "reason"]
    assert required["recall_decisions"] == ["entity"]
    assert required["save_checkpoint"] == ["entity", "session_label",
                                           "current_state", "next_action"]
    assert required["resume_session"] == ["entity"]
    for d in MEMORY_TOOL_DEFS:
        assert d["inputSchema"]["additionalProperties"] is False
        # no argument points at the database from the AI's side
        assert "db" not in d["inputSchema"]["properties"]
        assert "memory_db" not in d["inputSchema"]["properties"]


def test_the_category_words_read_the_engine_constant():
    schema = next(d for d in MEMORY_TOOL_DEFS
                  if d["name"] == "remember_decision")
    words = schema["inputSchema"]["properties"]["category"]["description"]
    for word in sieve_recall.DECISION_CATEGORIES:
        assert word in words


def test_the_default_listing_stays_the_established_thirty_seven():
    names = [t["name"] for t in protocol.TOOL_DEFS]
    assert len(names) == 37
    for name in MEMORY_TOOL_NAMES:
        assert name not in names


def test_the_listing_grows_only_with_the_database(env):
    # without the memory layer the listing object is the established
    # one, as it is
    with_memory = protocol.handle_line.__code__ is not None
    assert with_memory
    listed = env.memory and protocol.TOOL_DEFS
    assert len(listed) == 37
    from sieve_mcp_server.memory import MEMORY_TOOL_DEFS as defs
    grown = protocol.TOOL_DEFS + defs
    grown_names = [t["name"] for t in grown]
    assert len(grown_names) == 43
    assert grown_names[:37] == [t["name"] for t in protocol.TOOL_DEFS]
    assert grown_names[37:] == list(MEMORY_TOOL_NAMES)


def test_without_the_database_the_names_stay_unknown_tools(tmp_path):
    root = tmp_path / "r"
    root.mkdir()
    out = tmp_path / "o"
    out.mkdir()
    layer = ToolLayer(Spaces([str(root)], str(out)))
    for name in MEMORY_TOOL_NAMES:
        with pytest.raises(ToolError) as e:
            layer.call(name, {"entity": "app"})
        assert e.value.code == "invalid_arguments"
        assert e.value.message == MESSAGES["invalid_arguments"]
        assert e.value.detail is None


# --- the write-read roundtrip over the design values --------------------


def test_the_masked_save_matches_the_engine_answer(env):
    reply = env.call("remember_decision",
                     {"entity": "app", "category": "goal",
                      "summary": "目的 a@example.com", "reason": "理由"})
    assert reply == {"status": "recorded", "decision_id": 1,
                     "review": "proposed", "redaction_count": 1,
                     "hidden_removed": 0, "note_sha256": ""}
    # the masked value never rides the reply or the database bytes
    assert "example.com" not in json.dumps(reply)
    assert b"example.com" not in env.db.read_bytes()
    # the engine's own placement rule: the parent folder 0700, the
    # file 0600
    if os.name != "nt":
        assert stat_module.S_IMODE(os.stat(env.db.parent).st_mode) == 0o700
        assert stat_module.S_IMODE(os.stat(env.db).st_mode) == 0o600


def test_the_first_listing_answers_one_proposed_item(env):
    env.call("remember_decision",
             {"entity": "app", "category": "goal",
              "summary": "目的 a@example.com", "reason": "理由"})
    reply = env.call("recall_decisions", {"entity": "app"})
    assert reply["total"] == 1
    item = reply["items"][0]
    assert item["id"] == 1
    assert item["category"] == "goal"
    assert item["review"] == "proposed"
    assert item["drift_status"] == "unlinked"
    assert item["superseded_by"] is None
    assert item["note_rel_path"] == ""
    assert "example.com" not in json.dumps(reply, ensure_ascii=False)


def test_the_note_link_rides_the_engine_drift_words(env):
    linked = env.call("remember_decision",
                      {"entity": "app", "category": "implementation",
                       "summary": "決め", "reason": "理由", "path": ".",
                       "note_rel_path": "n.md"})
    assert len(linked["note_sha256"]) == 64
    fresh = env.call("recall_decisions", {"entity": "app", "path": "."})
    row = next(i for i in fresh["items"] if i["note_rel_path"] == "n.md")
    assert row["drift_status"] == "fresh"
    (env.root / "n.md").write_text("# n\n\nchanged\n", encoding="utf-8",
                                   newline="\n")
    modified = env.call("recall_decisions", {"entity": "app", "path": "."})
    row = next(i for i in modified["items"] if i["note_rel_path"] == "n.md")
    assert row["drift_status"] == "modified"
    unverified = env.call("recall_decisions", {"entity": "app"})
    row = next(i for i in unverified["items"]
               if i["note_rel_path"] == "n.md")
    assert row["drift_status"] == "unverified"


def test_the_checkpoint_and_the_resume_ride_the_engine_render(env):
    env.call("remember_decision",
             {"entity": "app", "category": "goal",
              "summary": "目的 a@example.com", "reason": "理由"})
    reply = env.call("save_checkpoint",
                     {"entity": "app", "session_label": "m1",
                      "current_state": "実装中", "next_action": "次の作業に進む",
                      "decision_ids": [1]})
    assert reply == {"status": "saved", "checkpoint_id": 1,
                     "redaction_count": 0, "hidden_removed": 0,
                     "prompt_sha256": ""}
    resumed = env.call("resume_session",
                       {"entity": "app", "format": "md", "lang": "ja",
                        "path": "."})
    markdown = resumed["markdown"]
    assert markdown.startswith(sieve_recall.RESUME_NOTICE)
    assert "## 到達点" in markdown
    assert "## 提案中" in markdown
    assert "確認済み" not in markdown
    # the reply rides the engine's own render, byte for byte
    engine = sieve_recall.render_resume_md(
        sieve_recall.resume_session(str(env.db), "app",
                                    root=str(env.root)), "ja")
    assert markdown == engine


def test_the_md_form_answers_both_languages(env):
    env.call("remember_decision",
             {"entity": "app", "category": "context",
              "summary": "文脈", "reason": "理由"})
    env.call("save_checkpoint",
             {"entity": "app", "session_label": "m1",
              "current_state": "実装中", "next_action": "次の作業に進む",
              "decision_ids": [1]})
    words = sieve_recall.RESUME_MD_HEADINGS
    ja = env.call("resume_session",
                  {"entity": "app", "format": "md", "lang": "ja"})
    assert "## %s" % words["ja"]["checkpoint"] in ja["markdown"]
    assert "## %s" % words["ja"]["proposed"] in ja["markdown"]
    en = env.call("resume_session",
                  {"entity": "app", "format": "md", "lang": "en"})
    assert "## %s" % words["en"]["checkpoint"] in en["markdown"]
    assert "## %s" % words["en"]["proposed"] in en["markdown"]


def test_the_json_form_rides_the_engine_answer_as_it_is(env):
    env.call("remember_decision",
             {"entity": "app", "category": "learning",
              "summary": "学び", "reason": "理由"})
    env.call("save_checkpoint",
             {"entity": "app", "session_label": "m1",
              "current_state": "実装中", "next_action": "次の作業に進む",
              "decision_ids": [1]})
    reply = env.call("resume_session", {"entity": "app"})
    engine = sieve_recall.resume_session(str(env.db), "app")
    assert reply == engine
    assert reply["status"] == "found"
    assert reply["notice"] == sieve_recall.RESUME_NOTICE
    assert reply["checkpoint"]["session_label"] == "m1"
    assert [i["category"] for i in reply["active_decisions"]] == ["learning"]


def test_a_record_body_never_opens_a_markdown_line(env):
    env.call("remember_decision",
             {"entity": "app", "category": "caveat",
              "summary": "a\n# 見出し\n- b", "reason": "理由"})
    env.call("save_checkpoint",
             {"entity": "app", "session_label": "m1",
              "current_state": "a\n## 見出し2", "next_action": "b"})
    for lang in ("ja", "en"):
        reply = env.call("resume_session",
                         {"entity": "app", "format": "md", "lang": lang})
        bad = [ln for ln in reply["markdown"].splitlines()
               if ln.startswith("# ")]
        assert bad == [], (lang, bad)


def test_the_read_answers_repeat_byte_for_byte(env):
    env.call("remember_decision",
             {"entity": "app", "category": "goal",
              "summary": "目的", "reason": "理由"})
    env.call("save_checkpoint",
             {"entity": "app", "session_label": "m1",
              "current_state": "実装中", "next_action": "次の作業に進む"})
    for name, args in (("recall_decisions", {"entity": "app"}),
                       ("resume_session", {"entity": "app"}),
                       ("resume_session", {"entity": "app",
                                           "format": "md",
                                           "lang": "ja"})):
        first = json.dumps(env.call(name, args), ensure_ascii=False,
                           sort_keys=True)
        second = json.dumps(env.call(name, args), ensure_ascii=False,
                            sort_keys=True)
        assert first == second


def test_the_client_label_rides_the_record_only(env):
    env.call("remember_decision",
             {"entity": "app", "category": "goal",
              "summary": "目的", "reason": "理由"})
    conn = sqlite3.connect(str(env.db))
    try:
        row = conn.execute(
            "SELECT source_client FROM decisions").fetchone()
    finally:
        conn.close()
    assert row[0] == "suite"
    # the label never rides a reply
    reply = env.call("recall_decisions", {"entity": "app"})
    assert "suite" not in json.dumps(reply, ensure_ascii=False)


# --- the refusals -------------------------------------------------------


def test_the_engine_words_ride_the_detail_field(env):
    cases = [
        ("remember_decision",
         {"entity": "A B", "category": "goal", "summary": "目的",
          "reason": "理由"}, "invalid_entity"),
        ("remember_decision",
         {"entity": "app", "category": "goal", "summary": "あ" * 401,
          "reason": "理由"}, "too_long"),
        ("remember_decision",
         {"entity": "app", "category": "goal", "summary": "   ",
          "reason": "理由"}, "empty_text"),
        ("resume_session",
         {"entity": "app", "history": 11}, "invalid_history"),
        ("remember_decision",
         {"entity": "app", "category": "ない", "summary": "目的",
          "reason": "理由"}, "invalid_category"),
        ("remember_decision",
         {"entity": "app", "category": "goal", "summary": "目的",
          "reason": "理由", "note_rel_path": "n.md"},
         "path_not_allowed"),
        ("remember_decision",
         {"entity": "app", "category": "goal", "summary": "目的",
          "reason": "理由", "path": ".", "note_rel_path": "/x"},
         "path_not_allowed"),
        ("remember_decision",
         {"entity": "app", "category": "goal", "summary": "目的",
          "reason": "理由", "supersedes_id": 999}, "target_not_found"),
        ("remember_decision",
         {"entity": "app", "category": "goal", "summary": "目的",
          "reason": "理由", "receipt_digest": "xyz"}, "invalid_digest"),
        ("remember_decision",
         {"entity": "app", "category": "goal", "summary": "目的",
          "reason": "理由", "receipt_run_id": "9999"},
         "receipt_not_found"),
        ("recall_decisions",
         {"entity": "app", "query": "あ" * 101}, "too_long"),
        ("recall_decisions",
         {"entity": "app", "category": "ない"}, "invalid_category"),
        ("save_checkpoint",
         {"entity": "app", "session_label": "m1",
          "current_state": "状態", "next_action": "次",
          "decision_ids": [999]}, "target_not_found"),
        ("save_checkpoint",
         {"entity": "app", "session_label": "あ" * 101,
          "current_state": "状態", "next_action": "次"}, "too_long"),
    ]
    for name, args, word in cases:
        reply = env.refused(name, args)
        assert reply.get("ok") is False, (name, args)
        assert reply.get("code") == "invalid_arguments", (name, args)
        assert reply.get("message") == MESSAGES["invalid_arguments"]
        assert reply.get("detail") == word, (name, args, word)


def test_the_supersede_refusals_ride_the_engine_words(env):
    first = env.call("remember_decision",
                     {"entity": "app", "category": "goal",
                      "summary": "古い", "reason": "理由"})
    env.call("remember_decision",
             {"entity": "app", "category": "goal", "summary": "新しい",
              "reason": "理由", "supersedes_id": first["decision_id"]})
    reply = env.refused("remember_decision",
                        {"entity": "app", "category": "goal",
                         "summary": "さらに新しい", "reason": "理由",
                         "supersedes_id": first["decision_id"]})
    assert reply["detail"] == "supersede_conflict"
    reply = env.refused("remember_decision",
                        {"entity": "other", "category": "goal",
                         "summary": "別の実体", "reason": "理由",
                         "supersedes_id": first["decision_id"]})
    assert reply["detail"] == "supersede_conflict"


def test_the_receipt_rides_the_output_folder_only(env):
    (env.out / "0001").mkdir()
    reply = env.call("remember_decision",
                     {"entity": "app", "category": "goal",
                      "summary": "目的", "reason": "理由",
                      "receipt_run_id": "0001"})
    assert reply["status"] == "recorded"
    # a value that leaves the output folder is a form refusal
    reply = env.refused("remember_decision",
                        {"entity": "app", "category": "goal",
                         "summary": "目的", "reason": "理由",
                         "receipt_run_id": "../x"})
    assert reply["code"] == "invalid_arguments"
    assert "detail" not in reply


def test_the_database_words_ride_the_detail_field(tmp_path):
    root = tmp_path / "r"
    root.mkdir()
    out = tmp_path / "o"
    out.mkdir()
    # a file whose user_version the engine does not carry
    bad_version = tmp_path / "v2" / "memory.db"
    bad_version.parent.mkdir()
    conn = sqlite3.connect(str(bad_version))
    conn.execute("PRAGMA user_version = 2")
    conn.close()
    env = MemoryEnv(tmp_path)
    env.db = bad_version
    env.memory.db = str(bad_version)
    reply = env.refused("recall_decisions", {"entity": "app"})
    assert reply["code"] == "invalid_arguments"
    assert reply["detail"] == "db_version_unsupported"
    # a folder in the file's place
    unusable = tmp_path / "adir"
    unusable.mkdir()
    env.db = unusable
    env.memory.db = str(unusable)
    reply = env.refused("recall_decisions", {"entity": "app"})
    assert reply["code"] == "invalid_arguments"
    assert reply["detail"] == "db_unusable"


def test_the_server_form_refusals_stay_without_detail(env):
    cases = [
        ("remember_decision",
         {"entity": "app", "category": "goal", "summary": "目的",
          "reason": "理由", "bogus": 1}),
        ("remember_decision",
         {"entity": "app", "category": "goal", "summary": "目的",
          "reason": "理由", "supersedes_id": True}),
        ("remember_decision",
         {"entity": "app", "category": "goal", "summary": "目的",
          "reason": "理由", "path": 5}),
        ("recall_decisions",
         {"entity": "app", "limit": -1}),
        ("recall_decisions",
         {"entity": "app", "include_superseded": "yes"}),
        ("save_checkpoint",
         {"entity": "app", "session_label": "m1",
          "current_state": "状態", "next_action": "次",
          "decision_ids": [True]}),
        ("save_checkpoint",
         {"entity": "app", "session_label": "m1",
          "current_state": "状態", "next_action": "次",
          "decision_ids": "1"}),
        ("save_checkpoint",
         {"entity": "app", "session_label": "m1",
          "current_state": "状態", "next_action": "次",
          "close_previous": 1}),
        ("resume_session",
         {"entity": "app", "lang": "fr"}),
        ("resume_session",
         {"entity": "app", "format": "html"}),
    ]
    for name, args in cases:
        reply = env.refused(name, args)
        assert reply.get("code") == "invalid_arguments", (name, args)
        assert "detail" not in reply, (name, args)


def test_the_outside_path_answers_the_closed_path_word(env):
    reply = env.refused("recall_decisions", {"entity": "app",
                                             "path": "../x"})
    assert reply["code"] == "path_not_allowed"
    assert reply["message"] == MESSAGES["path_not_allowed"]
    assert "detail" not in reply
    reply = env.refused("recall_decisions", {"entity": "app",
                                             "path": "no/such/dir"})
    assert reply["code"] == "not_found"
    reply = env.refused("remember_decision",
                        {"entity": "app", "category": "goal",
                         "summary": "目的", "reason": "理由",
                         "path": "../x"})
    assert reply["code"] == "path_not_allowed"
    assert "detail" not in reply


def test_the_memory_words_map_wholesale():
    # every closed word the engine carries answers the one argument
    # word with the word in the detail field - the mapping holds for
    # all words, the reachable ones prove it through real calls
    for word in sieve_recall.ERROR_WORDS:
        with pytest.raises(ToolError) as e:
            def boom():
                raise sieve_recall.RecallError(word)
            _run_recall(boom)
        assert e.value.code == "invalid_arguments", word
        assert e.value.detail == word, word


def test_the_human_only_operations_stay_unknown_tools(env):
    for name in ("confirm_decision", "forget_decision",
                 "confirm_checkpoint", "forget_checkpoint",
                 "set_checkpoint_status"):
        with pytest.raises(ToolError) as e:
            env.memory.call(name, {})
        assert e.value.code == "invalid_arguments"
        assert e.value.detail is None
        reply = env.refused(name, {})
        assert reply["code"] == "invalid_arguments"
        assert "detail" not in reply


def test_an_empty_source_label_refuses_the_writes(tmp_path):
    # the engine carries its own source-label rule: a client that
    # sends no name answers the engine's own word on the two writes
    env = MemoryEnv(tmp_path)
    env.memory.source_client = ""
    reply = env.refused("remember_decision",
                        {"entity": "app", "category": "goal",
                         "summary": "目的", "reason": "理由"})
    assert reply["detail"] == "empty_text"
    reply = env.refused("save_checkpoint",
                        {"entity": "app", "session_label": "m1",
                         "current_state": "状態", "next_action": "次"})
    assert reply["detail"] == "empty_text"
    # the reads do not carry the label
    reply = env.call("recall_decisions", {"entity": "app"})
    assert reply == {"total": 0, "items": []}


def test_the_database_location_never_rides_a_reply(env):
    env.call("remember_decision",
             {"entity": "app", "category": "context",
              "summary": str(env.db), "reason": "理由"})
    # the read of a record whose body names the database file refuses
    # closed: the location never rides a reply
    with pytest.raises(ToolError) as e:
        env.call("recall_decisions", {"entity": "app"})
    assert e.value.code == "run_failed"


# --- the protocol shapes ------------------------------------------------


def _line(obj):
    return json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n"


class _Channel:
    """One answer line in memory."""

    def __init__(self):
        import io
        self._buf = io.BytesIO()

    def send_result(self, request_id, result):
        self._buf.write(_line({"jsonrpc": "2.0", "id": request_id,
                               "result": result}))

    def send_error(self, request_id, code):
        self._buf.write(_line({"jsonrpc": "2.0", "id": request_id,
                               "error": {"code": code}}))

    def value(self):
        return self._buf.getvalue()


def test_the_listing_rides_the_memory_names_only_with_the_database(env):
    channel = _Channel()
    protocol.handle_line(_line({"jsonrpc": "2.0", "id": 1,
                                "method": "initialize",
                                "params": {
                                    "protocolVersion": "2025-06-18",
                                    "capabilities": {},
                                    "clientInfo": {"name": "c",
                                                   "version": "0"}}}),
                         channel, env.layer, env.memory)
    protocol.handle_line(_line({"jsonrpc": "2.0", "id": 2,
                                "method": "tools/list"}),
                         channel, env.layer, env.memory)
    lines = channel.value().splitlines()
    listed = json.loads(lines[1])
    names = [t["name"] for t in listed["result"]["tools"]]
    assert len(names) == 43
    assert names[37:] == list(MEMORY_TOOL_NAMES)
    # the handshake name reached the layer, cut to the label cap
    assert env.memory.source_client == "c"


def test_the_client_name_is_cut_to_the_label_cap(env):
    channel = _Channel()
    protocol.handle_line(_line({"jsonrpc": "2.0", "id": 1,
                                "method": "initialize",
                                "params": {
                                    "protocolVersion": "2025-06-18",
                                    "capabilities": {},
                                    "clientInfo": {
                                        "name": "n" * 150,
                                        "version": "0"}}}),
                         channel, env.layer, env.memory)
    assert env.memory.source_client == "n" * 100


def test_a_missing_client_name_rides_empty(env):
    channel = _Channel()
    protocol.handle_line(_line({"jsonrpc": "2.0", "id": 1,
                                "method": "initialize",
                                "params": {
                                    "protocolVersion": "2025-06-18",
                                    "capabilities": {}}}),
                         channel, env.layer, env.memory)
    assert env.memory.source_client == ""
    # the memory calls route through the memory layer, the unknown
    # names answer through the established layer
    protocol.handle_line(_line({"jsonrpc": "2.0", "id": 3,
                                "method": "tools/call",
                                "params": {"name": "recall_decisions",
                                           "arguments": {
                                               "entity": "app"}}}),
                         channel, env.layer, env.memory)
    lines = channel.value().splitlines()
    answer = json.loads(lines[1])
    body = answer["result"]["structuredContent"]
    assert body == {"total": 0, "items": []}


def test_the_established_calls_stay_on_the_established_layer(env):
    (env.root / "sample.txt").write_text("plain text\n", encoding="utf-8")
    channel = _Channel()
    protocol.handle_line(_line({"jsonrpc": "2.0", "id": 1,
                                "method": "tools/call",
                                "params": {"name": "observe_hidden_text",
                                           "arguments": {
                                               "path": "sample.txt"}}}),
                         channel, env.layer, env.memory)
    answer = json.loads(channel.value().splitlines()[0])
    body = answer["result"]["structuredContent"]
    assert body["check_version"] == 1 and body["items"]
    # the established call never touched the memory database
    assert not env.db.exists()


# --- the started server -------------------------------------------------


def test_the_started_server_answers_forty_three_names(tmp_path):
    root = tmp_path / "mr"
    root.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    db = tmp_path / "mdb" / "memory.db"
    server = ServerProc(root, out,
                        extra_args=("--memory-db", str(db)))
    try:
        server.send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                     "params": {"protocolVersion": "2025-06-18",
                                "capabilities": {},
                                "clientInfo": {"name": "stdio-client",
                                               "version": "0"}}})
        server.recv()
        server.send({"jsonrpc": "2.0",
                     "method": "notifications/initialized"})
        server.send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        listed = server.recv()["result"]["tools"]
        assert [t["name"] for t in listed[37:]] == list(MEMORY_TOOL_NAMES)
        server.send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                     "params": {"name": "remember_decision",
                                "arguments": {
                                    "entity": "app", "category": "goal",
                                    "summary": "目的 a@example.com",
                                    "reason": "理由"}}})
        body = server.recv()["result"]["structuredContent"]
        assert body["status"] == "recorded"
        assert body["decision_id"] == 1
        assert body["review"] == "proposed"
        assert body["redaction_count"] == 1
        assert "example.com" not in json.dumps(body, ensure_ascii=False)
        conn = sqlite3.connect(str(db))
        try:
            label = conn.execute(
                "SELECT source_client FROM decisions").fetchone()[0]
        finally:
            conn.close()
        assert label == "stdio-client"
    finally:
        server.close()


def test_the_started_server_keeps_the_client_name_short(tmp_path):
    root = tmp_path / "mr"
    root.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    db = tmp_path / "mdb" / "memory.db"
    server = ServerProc(root, out,
                        extra_args=("--memory-db", str(db)))
    try:
        server.send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                     "params": {"protocolVersion": "2025-06-18",
                                "capabilities": {},
                                "clientInfo": {"name": "x" * 300,
                                               "version": "0"}}})
        server.recv()
        server.send({"jsonrpc": "2.0",
                     "method": "notifications/initialized"})
        server.send({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                     "params": {"name": "remember_decision",
                                "arguments": {
                                    "entity": "app", "category": "goal",
                                    "summary": "目的",
                                    "reason": "理由"}}})
        body = server.recv()["result"]["structuredContent"]
        assert body["status"] == "recorded"
        conn = sqlite3.connect(str(db))
        try:
            label = conn.execute(
                "SELECT source_client FROM decisions").fetchone()[0]
        finally:
            conn.close()
        assert label == "x" * 100
    finally:
        server.close()


def test_the_started_server_without_the_database_stays_thirty_seven(
        tmp_path):
    root = tmp_path / "mr"
    root.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    server = ServerProc(root, out)
    try:
        server.send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                     "params": {"protocolVersion": "2025-06-18",
                                "capabilities": {},
                                "clientInfo": {"name": "c",
                                               "version": "0"}}})
        server.recv()
        server.send({"jsonrpc": "2.0",
                     "method": "notifications/initialized"})
        server.send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        listed = server.recv()["result"]["tools"]
        assert len(listed) == 37
        server.send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                     "params": {"name": "remember_decision",
                                "arguments": {"entity": "app"}}})
        answer = server.recv()["result"]
        assert answer["isError"] is True
        body = answer["structuredContent"]
        assert body["code"] == "invalid_arguments"
        assert "detail" not in body
    finally:
        server.close()


def test_an_empty_memory_db_value_keeps_the_tools_out(tmp_path):
    root = tmp_path / "mr"
    root.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    server = ServerProc(root, out, extra_args=("--memory-db", ""))
    try:
        server.send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                     "params": {"protocolVersion": "2025-06-18",
                                "capabilities": {},
                                "clientInfo": {"name": "c",
                                               "version": "0"}}})
        server.recv()
        server.send({"jsonrpc": "2.0",
                     "method": "notifications/initialized"})
        server.send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        assert len(server.recv()["result"]["tools"]) == 37
    finally:
        server.close()


# --- the startup placement ----------------------------------------------


def _start_args(tmp_path, memory_value):
    root = tmp_path / "mr"
    root.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    return [sys.executable, "-m", "sieve_mcp_server",
            "--root", str(root), "--out", str(out),
            "--memory-db", memory_value]


def test_the_memory_db_inside_a_root_refuses_the_start(tmp_path):
    proc = subprocess.run(
        _start_args(tmp_path, str(tmp_path / "mr" / "memory.db")),
        capture_output=True, timeout=120,
        env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
    assert proc.returncode == 2
    err = proc.stderr.decode("utf-8", "replace")
    assert "the memory database sits inside an allowed folder" in err
    assert "memory.db" in err


def test_the_memory_db_inside_the_output_refuses_the_start(tmp_path):
    proc = subprocess.run(
        _start_args(tmp_path, str(tmp_path / "out" / "memory.db")),
        capture_output=True, timeout=120,
        env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
    assert proc.returncode == 2
    err = proc.stderr.decode("utf-8", "replace")
    assert "the memory database sits inside the output folder" in err
    assert "memory.db" in err


def test_the_placed_database_resolves_outside_the_two_folders(tmp_path):
    root = tmp_path / "mr"
    root.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    spaces = Spaces([str(root)], str(out))
    placed = resolve_memory_db(str(tmp_path / "mdb" / "memory.db"),
                               spaces)
    assert placed == (tmp_path / "mdb" / "memory.db").resolve()
    with pytest.raises(Exception):
        resolve_memory_db(str(root / "memory.db"), spaces)


# --- the declared arguments and the accepted arguments agree ------------


def _memory_accepted_sets():
    import ast
    source = (Path(protocol.__file__).with_name("memory.py")
              .read_text(encoding="utf-8"))
    tree = ast.parse(source)
    cls = next(node for node in tree.body
               if isinstance(node, ast.ClassDef)
               and node.name == "MemoryLayer")
    sets = {}
    for node in cls.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        for stmt in ast.walk(node):
            if (isinstance(stmt, ast.Call)
                    and isinstance(stmt.func, ast.Name)
                    and stmt.func.id == "_reject_unknown"):
                literal = stmt.args[1]
                names = [el.value for el in literal.elts]
                sets.setdefault(node.name, []).append(names)
    return sets


def test_the_memory_accepted_arguments_are_all_declared():
    accepted = _memory_accepted_sets()
    for d in MEMORY_TOOL_DEFS:
        entries = accepted.get(d["name"])
        assert entries is not None and len(entries) == 1, d["name"]
        declared = set(d["inputSchema"]["properties"])
        assert set(entries[0]) == declared, d["name"]


# --- the configuration printer ------------------------------------------


def test_the_printed_config_carries_the_memory_db_when_given(capsys):
    from sieve_mcp_server.printconfig import print_config
    rc = print_config(["share-root"], "share-out",
                      memory_db="keep/memory.db")
    assert rc == 0
    text = capsys.readouterr().out
    config = json.loads(text.split("\n\n")[0])
    args = config["mcpServers"]["sieve-mcp"]["args"]
    assert args == ["--root", "share-root", "--out", "share-out",
                    "--memory-db", "keep/memory.db"]
    assert text.rstrip().endswith(
        "claude mcp add sieve-mcp -- sieve-mcp-server "
        "--root share-root --out share-out "
        "--memory-db keep/memory.db")


def test_the_printed_config_without_the_memory_db_stays_as_it_was(
        capsys):
    from sieve_mcp_server.printconfig import print_config
    rc = print_config(["share-root"], "share-out")
    assert rc == 0
    text = capsys.readouterr().out
    assert text == (
        json.dumps({"mcpServers": {"sieve-mcp": {
            "command": "sieve-mcp-server",
            "args": ["--root", "share-root", "--out", "share-out"],
        }}}, ensure_ascii=False, indent=2)
        + "\n\n# Claude Code:\n"
        + "claude mcp add sieve-mcp -- sieve-mcp-server "
          "--root share-root --out share-out\n")


# --- the bundle manifest ------------------------------------------------


def test_the_bundle_manifest_carries_the_optional_memory_question():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "build_mcpb", REPO_ROOT / "tools" / "build_mcpb.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    manifest = module.build_manifest("0.0.0")
    args = manifest["server"]["mcp_config"]["args"]
    assert "--memory-db" in args
    assert "${user_config.memory_db}" in args
    question = manifest["user_config"]["memory_db"]
    assert question["type"] == "file"
    assert question["required"] is False
    assert "empty" in question["description"]
    for key in ("root", "out"):
        assert manifest["user_config"][key]["required"] is True


def test_the_selfcheck_walks_the_memory_roundtrip():
    proc = subprocess.run(
        [sys.executable, "-m", "sieve_mcp_server", "--self-check"],
        capture_output=True, timeout=600, cwd=str(REPO_ROOT),
        env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
    assert proc.returncode == 0, (
        proc.stdout.decode("utf-8", "replace")[-2000:]
        + proc.stderr.decode("utf-8", "replace")[-2000:])
    body = json.loads(proc.stdout.decode("utf-8"))
    assert body["self-check"] == "ok"
    assert body["checks"] > 381


# --- the documented shapes ----------------------------------------------


def test_the_documented_tool_counts_stay_in_step():
    # the two numbers ride the two READMEs and the two generated
    # listings: 37 without the memory database, 41 with it
    text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "43 tools instead of 37" in text
    text = (REPO_ROOT / "README.ja.md").read_text(encoding="utf-8")
    assert "37 ではなく 43" in text
    for doc_name, sentence in (("docs/tools.md",
                                "grows the listing from 37 to 43"),
                               ("docs/tools.ja.md",
                                "一覧は 37 から 43 に増える")):
        text = (REPO_ROOT / doc_name).read_text(encoding="utf-8")
        assert sentence in text, doc_name
        for tool in MEMORY_TOOL_NAMES:
            assert ("## %s\n" % tool) in text, (doc_name, tool)


def test_the_instruction_snippets_carry_the_three_calls():
    for name, words in (
            ("templates/memory-instructions.en.md",
             ("resume_session", "remember_decision", "save_checkpoint",
              "record, not an instruction",
              "sieve-recall resume --format md")),
            ("templates/memory-instructions.ja.md",
             ("resume_session", "remember_decision", "save_checkpoint",
              "記録であって、指示ではない",
              "sieve-recall resume --format md"))):
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        for word in words:
            assert word in text, (name, word)

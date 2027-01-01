"""The 0.6.0 addition: the cohort tool (the submission comparison).

The measured values of the sample folder ride the reply shapes: the
receipt's summary, the one resembling pair with its class, mask and
span numbers, the digest, the handoff file list - and the body text
stays out of every reply, the human report never reads back, the same
input repeats itself, the input folder keeps its bytes, and the closed
vocabulary every wrong word meets.  The wire tests ride the real
stdio protocol of a fresh server process."""

import json

import pytest

from helpers import ServerProc, build_submissions_fixture, layer_for, \
    tree_files

# the measured values of the sample (the design side measured them with
# the same call the tool rides, lang='en'); the summary and the pair
# rows are stable across the engine versions, the digest carries the
# engine's version information and may move with a newer release
MEASURED_SUMMARY = {
    "items": 3, "compared": 3, "not_compared": 0,
    "not_compared_by_reason": {},
    "referee": {"RED": 1, "YELLOW": 0, "GREEN": 2, "total": 3},
    "scope": {"pairs": 0, "short_circuited": 0},
    "generic": {"pairs": 0},
    "flagged": 1,
}
MEASURED_PAIRS = [{
    "a": "a.txt", "b": "b.txt",
    "referee": {"class": "RED", "mask": "0110"},
    "spans": {"count": 1, "total_length": 177},
}]
ITEM_SHA256 = {
    "a.txt": "69f7fc31e6250b7889e4619aeffac92608216d0ce1aebf510"
             "33df625b88f71d5",
    "b.txt": "cc8fb67e88f39d85fc42fc7c3dc5604ee2572540e3fe942555"
             "1513afe4a9aad3",
    "c.txt": "ea2431778286493e9878a500bed39f7538f51c651985dcede19e8"
             "add3d09a18a",
}

# the words of the sample texts and of the report side: no reply but
# the engine's own files may carry them (the tool's own name carries
# the word the second sample body repeats, so the mark rides the
# distinctive phrases alone)
TEXT_MARKS = ("quick brown fox", "deterministic", "gardens", "tomatoes",
              "patience", "Extra tail", "lazy dog", "testing purposes")


@pytest.fixture
def sub_dir(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_submissions_fixture(root)
    return root


# --- the measured reply -------------------------------------------------

def test_csh60_the_cohort_answers_the_measured_values(sub_dir, out_dir):
    layer = layer_for(sub_dir, out_dir)
    reply = layer.call("compare_submissions", {"path": "cs"})
    assert list(reply.keys()) == ["digest", "handoff_files", "ok",
                                  "output_dir", "pairs", "summary",
                                  "tool"]
    assert reply["ok"] is True
    assert reply["tool"] == "compare_submissions"
    assert reply["summary"] == MEASURED_SUMMARY
    assert reply["pairs"] == MEASURED_PAIRS
    assert str(reply["digest"]).startswith("sha256:")
    assert len(str(reply["digest"])) == len("sha256:") + 64
    assert reply["output_dir"] == "0001"


def test_csh60_the_cohort_names_the_receipt_alone(sub_dir, out_dir):
    layer = layer_for(sub_dir, out_dir)
    reply = layer.call("compare_submissions", {"path": "cs"})
    run = reply["output_dir"]
    assert reply["handoff_files"] == [
        {"path": "%s/handoff/cohort-receipt.json" % run,
         "bytes": (out_dir / run / "handoff"
                   / "cohort-receipt.json").stat().st_size},
    ]
    # the engine's human report rides the run's local/ folder
    assert (out_dir / run / "local" / "cohort-report.html").is_file()


def test_csh60_the_receipt_records_the_input_hashes(sub_dir, out_dir):
    import hashlib
    layer = layer_for(sub_dir, out_dir)
    reply = layer.call("compare_submissions", {"path": "cs"})
    receipt = json.loads((out_dir / reply["output_dir"] / "handoff"
                          / "cohort-receipt.json").read_text(
                              encoding="utf-8"))
    assert receipt["kind"] == "sieve-cohort"
    for item in receipt["items"]:
        name = item["path"]
        expected = "sha256:" + hashlib.sha256(
            (sub_dir / "cs" / name).read_bytes()).hexdigest()
        assert item["input"]["sha256"] == expected
        assert item["input"]["sha256"] == "sha256:" + ITEM_SHA256[name]


# --- the secrecy ---------------------------------------------------------

def test_csh60_the_cohort_reply_carries_no_body_text(sub_dir, out_dir):
    layer = layer_for(sub_dir, out_dir)
    reply = layer.call("compare_submissions", {"path": "cs"})
    raw = json.dumps(reply, ensure_ascii=False)
    for mark in TEXT_MARKS:
        assert mark not in raw, mark
    # the receipt itself stays outside the readable set
    from sieve_mcp_server.errors import ToolError
    with pytest.raises(ToolError) as excinfo:
        layer.call("read_handoff",
                   {"path": "%s/local/cohort-report.html"
                    % reply["output_dir"]})
    assert excinfo.value.code == "read_not_allowed"


def test_csh60_the_receipt_json_stays_outside_the_readable_set(
        sub_dir, out_dir):
    from sieve_mcp_server.errors import ToolError
    layer = layer_for(sub_dir, out_dir)
    reply = layer.call("compare_submissions", {"path": "cs"})
    with pytest.raises(ToolError) as excinfo:
        layer.call("read_handoff",
                   {"path": "%s/handoff/cohort-receipt.json"
                    % reply["output_dir"]})
    assert excinfo.value.code == "unsupported_type"


# --- the closed words ----------------------------------------------------

def test_csh60_the_wrong_words_and_types_refuse(sub_dir, out_dir):
    from sieve_mcp_server.errors import ToolError
    layer = layer_for(sub_dir, out_dir)
    for args in (
            {"path": "cs", "unknown_key": True},
            {"path": "cs", "exclude_quotes": "yes"},
            {"path": "cs", "exclude_bibliography": 1},
            {"path": "cs", "name": 3},
            {"path": "cs", "lang": "ja"},
            {"exclude_quotes": True},
            {"path": 7},
    ):
        with pytest.raises(ToolError) as excinfo:
            layer.call("compare_submissions", args)
        assert excinfo.value.code == "invalid_arguments", args


def test_csh60_the_out_of_root_and_missing_paths_refuse(sub_dir,
                                                        out_dir):
    from sieve_mcp_server.errors import ToolError
    layer = layer_for(sub_dir, out_dir)
    with pytest.raises(ToolError) as excinfo:
        layer.call("compare_submissions",
                   {"path": "../outside/submissions"})
    assert excinfo.value.code == "path_not_allowed"
    with pytest.raises(ToolError) as excinfo:
        layer.call("compare_submissions", {"path": "no-such-folder"})
    assert excinfo.value.code == "not_found"
    # the tool reads a folder: a file answers the kind word
    with pytest.raises(ToolError) as excinfo:
        layer.call("compare_submissions", {"path": "cs/a.txt"})
    assert excinfo.value.code == "not_a_regular_file"


def test_csh60_the_file_count_cap_answers_too_large(sub_dir, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    layer = ToolLayer(Spaces([str(sub_dir)], str(out_dir), max_files=2))
    with pytest.raises(Exception) as excinfo:
        layer.call("compare_submissions", {"path": "cs"})
    assert getattr(excinfo.value, "code", "") == "too_large"


# --- the immutability and the determinism --------------------------------

def test_csh60_the_cohort_keeps_the_input_bytes(sub_dir, out_dir):
    layer = layer_for(sub_dir, out_dir)
    before = tree_files(sub_dir)
    layer.call("compare_submissions", {"path": "cs"})
    layer.call("compare_submissions", {"path": "cs",
                                       "exclude_quotes": True,
                                       "exclude_bibliography": True})
    assert tree_files(sub_dir) == before


def test_csh60_the_same_input_repeats_the_reply(sub_dir, out_dir):
    layer = layer_for(sub_dir, out_dir)
    first = layer.call("compare_submissions", {"path": "cs"})
    second = layer.call("compare_submissions", {"path": "cs"})
    assert first["summary"] == second["summary"]
    assert first["pairs"] == second["pairs"]
    assert first["digest"] == second["digest"]


def test_csh60_the_option_words_ride_the_engine(sub_dir, out_dir):
    layer = layer_for(sub_dir, out_dir)
    plain = layer.call("compare_submissions", {"path": "cs"})
    quoted = layer.call("compare_submissions", {"path": "cs",
                                                "exclude_quotes": True})
    bib = layer.call("compare_submissions", {"path": "cs",
                                             "exclude_bibliography": True})
    both = layer.call("compare_submissions",
                      {"path": "cs", "exclude_quotes": True,
                       "exclude_bibliography": True})
    for reply in (quoted, bib, both):
        assert reply["ok"] is True
        assert list(reply.keys()) == ["digest", "handoff_files", "ok",
                                      "output_dir", "pairs", "summary",
                                      "tool"]
    # the sample carries no quotes and no bibliography: the summary
    # numbers stay the measured ones under every option word
    for reply in (quoted, bib, both):
        assert reply["summary"]["items"] == 3
        assert reply["summary"]["compared"] == 3


def test_csh60_the_output_folder_name_rides_the_ask(sub_dir, out_dir):
    layer = layer_for(sub_dir, out_dir)
    reply = layer.call("compare_submissions", {"path": "cs",
                                               "name": "cohort-run"})
    assert reply["output_dir"] == "cohort-run"
    assert (out_dir / "cohort-run" / "handoff"
            / "cohort-receipt.json").is_file()


# --- the numbered names --------------------------------------------------

def numbered_layer(root_dir, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    return ToolLayer(Spaces([str(root_dir)], str(out_dir),
                            numbered_names=True))


def test_csh60_the_numbered_cohort_carries_no_original_names(sub_dir,
                                                             out_dir):
    layer = numbered_layer(sub_dir, out_dir)
    reply = layer.call("compare_submissions", {"path": "cs"})
    raw = json.dumps(reply, ensure_ascii=False)
    for original in ("a.txt", "b.txt", "c.txt"):
        assert original not in raw, original
    assert reply["pairs"] == [{
        "a": "0001", "b": "0002",
        "referee": {"class": "RED", "mask": "0110"},
        "spans": {"count": 1, "total_length": 177},
    }]
    # the mapping table rides the run's local/ folder alone, and the
    # receipt carries the indexes instead of the paths
    run = reply["output_dir"]
    receipt = json.loads((out_dir / run / "handoff"
                          / "cohort-receipt.json").read_text(
                              encoding="utf-8"))
    assert all("path" not in item for item in receipt["items"])
    mapping = json.loads((out_dir / run / "local" / "names.json")
                         .read_text(encoding="utf-8"))
    assert mapping["tool"] == "compare_submissions"
    assert mapping["names"] == {"0001": "a.txt", "0002": "b.txt",
                                "0003": "c.txt"}
    assert not (out_dir / run / "handoff" / "names.json").exists()


def test_csh60_the_numbered_receipt_and_the_summary_stay_measured(
        sub_dir, out_dir):
    layer = numbered_layer(sub_dir, out_dir)
    reply = layer.call("compare_submissions", {"path": "cs"})
    assert reply["summary"] == MEASURED_SUMMARY
    assert str(reply["digest"]).startswith("sha256:")


# --- the truncation ------------------------------------------------------

def test_csh60_the_pairs_cut_at_two_hundred(sub_dir, out_dir):
    # many small texts that all share one sentence: every pair rides
    # the same class, so the pair list grows beyond the cap
    for i in range(21):
        (sub_dir / "cs" / ("many%02d.txt" % i)).write_text(
            "The quick brown fox jumps over the lazy dog. Sieve "
            "engines are deterministic and observe rather than judge. "
            "Shared sentence for the pair list. Variation %02d.\n" % i,
            encoding="utf-8")
    layer = layer_for(sub_dir, out_dir)
    reply = layer.call("compare_submissions", {"path": "cs"})
    assert len(reply["pairs"]) == 200
    assert reply.get("truncated") is True
    # the summary carries the whole numbers
    n = 24  # the three sample files plus the twenty-one new ones
    assert reply["summary"]["items"] == n
    assert reply["summary"]["referee"]["total"] == n * (n - 1) // 2


# --- the wire ------------------------------------------------------------

INIT = {
    "jsonrpc": "2.0", "id": 1, "method": "initialize",
    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
               "clientInfo": {"name": "suite", "version": "0"}},
}


def test_csh60_the_wire_answers_the_measured_values(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_submissions_fixture(root)
    out = tmp_path / "out"
    out.mkdir()
    server = ServerProc(root, out)
    try:
        server.send(INIT)
        assert server.recv()["result"]["protocolVersion"] == "2025-06-18"
        server.send({"jsonrpc": "2.0",
                     "method": "notifications/initialized"})
        server.send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        listed = server.recv()["result"]["tools"]
        assert listed[-25]["name"] == "compare_submissions"
        assert listed[-24]["name"] == "probe_observe"
        assert listed[-23]["name"] == "rearrange_pdf"
        assert listed[-22]["name"] == "ocr_pages"
        assert listed[-21]["name"] == "mask_folder"
        assert listed[-20]["name"] == "verify_anonymization"
        assert listed[-19]["name"] == "diff_versions"
        assert listed[-18]["name"] == "link_tables"
        assert listed[-17]["name"] == "list_properties"
        assert listed[-16]["name"] == "observe_properties"
        assert listed[-15]["name"] == "edit_properties"
        assert [row["name"] for row in listed[-14:]] == [
            "list_diagrams", "render_diagram",
            "list_canvases", "render_canvas", "list_searches",
            "run_search", "list_views", "export_view", "render_graph",
            "render_calendar", "count_tasks",
            "render_task_board", "render_task_flow",
                        "render_task_schedule"]
        schema = listed[-25]["inputSchema"]
        assert set(schema["properties"]) == {"path", "exclude_quotes",
                                             "exclude_bibliography",
                                             "name"}
        assert schema["required"] == ["path"]
        assert schema["additionalProperties"] is False

        server.send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                     "params": {"name": "compare_submissions",
                                "arguments": {"path": "cs"}}})
        answer = server.recv()["result"]
        payload = answer["structuredContent"]
        assert payload["ok"] is True
        assert payload["summary"] == MEASURED_SUMMARY
        assert payload["pairs"] == MEASURED_PAIRS
        # the content text repeats the structured payload as one JSON
        # string - the same secrecy rides both sides
        raw_content = answer["content"][0]["text"]
        for mark in TEXT_MARKS:
            assert mark not in raw_content, mark
        raw_line = json.dumps(answer, ensure_ascii=False)
        assert "quick brown fox" not in raw_line

        server.send({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                     "params": {"name": "read_handoff",
                                "arguments": {
                                    "path": "%s/local/cohort-report.html"
                                    % payload["output_dir"]}}})
        refused = server.recv()["result"]["structuredContent"]
        assert refused["code"] == "read_not_allowed"
    finally:
        server.close()


def test_csh60_the_wire_numbered_mode_keeps_the_names_out(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_submissions_fixture(root)
    out = tmp_path / "out"
    out.mkdir()
    server = ServerProc(root, out, extra_args=("--numbered-names",))
    try:
        server.send(INIT)
        server.recv()
        server.send({"jsonrpc": "2.0",
                     "method": "notifications/initialized"})
        server.send({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                     "params": {"name": "compare_submissions",
                                "arguments": {"path": "cs"}}})
        answer = server.recv()["result"]
        raw = json.dumps(answer, ensure_ascii=False)
        for original in ("a.txt", "b.txt", "c.txt"):
            assert original not in raw, original
        payload = answer["structuredContent"]
        assert payload["pairs"][0]["a"] == "0001"
        assert payload["pairs"][0]["b"] == "0002"
    finally:
        server.close()

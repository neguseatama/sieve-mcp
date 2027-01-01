"""The 0.7.0 addition: the distribution observation (probe_observe).

The measured values of the probe sample ride the reply shapes: the
compare answer with the margin, the ranks and the top cells, the
stability answer with the per-cell noise, the coverage answer with the
unseen counts, the series answer with the room rows - and the answer
words never enter a reply, the observation files keep their bytes, the
closed vocabulary every wrong word meets, the probe's own error words
ride the detail field, and the numbered names keep the file names out.
The wire tests ride the real stdio protocol of a fresh server process
and the communication answers around the observation call.
"""

import hashlib
import json

import pytest

from helpers import (ServerProc, build_fixture, build_probe_fixture,
                     layer_for, tree_files)

MEASURED_COMPARE = {
    "status": "within_noise_allowance",
    "nearest": "nearest_is_declared",
    "common_cells": 3,
    "s_obs": "0.013012",
    "margin": {"next": "B", "next_distance": "0.060126",
               "value": "+0.051529", "word": "declared_separated"},
}
MEASURED_REFERENCES = [
    {"name": "A", "distance": "0.008597", "s_ref": "0.021300", "rank": 1},
    {"name": "B", "distance": "0.060126", "s_ref": "0.011617", "rank": 2},
]
MEASURED_PER_CELL = [
    {"cell": "p01",
     "distances": {"A": "0.010546", "B": "0.084675"}},
    {"cell": "p02",
     "distances": {"A": "0.007947", "B": "0.029049"}},
    {"cell": "p03",
     "distances": {"A": "0.007299", "B": "0.066654"}},
]
MEASURED_TOP_CELLS = [
    {"cell": "p01", "contribution": "0.003515"},
    {"cell": "p02", "contribution": "0.002649"},
]
MEASURED_STABILITY = {
    "status": "measured",
    "noise": "0.013012",
    "cells": 3,
    "per_cell": [
        {"cell": "p01", "distinct": 3, "mode_share": "0.500000",
         "noise": "0.039036", "samples": 10},
        {"cell": "p02", "distinct": 2, "mode_share": "0.600000",
         "noise": "0.000000", "samples": 10},
        {"cell": "p03", "distinct": 2, "mode_share": "0.600000",
         "noise": "0.000000", "samples": 10},
    ],
}
MEASURED_SERIES_ROWS = [
    {"distance": "0.008597", "margin_word": "declared_separated",
     "room": "+0.025715", "room_change": None},
    {"distance": "0.084264", "margin_word": "confusable",
     "room": "-0.011777", "room_change": "-0.037492"},
]

# the answer words of the sample recordings (green stays as a guard
# word): no reply may carry them
ANSWER_MARKS = ("seven", "three", "five", "blue", "apple", "green",
                "red", "banana", "pear")
# the original file names of the sample: the numbered mode keeps them out
FILE_NAMES = ("obs.json", "obs2.json", "refA.json", "refB.json")

REFS = [{"name": "A", "path": "probe/refA.json"},
        {"name": "B", "path": "probe/refB.json"}]
COMPARE_ARGS = {"analysis": "compare", "observations": ["probe/obs.json"],
                "references": REFS, "declare": "A",
                "min_samples": 5, "min_cells": 2, "top": 2}


@pytest.fixture
def probe_dir(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_probe_fixture(root)
    return root


def sha_of(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_inputs(reply, probe_dir):
    inputs = reply["inputs"]
    assert inputs[0] == {"file": "obs.json", "name": "observation",
                         "role": "observation",
                         "sha256": sha_of(probe_dir / "probe" / "obs.json")}
    assert inputs[1] == {"file": "refA.json", "name": "A",
                         "role": "reference",
                         "sha256": sha_of(probe_dir / "probe" / "refA.json")}
    assert inputs[2] == {"file": "refB.json", "name": "B",
                         "role": "reference",
                         "sha256": sha_of(probe_dir / "probe" / "refB.json")}


# --- the measured compare reply -----------------------------------------

def test_pob070_the_compare_answers_the_measured_values(probe_dir,
                                                        out_dir):
    layer = layer_for(probe_dir, out_dir)
    reply = layer.call("probe_observe", COMPARE_ARGS)
    assert list(reply.keys()) == ["analysis", "exit_code", "inputs",
                                  "result"]
    assert reply["analysis"] == "compare"
    assert reply["exit_code"] == 0
    check_inputs(reply, probe_dir)
    result = reply["result"]
    assert list(result.keys()) == ["status", "nearest", "common_cells",
                                   "s_obs", "margin", "references",
                                   "per_cell", "top_cells"]
    for key, value in MEASURED_COMPARE.items():
        assert result[key] == value, key
    assert result["references"] == MEASURED_REFERENCES
    for row, measured in zip(result["per_cell"], MEASURED_PER_CELL):
        assert row["distances"] == measured["distances"]
        assert row["cell"] == measured["cell"]
        assert set(row.keys()) == {"cell", "distances", "noise_obs",
                                   "noise_ref"}
    for row, measured in zip(result["top_cells"], MEASURED_TOP_CELLS):
        assert row["cell"] == measured["cell"]
        assert row["contribution"] == measured["contribution"]
        assert set(row.keys()) == {"cell", "contribution", "distance",
                                   "noise_obs", "noise_ref"}


def test_pob070_the_compare_without_top_leaves_the_top_cells_out(
        probe_dir, out_dir):
    layer = layer_for(probe_dir, out_dir)
    args = {k: v for k, v in COMPARE_ARGS.items() if k != "top"}
    reply = layer.call("probe_observe", args)
    result = reply["result"]
    assert list(result.keys()) == ["status", "nearest", "common_cells",
                                   "s_obs", "margin", "references",
                                   "per_cell"]
    assert result["status"] == "within_noise_allowance"


def test_pob070_the_second_observation_answers_beyond(probe_dir,
                                                      out_dir):
    layer = layer_for(probe_dir, out_dir)
    reply = layer.call("probe_observe", {
        "analysis": "compare", "observations": ["probe/obs2.json"],
        "references": REFS, "declare": "A",
        "min_samples": 5, "min_cells": 2})
    assert reply["exit_code"] == 1
    result = reply["result"]
    assert result["status"] == "beyond_noise_allowance"
    assert result["nearest"] == "nearest_is_other"
    assert result["s_obs"] == "0.051187"
    assert result["margin"]["word"] == "confusable"
    assert result["margin"]["value"] == "-0.064239"


def test_pob070_the_distance_of_one_reference_answers_without_margin(
        probe_dir, out_dir):
    layer = layer_for(probe_dir, out_dir)
    reply = layer.call("probe_observe", {
        "analysis": "compare", "observations": ["probe/obs.json"],
        "references": [{"name": "A", "path": "probe/refA.json"}],
        "declare": "A", "min_samples": 5, "min_cells": 2})
    assert reply["exit_code"] == 0
    result = reply["result"]
    assert "margin" not in result
    assert result["nearest"] == "nearest_is_declared"
    assert result["references"] == [
        {"name": "A", "distance": "0.008597", "s_ref": "0.021300",
         "rank": 1}]


# --- the measured stability, coverage and series replies ----------------

def test_pob070_the_default_stability_answers_too_few(probe_dir,
                                                      out_dir):
    layer = layer_for(probe_dir, out_dir)
    reply = layer.call("probe_observe",
                       {"analysis": "stability",
                        "observations": ["probe/obs.json"]})
    assert reply["analysis"] == "stability"
    assert reply["exit_code"] == 2
    result = reply["result"]
    assert list(result.keys()) == ["status", "cells", "per_cell"]
    assert result["status"] == "too_few_samples"
    assert result["cells"] == 3
    assert result["per_cell"] == []


def test_pob070_the_stability_answers_the_measured_noise(probe_dir,
                                                         out_dir):
    layer = layer_for(probe_dir, out_dir)
    reply = layer.call("probe_observe", {
        "analysis": "stability", "observations": ["probe/obs.json"],
        "min_samples": 5, "min_cells": 2})
    assert reply["exit_code"] == 0
    result = reply["result"]
    assert list(result.keys()) == ["status", "noise", "cells",
                                   "per_cell"]
    assert result == MEASURED_STABILITY


def test_pob070_the_coverage_answers_the_unseen_counts(probe_dir,
                                                       out_dir):
    layer = layer_for(probe_dir, out_dir)
    reply = layer.call("probe_observe", {
        "analysis": "coverage", "observations": ["probe/obs2.json"],
        "references": REFS})
    assert reply["analysis"] == "coverage"
    assert reply["exit_code"] == 0
    result = reply["result"]
    assert list(result.keys()) == ["references"]
    assert result["references"] == [
        {"name": "A", "per_cell": [{"cell": "p03", "samples": 10,
                                    "share": "0.100000", "unseen": 1}],
         "samples": 30, "unseen_samples": 1,
         "unseen_share": "0.033333"},
        {"name": "B", "per_cell": [{"cell": "p03", "samples": 10,
                                    "share": "0.100000", "unseen": 1}],
         "samples": 30, "unseen_samples": 1,
         "unseen_share": "0.033333"}]


def test_pob070_the_coverage_of_the_first_observation_is_whole(
        probe_dir, out_dir):
    layer = layer_for(probe_dir, out_dir)
    reply = layer.call("probe_observe", {
        "analysis": "coverage", "observations": ["probe/obs.json"],
        "references": REFS})
    result = reply["result"]
    assert result["references"][0]["unseen_samples"] == 0
    assert result["references"][0]["per_cell"] == []


def test_pob070_the_series_answers_the_measured_rows(probe_dir,
                                                     out_dir):
    layer = layer_for(probe_dir, out_dir)
    reply = layer.call("probe_observe", {
        "analysis": "series",
        "observations": ["probe/obs.json", "probe/obs2.json"],
        "references": REFS, "declare": "A",
        "min_samples": 5, "min_cells": 2, "gaps": True})
    assert reply["analysis"] == "series"
    assert reply["exit_code"] == 1
    result = reply["result"]
    assert list(result.keys()) == ["declared", "rows"]
    assert result["declared"] == "A"
    rows = result["rows"]
    assert len(rows) == 2
    assert rows[0]["label"] == "obs" and rows[1]["label"] == "obs2"
    assert rows[1]["collected_on"] == "2026-12-01"
    for row, measured in zip(rows, MEASURED_SERIES_ROWS):
        assert row["distance"] == measured["distance"]
        assert row["margin"]["word"] == measured["margin_word"]
        assert row["room"] == measured["room"]
        assert row["room_change"] == measured["room_change"]
        assert set(row.keys()) == {"collected_on", "distance", "file",
                                   "index", "label", "margin", "nearest",
                                   "room", "room_change", "s_obs",
                                   "s_ref", "status"}


def test_pob070_the_series_without_gaps_leaves_the_room_out(probe_dir,
                                                            out_dir):
    layer = layer_for(probe_dir, out_dir)
    reply = layer.call("probe_observe", {
        "analysis": "series",
        "observations": ["probe/obs.json", "probe/obs2.json"],
        "references": REFS, "declare": "A",
        "min_samples": 5, "min_cells": 2})
    for row in reply["result"]["rows"]:
        assert "room" not in row and "room_change" not in row


# --- the secrecy and the immutability -----------------------------------

def test_pob070_the_answers_stay_out_of_every_reply(probe_dir, out_dir):
    layer = layer_for(probe_dir, out_dir)
    calls = [
        COMPARE_ARGS,
        {"analysis": "stability", "observations": ["probe/obs.json"],
         "min_samples": 5, "min_cells": 2},
        {"analysis": "coverage", "observations": ["probe/obs2.json"],
         "references": REFS},
        {"analysis": "series",
         "observations": ["probe/obs.json", "probe/obs2.json"],
         "references": REFS, "declare": "A",
         "min_samples": 5, "min_cells": 2, "gaps": True},
    ]
    for args in calls:
        raw = json.dumps(layer.call("probe_observe", args),
                         ensure_ascii=False)
        for mark in ANSWER_MARKS:
            # the JSON string form: an answer word can only ride a
            # reply as a string of its own (the bare letters would
            # meet declared, which every compare reply carries)
            assert json.dumps(mark) not in raw, (args["analysis"], mark)


def test_pob070_the_observations_keep_their_bytes(probe_dir, out_dir):
    layer = layer_for(probe_dir, out_dir)
    before = tree_files(probe_dir)
    layer.call("probe_observe", COMPARE_ARGS)
    layer.call("probe_observe", {
        "analysis": "series",
        "observations": ["probe/obs.json", "probe/obs2.json"],
        "references": REFS, "declare": "A", "gaps": True})
    assert tree_files(probe_dir) == before


# --- the wrong words ----------------------------------------------------

def test_pob070_the_wrong_keys_and_types_refuse(probe_dir, out_dir):
    from sieve_mcp_server.errors import ToolError
    layer = layer_for(probe_dir, out_dir)
    cases = [
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": REFS, "declare": "A", "unknown_key": True},
        {"observations": ["probe/obs.json"], "references": REFS,
         "declare": "A"},
        {"analysis": 7, "observations": ["probe/obs.json"],
         "references": REFS, "declare": "A"},
        {"analysis": "diagnose", "observations": ["probe/obs.json"],
         "references": REFS, "declare": "A"},
        {"analysis": "compare", "observations": "probe/obs.json",
         "references": REFS, "declare": "A"},
        {"analysis": "compare", "observations": [],
         "references": REFS, "declare": "A"},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": REFS, "declare": "A", "min_samples": "5"},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": REFS, "declare": "A", "min_samples": 0},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": REFS, "declare": "A", "min_cells": 0},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": REFS, "declare": "A", "top": 0},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": REFS, "declare": "A", "gaps": True},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": REFS},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": "A=probe/refA.json", "declare": "A"},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": [{"name": "A"}], "declare": "A"},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": [{"path": "probe/refA.json"}], "declare": "A"},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": [{"name": 7, "path": "probe/refA.json"}],
         "declare": "A"},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": [{"name": "A", "path": 7}], "declare": "A"},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": [{"name": "A", "path": "probe/refA.json"},
                        {"name": "A", "path": "probe/refB.json"}],
         "declare": "A"},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": [], "declare": "A"},
        {"analysis": "stability", "observations": ["probe/obs.json"],
         "references": REFS},
        {"analysis": "stability", "observations": ["probe/obs.json"],
         "declare": "A"},
        {"analysis": "stability", "observations": ["probe/obs.json"],
         "top": 2},
        {"analysis": "stability", "observations": ["probe/obs.json"],
         "gaps": True},
        {"analysis": "coverage", "observations": ["probe/obs.json"],
         "references": REFS, "declare": "A"},
        {"analysis": "coverage", "observations": ["probe/obs.json"],
         "references": REFS, "min_samples": 5},
        {"analysis": "coverage", "observations": ["probe/obs.json"],
         "references": REFS, "gaps": True},
        {"analysis": "series",
         "observations": ["probe/obs.json"], "references": REFS,
         "declare": "A"},
        {"analysis": "series",
         "observations": ["probe/obs.json", "probe/obs2.json"],
         "references": REFS, "declare": "A", "top": 2},
        {"analysis": "series",
         "observations": ["probe/obs.json", "probe/obs2.json"],
         "references": REFS, "declare": "A", "gaps": "yes"},
        {"analysis": "compare", "observations": ["probe/obs.json"],
         "references": REFS, "declare": "A", "name": 3},
    ]
    for args in cases:
        with pytest.raises(ToolError) as excinfo:
            layer.call("probe_observe", args)
        assert excinfo.value.code == "invalid_arguments", args


def test_pob070_the_declared_reference_answers_with_the_probe_word(
        probe_dir, out_dir):
    from sieve_mcp_server.errors import ToolError
    layer = layer_for(probe_dir, out_dir)
    with pytest.raises(ToolError) as excinfo:
        layer.call("probe_observe", {
            "analysis": "compare", "observations": ["probe/obs.json"],
            "references": REFS, "declare": "C"})
    assert excinfo.value.code == "invalid_arguments"
    assert excinfo.value.detail == "declared_not_in_references"


def test_pob070_the_broken_files_answer_with_the_probe_word(probe_dir,
                                                            out_dir):
    from sieve_mcp_server.errors import ToolError
    (probe_dir / "probe" / "broken.json").write_text("{not json}\n",
                                                     encoding="utf-8")
    (probe_dir / "probe" / "oldversion.json").write_text(
        json.dumps({"probe_obs_version": 2, "samples": []}) + "\n",
        encoding="utf-8", newline="\n")
    (probe_dir / "probe" / "gapped.json").write_text(
        json.dumps({
            "probe_obs_version": 1,
            "samples": [{"cell": "p01", "sample": 0, "answer": "a"},
                        {"cell": "p01", "sample": 2, "answer": "b"}],
        }) + "\n", encoding="utf-8", newline="\n")
    layer = layer_for(probe_dir, out_dir)
    for name, word in (("broken.json", "not_json"),
                       ("oldversion.json", "probe_version_mismatch"),
                       ("gapped.json", "sample_sequence_gap")):
        with pytest.raises(ToolError) as excinfo:
            layer.call("probe_observe", {
                "analysis": "stability",
                "observations": ["probe/%s" % name]})
        assert excinfo.value.code == "invalid_arguments", name
        assert excinfo.value.detail == word, name


def test_pob070_the_out_of_root_and_missing_paths_refuse(probe_dir,
                                                         out_dir):
    from sieve_mcp_server.errors import ToolError
    layer = layer_for(probe_dir, out_dir)
    with pytest.raises(ToolError) as excinfo:
        layer.call("probe_observe", {
            "analysis": "stability",
            "observations": ["../outside/obs.json"]})
    assert excinfo.value.code == "path_not_allowed"
    with pytest.raises(ToolError) as excinfo:
        layer.call("probe_observe", {
            "analysis": "stability",
            "observations": ["probe/no-such.json"]})
    assert excinfo.value.code == "not_found"
    with pytest.raises(ToolError) as excinfo:
        layer.call("probe_observe", {
            "analysis": "compare", "observations": ["probe/obs.json"],
            "references": [{"name": "A", "path": "../outside/ref.json"}],
            "declare": "A"})
    assert excinfo.value.code == "path_not_allowed"
    with pytest.raises(ToolError) as excinfo:
        layer.call("probe_observe", {
            "analysis": "compare", "observations": ["probe/obs.json"],
            "references": [{"name": "A", "path": "probe/missing.json"}],
            "declare": "A"})
    assert excinfo.value.code == "not_found"
    with pytest.raises(ToolError) as excinfo:
        layer.call("probe_observe", {
            "analysis": "stability", "observations": ["probe"]})
    assert excinfo.value.code == "not_a_regular_file"


# --- the numbered names -------------------------------------------------

def numbered_layer(root_dir, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    return ToolLayer(Spaces([str(root_dir)], str(out_dir),
                            numbered_names=True))


def test_pob070_the_numbered_reply_keeps_the_names_out(probe_dir,
                                                       out_dir):
    layer = numbered_layer(probe_dir, out_dir)
    reply = layer.call("probe_observe", COMPARE_ARGS)
    raw = json.dumps(reply, ensure_ascii=False)
    for original in FILE_NAMES:
        assert original not in raw, original
    # the observation rides the first number, the references follow in
    # the inputs' order, the user-given reference names stay as they are
    assert reply["inputs"][0]["file"] == "0001"
    assert reply["inputs"][1] == {"file": "0002", "name": "A",
                                  "role": "reference",
                                  "sha256": sha_of(
                                      probe_dir / "probe" / "refA.json")}
    assert reply["inputs"][2]["file"] == "0003"
    result = reply["result"]
    for row in result["per_cell"] + result["top_cells"]:
        assert "probe/" not in json.dumps(row)


def test_pob070_the_numbered_series_keeps_the_names_and_labels_out(
        probe_dir, out_dir):
    layer = numbered_layer(probe_dir, out_dir)
    reply = layer.call("probe_observe", {
        "analysis": "series",
        "observations": ["probe/obs.json", "probe/obs2.json"],
        "references": REFS, "declare": "A", "gaps": True})
    raw = json.dumps(reply, ensure_ascii=False)
    for original in FILE_NAMES:
        assert original not in raw, original
    assert raw.count('"obs"') == 0 and '"obs2"' not in raw
    rows = reply["result"]["rows"]
    assert rows[0]["file"] == "0001" and rows[0]["label"] == "0001"
    assert rows[1]["file"] == "0002" and rows[1]["label"] == "0002"
    assert reply["inputs"][0]["file"] == "0001"
    assert reply["inputs"][1]["file"] == "0002"
    assert reply["inputs"][1]["name"] == "0002"
    assert reply["inputs"][2]["file"] == "0003"
    assert reply["inputs"][3]["file"] == "0004"
    # the reference names stay (the user gave them in the same call)
    assert reply["result"]["declared"] == "A"


def test_pob070_the_plain_mode_rides_the_names(probe_dir, out_dir):
    layer = layer_for(probe_dir, out_dir)
    reply = layer.call("probe_observe", COMPARE_ARGS)
    assert reply["inputs"][0]["file"] == "obs.json"


# --- the wire ------------------------------------------------------------

INIT = {
    "jsonrpc": "2.0", "id": 1, "method": "initialize",
    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
               "clientInfo": {"name": "suite", "version": "0"}},
}


def test_pob070_the_wire_answers_the_measured_values(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_fixture(root)
    build_probe_fixture(root)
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
        assert len(listed) == 40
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
            "run_search", "list_views", "export_view",
            "render_graph", "render_calendar", "count_tasks",
            "render_task_board", "render_task_flow",
            "render_task_schedule"]
        schema = listed[-24]["inputSchema"]
        assert set(schema["properties"]) == {
            "analysis", "observations", "references", "declare",
            "min_samples", "min_cells", "top", "gaps"}
        assert schema["required"] == ["analysis", "observations"]
        assert schema["additionalProperties"] is False

        # a share before and after the observation: the communication
        # survives the probe call on both sides
        server.send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                     "params": {"name": "prepare_for_sharing",
                                "arguments": {"path": "plain.txt"}}})
        before = server.recv()["result"]["structuredContent"]
        assert before["ok"] is True
        visible_rel = next(f["path"] for f in before["handoff_files"]
                           if f["path"].endswith(".txt"))

        server.send({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                     "params": {"name": "probe_observe",
                                "arguments": COMPARE_ARGS}})
        answer = server.recv()["result"]
        payload = answer["structuredContent"]
        assert payload["analysis"] == "compare"
        assert payload["exit_code"] == 0
        assert payload["result"]["status"] == "within_noise_allowance"
        assert payload["result"]["margin"]["word"] == \
            "declared_separated"
        # the content text repeats the structured payload as one JSON
        # string - the same secrecy rides both sides, in the JSON
        # string form (the bare letters would meet declared)
        raw_line = json.dumps(answer, ensure_ascii=False)
        for mark in ANSWER_MARKS:
            assert json.dumps(mark) not in raw_line, mark

        server.send({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                     "params": {"name": "read_handoff",
                                "arguments": {"path": visible_rel}}})
        after = server.recv()["result"]
        assert after["structuredContent"]["ok"] is True
        assert after["structuredContent"]["content"] == "plain text\n"
    finally:
        server.close()


def test_pob070_the_wire_numbered_mode_keeps_the_names_out(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_probe_fixture(root)
    out = tmp_path / "out"
    out.mkdir()
    server = ServerProc(root, out, extra_args=("--numbered-names",))
    try:
        server.send(INIT)
        server.recv()
        server.send({"jsonrpc": "2.0",
                     "method": "notifications/initialized"})
        server.send({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                     "params": {"name": "probe_observe",
                                "arguments": {
                                    "analysis": "series",
                                    "observations": ["probe/obs.json",
                                                     "probe/obs2.json"],
                                    "references": REFS,
                                    "declare": "A"}}})
        answer = server.recv()["result"]
        raw = json.dumps(answer, ensure_ascii=False)
        for original in FILE_NAMES:
            assert original not in raw, original
        rows = answer["structuredContent"]["result"]["rows"]
        assert rows[0]["file"] == "0001" and rows[1]["file"] == "0002"
    finally:
        server.close()

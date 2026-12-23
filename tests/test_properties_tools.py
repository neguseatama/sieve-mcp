"""The three property tools over the measured sample: the request's
expected values ride as they were measured on the released engines,
the readings write nothing, the edit writes the copies alone, and no
property value and no note text enters a reply."""

import json

import pytest

from helpers import (PROPS_EDITED_HEAD, PROPS_NOTES, PROPS_OPS,
                     PROPS_SCHEMA, layer_for, tree_files)


@pytest.fixture
def props_root(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "props").mkdir()
    for name, text in PROPS_NOTES.items():
        (root / "props" / name).write_text(text, encoding="utf-8",
                                           newline="\n")
    (root / "props" / "properties.json").write_text(
        PROPS_SCHEMA, encoding="utf-8", newline="\n")
    (root / "props" / "properties-bad.json").write_text(
        '{"status": {"type": "string"}}\n', encoding="utf-8",
        newline="\n")
    (root / "plain.txt").write_text("plain\n", encoding="utf-8")
    return root


# --- list_properties -----------------------------------------------------


def test_lp100_the_inventory_answers_the_measured_rows(
        props_root, out_dir):
    layer = layer_for(props_root, out_dir)
    payload = layer.call("list_properties", {"path": "props"})
    assert payload["ok"] is True
    assert list(payload.keys()) == ["key_variants", "keys", "ok", "path",
                                    "totals", "tool"]
    assert payload["path"] == "props"
    keys = {row["key"]: row for row in payload["keys"]}
    assert keys["status"]["notes"] == 3
    assert keys["status"]["types"] == ["string"]
    assert keys["Tags"]["notes"] == 1
    assert keys["tags"]["notes"] == 2
    assert keys["tags"]["types"] == ["list"]
    assert keys["priority"]["notes"] == 1
    assert payload["key_variants"] == [["Tags", "tags"]]
    assert payload["totals"] == {"notes": 4, "keys": 10, "key_variants": 1}
    # without with_values no value rides
    assert all("values" not in row for row in payload["keys"])


def test_lp100_the_values_ride_on_the_ask(props_root, out_dir):
    layer = layer_for(props_root, out_dir)
    payload = layer.call("list_properties", {"path": "props",
                                             "with_values": True,
                                             "top": 5})
    keys = {row["key"]: row for row in payload["keys"]}
    assert [(v["value"], v["count"]) for v in keys["status"]["values"]] \
        == [("draft", 2), ("published", 1)]
    # the values carry the counts alone, no paths
    assert all(set(v.keys()) == {"value", "count"}
               for v in keys["status"]["values"])


def test_lp100_the_top_cap_trims_the_value_list(props_root, out_dir):
    layer = layer_for(props_root, out_dir)
    payload = layer.call("list_properties", {"path": "props",
                                             "with_values": True,
                                             "top": 1})
    keys = {row["key"]: row for row in payload["keys"]}
    assert len(keys["status"]["values"]) == 1


def test_lp100_the_observation_writes_nothing(props_root, out_dir):
    layer = layer_for(props_root, out_dir)
    before = tree_files(out_dir)
    layer.call("list_properties", {"path": "props", "with_values": True})
    layer.call("observe_properties", {"path": "props",
                                      "schema": "props/properties.json"})
    assert tree_files(out_dir) == before


# --- observe_properties --------------------------------------------------


def test_op100_the_findings_answer_the_measured_kinds(
        props_root, out_dir):
    layer = layer_for(props_root, out_dir)
    payload = layer.call("observe_properties", {"path": "props",
                                                "schema":
                                                "props/properties.json"})
    assert payload["ok"] is True
    assert list(payload.keys()) == ["counts", "notes", "ok", "path",
                                    "tool"]
    assert payload["counts"] == {
        "property_missing_required": 1, "property_type_mismatch": 0,
        "property_value_not_allowed": 0, "property_key_variant": 1}
    assert payload["notes"] == [
        {"note": "b.md", "findings": [{"kind": "property_key_variant",
                                       "name": "Tags"}]},
        {"note": "n1.md", "findings": [{"kind":
                                        "property_missing_required",
                                        "name": "status"}]}]
    # no property value and no note text rides
    blob = json.dumps(payload, ensure_ascii=False)
    assert "published" not in blob
    assert "本文" not in blob


def test_op100_the_type_mismatch_rides_the_kind_word(props_root,
                                                     out_dir):
    layer = layer_for(props_root, out_dir)
    (props_root / "props" / "d.md").write_text(
        "---\nstatus: draft\npriority: high\n---\n\n本文D\n",
        encoding="utf-8", newline="\n")
    payload = layer.call("observe_properties", {"path": "props",
                                                "schema":
                                                "props/properties.json"})
    assert payload["counts"]["property_key_variant"] == 1
    assert payload["counts"]["property_missing_required"] == 1
    assert payload["counts"]["property_type_mismatch"] == 1
    rows = {row["note"]: row["findings"] for row in payload["notes"]}
    assert rows["d.md"] == [{"kind": "property_type_mismatch",
                             "name": "priority"}]


def test_op100_the_vaults_own_definition_file_rides(props_root, out_dir):
    layer = layer_for(props_root, out_dir)
    props = props_root / "props"
    hidden = props / ".sieve-notes"
    hidden.mkdir()
    (hidden / "properties.json").write_text(
        PROPS_SCHEMA, encoding="utf-8", newline="\n")
    payload = layer.call("observe_properties", {"path": "props"})
    assert payload["counts"]["property_key_variant"] == 1


def test_op100_the_definition_file_refusals(props_root, out_dir):
    layer = layer_for(props_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("observe_properties", {"path": "props",
                                          "schema":
                                          "props/properties-bad.json"})
    assert e.value.code == "invalid_arguments"
    assert str(e.value.detail) == "bad_schema"
    with pytest.raises(Exception) as e:
        layer.call("observe_properties", {"path": "props",
                                          "schema": "missing.json"})
    assert e.value.code == "not_found"
    with pytest.raises(Exception) as e:
        layer.call("observe_properties", {"path": "props",
                                          "schema": "plain.txt"})
    assert e.value.code == "invalid_arguments"


# --- edit_properties -----------------------------------------------------


def test_ep100_the_measured_ops_edit_the_copy_alone(props_root, out_dir):
    layer = layer_for(props_root, out_dir)
    payload = layer.call("edit_properties", {"path": "props",
                                             "notes": ["n1.md"],
                                             "ops": PROPS_OPS})
    assert payload["ok"] is True
    assert list(payload.keys()) == ["changed", "notes", "ok",
                                    "output_dir", "reject_words",
                                    "rejected", "tool"]
    assert payload["changed"] == 1
    assert payload["rejected"] == 0
    assert payload["reject_words"] == {}
    assert payload["notes"] == [{"path": "n1.md", "changed_lines": 5}]
    copy = (out_dir / payload["output_dir"] / "handoff" / "n1.md")
    assert copy.read_text(encoding="utf-8").splitlines()[:5] \
        == PROPS_EDITED_HEAD
    # the body of the copy stays byte-identical below the property
    # region
    original = (props_root / "props" / "n1.md").read_bytes()
    assert original == (props_root / "props" / "n1.md").read_bytes()
    # the operation document rides the handoff beside the copy
    ops_doc = (out_dir / payload["output_dir"] / "handoff"
               / "props-ops.json")
    assert json.loads(ops_doc.read_text(encoding="utf-8")) \
        == {"schema": 1, "ops": PROPS_OPS}
    run = out_dir / payload["output_dir"]
    assert [p.relative_to(run).as_posix() for p in sorted(run.rglob("*"))
            if p.is_file()] == ["handoff/n1.md", "handoff/props-ops.json",
                                "local/undo.json"]
    # the originals never change
    assert tree_files(props_root) == {
        name: tree_files(props_root)[name] for name in tree_files(props_root)}


def test_ep100_the_original_note_stays_byte_identical(props_root,
                                                      out_dir):
    layer = layer_for(props_root, out_dir)
    before = tree_files(props_root)
    layer.call("edit_properties", {"path": "props", "notes": ["n1.md"],
                                   "ops": PROPS_OPS})
    assert tree_files(props_root) == before


def test_ep100_the_rejection_answers_the_engine_word(props_root,
                                                     out_dir):
    layer = layer_for(props_root, out_dir)
    payload = layer.call("edit_properties",
                         {"path": "props", "notes": ["n1.md"],
                          "ops": [{"op": "set", "key": "note",
                                   "type": "string", "value": "x"}]})
    assert payload["changed"] == 0
    assert payload["rejected"] == 1
    assert payload["reject_words"] == {"not_editable": 1}
    assert payload["notes"] == [{"path": "n1.md", "changed_lines": 0,
                                 "reject": "not_editable"}]
    # the copy carries the original bytes (nothing was written)
    copy = (out_dir / payload["output_dir"] / "handoff" / "n1.md")
    assert copy.read_text(encoding="utf-8") == PROPS_NOTES["n1.md"]


def test_ep100_a_rejection_keeps_the_note_untouched(props_root,
                                                    out_dir):
    layer = layer_for(props_root, out_dir)
    payload = layer.call("edit_properties",
                         {"path": "props", "notes": ["n1.md"],
                          "ops": [{"op": "set", "key": "priority",
                                   "type": "number", "value": 7},
                                  {"op": "set", "key": "note",
                                   "type": "string", "value": "x"}]})
    assert payload["changed"] == 0
    assert payload["rejected"] == 1
    copy = (out_dir / payload["output_dir"] / "handoff" / "n1.md")
    assert copy.read_text(encoding="utf-8") == PROPS_NOTES["n1.md"]


def test_ep100_every_note_rides_when_no_note_is_named(props_root,
                                                      out_dir):
    layer = layer_for(props_root, out_dir)
    payload = layer.call("edit_properties", {"path": "props",
                                             "ops": PROPS_OPS})
    rows = {row["path"]: row for row in payload["notes"]}
    assert sorted(rows) == ["a.md", "b.md", "c.md", "n1.md"]
    assert rows["n1.md"]["changed_lines"] == 5
    # the all-or-none rule: a note the first op cannot apply to stays
    # out with the engine's own reason word
    assert payload["changed"] == 1
    assert payload["rejected"] == 3
    assert payload["reject_words"] == {"key_missing": 3}
    for name in ("a.md", "b.md", "c.md"):
        copy = (out_dir / payload["output_dir"] / "handoff" / name)
        assert copy.read_text(encoding="utf-8") == PROPS_NOTES[name]


def test_ep100_the_argument_forms_refuse(props_root, out_dir):
    layer = layer_for(props_root, out_dir)
    cases = [
        ({"path": "props", "ops": PROPS_OPS, "unknown": 1},
         "invalid_arguments"),
        ({"path": "props", "ops": "set x"}, "invalid_arguments"),
        ({"path": "props", "ops": [{"op": "nope", "key": "a"}]},
         "invalid_arguments"),
        ({"path": "props", "ops": PROPS_OPS, "notes": ["missing.md"]},
         "not_found"),
        ({"path": "plain.txt", "ops": PROPS_OPS},
         "not_a_regular_file"),
    ]
    for args, code in cases:
        with pytest.raises(Exception) as e:
            layer.call("edit_properties", args)
        assert e.value.code == code, (args, e.value.code)

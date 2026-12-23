"""The folder masking and the table verification over the measured
samples: the request's expected values ride as they were measured on
the released engines, the refusals answer the closed words with the
engine's own sentences, and neither the reply nor the tree carries a
path, a body text or a cell value it must not carry."""

import json
import shutil

import pytest

import sieve_tray

from helpers import REPO_ROOT, layer_for


@pytest.fixture
def mask_root(tmp_path):
    """The folder masking sample of the request: the notes folder with
    the two notes, the sub folder with the name-match note, a binary
    file and a vault folder."""
    root = tmp_path / "root"
    root.mkdir()
    notes = root / "notes"
    (notes / "sub").mkdir(parents=True)
    (notes / ".obsidian").mkdir()
    (notes / "a.txt").write_text("鈴木一郎です。連絡は 090-1234-5678 まで。\n",
                                 encoding="utf-8", newline="\n")
    (notes / "b.txt").write_text(
        "鈴木一郎さんへ。090-1234-5678 と 03-1234-5678。\n",
        encoding="utf-8", newline="\n")
    (notes / "sub" / "c.md").write_text("鈴木一郎の電話は 03-1234-5678。\n",
                                        encoding="utf-8", newline="\n")
    (notes / "sub" / "鈴木一郎の予定.md").write_text("予定表。\n",
                                                  encoding="utf-8",
                                                  newline="\n")
    (notes / "img.png").write_bytes(b"\x89PNG\r\n\x1a\nnot-an-image")
    (notes / ".obsidian" / "x.md").write_text("隠し\n", encoding="utf-8")
    return root


@pytest.fixture
def crowd_root(tmp_path):
    """The table verification sample: the released example table and
    its config, copied byte for byte into the root."""
    root = tmp_path / "root"
    root.mkdir()
    shutil.copyfile(REPO_ROOT / "tests" / "fixtures" / "people.csv",
                    root / "people.csv")
    shutil.copyfile(REPO_ROOT / "tests" / "fixtures" / "crowd-config.json",
                    root / "crowd.json")
    return root


RULES = ["鈴木一郎:same-value", "builtin:phone-jp:same-value"]


def _anonymized_table(root):
    """The anonymized table the request rides: the engine's own run
    over the example table, written back as csv (the same engine the
    tool calls, so the numbers below ride the released engine)."""
    import sieve_crowd
    header, rows, _notices = sieve_tray.crowd_read_table(root / "people.csv")
    cfg = sieve_tray.crowd_parse_config(
        (root / "crowd.json").read_text(encoding="utf-8"))
    result = sieve_crowd.anonymize(header, rows, cfg)
    lines = [",".join(result.header)]
    lines += [",".join(row) for row in result.rows]
    (root / "anonymized.csv").write_text("\n".join(lines) + "\n",
                                         encoding="utf-8")
    return result


# --- mask_folder ---------------------------------------------------------


def test_mkf100_the_folder_answers_the_measured_totals(
        mask_root, out_dir):
    layer = layer_for(mask_root, out_dir)
    payload = layer.call("mask_folder", {"path": "notes", "rules": RULES})
    assert payload["ok"] is True
    assert list(payload.keys()) == ["docx", "files", "ok", "output_dir",
                                    "symbols", "tool", "totals"]
    assert list(payload["totals"].keys()) == list(
        sieve_tray.MASK_FOLDER_TOTALS_ORDER)
    assert payload["totals"] == {"files": 4, "name_matches": 1,
                                 "redactions": 7, "skipped_files": 1,
                                 "skipped_hidden_dirs": 1}
    assert [(row["index"], row["redactions"], row["integrity"])
            for row in payload["files"]] == [
        (1, 2, True), (2, 3, True), (3, 2, True), (4, 0, True)]
    assert [(row["symbol"], row["occurrences"], row["files"])
            for row in payload["symbols"]] == [
        ("[REDACTED]1", 3, 3), ("[REDACTED]2", 2, 2), ("[REDACTED]3", 2, 2)]


def test_mkf100_the_masked_tree_reads_back_and_skips_the_rest(
        mask_root, out_dir):
    layer = layer_for(mask_root, out_dir)
    payload = layer.call("mask_folder", {"path": "notes", "rules": RULES})
    out_rel = payload["output_dir"]
    handoff = out_dir / out_rel / "handoff"
    read = layer.call("read_handoff",
                      {"path": out_rel + "/handoff/a.txt"})
    assert read["content"] == "[REDACTED]1です。連絡は [REDACTED]2 まで。\n"
    read_md = layer.call("read_handoff",
                         {"path": out_rel + "/handoff/sub/c.md"})
    assert read_md["content"] == "[REDACTED]1の電話は [REDACTED]3。\n"
    untouched = (handoff / "sub" / "鈴木一郎の予定.md").read_bytes()
    assert untouched == (mask_root / "notes" / "sub" / "鈴木一郎の予定.md") \
        .read_bytes()
    assert not (handoff / "img.png").exists()
    assert not (handoff / ".obsidian").exists()
    # the receipt the engine writes rides the handoff folder beside the
    # files, under the engine's own name
    assert (handoff / sieve_tray.MASK_FOLDER_RECEIPT_NAME).is_file()


def test_mkf100_the_reply_and_the_engine_prints_carry_no_path_or_value(
        mask_root, out_dir):
    layer = layer_for(mask_root, out_dir)
    payload = layer.call("mask_folder", {"path": "notes", "rules": RULES})
    blob = json.dumps(payload, ensure_ascii=False)
    for word in ("鈴木", "090", "a.txt", "予定", "img.png", "c.md"):
        assert word not in blob
    # the receipt the reply's rows come from carries digests and
    # counts alone - no path, no body text, no masked value
    receipt = json.loads(
        (out_dir / payload["output_dir"] / "handoff" /
         sieve_tray.MASK_FOLDER_RECEIPT_NAME).read_text(encoding="utf-8"))
    receipt_blob = json.dumps(receipt, ensure_ascii=False)
    for word in ("鈴木", "090", "a.txt", "予定"):
        assert word not in receipt_blob


def test_mkf100_two_runs_answer_the_same_reply_and_the_same_bytes(
        mask_root, out_dir):
    layer = layer_for(mask_root, out_dir)
    first = layer.call("mask_folder", {"path": "notes", "rules": RULES})
    second = layer.call("mask_folder",
                        {"path": "notes", "rules": RULES,
                         "name": "again"})
    first_payload = dict(first)
    second_payload = dict(second)
    first_payload.pop("output_dir")
    second_payload.pop("output_dir")
    assert first_payload == second_payload
    def digests(base):
        return {p.relative_to(base).as_posix(): p.read_bytes()
                for p in sorted(base.rglob("*")) if p.is_file()}
    assert digests(out_dir / first["output_dir"]) == \
        digests(out_dir / second["output_dir"])


def test_mkf100_the_original_folder_stays_untouched(mask_root, out_dir):
    layer = layer_for(mask_root, out_dir)
    def digest():
        return {p.relative_to(mask_root).as_posix(): p.read_bytes()
                for p in sorted(mask_root.rglob("*")) if p.is_file()}
    before = digest()
    layer.call("mask_folder", {"path": "notes", "rules": RULES})
    assert digest() == before


def test_mkf100_the_used_output_name_and_the_bad_entries_refuse(
        mask_root, out_dir):
    layer = layer_for(mask_root, out_dir)
    layer.call("mask_folder",
               {"path": "notes", "rules": RULES, "name": "run"})
    with pytest.raises(Exception) as excinfo:
        layer.call("mask_folder",
                   {"path": "notes", "rules": RULES, "name": "run"})
    assert excinfo.value.code == "invalid_arguments"
    for bad in ("x", [1], [""], ["  "], ["a\nb"], ["builtin:"]):
        with pytest.raises(Exception) as excinfo:
            layer.call("mask_folder", {"path": "notes", "rules": bad})
        assert excinfo.value.code == "invalid_arguments"


def test_mkf100_the_broken_rule_answers_the_engine_sentence(
        mask_root, out_dir):
    layer = layer_for(mask_root, out_dir)
    with pytest.raises(Exception) as excinfo:
        layer.call("mask_folder", {"path": "notes", "rules": ["foo"]})
    assert excinfo.value.code == "invalid_arguments"
    detail = excinfo.value.detail
    assert detail and "\n" not in detail
    # the engine's own usage sentence, and no scratch path in it
    assert "sieve-redact" in detail and "MODE" in detail
    assert "/" not in detail and "\\" not in detail


def test_mkf100_the_out_of_root_and_the_wrong_kinds_refuse(
        mask_root, out_dir):
    layer = layer_for(mask_root, out_dir)
    with pytest.raises(Exception) as excinfo:
        layer.call("mask_folder", {"path": "../outside", "rules": RULES})
    assert excinfo.value.code == "path_not_allowed"
    with pytest.raises(Exception) as excinfo:
        layer.call("mask_folder", {"path": "notes/missing", "rules": RULES})
    assert excinfo.value.code == "not_found"
    with pytest.raises(Exception) as excinfo:
        layer.call("mask_folder", {"path": "notes/a.txt", "rules": RULES})
    assert excinfo.value.code == "not_a_regular_file"


def test_mkf100_the_unknown_argument_refuses(mask_root, out_dir):
    layer = layer_for(mask_root, out_dir)
    with pytest.raises(Exception) as excinfo:
        layer.call("mask_folder",
                   {"path": "notes", "rules": RULES, "same_value": True})
    assert excinfo.value.code == "invalid_arguments"


def test_mkf100_the_empty_rules_run_the_engine_walk(mask_root, out_dir):
    layer = layer_for(mask_root, out_dir)
    payload = layer.call("mask_folder", {"path": "notes", "rules": []})
    assert payload["ok"] is True
    assert payload["totals"]["redactions"] == 0
    assert payload["totals"]["files"] == 4
    assert payload["symbols"] == []


def test_mkf100_the_file_count_limit_answers_too_large(
        mask_root, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    spaces = Spaces([str(mask_root)], str(out_dir), max_files=1)
    layer = ToolLayer(spaces)
    with pytest.raises(Exception) as excinfo:
        layer.call("mask_folder", {"path": "notes", "rules": RULES})
    assert excinfo.value.code == "too_large"


# --- verify_anonymization ------------------------------------------------


def test_van100_the_anonymized_table_answers_satisfied(
        crowd_root, out_dir):
    layer = layer_for(crowd_root, out_dir)
    _anonymized_table(crowd_root)
    payload = layer.call("verify_anonymization",
                         {"path": "anonymized.csv", "config": "crowd.json"})
    assert payload["ok"] is True
    assert list(payload.keys()) == sorted(payload.keys())
    assert payload["status"] == "satisfied"
    assert payload["records"] == 573
    assert payload["classes"] == 71
    assert payload["smallest_class"] == 5
    assert payload["unique_rows"] == 0
    assert payload["rows_below_k"] == 0
    assert payload["classes_below_k"] == 0
    assert payload["identifier_columns_present"] == []
    assert payload["reasons"] == []
    assert payload["k"] == 5 and payload["l"] == 2
    assert payload["sensitive"] == [
        {"classes_below_l": 0, "column": "diagnosis", "min_distinct": 2}]


def test_van100_the_k_override_answers_the_engine_judgment(
        crowd_root, out_dir):
    layer = layer_for(crowd_root, out_dir)
    _anonymized_table(crowd_root)
    payload = layer.call("verify_anonymization",
                         {"path": "anonymized.csv", "config": "crowd.json",
                          "k": 6})
    assert payload["status"] == "not_satisfied"
    assert payload["rows_below_k"] == 65
    assert payload["classes_below_k"] == 13
    assert payload["reasons"] == ["k"]
    payload_l = layer.call("verify_anonymization",
                           {"path": "anonymized.csv", "config": "crowd.json",
                            "l": 3})
    assert payload_l["status"] == "not_satisfied"
    assert payload_l["sensitive"][0]["classes_below_l"] == 3
    assert payload_l["rows_below_k"] == 0
    assert payload_l["reasons"] == ["l"]


def test_van100_the_identifier_column_refuses_satisfaction(
        crowd_root, out_dir):
    layer = layer_for(crowd_root, out_dir)
    _anonymized_table(crowd_root)
    text = (crowd_root / "anonymized.csv").read_text(encoding="utf-8")
    lines = text.splitlines()
    named = [lines[0] + ",name"] + [line + ",x" for line in lines[1:]]
    (crowd_root / "named.csv").write_text("\n".join(named) + "\n",
                                          encoding="utf-8")
    payload = layer.call("verify_anonymization",
                         {"path": "named.csv", "config": "crowd.json"})
    assert payload["status"] == "not_satisfied"
    assert payload["identifier_columns_present"] == ["name"]
    assert "identifier_columns_present" in payload["reasons"]


def test_van100_the_original_table_answers_not_satisfied(
        crowd_root, out_dir):
    layer = layer_for(crowd_root, out_dir)
    payload = layer.call("verify_anonymization",
                         {"path": "people.csv", "config": "crowd.json"})
    assert payload["status"] == "not_satisfied"
    assert payload["records"] == 600
    assert payload["identifier_columns_present"] == ["birth_date", "name"]
    assert payload["classes"] == 587
    assert payload["unique_rows"] == 574
    assert payload["reasons"] == ["k", "l", "identifier_columns_present"]


def test_van100_the_mismatch_answers_the_engine_sentence(
        crowd_root, out_dir):
    layer = layer_for(crowd_root, out_dir)
    text = (crowd_root / "crowd.json").read_text(encoding="utf-8")
    text = text.replace('    "age":        { "role": "qi", "type": '
                        '"numeric", "widths": [5, 10, 20] },\n', "")
    (crowd_root / "no-age.json").write_text(text, encoding="utf-8")
    _anonymized_table(crowd_root)
    with pytest.raises(Exception) as excinfo:
        layer.call("verify_anonymization",
                   {"path": "anonymized.csv", "config": "no-age.json"})
    assert excinfo.value.code == "invalid_arguments"
    detail = excinfo.value.detail
    assert "age" in detail and "\n" not in detail


def test_van100_no_cell_value_rides_the_reply(crowd_root, out_dir):
    layer = layer_for(crowd_root, out_dir)
    # the marker cells of the released example ride the observation,
    # and none of them may reach the reply
    header, rows, _notices = sieve_tray.crowd_read_table(
        crowd_root / "people.csv")
    markers = {row[0] for row in rows[:5]} | {rows[0][1]}
    payload = layer.call("verify_anonymization",
                         {"path": "people.csv", "config": "crowd.json"})
    blob = json.dumps(payload, ensure_ascii=False)
    for marker in markers:
        assert marker not in blob


def test_van100_the_verification_writes_nothing(crowd_root, out_dir):
    layer = layer_for(crowd_root, out_dir)
    def digest():
        return {p.relative_to(crowd_root).as_posix(): p.read_bytes()
                for p in sorted(crowd_root.rglob("*")) if p.is_file()}
    before = digest()
    layer.call("verify_anonymization",
               {"path": "people.csv", "config": "crowd.json", "k": 6})
    assert digest() == before


def test_van100_the_argument_forms_refuse(crowd_root, out_dir):
    layer = layer_for(crowd_root, out_dir)
    bad_calls = [
        {"path": "people.csv"},                       # no config
        {"config": "crowd.json"},                     # no path
        {"path": "people.csv", "config": "crowd.json",
         "k": -1},                                    # a negative k
        {"path": "people.csv", "config": "crowd.json", "k": True},
        {"path": "people.csv", "config": "crowd.json", "l": "3"},
        {"path": "people.csv", "config": "crowd.json", "bogus": 1},
        {"path": "people.csv", "config": "crowd.json", "k": 1},
    ]
    for bad in bad_calls:
        with pytest.raises(Exception) as excinfo:
            layer.call("verify_anonymization", bad)
        assert excinfo.value.code == "invalid_arguments", bad
    # k below the engine's floor rides the engine's own sentence
    with pytest.raises(Exception) as excinfo:
        layer.call("verify_anonymization",
                   {"path": "people.csv", "config": "crowd.json", "k": 0})
    assert excinfo.value.code == "invalid_arguments"
    assert "k must be an integer >= 2" in excinfo.value.detail


def test_van100_the_out_of_root_and_the_unreadable_refuse(
        crowd_root, out_dir):
    layer = layer_for(crowd_root, out_dir)
    with pytest.raises(Exception) as excinfo:
        layer.call("verify_anonymization",
                   {"path": "../people.csv", "config": "crowd.json"})
    assert excinfo.value.code == "path_not_allowed"
    with pytest.raises(Exception) as excinfo:
        layer.call("verify_anonymization",
                   {"path": "people.csv", "config": "missing.json"})
    assert excinfo.value.code == "not_found"
    with pytest.raises(Exception) as excinfo:
        layer.call("verify_anonymization",
                   {"path": "people.csv", "config": "."})
    assert excinfo.value.code == "not_a_regular_file"


def test_van100_the_unreadable_table_and_config_refuse(
        crowd_root, out_dir):
    layer = layer_for(crowd_root, out_dir)
    # the engine's own format list and encoding word ride the sentence
    _write_table_copy(crowd_root, "table.txt")
    with pytest.raises(Exception) as excinfo:
        layer.call("verify_anonymization",
                   {"path": "table.txt", "config": "crowd.json"})
    assert excinfo.value.code == "invalid_arguments"
    assert "unknown table format" in excinfo.value.detail
    (crowd_root / "broken.csv").write_bytes(b"\xff\xfe\x00not-utf8")
    with pytest.raises(Exception) as excinfo:
        layer.call("verify_anonymization",
                   {"path": "broken.csv", "config": "crowd.json"})
    assert excinfo.value.code == "invalid_arguments"
    assert "unsupported_encoding" in excinfo.value.detail
    (crowd_root / "broken.json").write_bytes(b"{nope")
    with pytest.raises(Exception) as excinfo:
        layer.call("verify_anonymization",
                   {"path": "people.csv", "config": "broken.json"})
    assert excinfo.value.code == "invalid_arguments"
    assert "not valid JSON" in excinfo.value.detail


def _write_table_copy(root, name):
    shutil.copyfile(root / "people.csv", root / name)
    return name

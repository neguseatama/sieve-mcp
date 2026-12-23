"""The external-table match over the measured sample: the request's
expected values ride as they were measured on the released engines,
the observation writes nothing, and no cell value ever enters the
reply."""

import pytest

from helpers import (LINK_CONFIG, LINK_EXTERNAL, LINK_PUBLIC, layer_for,
                     tree_files)


@pytest.fixture
def link_root(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "public.csv").write_text(LINK_PUBLIC, encoding="utf-8",
                                     newline="\n")
    (root / "external.csv").write_text(LINK_EXTERNAL, encoding="utf-8",
                                       newline="\n")
    (root / "config.json").write_text(LINK_CONFIG, encoding="utf-8",
                                      newline="\n")
    (root / "config-bad.json").write_text(
        '{"k": 5, "columns": {"birth_date": {"role": "qi",'
        ' "type": "exact"}}}', encoding="utf-8", newline="\n")
    (root / "people.csv").write_text("group,flag\na,甲\na,乙\nb,甲\nb,乙\n",
                                     encoding="utf-8", newline="\n")
    return root


ARGS = {"public": "public.csv", "external": "external.csv",
        "config": "config.json", "columns": ["age", "zip"]}


def test_lt100_the_match_answers_the_measured_buckets(link_root, out_dir):
    layer = layer_for(link_root, out_dir)
    payload = layer.call("link_tables", dict(ARGS))
    assert payload["ok"] is True
    assert list(payload.keys()) == ["external", "external_records",
                                    "leave_one_out", "matches", "ok",
                                    "on", "one_match_permille", "path",
                                    "public_records", "tool"]
    assert payload["public_records"] == 4
    assert payload["external_records"] == 4
    assert payload["path"] == "public.csv"
    assert payload["external"] == "external.csv"
    assert payload["on"] == [{"table": "age", "external": "age"},
                             {"table": "zip", "external": "zip"}]
    assert payload["matches"] == {"zero": 1, "one": 1, "two_or_more": 2}
    assert payload["one_match_permille"] == 250
    assert payload["leave_one_out"] == [{"without": "age",
                                         "single_match": 1},
                                        {"without": "zip",
                                         "single_match": 1}]


def test_lt100_the_mapped_pair_names_ride(link_root, out_dir):
    layer = layer_for(link_root, out_dir)
    args = dict(ARGS)
    args["columns"] = ["age=age", "zip=zip"]
    payload = layer.call("link_tables", args)
    assert payload["on"] == [{"table": "age", "external": "age"},
                             {"table": "zip", "external": "zip"}]
    assert payload["matches"] == {"zero": 1, "one": 1, "two_or_more": 2}


def test_lt100_the_observation_writes_nothing(link_root, out_dir):
    layer = layer_for(link_root, out_dir)
    before = tree_files(out_dir)
    layer.call("link_tables", dict(ARGS))
    assert tree_files(out_dir) == before


def test_lt100_no_cell_value_rides_the_reply(link_root, out_dir):
    layer = layer_for(link_root, out_dir)
    payload = layer.call("link_tables", dict(ARGS))
    blob = repr(payload)
    for word in ("1510011", "15100**", "cold", "flu", "1600001",
                 "9999999", "diagnosis", "A,", "D,", "17000"):
        assert word not in blob, word


def test_lt100_two_runs_answer_the_same_reply(link_root, out_dir):
    layer = layer_for(link_root, out_dir)
    first = layer.call("link_tables", dict(ARGS))
    second = layer.call("link_tables", dict(ARGS))
    assert first == second


def test_lt100_the_argument_forms_refuse(link_root, out_dir):
    layer = layer_for(link_root, out_dir)
    cases = [
        ({"public": "public.csv", "external": "external.csv",
          "config": "config.json", "columns": []}, "invalid_arguments"),
        ({"public": "public.csv", "external": "external.csv",
          "config": "config.json"}, "invalid_arguments"),
        ({"public": "public.csv", "external": "external.csv",
          "config": "config.json", "columns": ["age"],
          "unknown": 1}, "invalid_arguments"),
        ({"public": "public.csv", "external": "external.csv",
          "config": "config.json", "columns": "age"},
         "invalid_arguments"),
        ({"public": "missing.csv", "external": "external.csv",
          "config": "config.json", "columns": ["age"]}, "not_found"),
        ({"public": "public.csv", "external": "external.csv",
          "config": "missing.json", "columns": ["age"]}, "not_found"),
        ({"public": "people.csv", "external": "external.csv",
          "config": "config.json", "columns": ["age", "zip"]},
         "invalid_arguments"),
    ]
    for args, code in cases:
        with pytest.raises(Exception) as e:
            layer.call("link_tables", args)
        assert e.value.code == code, (args, e.value.code)


def test_lt100_the_bad_config_answers_the_engine_sentence(
        link_root, out_dir):
    layer = layer_for(link_root, out_dir)
    args = dict(ARGS)
    args["config"] = "config-bad.json"
    with pytest.raises(Exception) as e:
        layer.call("link_tables", args)
    assert e.value.code == "invalid_arguments"
    # the engine's own sentence rides the detail field: the missing
    # column names ride, no path and no cell value
    assert "age" in str(e.value.detail)
    assert "/" not in str(e.value.detail)

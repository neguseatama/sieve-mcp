"""The version comparison over the measured sample: the request's
expected values ride as they were measured on the released engines,
the engine's sentence-bearing JSON rides the run's handoff/ alone, and
the reply carries the counts, the tag words and the items to confirm
with no sentence text."""

import json

import pytest

from helpers import DIFF_V1, DIFF_V2, layer_for, tree_files


@pytest.fixture
def version_root(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "compare").mkdir()
    (root / "compare" / "v1.md").write_text(DIFF_V1, encoding="utf-8",
                                            newline="\n")
    (root / "compare" / "v2.md").write_text(DIFF_V2, encoding="utf-8",
                                            newline="\n")
    (root / "review.json").write_text(
        json.dumps({"8b4d751a1f139f70f6cd5d6d928a23711fc9a4cf0aae28c1d2"
                    "a4696a7f048423": {"status": "checked", "note": None}},
                   ensure_ascii=False) + "\n", encoding="utf-8",
        newline="\n")
    (root / "v1.txt").write_text(DIFF_V1, encoding="utf-8", newline="\n")
    (root / "table.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    return root


# --- the measured values -------------------------------------------------


def test_dv100_the_comparison_answers_the_measured_values(
        version_root, out_dir):
    layer = layer_for(version_root, out_dir)
    payload = layer.call("diff_versions", {"old": "compare/v1.md",
                                           "new": "compare/v2.md",
                                           "lang": "ja"})
    assert payload["ok"] is True
    assert list(payload.keys()) == ["counts", "json_path", "ok",
                                    "output_dir", "pending", "tags",
                                    "tool"]
    assert payload["counts"] == {"replaced": 2, "added": 1, "removed": 0,
                                 "moved": 0, "unchanged": 2}
    assert payload["tags"] == {
        "NUMBER_CHANGED": 1, "DATE_CHANGED": 0, "POLARITY_FLIPPED": 1,
        "QUANTIFIER_CHANGED": 0, "CITATION_CHANGED": 0,
        "PARENTHETICAL_CHANGED": 0, "HEADING_CHANGED": 0,
        "NORMALIZATION_ONLY": 0, "ADDED_SENTENCE": 1,
        "REMOVED_SENTENCE": 0}
    assert payload["pending"] == 3


def test_dv100_the_engine_json_rides_the_handoff_alone(
        version_root, out_dir):
    layer = layer_for(version_root, out_dir)
    payload = layer.call("diff_versions", {"old": "compare/v1.md",
                                           "new": "compare/v2.md",
                                           "lang": "ja"})
    blob = json.dumps(payload, ensure_ascii=False)
    for word in ("料金", "月額", "返金", "動作"):
        assert word not in blob
    doc = out_dir / payload["output_dir"] / "handoff" / "diff.json"
    text = doc.read_text(encoding="utf-8")
    for word in ("料金は月額1200円です。", "本製品は必ず動作します。"):
        assert word in text
    # the JSON is not one of the readable forms: read_handoff refuses it
    with pytest.raises(Exception) as e:
        layer.call("read_handoff", {"path": payload["json_path"]})
    assert e.value.code == "unsupported_type"
    # the run writes the handoff file alone (no other side files)
    run = out_dir / payload["output_dir"]
    assert [p.relative_to(run).as_posix() for p in sorted(run.rglob("*"))
            if p.is_file()] == ["handoff/diff.json"]


def test_dv100_the_confirmation_record_carries_the_checked_sentence(
        version_root, out_dir):
    layer = layer_for(version_root, out_dir)
    payload = layer.call("diff_versions", {"old": "compare/v1.md",
                                           "new": "compare/v2.md",
                                           "lang": "ja",
                                           "review": "review.json"})
    assert payload["pending"] == 2
    assert payload["counts"] == {"replaced": 2, "added": 1, "removed": 0,
                                 "moved": 0, "unchanged": 2}


def test_dv100_two_runs_answer_the_same_reply_and_the_same_bytes(
        version_root, out_dir):
    layer = layer_for(version_root, out_dir)
    first = layer.call("diff_versions", {"old": "compare/v1.md",
                                         "new": "compare/v2.md",
                                         "lang": "ja"})
    second = layer.call("diff_versions", {"old": "compare/v1.md",
                                          "new": "compare/v2.md",
                                          "lang": "ja", "name": "again"})
    second["output_dir"] = first["output_dir"]
    second["json_path"] = first["json_path"]
    assert first == second
    one = (out_dir / first["output_dir"] / "handoff" / "diff.json"
           ).read_bytes()
    two = (out_dir / second["output_dir"] / "handoff" / "diff.json"
           ).read_bytes()
    assert one == two


@pytest.fixture
def folder_root(tmp_path):
    root = tmp_path / "froot"
    root.mkdir()
    for name in ("a", "b"):
        (root / name).mkdir()
        (root / name / "x.md").write_text(
            DIFF_V1 if name == "a" else DIFF_V2, encoding="utf-8",
            newline="\n")
    return root


def test_dv100_the_folder_pair_runs(version_root, folder_root, out_dir):
    layer = layer_for(folder_root, out_dir)
    payload = layer.call("diff_versions", {"old": "a", "new": "b",
                                           "lang": "ja"})
    assert payload["counts"] == {"replaced": 2, "added": 1, "removed": 0,
                                 "moved": 0, "unchanged": 2}
    assert payload["pending"] == 3


def test_dv100_the_originals_stay_untouched(version_root, out_dir):
    layer = layer_for(version_root, out_dir)
    before = tree_files(version_root)
    layer.call("diff_versions", {"old": "compare/v1.md",
                                 "new": "compare/v2.md", "lang": "ja"})
    layer.call("diff_versions", {"old": "compare/v1.md",
                                 "new": "compare/v2.md", "lang": "ja",
                                 "review": "review.json"})
    assert tree_files(version_root) == before


# --- the refusals --------------------------------------------------------


def test_dv100_the_argument_forms_refuse(version_root, out_dir):
    layer = layer_for(version_root, out_dir)
    (version_root / "empty-folder").mkdir()
    cases = [
        ({"old": "compare/v1.md", "new": "compare", "lang": "ja"},
         "invalid_arguments"),
        ({"old": "compare", "new": "compare/v2.md"},
         "invalid_arguments"),
        ({"old": "compare/v1.md", "new": "compare/v2.md",
          "lang": "guess"}, "invalid_arguments"),
        ({"old": "compare/v1.md", "new": "compare/v2.md",
          "unknown": 1}, "invalid_arguments"),
        ({"old": "compare/v1.md"}, "invalid_arguments"),
        ({"old": "missing.md", "new": "compare/v2.md"}, "not_found"),
        ({"old": "compare/v1.md", "new": "compare/v2.md",
          "review": "missing.json"}, "not_found"),
        ({"old": "table.csv", "new": "compare/v2.md",
          "lang": "ja"}, "unsupported_type"),
        ({"old": "empty-folder", "new": "compare", "lang": "ja"},
         "unsupported_type"),
    ]
    for args, code in cases:
        with pytest.raises(Exception) as e:
            layer.call("diff_versions", args)
        assert e.value.code == code, (args, e.value.code)


def test_dv100_the_out_of_root_paths_refuse(version_root, out_dir):
    layer = layer_for(version_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("diff_versions", {"old": "../compare/v1.md",
                                     "new": "compare/v2.md"})
    assert e.value.code == "path_not_allowed"


def test_dv100_the_broken_record_refuses(version_root, out_dir):
    layer = layer_for(version_root, out_dir)
    (version_root / "broken.json").write_text("not the record\n",
                                              encoding="utf-8")
    with pytest.raises(Exception) as e:
        layer.call("diff_versions", {"old": "compare/v1.md",
                                     "new": "compare/v2.md",
                                     "review": "broken.json"})
    assert e.value.code == "invalid_arguments"


def test_dv100_the_used_output_name_refuses(version_root, out_dir):
    layer = layer_for(version_root, out_dir)
    layer.call("diff_versions", {"old": "compare/v1.md",
                                 "new": "compare/v2.md",
                                 "name": "run"})
    with pytest.raises(Exception) as e:
        layer.call("diff_versions", {"old": "compare/v1.md",
                                     "new": "compare/v2.md",
                                     "name": "run"})
    assert e.value.code == "invalid_arguments"

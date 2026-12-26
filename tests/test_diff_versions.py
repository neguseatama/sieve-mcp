"""The version comparison over the measured sample: the request's
expected values ride as they were measured on the released engines,
the engine's sentence-bearing JSON rides the run's handoff/ alone, and
the reply carries the counts, the tag words and the items to confirm
with no sentence text."""

import json

import pytest

from helpers import (DIFF_DOC_NEW, DIFF_DOC_OLD, DIFF_V1, DIFF_V2,
                     build_docx, build_odt, layer_for, tree_files)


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


# --- the document kinds (the Word and the ODF readers) ------------------


@pytest.fixture
def doc_root(tmp_path):
    root = tmp_path / "docroot"
    root.mkdir()
    dv = root / "dv"
    dv.mkdir()
    (dv / "o.docx").write_bytes(build_docx(DIFF_DOC_OLD.splitlines()))
    (dv / "n.docx").write_bytes(build_docx(DIFF_DOC_NEW.splitlines()))
    (dv / "o.odt").write_bytes(build_odt(DIFF_DOC_OLD.splitlines()))
    (dv / "n.odt").write_bytes(build_odt(DIFF_DOC_NEW.splitlines()))
    (dv / "o-del.docx").write_bytes(
        build_docx(DIFF_DOC_OLD.splitlines(), tracked=True))
    (dv / "o-com.docx").write_bytes(
        build_docx(DIFF_DOC_OLD.splitlines(), comment=True))
    (dv / "n-com.docx").write_bytes(
        build_docx(DIFF_DOC_NEW.splitlines(), comment=True))
    (root / "bad.docx").write_bytes(b"this is not a zip archive\n")
    (root / "o.md").write_text(DIFF_DOC_OLD, encoding="utf-8",
                               newline="\n")
    (root / "n.md").write_text(DIFF_DOC_NEW, encoding="utf-8",
                               newline="\n")
    return root


def test_dv110_the_word_pair_answers_the_measured_values(
        doc_root, out_dir):
    layer = layer_for(doc_root, out_dir)
    payload = layer.call("diff_versions", {"old": "dv/o.docx",
                                           "new": "dv/n.docx",
                                           "lang": "ja"})
    assert payload["ok"] is True
    assert payload["counts"] == {"replaced": 1, "added": 1, "removed": 0,
                                 "moved": 0, "unchanged": 2}
    assert payload["pending"] == 2
    assert payload["tags"]["POLARITY_FLIPPED"] == 1
    assert payload["tags"]["ADDED_SENTENCE"] == 1
    assert sum(payload["tags"].values()) == 2


def test_dv110_the_odf_pair_answers_the_same_counts(doc_root, out_dir):
    layer = layer_for(doc_root, out_dir)
    payload = layer.call("diff_versions", {"old": "dv/o.odt",
                                           "new": "dv/n.odt",
                                           "lang": "ja"})
    assert payload["counts"] == {"replaced": 1, "added": 1, "removed": 0,
                                 "moved": 0, "unchanged": 2}
    assert payload["pending"] == 2


def test_dv110_the_mixed_pair_runs(doc_root, out_dir):
    layer = layer_for(doc_root, out_dir)
    payload = layer.call("diff_versions", {"old": "dv/o.docx",
                                           "new": "dv/n.odt",
                                           "lang": "ja"})
    assert payload["counts"]["replaced"] == 1
    assert payload["counts"]["added"] == 1


def test_dv110_the_text_run_answers_without_the_document_keys(
        doc_root, out_dir):
    layer = layer_for(doc_root, out_dir)
    payload = layer.call("diff_versions", {"old": "o.md", "new": "n.md",
                                           "lang": "ja"})
    assert list(payload.keys()) == ["counts", "json_path", "ok",
                                    "output_dir", "pending", "tags",
                                    "tool"]


def test_dv110_the_html_switch_writes_the_report(doc_root, out_dir):
    layer = layer_for(doc_root, out_dir)
    payload = layer.call("diff_versions", {"old": "dv/o.docx",
                                           "new": "dv/n.docx",
                                           "lang": "ja", "html": True})
    assert list(payload.keys()) == ["counts", "html_path", "json_path",
                                    "ok", "output_dir", "pending",
                                    "tags", "tool"]
    assert payload["html_path"] == "%s/handoff/diff.html" \
        % payload["output_dir"]
    report = out_dir / payload["output_dir"] / "handoff" / "diff.html"
    text = report.read_text(encoding="utf-8")
    assert "<script" not in text and 'href="http' not in text
    assert "月は地球の衛星ではない。" in text
    # the sentence texts stay out of the reply itself
    assert "月は地球の衛星" not in json.dumps(payload, ensure_ascii=False)
    # read_handoff reads the report back
    read = layer.call("read_handoff", {"path": payload["html_path"]})
    assert "月は地球の衛星ではない。" in read["content"]


def test_dv110_the_html_report_is_deterministic(doc_root, out_dir):
    layer = layer_for(doc_root, out_dir)
    first = layer.call("diff_versions", {"old": "dv/o.docx",
                                         "new": "dv/n.docx",
                                         "lang": "ja", "html": True})
    second = layer.call("diff_versions", {"old": "dv/o.docx",
                                          "new": "dv/n.docx",
                                          "lang": "ja", "html": True,
                                          "name": "again"})
    one = (out_dir / first["output_dir"] / "handoff" / "diff.html"
           ).read_bytes()
    two = (out_dir / second["output_dir"] / "handoff" / "diff.html"
           ).read_bytes()
    assert one == two


def test_dv110_the_skip_kinds_answer_in_declaration_order(
        doc_root, out_dir):
    layer = layer_for(doc_root, out_dir)
    payload = layer.call("diff_versions", {"old": "dv/o-del.docx",
                                           "new": "dv/n.docx",
                                           "lang": "ja"})
    assert payload["skipped"] == ["tracked_deletions"]
    both = layer.call("diff_versions", {"old": "dv/o-com.docx",
                                        "new": "dv/o-del.docx",
                                        "lang": "ja"})
    assert both["skipped"] == ["comments", "tracked_deletions"]


def test_dv110_the_clean_documents_answer_without_skipped(
        doc_root, out_dir):
    layer = layer_for(doc_root, out_dir)
    payload = layer.call("diff_versions", {"old": "dv/o.docx",
                                           "new": "dv/n.docx",
                                           "lang": "ja"})
    assert "skipped" not in payload
    commented = layer.call("diff_versions", {"old": "dv/o-com.docx",
                                             "new": "dv/n-com.docx",
                                             "lang": "ja"})
    assert commented["skipped"] == ["comments"]
    assert commented["counts"] == payload["counts"]


def test_dv110_the_unreadable_document_refuses_with_the_closed_word(
        doc_root, out_dir):
    layer = layer_for(doc_root, out_dir)
    runs = len([p for p in out_dir.iterdir() if p.is_dir()])
    with pytest.raises(Exception) as e:
        layer.call("diff_versions", {"old": "bad.docx", "new": "dv/n.docx",
                                     "lang": "ja"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "not_zip"
    assert len([p for p in out_dir.iterdir() if p.is_dir()]) == runs


def test_dv110_the_folder_walk_stays_with_the_text_kinds(
        doc_root, out_dir):
    layer = layer_for(doc_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("diff_versions", {"old": "dv", "new": "dv",
                                     "lang": "ja"})
    assert e.value.code == "unsupported_type"

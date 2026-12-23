"""The Office observation over the measured samples: the Word, the
workbook and the deck documents answer the engine's own kind words,
the texts stay out of every reply, and the Word masking carries the
comment and property counts with the two keep choices."""

import json

import pytest

from helpers import (build_docx_sample, build_pptx_sample,
                     build_xlsx_sample, layer_for, tree_files)


@pytest.fixture
def office_root(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "memo.docx").write_bytes(build_docx_sample())
    (root / "ledger.xlsx").write_bytes(build_xlsx_sample())
    (root / "deck.pptx").write_bytes(build_pptx_sample())
    (root / "plain.txt").write_text("plain\n", encoding="utf-8")
    return root


def _kinds_of(payload, name):
    for item in payload.get("items") or []:
        if item.get("path") == name:
            return {k["word"]: k["count"]
                    for k in item.get("hidden_text", {}).get("kinds") or []}
    return None


# --- observe_hidden_text -------------------------------------------------


def test_ofl100_the_word_document_answers_the_office_kinds(
        office_root, out_dir):
    layer = layer_for(office_root, out_dir)
    payload = layer.call("observe_hidden_text", {"path": "memo.docx"})
    item = payload["items"][0]
    assert item["status"] == "found"
    assert _kinds_of(payload, "memo.docx") == {
        "docx_comment": 1, "docx_insertion": 1, "docx_property": 1,
        "comment": 1}
    # the reply carries the check shape beside the kinds
    assert list(item.keys()) == ["status", "reason", "detail",
                                 "hidden_text", "invisible", "path"]
    assert list(payload.keys()) == ["check_version", "kind", "tool",
                                    "excluded_dirs", "items", "summary"]
    blob = json.dumps(payload, ensure_ascii=False)
    for word in ("見直し", "公開する本文", "追加分", "計画書"):
        assert word not in blob, word


def test_ofl100_the_workbook_answers_the_office_kinds(office_root,
                                                      out_dir):
    layer = layer_for(office_root, out_dir)
    payload = layer.call("observe_hidden_text", {"path": "ledger.xlsx"})
    assert payload["items"][0]["status"] == "found"
    assert _kinds_of(payload, "ledger.xlsx") == {
        "xlsx_hidden_sheet": 1, "xlsx_hidden_row": 1,
        "xlsx_hidden_col": 1, "xlsx_comment": 1,
        "xlsx_defined_name": 1}
    blob = json.dumps(payload, ensure_ascii=False)
    for word in ("裏の値", "隠し行", "見える行", "確かめて", "台帳"):
        assert word not in blob, word


def test_ofl100_the_deck_answers_the_office_kinds(office_root, out_dir):
    layer = layer_for(office_root, out_dir)
    payload = layer.call("observe_hidden_text", {"path": "deck.pptx"})
    item = payload["items"][0]
    # the deck rides the same item shape the check route answers (the
    # route itself answers not_applicable; the tool observes it through
    # the same judge)
    assert item["status"] == "found"
    assert _kinds_of(payload, "deck.pptx") == {
        "pptx_note": 1, "pptx_hidden_slide": 1, "pptx_comment": 1}
    blob = json.dumps(payload, ensure_ascii=False)
    for word in ("表題のスライド", "隠れたスライド", "発表者のノート",
                 "直しておいて"):
        assert word not in blob, word


def test_ofl100_the_folder_answers_the_recounted_summary(
        office_root, out_dir):
    layer = layer_for(office_root, out_dir)
    payload = layer.call("observe_hidden_text", {"path": "."})
    assert payload["summary"] == {"found": 3, "clean": 1,
                                  "unobservable": 0,
                                  "not_applicable": 0}
    assert payload["excluded_dirs"] == 0


def test_ofl100_two_observes_answer_the_same_reply(office_root,
                                                   out_dir):
    layer = layer_for(office_root, out_dir)
    one = layer.call("observe_hidden_text", {"path": "memo.docx"})
    two = layer.call("observe_hidden_text", {"path": "memo.docx"})
    assert one == two


def test_ofl100_the_observation_writes_nothing(office_root, out_dir):
    layer = layer_for(office_root, out_dir)
    before = tree_files(out_dir)
    layer.call("observe_hidden_text", {"path": "."})
    assert tree_files(out_dir) == before


def test_ofl100_the_only_hidden_choice_keeps_the_shape(office_root,
                                                       out_dir):
    layer = layer_for(office_root, out_dir)
    payload = layer.call("observe_hidden_text", {"path": "memo.docx",
                                                 "only_hidden": True})
    assert payload["items"][0]["invisible"] == {"kinds": []}
    assert _kinds_of(payload, "memo.docx")["docx_comment"] == 1


def test_ofl100_the_plain_text_answers_the_established_shape(
        office_root, out_dir):
    layer = layer_for(office_root, out_dir)
    payload = layer.call("observe_hidden_text", {"path": "plain.txt"})
    assert payload["items"][0]["status"] == "clean"
    assert _kinds_of(payload, "plain.txt") == {}


# --- mask_folder (the Word lane) -----------------------------------------


def test_ofl100_the_word_masking_answers_the_measured_counts(
        office_root, out_dir):
    layer = layer_for(office_root, out_dir)
    payload = layer.call("mask_folder", {"path": ".", "rules": []})
    assert payload["ok"] is True
    assert payload["docx"] == {"removed_comments": 1,
                               "emptied_properties": 2}
    # the masked Word copy rides the handoff
    masked = out_dir / payload["output_dir"] / "handoff" / "memo.docx"
    assert masked.is_file()
    assert masked.read_bytes() != (office_root / "memo.docx").read_bytes()


def test_ofl100_the_keep_choices_leave_the_parts_in(office_root,
                                                    out_dir):
    layer = layer_for(office_root, out_dir)
    payload = layer.call("mask_folder", {"path": ".", "rules": [],
                                         "keep_comments": True,
                                         "keep_properties": True})
    assert payload["docx"] == {"removed_comments": 0,
                               "emptied_properties": 0}


def test_ofl100_the_two_choices_ride_separately(office_root, out_dir):
    layer = layer_for(office_root, out_dir)
    comments_kept = layer.call("mask_folder", {"path": ".", "rules": [],
                                               "keep_comments": True})
    assert comments_kept["docx"] == {"removed_comments": 0,
                                     "emptied_properties": 2}
    props_kept = layer.call("mask_folder", {"path": ".", "rules": [],
                                            "keep_properties": True})
    assert props_kept["docx"] == {"removed_comments": 1,
                                  "emptied_properties": 0}


def test_ofl100_the_masking_keeps_the_originals(office_root, out_dir):
    layer = layer_for(office_root, out_dir)
    before = tree_files(office_root)
    layer.call("mask_folder", {"path": ".", "rules": []})
    layer.call("mask_folder", {"path": ".", "rules": [],
                               "keep_comments": True})
    assert tree_files(office_root) == before


def test_ofl100_the_unknown_argument_refuses(office_root, out_dir):
    layer = layer_for(office_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("mask_folder", {"path": ".", "rules": [],
                                   "keep": True})
    assert e.value.code == "invalid_arguments"
    with pytest.raises(Exception) as e:
        layer.call("mask_folder", {"path": ".", "rules": [],
                                   "keep_comments": "yes"})
    assert e.value.code == "invalid_arguments"

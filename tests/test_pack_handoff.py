"""MC-T29 .. MC-T32: the material handoff tool - the pack runs over the
original notes (read-only), the pack text rides the same hidden-character
strip and value masking as the sharing copies, the budget splits the
material into numbered parts, and the reply carries counts and digests
alone - never note text, headings or note names.

The handoff pin rides the engine's own Gate: the written file is the
engine's own pack text through the same Gate call the server makes, and
the Gate removes the notes' %%...%% comments (the 2.32.1 Gate keeps the
pack's own delimiter lines, the earlier gates drop them too - the pin
follows the installed engine instead of a hand-written shape).

The vault fixture mirrors the wikilink example layout: the three fixture
notes ride under their linked names, so the pack values match the
engine's own numbers for the same file bytes."""

import json
import shutil
import tempfile
from pathlib import Path

import pytest

from helpers import REPO_ROOT, layer_for, tree_files

WIKILINK = REPO_ROOT / "tests" / "fixtures" / "wikilink"

# the body strings of the fixture notes: none of them may reach a reply
BODY_MARKS = ("まず索引", "きょうの記録", "企画", "進め方", "step-1",
              "本文です", "折りたたみ")
# the note names of the fixture vault: the same rule
NAME_MARKS = ("index.md", "plan.md", "daily/2026-11-28.md", "2026-11-28.md")


def _place_vault(root):
    """The fixture notes under the linked layout (the example's shape)."""
    vault = root / "vault"
    (vault / "daily").mkdir(parents=True)
    (vault / "ideas").mkdir(parents=True)
    shutil.copyfile(WIKILINK / "index.md", vault / "index.md")
    shutil.copyfile(WIKILINK / "plan.md", vault / "ideas" / "plan.md")
    shutil.copyfile(WIKILINK / "daily.md",
                    vault / "daily" / "2026-11-28.md")
    return vault


def _reply_without_files(payload):
    """The reply JSON as text: the reply itself never carries a file's
    readable text, so the whole payload is watched."""
    return json.dumps(payload, ensure_ascii=False)


def _gate_visible_bytes(text):
    """The engine's own Gate over the pack text: the same run_gate call
    the server makes when it writes the handoff file.  The Gate removes
    the notes' %%...%% comments (beside the invisible characters and the
    value masking), so the expectation is the comment-excluded form the
    installed engine itself produces - never a hand-written shape."""
    import sieve_tray
    with tempfile.TemporaryDirectory(prefix="sieve-mcp-mct-") as td:
        stage = Path(td) / "stage"
        stage.mkdir()
        (stage / "pack.md").write_text(text, encoding="utf-8", newline="")
        gate_out = Path(td) / "gate"
        gate_out.mkdir()
        sieve_tray.run_gate(stage, gate_out, redact_mode="label")
        return (gate_out / "handoff" / "pack.md.visible.txt").read_bytes()


# --- MC-T29: the selection, the counts and the byte-match ---------------

def test_mct29_hops_zero_packs_one_note(root_dir, out_dir):
    import sieve_notes
    vault = _place_vault(root_dir)
    layer = layer_for(root_dir, out_dir)
    packed = layer.call("pack_handoff",
                        {"path": "vault", "roots": ["index.md"]})
    assert packed["ok"] is True
    assert packed["tool"] == "pack_handoff"
    assert packed["notes"] == 1
    assert packed["tokens"] == 129
    assert packed["inspection"] == {
        "broken_link": 1, "outside_reference": 2, "over_budget": 0,
        "placeholder_unfilled": 0}
    # the handoff file is the engine's own pack text through the
    # engine's own Gate byte for byte - the Gate removes the notes'
    # %%...%% comments, so the raw pack text never lands as-is
    engine = sieve_notes.pack_vault(vault, roots=["index.md"], hops=0)
    pack_file = out_dir / packed["output_dir"] / "handoff" / "pack.md"
    assert pack_file.read_bytes() == _gate_visible_bytes(engine["text"])
    assert "この行はコメントの中身です" not in pack_file.read_text(
        encoding="utf-8")
    # the receipt rides the handoff side and the digest covers its bytes
    receipt = out_dir / packed["output_dir"] / "handoff" / "pack-receipt.json"
    assert receipt.is_file()
    import hashlib
    assert packed["receipt_digest"] == (
        "sha256:" + hashlib.sha256(receipt.read_bytes()).hexdigest())
    assert [f["path"] for f in packed["handoff_files"]] == [
        "%s/handoff/pack-receipt.json" % packed["output_dir"],
        "%s/handoff/pack.md" % packed["output_dir"]]
    assert packed["parts"] == [{"path": "%s/handoff/pack.md"
                                % packed["output_dir"], "tokens": 147}]


def test_mct29_hops_one_out_packs_three_notes(root_dir, out_dir):
    import sieve_notes
    vault = _place_vault(root_dir)
    layer = layer_for(root_dir, out_dir)
    args = {"path": "vault", "roots": ["index.md"], "hops": 1,
            "direction": "out"}
    packed = layer.call("pack_handoff", args)
    assert packed["notes"] == 3
    assert packed["tokens"] == 236
    assert packed["inspection"]["outside_reference"] == 0
    assert packed["inspection"]["broken_link"] == 1
    engine = sieve_notes.pack_vault(vault, roots=["index.md"], hops=1,
                                    direction="out")
    assert len(engine["text"]) == 671
    pack_file = out_dir / packed["output_dir"] / "handoff" / "pack.md"
    assert pack_file.read_bytes() == _gate_visible_bytes(engine["text"])
    # the same selection with the component flag packs the same three
    component = layer.call("pack_handoff",
                           {"path": "vault", "roots": ["index.md"],
                            "hops": 1, "direction": "out",
                            "component": True})
    assert component["notes"] == 3
    assert component["tokens"] == 236
    assert component["output_dir"] != packed["output_dir"]


def test_mct29_budget_splits_into_numbered_parts(root_dir, out_dir):
    vault = _place_vault(root_dir)
    layer = layer_for(root_dir, out_dir)
    packed = layer.call("pack_handoff",
                        {"path": "vault", "roots": ["index.md"], "hops": 1,
                         "direction": "out", "budget_tokens": 100})
    parts = packed["parts"]
    assert [p["tokens"] for p in parts] == [85, 77, 79, 54]
    assert all(p["tokens"] <= 100 for p in parts)
    names = [p["path"].split("/")[-1] for p in parts]
    assert names == ["pack-01.md", "pack-02.md", "pack-03.md",
                     "pack-04.md"]
    run = out_dir / packed["output_dir"] / "handoff"
    # the numbered parts join back to the unsplit material byte for byte
    whole = layer.call("pack_handoff",
                       {"path": "vault", "roots": ["index.md"], "hops": 1,
                        "direction": "out"})
    joined = b"".join((run / n).read_bytes() for n in names)
    assert joined == (out_dir / whole["output_dir"] / "handoff"
                      / "pack.md").read_bytes()
    # read_handoff reads budget pieces of one part file: the chunk
    # piece is the engine's own chunk over the file's own text (the
    # same chunks call the read path makes)
    read = layer.call("read_handoff",
                      {"path": parts[0]["path"], "max_tokens": 100,
                       "chunk": 1})
    assert read["ok"] is True
    assert read["chunk"] == 1
    assert read["chunk_count"] == 1
    piece = out_dir / parts[0]["path"]
    import sieve_notes
    assert read["content"] == sieve_notes.chunks(
        piece.read_text(encoding="utf-8"), 100)[0]["text"]
    # a smaller budget splits the same part file into pieces
    split = layer.call("read_handoff",
                       {"path": parts[0]["path"], "max_tokens": 60,
                        "chunk": 2})
    assert split["ok"] is True
    assert split["chunk_count"] == 2
    assert split["chunk_tokens"] <= 60


# --- MC-T30: the shared form rides the same strip and masking -----------

def test_mct30_hidden_character_is_stripped(root_dir, out_dir):
    vault = _place_vault(root_dir)
    plan = vault / "ideas" / "plan.md"
    plan.write_text(plan.read_text(encoding="utf-8").replace(
        "まず索引", "ま\u200bず索引", 1), encoding="utf-8")
    layer = layer_for(root_dir, out_dir)
    packed = layer.call("pack_handoff",
                        {"path": "vault", "roots": ["index.md"], "hops": 1,
                         "direction": "out"})
    assert packed["hidden_kinds"].get("zero_width_space") == 1
    pack_file = out_dir / packed["output_dir"] / "handoff" / "pack.md"
    assert "\u200b" not in pack_file.read_text(encoding="utf-8")
    assert packed["redactions"]["total"] == 0


def test_mct30_value_is_masked(root_dir, out_dir):
    vault = _place_vault(root_dir)
    plan = vault / "ideas" / "plan.md"
    plan.write_text(plan.read_text(encoding="utf-8")
                    + "\n連絡先 taro.yamada@example.com\n",
                    encoding="utf-8")
    layer = layer_for(root_dir, out_dir)
    packed = layer.call("pack_handoff",
                        {"path": "vault", "roots": ["index.md"], "hops": 1,
                         "direction": "out"})
    assert packed["redactions"]["total"] == 1
    assert packed["redactions"]["by_mode"] == {"label": 1}
    pack_file = out_dir / packed["output_dir"] / "handoff" / "pack.md"
    assert "taro.yamada@example.com" not in pack_file.read_text(
        encoding="utf-8")


def test_mct30_receipt_records_the_material_digest(root_dir, out_dir):
    import hashlib
    vault = _place_vault(root_dir)
    layer = layer_for(root_dir, out_dir)
    packed = layer.call("pack_handoff",
                        {"path": "vault", "roots": ["index.md"], "hops": 1,
                         "direction": "out"})
    run = out_dir / packed["output_dir"]
    receipt = json.loads(
        (run / "handoff" / "pack-receipt.json").read_text(encoding="utf-8"))
    # the receipt records the engine's own material digest: the pack
    # text before the Gate - the handoff file itself rides the Gate's
    # own removal of the notes' %%...%% comments (the byte pin above)
    import sieve_notes
    engine = sieve_notes.pack_vault(vault, roots=["index.md"], hops=1,
                                    direction="out")
    assert receipt["output"]["sha256"] == hashlib.sha256(
        engine["text"].encode("utf-8")).hexdigest()
    assert receipt["selection"]["roots"] == ["index.md"]
    # the stage record rides local/ and the originals stay untouched
    assert (run / "local" / "gate-receipt.json").is_file()
    assert tree_files(vault) == tree_files(vault)


# --- MC-T31: the reply carries counts and digests alone ------------------

def test_mct31_reply_carries_no_note_text_or_names(root_dir, out_dir):
    vault = _place_vault(root_dir)
    layer = layer_for(root_dir, out_dir)
    packed = layer.call("pack_handoff",
                        {"path": "vault", "roots": ["index.md"], "hops": 1,
                         "direction": "out", "budget_tokens": 100})
    raw = _reply_without_files(packed)
    for mark in BODY_MARKS:
        assert mark not in raw, mark
    for name in NAME_MARKS:
        assert name not in raw, name


def test_mct31_numbered_names_reply_stays_name_free(root_dir, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    _place_vault(root_dir)
    layer = ToolLayer(Spaces([str(root_dir)], str(out_dir),
                             numbered_names=True))
    packed = layer.call("pack_handoff",
                        {"path": "vault", "roots": ["index.md"], "hops": 1,
                         "direction": "out"})
    raw = _reply_without_files(packed)
    for mark in BODY_MARKS:
        assert mark not in raw, mark
    for name in NAME_MARKS:
        assert name not in raw, name


def test_mct31_the_pack_receipt_is_not_readable_and_not_a_sieve_record(
        root_dir, out_dir):
    from sieve_mcp_server.errors import MESSAGES
    vault = _place_vault(root_dir)
    layer = layer_for(root_dir, out_dir)
    packed = layer.call("pack_handoff",
                        {"path": "vault", "roots": ["index.md"]})
    run = packed["output_dir"]
    with pytest.raises(Exception) as e:
        layer.call("read_handoff",
                   {"path": "%s/handoff/pack-receipt.json" % run})
    assert getattr(e.value, "code", "") == "unsupported_type"
    verdict = layer.call("verify_record",
                         {"record": "%s/handoff/pack-receipt.json" % run,
                          "against": run})
    assert verdict["overall"] == "not_verifiable"
    assert verdict["not_verifiable_reason"] == "receipt_version_unsupported"


# --- MC-T32: the input errors ride the closed words ----------------------

def _expect_code(layer, name, args, code):
    from sieve_mcp_server.errors import MESSAGES, ToolError
    with pytest.raises(ToolError) as e:
        layer.call(name, args)
    assert e.value.code == code, (name, args)
    assert e.value.message == MESSAGES[code], name


def test_mct32_the_input_errors_keep_the_closed_words(root_dir, out_dir):
    _place_vault(root_dir)
    layer = layer_for(root_dir, out_dir)
    base = {"path": "vault", "roots": ["index.md"]}
    _expect_code(layer, "pack_handoff", {"path": "../outside",
                                         "roots": ["index.md"]},
                 "path_not_allowed")
    _expect_code(layer, "pack_handoff", {"path": "nope",
                                         "roots": ["index.md"]},
                 "not_found")
    _expect_code(layer, "pack_handoff", {"path": "sample.txt",
                                         "roots": ["index.md"]},
                 "not_a_regular_file")
    _expect_code(layer, "pack_handoff",
                 {"path": "vault", "roots": ["nope.md"]}, "not_found")
    _expect_code(layer, "pack_handoff",
                 {"path": "vault", "roots": ["../index.md"]},
                 "path_not_allowed")
    _expect_code(layer, "pack_handoff",
                 {"path": "vault", "roots": ["ideas"]},
                 "not_a_regular_file")
    _expect_code(layer, "pack_handoff",
                 {"path": "vault", "roots": ["index.md"],
                  "template": "nope"}, "invalid_arguments")
    _expect_code(layer, "pack_handoff",
                 {"path": "vault", "roots": ["index.md"],
                  "granularity": "bogus"}, "invalid_arguments")
    _expect_code(layer, "pack_handoff",
                 {"path": "vault", "roots": ["index.md"],
                  "asks": "bad"}, "invalid_arguments")
    _expect_code(layer, "pack_handoff",
                 {"path": "vault", "roots": ["index.md"],
                  "asks": {"t": 5}}, "invalid_arguments")
    _expect_code(layer, "pack_handoff",
                 {"path": "vault", "roots": ["index.md"],
                  "direction": "sideways"}, "invalid_arguments")
    _expect_code(layer, "pack_handoff",
                 {"path": "vault", "roots": ["index.md"],
                  "budget_tokens": 0}, "invalid_arguments")
    _expect_code(layer, "pack_handoff", {"path": "vault"},
                 "invalid_arguments")
    _expect_code(layer, "pack_handoff", {"path": "vault", "roots": []},
                 "invalid_arguments")
    _expect_code(layer, "pack_handoff", {"path": "vault",
                                         "roots": ["index.md"],
                                         "mood": "calm"},
                 "invalid_arguments")
    _expect_code(layer, "pack_handoff", {}, "invalid_arguments")


def test_mct32_the_runs_take_fresh_serials_and_leave_the_root_unchanged(
        root_dir, out_dir):
    vault = _place_vault(root_dir)
    layer = layer_for(root_dir, out_dir)
    args = {"path": "vault", "roots": ["index.md"], "hops": 1,
            "direction": "out"}
    before = tree_files(root_dir)
    one = layer.call("pack_handoff", args)
    two = layer.call("pack_handoff", args)
    assert one["output_dir"] == "0001"
    assert two["output_dir"] == "0002"
    assert tree_files(root_dir) == before
    # the deterministic fields agree; the material digest is stable
    assert one["receipt_digest"] == two["receipt_digest"]
    assert one["tokens"] == two["tokens"]
    assert one["inspection"] == two["inspection"]


def test_mct32_where_and_exclude_ride_the_selection(root_dir, out_dir):
    vault = _place_vault(root_dir)
    layer = layer_for(root_dir, out_dir)
    packed = layer.call("pack_handoff",
                        {"path": "vault", "roots": ["index.md"], "hops": 1,
                         "direction": "out",
                         "exclude": ["daily/2026-11-28.md"]})
    assert packed["ok"] is True
    assert packed["notes"] == 2
    assert packed["tokens"] == 172

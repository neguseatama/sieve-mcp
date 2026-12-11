"""MC-T33: the reply check tool - the quote and math observations ride
against the material of a previous run, the level words are the engine's
own observations, the reply carries line ranges, char counts, digest
prefixes and match paths alone, and the link observations stay out.

The scenario mirrors the canonical reply-check: one blockquote (exact),
one bracket with extra spacing (spacing), one short bracket, one absent
bracket, and three display-math blocks (exact, absent, spacing)."""

import json
import shutil

import pytest

from helpers import REPO_ROOT, layer_for

WIKILINK = REPO_ROOT / "tests" / "fixtures" / "wikilink"

MATH_NOTE = "$$\na + b\n$$\n"

# the 21-line reply of the scenario: the quote rows ride lines 3, 5, 6
# and 7 and the math blocks ride lines 9-11, 13-15 and 17-19
REPLY = (
    "# reply\n"
    "\n"
    "> まず索引 [[index]] を読む。\n"
    "\n"
    "「まず索引  [[index]]  を読む。」\n"
    "「abcde」\n"
    "「no such quote.」\n"
    "\n"
    "$$\na + b\n$$\n"
    "\n"
    "$$\nc + d\n$$\n"
    "\n"
    "$$\na   + b\n$$\n"
    "\n"
)

MATERIAL_PATHS = ["ideas/plan.md.visible.txt", "math.md.visible.txt"]

# the strings the reply must never carry: the quoted and the material
# texts of the scenario
TEXT_MARKS = ("まず索引", "abcde", "no such quote", "a + b", "c + d",
              "企画", "進め方")


def _prepare_material(root_dir, out_dir, layer):
    """The wikilink vault with the math note rides the sharing copy, so
    the run's handoff/ carries the .visible.txt materials."""
    vault = root_dir / "vault"
    (vault / "daily").mkdir(parents=True)
    (vault / "ideas").mkdir(parents=True)
    shutil.copyfile(WIKILINK / "index.md", vault / "index.md")
    shutil.copyfile(WIKILINK / "plan.md", vault / "ideas" / "plan.md")
    shutil.copyfile(WIKILINK / "daily.md",
                    vault / "daily" / "2026-11-28.md")
    (vault / "math.md").write_text(MATH_NOTE, encoding="utf-8")
    prepared = layer.call("prepare_for_sharing", {"path": "vault"})
    assert prepared["ok"] is True
    run = prepared["output_dir"]
    handoff = out_dir / run / "handoff"
    names = [p.relative_to(handoff).as_posix()
             for p in sorted(handoff.rglob("*.visible.txt"))]
    assert "ideas/plan.md.visible.txt" in names
    assert "math.md.visible.txt" in names
    return run


def test_mct33_the_quote_and_math_observations(root_dir, out_dir):
    layer = layer_for(root_dir, out_dir)
    run = _prepare_material(root_dir, out_dir, layer)
    checked = layer.call("check_reply",
                         {"output_dir": run, "paths": MATERIAL_PATHS,
                          "reply": REPLY})
    assert checked["ok"] is True
    assert checked["tool"] == "check_reply"
    quotes = checked["quotes"]
    assert [q["type"] for q in quotes] == ["blockquote", "bracket",
                                           "bracket", "bracket"]
    assert [(q["start_line"], q["end_line"]) for q in quotes] == [
        (3, 3), (5, 5), (6, 6), (7, 7)]
    assert [q["chars"] for q in quotes] == [19, 21, 5, 14]
    assert quotes[0]["sha256"] == "9025bbb5"
    assert [q["level"] for q in quotes] == ["exact", "spacing", "short",
                                            "absent"]
    assert quotes[0]["matches"] == [{"path": "ideas/plan.md.visible.txt",
                                     "line": 5}]
    assert quotes[1]["matches"] == [{"path": "ideas/plan.md.visible.txt"}]
    assert quotes[2]["matches"] == []
    assert quotes[3]["matches"] == []
    math = checked["math"]
    assert [(m["start_line"], m["end_line"]) for m in math] == [
        (9, 11), (13, 15), (17, 19)]
    assert [m["level"] for m in math] == ["exact", "absent", "spacing"]
    assert math[0]["matches"] == [{"path": "math.md.visible.txt"}]
    assert math[1]["matches"] == []
    assert math[2]["matches"] == [{"path": "math.md.visible.txt"}]
    assert checked["totals"] == {
        "quotes": 4,
        "quotes_by_level": {"absent": 1, "exact": 1, "short": 1,
                            "spacing": 1},
        "math": 3,
        "math_by_level": {"absent": 1, "exact": 1, "spacing": 1},
    }
    # the link observations stay out: no links row and no links total
    assert "links" not in checked
    raw = json.dumps(checked, ensure_ascii=False)
    for mark in TEXT_MARKS:
        assert mark not in raw, mark


def test_mct33_the_same_input_answers_the_same_bytes(root_dir, out_dir):
    layer = layer_for(root_dir, out_dir)
    run = _prepare_material(root_dir, out_dir, layer)
    args = {"output_dir": run, "paths": MATERIAL_PATHS, "reply": REPLY}
    one = layer.call("check_reply", args)
    two = layer.call("check_reply", args)
    assert json.dumps(one, sort_keys=True) == json.dumps(two,
                                                         sort_keys=True)
    crlf = layer.call("check_reply",
                      {"output_dir": run, "paths": MATERIAL_PATHS,
                       "reply": REPLY.replace("\n", "\r\n")})
    assert json.dumps(crlf, sort_keys=True) == json.dumps(one,
                                                          sort_keys=True)


def test_mct33_the_character_cap_answers_the_closed_word(root_dir,
                                                         out_dir):
    layer = layer_for(root_dir, out_dir)
    run = _prepare_material(root_dir, out_dir, layer)
    from sieve_mcp_server.errors import MESSAGES, ToolError
    with pytest.raises(ToolError) as e:
        layer.call("check_reply",
                   {"output_dir": run, "paths": MATERIAL_PATHS,
                    "reply": "x" * 200001})
    assert e.value.code == "invalid_arguments"
    assert e.value.message == MESSAGES["invalid_arguments"]


def test_mct33_the_default_paths_pick_the_pack_then_the_visible_texts(
        root_dir, out_dir):
    layer = layer_for(root_dir, out_dir)
    run = _prepare_material(root_dir, out_dir, layer)
    # no pack.md in the sharing copy: every .visible.txt rides, sorted
    checked = layer.call("check_reply",
                         {"output_dir": run, "reply": REPLY})
    matches = [m["path"] for q in checked["quotes"]
               for m in q["matches"]]
    assert matches and all(p.endswith(".visible.txt") for p in matches)
    # a pack run's handoff carries pack.md: the default picks it
    packed = layer.call("pack_handoff",
                        {"path": "vault", "roots": ["index.md"],
                         "hops": 1, "direction": "out"})
    checked = layer.call("check_reply",
                         {"output_dir": packed["output_dir"],
                          "reply": REPLY})
    assert checked["totals"]["quotes"] >= 1
    pack_matches = [m["path"] for q in checked["quotes"]
                    for m in q["matches"]]
    assert pack_matches and all(p == "pack.md" for p in pack_matches)


def test_mct33_min_chars_moves_the_short_line(root_dir, out_dir):
    layer = layer_for(root_dir, out_dir)
    run = _prepare_material(root_dir, out_dir, layer)
    checked = layer.call("check_reply",
                         {"output_dir": run, "paths": MATERIAL_PATHS,
                          "reply": REPLY, "min_chars": 3})
    assert checked["quotes"][2]["level"] == "absent"
    assert checked["totals"]["quotes_by_level"]["short"] == 0


def test_mct33_the_input_errors_keep_the_closed_words(root_dir, out_dir):
    layer = layer_for(root_dir, out_dir)
    run = _prepare_material(root_dir, out_dir, layer)
    from sieve_mcp_server.errors import MESSAGES, ToolError

    def expect(args, code):
        with pytest.raises(ToolError) as e:
            layer.call("check_reply", args)
        assert e.value.code == code, (args, code)
        assert e.value.message == MESSAGES[code]

    expect({"output_dir": run, "reply": REPLY, "paths": ["nope.txt"]},
           "not_found")
    expect({"output_dir": run, "reply": REPLY,
            "paths": ["../out/0001/handoff/pack.md"]}, "path_not_allowed")
    # an absolute path inside the output tree but outside every handoff
    # folder stays out: the handoff rule answers
    outside = str(out_dir / run / "local" / "gate-report.html")
    expect({"output_dir": run, "reply": REPLY, "paths": [outside]},
           "read_not_allowed")
    expect({"output_dir": run, "reply": REPLY,
            "paths": ["gate-receipt.json"]}, "unsupported_type")
    expect({"output_dir": "nope", "reply": REPLY}, "not_found")
    expect({"output_dir": run}, "invalid_arguments")
    expect({"reply": REPLY}, "invalid_arguments")
    expect({"output_dir": run, "reply": REPLY, "min_chars": -1},
           "invalid_arguments")
    expect({"output_dir": run, "reply": REPLY, "paths": "bad"},
           "invalid_arguments")
    expect({"output_dir": run, "reply": REPLY, "paths": []},
           "invalid_arguments")
    expect({"output_dir": run, "reply": REPLY, "paths": [""]},
           "invalid_arguments")

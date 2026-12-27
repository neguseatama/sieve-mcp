"""The month calendar: the dated notes of one month draw as a
deterministic SVG into the run's handoff/ alone, the reply carries the
calendar's numbers alone (no note name, no heading, no second month),
the week start and the weekday words shape the grid, and the refusals
answer the engine's own closed word with nothing written.  The
calendar switch of the folder html export rides the date pages alone,
and the calls without the switch answer the 0.17.0 bytes."""

import json

import pytest

from helpers import layer_for, tree_files


def numbered_layer(root_dir, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    return ToolLayer(Spaces([str(root_dir)], str(out_dir),
                            numbered_names=True))


# the measured sample: the four notes the calendar design values ride
CAL_FILES = {
    "cal/a.md": "---\ndate: 2026-12-03\n---\n\n# A\n",
    "cal/b.md": "---\ndate: 2026-12-03\n---\n\n# B\n",
    "cal/c.md": "---\ndate: 2026-11-30\n---\n\n# C\n",
    "cal/d.md": "# D\n",
}

# the reply keys the engine's own carried numbers ride beside: the
# fixed seats of the export reply
_EXPORT_REPLY_FIXED = ("ok", "tool", "output_dir", "files")


@pytest.fixture
def cal_root(tmp_path):
    root = tmp_path / "root"
    for rel, body in CAL_FILES.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8", newline="\n")
    return root


def test_cl100_the_plain_run_answers_the_measured_values(
        cal_root, out_dir):
    before = tree_files(cal_root)
    layer = layer_for(cal_root, out_dir)
    payload = layer.call("render_calendar", {"path": "cal",
                                             "month": "2026-12"})
    assert payload["ok"] is True
    assert payload["tool"] == "render_calendar"
    assert payload["month"] == "2026-12"
    assert payload["week_start"] == "mon"
    assert payload["weeks"] == 5
    assert payload["total"] == 2
    assert payload["days"] == [{"day": 3, "count": 2}]
    assert payload["files"][0]["name"] == "calendar.svg"
    svg = (out_dir / payload["output_dir"] / "handoff"
           / "calendar.svg")
    assert svg.is_file()
    assert payload["files"][0]["bytes"] == svg.stat().st_size
    # the originals stay untouched
    assert tree_files(cal_root) == before


def test_cl100_no_note_name_or_heading_enters_the_reply(
        cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    payload = layer.call("render_calendar", {"path": "cal",
                                             "month": "2026-12"})
    blob = json.dumps(payload, ensure_ascii=False)
    for word in ("a.md", "b.md", "c.md", "d.md", "A", "B", "C", "D",
                 "# A", "2026-11"):
        assert word not in blob, word


def test_cl100_the_grid_rides_the_svg_alone(cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    payload = layer.call("render_calendar", {"path": "cal",
                                             "month": "2026-12"})
    rel = "%s/handoff/calendar.svg" % payload["output_dir"]
    read = layer.call("read_handoff", {"path": rel})
    assert "2026-12" in read["content"]
    # the weekday words ride the drawn grid (the auto word answers the
    # ja names, the same resolution every system rides)
    assert all(word in read["content"] for word in
               ("月", "火", "水", "木", "金", "土", "日"))
    # the note names and the second month stay out of the drawn grid
    for word in ("a.md", "d.md", "2026-11-30"):
        assert word not in read["content"]


def test_cl100_the_same_month_draws_the_same_bytes(cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    first = layer.call("render_calendar", {"path": "cal",
                                           "month": "2026-12"})
    second = layer.call("render_calendar", {"path": "cal",
                                            "month": "2026-12",
                                            "name": "again"})
    one = (out_dir / first["output_dir"] / "handoff" / "calendar.svg"
           ).read_bytes()
    two = (out_dir / second["output_dir"] / "handoff" / "calendar.svg"
           ).read_bytes()
    assert one == two
    assert {k: v for k, v in first.items()
            if k not in ("output_dir",)} == \
        {k: v for k, v in second.items() if k not in ("output_dir",)}


def test_cl100_the_week_start_lays_out_the_rows(cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    sun = layer.call("render_calendar",
                     {"path": "cal", "month": "2026-11",
                      "week_start": "sun"})
    assert sun["ok"] is True
    assert sun["week_start"] == "sun"
    # the measured value: the november grid answers five rows under
    # the sunday start, not six
    assert sun["weeks"] == 5
    assert sun["total"] == 1
    assert sun["days"] == [{"day": 30, "count": 1}]
    mon = layer.call("render_calendar",
                     {"path": "cal", "month": "2026-11",
                      "week_start": "mon"})
    assert mon["weeks"] == 6


def test_cl100_the_empty_month_answers_the_grid(cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    payload = layer.call("render_calendar", {"path": "cal",
                                             "month": "2026-10"})
    assert payload["ok"] is True
    assert payload["total"] == 0
    assert payload["days"] == []
    assert payload["weeks"] == 5
    svg = (out_dir / payload["output_dir"] / "handoff"
           / "calendar.svg").read_bytes()
    assert svg.startswith(b"<svg")


def test_cl100_the_lang_word_picks_the_weekday_words(
        cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    auto = layer.call("render_calendar", {"path": "cal",
                                          "month": "2026-12"})
    en = layer.call("render_calendar", {"path": "cal", "month": "2026-12",
                                        "lang": "en"})
    ja = layer.call("render_calendar", {"path": "cal", "month": "2026-12",
                                        "lang": "ja"})
    en_svg = (out_dir / en["output_dir"] / "handoff" / "calendar.svg"
              ).read_text("utf-8")
    assert all(word in en_svg for word in
               ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))
    auto_svg = (out_dir / auto["output_dir"] / "handoff" / "calendar.svg"
                ).read_text("utf-8")
    ja_svg = (out_dir / ja["output_dir"] / "handoff" / "calendar.svg"
              ).read_text("utf-8")
    assert ja_svg == auto_svg
    assert all(word in ja_svg for word in
               ("月", "火", "水", "木", "金", "土", "日"))


def test_cl100_the_aliases_word_rides(cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    plain = layer.call("render_calendar", {"path": "cal",
                                           "month": "2026-12"})
    resolved = layer.call("render_calendar",
                          {"path": "cal", "month": "2026-12",
                           "aliases": True})
    assert resolved["ok"] is True
    assert resolved["days"] == plain["days"]
    assert resolved["total"] == plain["total"]


def test_cl110_the_refusals_ride_the_closed_words(cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    before = tree_files(out_dir)
    with pytest.raises(Exception) as e:
        layer.call("render_calendar", {"path": "cal",
                                       "month": "2026-13"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "bad_month"
    # the closed word rides the engine's own set, read at call time
    import sieve_notes
    assert "bad_month" in sieve_notes.CALENDAR_ERROR_WORDS
    with pytest.raises(Exception) as e:
        layer.call("render_calendar", {"path": "cal", "month": "abc"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "bad_month"
    with pytest.raises(Exception) as e:
        layer.call("render_calendar", {"path": "cal", "month": "2026-1"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "bad_month"
    with pytest.raises(Exception) as e:
        layer.call("render_calendar", {"path": "cal",
                                       "month": "2026-12",
                                       "week_start": "tue"})
    assert e.value.code == "invalid_arguments"
    with pytest.raises(Exception) as e:
        layer.call("render_calendar", {"path": "cal", "month": "2026-12",
                                       "lang": "fr"})
    assert e.value.code == "invalid_arguments"
    # no output folder appeared for any refusal
    assert tree_files(out_dir) == before


def test_cl110_the_out_of_root_paths_refuse(cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("render_calendar", {"path": "../cal",
                                       "month": "2026-12"})
    assert e.value.code == "path_not_allowed"
    with pytest.raises(Exception) as e:
        layer.call("render_calendar", {"path": "missing",
                                       "month": "2026-12"})
    assert e.value.code == "not_found"


def test_cl110_the_existing_name_answers_the_fixed_sentence(
        cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    layer.call("render_calendar", {"path": "cal", "month": "2026-12",
                                   "name": "twice"})
    with pytest.raises(Exception) as e:
        layer.call("render_calendar", {"path": "cal", "month": "2026-12",
                                       "name": "twice"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "The output name already exists."


def test_cl110_the_declared_arguments_are_the_accepted_ones(
        cal_root, out_dir):
    from sieve_mcp_server import protocol
    schema = protocol._TOOL_SCHEMAS["render_calendar"]
    assert set(schema["properties"]) == {
        "path", "month", "week_start", "lang", "tasks", "aliases",
        "name"}
    assert schema["required"] == ["path", "month"]
    assert schema["additionalProperties"] is False


def test_cl110_the_month_rides_every_call(cal_root, out_dir):
    """The month always comes from the argument: a call never answers
    from today's date (the reply carries the asked month alone)."""
    layer = layer_for(cal_root, out_dir)
    payload = layer.call("render_calendar", {"path": "cal",
                                             "month": "2025-12"})
    assert payload["month"] == "2025-12"
    assert payload["total"] == 0 and payload["days"] == []


def test_cl110_the_numbered_names_map_the_drawn_file(tmp_path):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    root = tmp_path / "nroot"
    for rel, body in CAL_FILES.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8", newline="\n")
    out = tmp_path / "out"
    out.mkdir()
    layer = ToolLayer(Spaces([str(root)], str(out), numbered_names=True))
    payload = layer.call("render_calendar", {"path": "cal",
                                             "month": "2026-12"})
    assert payload["files"][0]["name"] == "0001.svg"
    run = out / payload["output_dir"]
    assert (run / "handoff" / "0001.svg").is_file()
    mapping = json.loads(
        (run / "local" / "names.json").read_text(encoding="utf-8"))
    assert mapping["names"] == {"0001.svg": "calendar.svg"}
    assert mapping["tool"] == "render_calendar"
    raw = json.dumps(payload, ensure_ascii=False)
    assert "calendar.svg" not in raw
    read = layer.call("read_handoff",
                      {"path": "%s/handoff/0001.svg"
                       % payload["output_dir"]})
    assert "2026-12" in read["content"]


# --- the calendar switch of the folder html export ---------------------------

# the leaks the export reply never carries (the date-pages paths ride
# the manifest as the existing convention names them)
_EXPORT_LEAKS = ("a.md", "b.md", "c.md", "d.md",
                 "# A", "# B", "# C", "# D")

REFUSALS = [
    ({"path": "cal", "format": "html", "calendar": True},
     "the calendar without the date pages"),
    ({"path": "cal", "format": "html", "calendar": True,
      "date_pages": False}, "the calendar beside the off date pages"),
    ({"path": "cal", "format": "epub", "calendar": True,
      "date_pages": True}, "the calendar on the epub"),
    ({"path": "cal", "format": "slides", "calendar": True,
      "date_pages": True}, "the calendar on the slides"),
    ({"path": "cal/a.md", "format": "html", "calendar": True,
      "date_pages": True}, "the calendar on the single note"),
]


def test_cl120_the_calendar_switch_draws_the_date_pages(
        cal_root, out_dir):
    before = tree_files(cal_root)
    layer = layer_for(cal_root, out_dir)
    payload = layer.call("export_notes",
                         {"path": "cal", "format": "html",
                          "date_pages": True, "calendar": True})
    assert payload["ok"] is True
    assert payload["tool"] == "export_notes"
    assert payload["pages"] == 4
    assert payload["exit_code"] == 0
    paths = [row["path"] for row in payload["manifest"]]
    assert "dates/2026-12.html" in paths
    assert "dates/2026-11.html" in paths
    run = out_dir / payload["output_dir"]
    page = (run / "handoff" / "dates" / "2026-12.html").read_text(
        encoding="utf-8")
    assert page.count("<svg") == 1
    assert 'href="#d-03"' in page
    # the plain november page carries the grid with no day link
    november = (run / "handoff" / "dates" / "2026-11.html").read_text(
        encoding="utf-8")
    assert november.count("<svg") == 1
    # the note pages carry no grid
    note = (run / "handoff" / "a.html").read_text(encoding="utf-8")
    assert "<svg" not in note
    # the originals stay untouched
    assert tree_files(cal_root) == before


def test_cl120_the_reply_carries_the_existing_items_alone(
        cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    payload = layer.call("export_notes",
                         {"path": "cal", "format": "html",
                          "date_pages": True, "calendar": True})
    blob = json.dumps(payload, ensure_ascii=False)
    assert all(word not in blob for word in _EXPORT_LEAKS)
    plain = layer.call("export_notes",
                       {"path": "cal", "format": "html",
                        "date_pages": True})
    # the reply's items are the existing ones (the calendar flag only
    # redraws the date pages: the manifest rows keep their paths, the
    # digest follows the produced bytes)
    assert sorted(plain) == sorted(payload)
    assert [row["path"] for row in plain["manifest"]] == \
        [row["path"] for row in payload["manifest"]]
    assert plain["manifest_sha256"] != payload["manifest_sha256"]
    plain_sizes = {row["name"]: row["bytes"] for row in plain["files"]}
    sizes = {row["name"]: row["bytes"] for row in payload["files"]}
    assert plain_sizes["dates/2026-12.html"] \
        < sizes["dates/2026-12.html"]
    plain_blob = json.dumps(plain, ensure_ascii=False)
    assert all(word not in plain_blob for word in _EXPORT_LEAKS)


def test_cl120_the_plain_html_stays_the_plain_html(cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    payload = layer.call("export_notes", {"path": "cal",
                                          "format": "html"})
    assert payload["ok"] is True
    assert [row["path"] for row in payload["manifest"]] == \
        ["a.html", "b.html", "c.html", "d.html", "sitemap.html"]
    run = out_dir / payload["output_dir"]
    assert not (run / "handoff" / "dates").exists()


def test_cl120_the_refusals_ride_the_closed_words(cal_root, out_dir):
    layer = layer_for(cal_root, out_dir)
    before = tree_files(out_dir)
    for arguments, _label in REFUSALS:
        with pytest.raises(Exception) as e:
            layer.call("export_notes", arguments)
        assert e.value.code == "invalid_arguments", (arguments,
                                                     e.value.code)
    assert tree_files(out_dir) == before

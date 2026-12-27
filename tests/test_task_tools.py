"""The due tasks: the calendar render overlays the month's due tasks
on the drawn grid and answers the engine's own count fields beside the
calendar numbers, the counts tool answers the sums alone (no per-note
breakdown, no note name, no task text), and the export's
calendar-tasks switch rides the calendar date pages alone.  The calls
without the new switches answer the 0.18.0 items alone."""

import json

import pytest

from helpers import layer_for, tree_files


# the measured sample: the seven task lines and the dated note the
# design values ride
TASK_FILES = {
    "tk/p.md": "# p\n\n"
               "- [ ] 設計 #todo 📅 2026-12-30\n"
               "- [x] 実装 ✅ 2026-12-20\n"
               "- [ ] 検収 due:: 2026-12-31\n"
               "- [-] 中止\n"
               "- [/] 進行中\n"
               "- [x] 提出 📅 2026-12-30\n"
               "- [ ] 無効 📅 2026-02-30\n",
    "tk/q.md": "---\ndate: 2026-12-30\n---\n\n# Q\n",
}

# the words the task replies never carry: the note names, the task
# texts, the heading of the dated note and the bad due form's date
TASK_LEAKS = ("p.md", "q.md", "設計", "実装", "検収", "中止", "進行中",
              "提出", "無効", "# Q", "2026-02-30", "2026-12-20",
              "2026-12-31")


@pytest.fixture
def tk_root(tmp_path):
    root = tmp_path / "root"
    for rel, body in TASK_FILES.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8", newline="\n")
    return root


# --- the calendar render's tasks switch --------------------------------------

def test_ct100_the_task_overlay_answers_the_measured_days(
        tk_root, out_dir):
    before = tree_files(tk_root)
    layer = layer_for(tk_root, out_dir)
    payload = layer.call("render_calendar", {"path": "tk",
                                             "month": "2026-12",
                                             "tasks": True})
    assert payload["ok"] is True
    assert payload["tool"] == "render_calendar"
    assert payload["month"] == "2026-12"
    assert payload["week_start"] == "mon"
    assert payload["weeks"] == 5
    assert payload["total"] == 1
    assert payload["tasks_total"] == 3
    assert payload["days"] == [
        {"day": 30, "count": 1, "tasks": 2, "tasks_open": 1,
         "tasks_done": 1, "tasks_other": 0},
        {"day": 31, "tasks": 1, "tasks_open": 1, "tasks_done": 0,
         "tasks_other": 0}]
    svg = (out_dir / payload["output_dir"] / "handoff" / "calendar.svg"
           ).read_text("utf-8")
    assert svg.startswith("<svg")
    assert svg.count("calendar-tasks") == 2
    # the originals stay untouched
    assert tree_files(tk_root) == before


def test_ct100_no_note_name_or_task_text_enters_the_reply(
        tk_root, out_dir):
    layer = layer_for(tk_root, out_dir)
    payload = layer.call("render_calendar", {"path": "tk",
                                             "month": "2026-12",
                                             "tasks": True})
    blob = json.dumps(payload, ensure_ascii=False)
    for word in TASK_LEAKS:
        assert word not in blob, word
    svg = (out_dir / payload["output_dir"] / "handoff" / "calendar.svg"
           ).read_text("utf-8")
    for word in ("p.md", "q.md", "設計", "実装", "検収", "無効"):
        assert word not in svg, word


def test_ct100_the_task_grid_reads_back(tk_root, out_dir):
    layer = layer_for(tk_root, out_dir)
    payload = layer.call("render_calendar", {"path": "tk",
                                             "month": "2026-12",
                                             "tasks": True})
    rel = "%s/handoff/calendar.svg" % payload["output_dir"]
    read = layer.call("read_handoff", {"path": rel})
    assert read["ok"] is True
    assert "2026-12" in read["content"]
    assert all(word in read["content"] for word in
               ("月", "火", "水", "木", "金", "土", "日"))


def test_ct100_the_same_task_month_draws_the_same_bytes(
        tk_root, out_dir):
    layer = layer_for(tk_root, out_dir)
    first = layer.call("render_calendar", {"path": "tk",
                                           "month": "2026-12",
                                           "tasks": True})
    second = layer.call("render_calendar", {"path": "tk",
                                            "month": "2026-12",
                                            "tasks": True,
                                            "name": "again"})
    one = (out_dir / first["output_dir"] / "handoff" / "calendar.svg"
           ).read_bytes()
    two = (out_dir / second["output_dir"] / "handoff" / "calendar.svg"
           ).read_bytes()
    assert one == two


def test_ct100_the_plain_call_answers_the_plain_items(tk_root, out_dir):
    """Without the switch the reply carries no task item at all - the
    items are the ones the 0.18.0 wheel answered."""
    layer = layer_for(tk_root, out_dir)
    plain = layer.call("render_calendar", {"path": "tk",
                                           "month": "2026-12"})
    assert plain["ok"] is True
    assert plain["days"] == [{"day": 30, "count": 1}]
    assert plain["total"] == 1
    assert "tasks_total" not in plain
    assert all("tasks" not in row for row in plain["days"])


def test_ct100_the_month_rides_the_task_call(tk_root, out_dir):
    layer = layer_for(tk_root, out_dir)
    payload = layer.call("render_calendar", {"path": "tk",
                                             "month": "2025-12",
                                             "tasks": True})
    assert payload["month"] == "2025-12"
    assert payload["total"] == 0 and payload["days"] == []
    assert payload["tasks_total"] == 0


# --- the counts tool ----------------------------------------------------------

def test_ct110_the_sums_answer_alone(tk_root, out_dir):
    layer = layer_for(tk_root, out_dir)
    payload = layer.call("count_tasks", {"path": "tk"})
    assert payload == {"notes": 2, "notes_with_tasks": 1, "open": 3,
                       "done": 2, "other": 2}


def test_ct110_the_month_counts_ride_the_due_month(tk_root, out_dir):
    layer = layer_for(tk_root, out_dir)
    payload = layer.call("count_tasks", {"path": "tk",
                                         "due_month": "2026-12"})
    assert payload == {"notes": 2, "notes_with_tasks": 1, "open": 3,
                       "done": 2, "other": 2, "due": 3, "due_open": 2,
                       "due_done": 1, "due_other": 0, "bad_due": 1}
    november = layer.call("count_tasks", {"path": "tk",
                                          "due_month": "2026-11"})
    assert november["due"] == 0
    assert november["bad_due"] == 1


def test_ct110_no_note_name_or_task_text_enters_the_counts(
        tk_root, out_dir):
    layer = layer_for(tk_root, out_dir)
    for arguments in ({"path": "tk"}, {"path": "tk",
                                       "due_month": "2026-12"}):
        blob = json.dumps(layer.call("count_tasks", arguments),
                          ensure_ascii=False)
        for word in TASK_LEAKS:
            assert word not in blob, word


def test_ct110_the_tool_writes_nothing(tk_root, out_dir):
    before = tree_files(out_dir)
    layer = layer_for(tk_root, out_dir)
    layer.call("count_tasks", {"path": "tk", "due_month": "2026-12"})
    assert tree_files(out_dir) == before


def test_ct110_the_refusals_ride_the_closed_words(tk_root, out_dir):
    layer = layer_for(tk_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("count_tasks", {"path": "tk", "due_month": "2026-13"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "bad_month"
    # the closed word rides the engine's own set, read at call time
    import sieve_notes
    assert "bad_month" in sieve_notes.CALENDAR_ERROR_WORDS
    with pytest.raises(Exception) as e:
        layer.call("count_tasks", {"path": "tk", "due_month": "abc"})
    assert e.value.code == "invalid_arguments"
    assert e.value.detail == "bad_month"


def test_ct110_the_out_of_root_paths_refuse(tk_root, out_dir):
    layer = layer_for(tk_root, out_dir)
    with pytest.raises(Exception) as e:
        layer.call("count_tasks", {"path": "../tk"})
    assert e.value.code == "path_not_allowed"
    with pytest.raises(Exception) as e:
        layer.call("count_tasks", {"path": "missing"})
    assert e.value.code == "not_found"


def test_ct110_the_declared_arguments_are_the_accepted_ones(
        tk_root, out_dir):
    from sieve_mcp_server import protocol
    schema = protocol._TOOL_SCHEMAS["count_tasks"]
    assert set(schema["properties"]) == {"path", "due_month", "aliases"}
    assert schema["required"] == ["path"]
    assert schema["additionalProperties"] is False


# --- the export's calendar-tasks switch ---------------------------------------

def test_ct120_the_calendar_tasks_switch_overlays_the_date_page(
        tk_root, out_dir):
    before = tree_files(tk_root)
    layer = layer_for(tk_root, out_dir)
    payload = layer.call("export_notes",
                         {"path": "tk", "format": "html",
                          "date_pages": True, "calendar": True,
                          "calendar_tasks": True})
    assert payload["ok"] is True
    assert payload["tool"] == "export_notes"
    assert payload["pages"] == 2
    assert payload["exit_code"] == 0
    paths = [row["path"] for row in payload["manifest"]]
    assert "dates/2026-12.html" in paths
    run = out_dir / payload["output_dir"]
    page = (run / "handoff" / "dates" / "2026-12.html").read_text(
        encoding="utf-8")
    assert page.count("<svg") == 1
    assert page.count("calendar-tasks") == 2
    # the note pages carry no grid
    note = (run / "handoff" / "p.html").read_text(encoding="utf-8")
    assert "<svg" not in note
    blob = json.dumps(payload, ensure_ascii=False)
    for word in TASK_LEAKS:
        assert word not in blob, word
    # the originals stay untouched
    assert tree_files(tk_root) == before


def test_ct120_the_switch_off_reply_keeps_the_existing_items(
        tk_root, out_dir):
    layer = layer_for(tk_root, out_dir)
    with_switch = layer.call("export_notes",
                             {"path": "tk", "format": "html",
                              "date_pages": True, "calendar": True,
                              "calendar_tasks": True})
    without_switch = layer.call("export_notes",
                                {"path": "tk", "format": "html",
                                 "date_pages": True, "calendar": True})
    # the reply's items are the existing ones (the calendar-tasks flag
    # only redraws the date pages: the manifest rows keep their paths)
    assert sorted(without_switch) == sorted(with_switch)
    assert [row["path"] for row in without_switch["manifest"]] == \
        [row["path"] for row in with_switch["manifest"]]
    page = (out_dir / without_switch["output_dir"] / "handoff"
            / "dates" / "2026-12.html").read_text(encoding="utf-8")
    assert page.count("calendar-tasks") == 0


REFUSALS = [
    ({"path": "tk", "format": "html", "calendar_tasks": True},
     "the calendar-tasks without the calendar"),
    ({"path": "tk", "format": "html", "date_pages": True,
      "calendar_tasks": True},
     "the calendar-tasks without the calendar switch"),
    ({"path": "tk", "format": "html", "date_pages": True,
      "calendar": False, "calendar_tasks": True},
     "the calendar-tasks beside the off calendar"),
    ({"path": "tk", "format": "epub", "date_pages": True,
      "calendar": True, "calendar_tasks": True},
     "the calendar-tasks on the epub"),
    ({"path": "tk", "format": "slides", "date_pages": True,
      "calendar": True, "calendar_tasks": True},
     "the calendar-tasks on the slides"),
    ({"path": "tk/p.md", "format": "html", "date_pages": True,
      "calendar": True, "calendar_tasks": True},
     "the calendar-tasks on the single note"),
]


def test_ct120_the_refusals_ride_the_closed_words(tk_root, out_dir):
    layer = layer_for(tk_root, out_dir)
    before = tree_files(out_dir)
    for arguments, _label in REFUSALS:
        with pytest.raises(Exception) as e:
            layer.call("export_notes", arguments)
        assert e.value.code == "invalid_arguments", (arguments,
                                                     e.value.code)
    assert tree_files(out_dir) == before

"""The install order: the wheel installed into a fresh environment
answers with the engines the tools call, whatever order the engines
arrive in - the Word masking route rides the bundled Redact engine,
the external-table match rides the bundled Crowd engine, and the
floored engines alone run the whole flow.  The newest Tray and the
Notes and Referee floors install beside each other in either order,
and the canvas, the Word comparison, the graph render, the task board
and flow draws and the XY chart render run from the
installed wheel in both orders.  The memory engine rides either order
too: the memory tools answer the started wheel with the same
words whatever the install order was."""

import json
import os
import subprocess
import sys
import venv
from pathlib import Path

from test_package import _build_wheel

# the floors the server declares (the same five the pyproject carries)
FLOORS = ("sieve-tray==2.37.0", "sieve-notes==0.49.0",
          "sieve-referee==1.8.0", "sieve-probe==0.6.0",
          "sieve-recall==0.10.0")

# the newest tray wheel and the floors the calendar render, the task
# tools, the graph tools and the memory tools ride, pinned both ways
# below (the newest tray asks notes>=0.39.0 and bundles none of it, so
# the pair installs in either order)
NEWEST_TRAY = ("sieve-tray==2.49.0", "sieve-notes==0.49.0",
               "sieve-referee==1.8.0", "sieve-probe==0.6.0",
               "sieve-recall==0.10.0")


def _pip(venv_path: Path, *args: str) -> None:
    py = venv_path / "Scripts" / "python.exe" if sys.platform == "win32" \
        else venv_path / "bin" / "python"
    subprocess.run([str(py), "-m", "pip", "install", "--quiet",
                    "--no-input", *args],
                   capture_output=True, check=True, timeout=1200)


def _run_code(venv_path: Path, code: str) -> str:
    py = venv_path / "Scripts" / "python.exe" if sys.platform == "win32" \
        else venv_path / "bin" / "python"
    proc = subprocess.run([str(py), "-c", code], capture_output=True,
                          check=True, timeout=600)
    return proc.stdout.decode("utf-8").strip()


CHECK_CODE = """
import json

import sieve_crowd
import sieve_crowd.link
import sieve_notes
import sieve_recall
import sieve_referee
import sieve_redact
import sieve_tray

docx_keys = getattr(sieve_redact, "DOCX_RECEIPT_KEYS", ())
print(json.dumps({
    "redact_version": sieve_redact.VERSION,
    "docx_route": "removed_comments" in docx_keys and
                  "emptied_properties" in docx_keys and
                  hasattr(sieve_redact, "DEFAULT_EXT_LIST") and
                  ".docx" in sieve_redact.DEFAULT_EXT_LIST,
    "crowd_link": hasattr(sieve_crowd.link, "link_table"),
    "crowd_version": sieve_crowd.__version__,
    "notes_version": sieve_notes.__version__,
    "referee_version": sieve_referee.__version__,
    "tray_version": sieve_tray.__version__,
    "recall_words": len(sieve_recall.ERROR_WORDS) > 10,
}))
"""


def _check_engines(venv_path: Path) -> dict:
    answer = json.loads(_run_code(venv_path, CHECK_CODE))
    assert answer["docx_route"] is True, answer
    assert answer["crowd_link"] is True, answer
    assert answer["redact_version"] == "0.14.0", answer
    assert answer["crowd_version"] == "0.11.0", answer
    assert answer["notes_version"] >= "0.46.0", answer
    assert answer["referee_version"] == "1.8.0", answer
    assert answer["tray_version"] >= "2.37.0", answer
    assert answer["recall_words"] is True, answer
    return answer


def test_the_wheel_install_carries_the_new_engines(tmp_path):
    wheel = _build_wheel(tmp_path)
    venv_path = tmp_path / "venv-order-a"
    venv.create(str(venv_path), with_pip=True)
    _pip(venv_path, "pip", "--upgrade")
    # one install: the resolver picks the newest engines the floors allow
    _pip(venv_path, str(wheel))
    _check_engines(venv_path)
    # the wheel's own constraint: the tray floor the tools ride
    answer = _run_code(venv_path,
                       "import json, importlib.metadata as m;"
                       "print(json.dumps({p: m.version(p) for p in"
                       " ('sieve-tray', 'sieve-notes', 'sieve-referee',"
                       "  'sieve-probe')}))")
    versions = json.loads(answer)
    assert versions["sieve-tray"] >= "2.37.0"
    assert versions["sieve-notes"] >= "0.46.0"
    assert versions["sieve-referee"] >= "1.8.0"
    assert versions["sieve-probe"] >= "0.6.0"


def test_the_floored_engines_in_swapped_order_run_the_flow(tmp_path):
    wheel = _build_wheel(tmp_path)
    venv_path = tmp_path / "venv-order-b"
    venv.create(str(venv_path), with_pip=True)
    _pip(venv_path, "pip", "--upgrade")
    # the tray first, then the standalone engines at their floors, the
    # wheel last without its dependencies: the order the bundled copies
    # could lose in
    _pip(venv_path, FLOORS[0])
    _pip(venv_path, FLOORS[3], FLOORS[2], FLOORS[1], FLOORS[4])
    _pip(venv_path, "--no-deps", str(wheel))
    _check_engines(venv_path)
    # the floored engines alone run the whole flow
    proc = subprocess.run(
        [str(venv_path / ("Scripts/python.exe" if sys.platform == "win32"
                          else "bin/python")),
         "-m", "sieve_mcp_server", "--self-check"],
        capture_output=True, timeout=1200)
    assert proc.returncode == 0, (
        proc.stdout.decode("utf-8", "replace")[-2000:]
        + proc.stderr.decode("utf-8", "replace")[-2000:])


ENGINE_CODE = """
import io
import json
import tempfile
import zipfile
from pathlib import Path

import sieve_notes
import sieve_referee
import sieve_tray

from sieve_mcp_server.paths import Spaces
from sieve_mcp_server.tools import ToolLayer

canvas = ('{"nodes":[{"id":"n1","type":"text","text":"t","x":0,"y":0,'
          '"width":240,"height":100},{"id":"n2","type":"file",'
          '"file":"a.md","x":320,"y":0,"width":240,"height":100}],'
          '"edges":[]}')
W = ("http://schemas.openxmlformats.org/wordprocessingml/2006/main")
XML = ("<?xml version=\\"1.0\\" encoding=\\"UTF-8\\" standalone=\\"yes\\"?>"
       "<w:document xmlns:w=\\"" + W + "\\"><w:body>%s</w:body>"
       "</w:document>")
OLD = "".join("<w:p><w:r><w:t>%s</w:t></w:r></w:p>" % t
              for t in ("月は地球の衛星です。", "この表は並びます。"))
NEW = "".join("<w:p><w:r><w:t>%s</w:t></w:r></w:p>" % t
              for t in ("月は地球の衛星ではない。", "この表は並びます。",
                        "追加の文です。"))


def docx(body):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", XML % body)
    return buf.getvalue()


with tempfile.TemporaryDirectory() as td:
    root = Path(td) / "data"
    root.mkdir()
    (root / ".sieve-notes").mkdir()
    (root / "a.md").write_text("# A\\n", encoding="utf-8")
    (root / "c.canvas").write_text(canvas, encoding="utf-8")
    (root / "o.docx").write_bytes(docx(OLD))
    (root / "n.docx").write_bytes(docx(NEW))
    tk = root / "tk"
    tk.mkdir()
    (tk / "p.md").write_text(
        "# p\\n\\n- [ ] a\\n- [x] b\\n- [/] c\\n- [-] d\\n"
        "- [ ] e\\n- [ ] f\\n- [x] g\\n", encoding="utf-8")
    (root / "xy.md").write_text(
        "# xy\\n\\n```mermaid\\nxychart-beta\\n  title \\"s\\"\\n"
        "  x-axis [a, b, c]\\n  y-axis \\"y\\" 0 --> 10\\n"
        "  bar [3, 5, 2]\\n  line [1, 2, 4]\\n```\\n",
        encoding="utf-8")
    gv = root / "gv"
    gv.mkdir()
    (gv / "a.md").write_text("---\\ntags: [x]\\n---\\n\\n[[b]]\\n",
                             encoding="utf-8")
    (gv / "b.md").write_text("", encoding="utf-8")
    cal = root / "cal"
    cal.mkdir()
    (cal / "a.md").write_text(
        "---\\ndate: 2026-12-03\\n---\\n\\n# A\\n\\n"
        "- [ ] まとめる 📅 2026-12-30\\n", encoding="utf-8")
    out = Path(td) / "out"
    out.mkdir()
    layer = ToolLayer(Spaces([str(root)], str(out)))
    listed = layer.call("list_canvases", {"path": "."})
    drawn = layer.call("render_canvas", {"path": "c.canvas"})
    diffed = layer.call("diff_versions", {"old": "o.docx",
                                          "new": "n.docx",
                                          "lang": "ja", "html": True})
    graph = layer.call("render_graph", {"path": "gv", "color_by": "tag"})
    calendar = layer.call("render_calendar", {"path": "cal",
                                              "month": "2026-12"})
    tasks = layer.call("count_tasks", {"path": "cal",
                                       "due_month": "2026-12"})
    board = layer.call("render_task_board", {"path": "tk"})
    flow = layer.call("render_task_flow", {"path": "tk"})
    xy = layer.call("render_diagram", {"path": "xy.md"})
    print(json.dumps({
        "notes_version": sieve_notes.__version__,
        "tray_version": sieve_tray.__version__,
        "referee_version": sieve_referee.__version__,
        "nodes": drawn["nodes"], "edges": drawn["edges"],
        "ok": drawn["ok"], "file": drawn["files"][0]["name"],
        "rows": listed["canvases"],
        "diff_counts": diffed["counts"], "diff_pending": diffed["pending"],
        "html": diffed.get("html_path"),
        "graph_nodes": graph["nodes"], "graph_groups": graph["groups"],
        "calendar_total": calendar["total"],
        "calendar_days": calendar["days"],
        "calendar_weeks": calendar["weeks"],
        "calendar_file": calendar["files"][0]["name"],
        "task_open": tasks["open"], "task_due": tasks["due"],
        "task_due_open": tasks["due_open"], "task_notes": tasks["notes"],
        "task_notes_with": tasks["notes_with_tasks"],
        "board_columns": board["columns"], "board_cards": board["cards"],
        "board_file": board["files"][0]["name"],
        "flow_nodes": flow["nodes"], "flow_links": flow["links"],
        "flow_file": flow["files"][0]["name"],
        "xy_ok": xy["ok"], "xy_series": xy["series"],
        "xy_labels": xy["labels"],
    }))
"""


def _check_engines_flow(venv_path: Path) -> dict:
    answer = json.loads(_run_code(venv_path, ENGINE_CODE))
    assert answer["ok"] is True, answer
    assert answer["nodes"] == 2 and answer["edges"] == 0, answer
    assert answer["file"] == "canvas.svg", answer
    assert answer["rows"] == [{"edges": 0, "files": 1, "missing": 0,
                               "nodes": 2, "path": "c.canvas",
                               "status": "ok"}], answer
    assert answer["diff_counts"] == {"replaced": 1, "added": 1,
                                     "removed": 0, "moved": 0,
                                     "unchanged": 1}, answer
    assert answer["diff_pending"] == 2, answer
    assert answer["html"].endswith("/handoff/diff.html"), answer
    assert answer["graph_nodes"] == 2, answer
    assert answer["graph_groups"] == [{"color": "#0072B2", "count": 1,
                                       "key": "x"}], answer
    assert answer["calendar_total"] == 1, answer
    assert answer["calendar_days"] == [{"day": 3, "count": 1}], answer
    assert answer["calendar_weeks"] == 5, answer
    assert answer["calendar_file"] == "calendar.svg", answer
    assert answer["task_open"] == 1 and answer["task_due"] == 1, answer
    assert answer["task_due_open"] == 1, answer
    assert answer["task_notes"] == 1 and answer["task_notes_with"] == 1, \
        answer
    assert answer["board_columns"] == 4 and answer["board_cards"] == 7, \
        answer
    assert answer["board_file"] == "board.svg", answer
    assert answer["flow_nodes"] == 4 and answer["flow_links"] == 3, answer
    assert answer["flow_file"] == "flow.svg", answer
    assert answer["xy_ok"] is True, answer
    assert answer["xy_series"] == 2 and answer["xy_labels"] == 3, answer
    return answer


def test_the_newest_tray_and_the_engine_floors_run_both_ways(tmp_path):
    wheel = _build_wheel(tmp_path)
    # order A: the newest tray first, the engine floors downgrade beside
    # it; order B: the engine floors first, the newest tray accepts them
    for name, pinned in (("venv-engines-a", NEWEST_TRAY),
                         ("venv-engines-b", (NEWEST_TRAY[1], NEWEST_TRAY[0],
                                             NEWEST_TRAY[2],
                                             NEWEST_TRAY[3]))):
        venv_path = tmp_path / name
        venv.create(str(venv_path), with_pip=True)
        _pip(venv_path, "pip", "--upgrade")
        _pip(venv_path, *pinned)
        _pip(venv_path, "--no-deps", str(wheel))
        answer = _check_engines_flow(venv_path)
        assert answer["notes_version"] == "0.49.0", answer
        assert answer["tray_version"] == "2.49.0", answer
        assert answer["referee_version"] == "1.8.0", answer


MEMORY_CODE = """
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import sieve_recall

with tempfile.TemporaryDirectory() as td:
    base = Path(td)
    root = base / "mr"
    root.mkdir()
    (root / "n.md").write_text("# n\\n\\nbody\\n", encoding="utf-8")
    out = base / "out"
    out.mkdir()
    db = base / "mdb" / "memory.db"
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    proc = subprocess.Popen(
        [sys.executable, "-m", "sieve_mcp_server", "--root", str(root),
         "--out", str(out), "--memory-db", str(db)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, env=env)

    def send(obj):
        proc.stdin.write(json.dumps(obj, ensure_ascii=False)
                         .encode("utf-8") + b"\\n")
        proc.stdin.flush()

    def exchange(obj):
        send(obj)
        return json.loads(proc.stdout.readline())

    def call(rid, name, arguments):
        answer = exchange({"jsonrpc": "2.0", "id": rid,
                           "method": "tools/call",
                           "params": {"name": name,
                                      "arguments": arguments}})
        return answer["result"]["structuredContent"]

    exchange({"jsonrpc": "2.0", "id": 1, "method": "initialize",
              "params": {"protocolVersion": "2025-06-18",
                         "capabilities": {},
                         "clientInfo": {"name": "wheel-client",
                                        "version": "0"}}})
    send({"jsonrpc": "2.0",
          "method": "notifications/initialized"})
    listed = exchange({"jsonrpc": "2.0", "id": 2,
                       "method": "tools/list"})["result"]["tools"]
    saved = call(3, "remember_decision",
                 {"entity": "app", "category": "goal",
                  "summary": "目的 a@example.com", "reason": "理由"})
    recalled = call(4, "recall_decisions", {"entity": "app"})
    linked = call(5, "remember_decision",
                  {"entity": "app", "category": "implementation",
                   "summary": "決め", "reason": "理由", "path": ".",
                   "note_rel_path": "n.md"})
    fresh = call(6, "recall_decisions", {"entity": "app", "path": "."})
    doctor = call(20, "memory_doctor", {"path": "."})
    saved_cp = call(7, "save_checkpoint",
                    {"entity": "app", "session_label": "m1",
                     "current_state": "実装中", "next_action": "次の作業に進む",
                     "decision_ids": [1]})
    resumed = call(8, "resume_session",
                   {"entity": "app", "format": "md", "lang": "ja",
                    "path": "."})
    refused = call(9, "remember_decision",
                   {"entity": "A B", "category": "goal",
                    "summary": "目的", "reason": "理由"})
    unknown = call(11, "confirm_decision", {})
    overview = call(21, "memory_overview", {})
    diagram = call(22, "render_memory_diagram",
                   {"entity": "app", "kind": "flow"})
    budgeted = call(23, "resume_session",
                    {"entity": "app", "format": "md", "lang": "ja",
                     "path": ".", "budget": 330})
    short_budget = call(24, "resume_session",
                        {"entity": "app", "format": "md", "lang": "ja",
                         "path": ".", "budget": 99})
    unknown_kind = call(25, "render_memory_diagram",
                        {"entity": "app", "kind": "pie"})
    engine_budgeted = sieve_recall.render_resume_md(
        sieve_recall.resume_session(str(db), "app", root=str(root)),
        "ja", budget=330)
    modes = ((stat.S_IMODE(os.stat(db).st_mode),
              stat.S_IMODE(os.stat(db.parent).st_mode))
             if os.name != "nt" else (0, 0))
    db_bytes = db.read_bytes()
    proc.stdin.close()
    proc.wait(timeout=60)
    print(json.dumps({
        "doctor": doctor,
        "tail": [t["name"] for t in listed[40:]],
        "whole": len(listed),
        "saved": saved,
        "recalled": recalled,
        "sha_len": len(linked["note_sha256"]),
        "fresh": [i["drift_status"] for i in fresh["items"]
                  if i["note_rel_path"] == "n.md"],
        "checkpoint": saved_cp,
        "markdown": resumed["markdown"],
        "refused": refused,
        "unknown": unknown,
        "overview": overview,
        "diagram": diagram,
        "budgeted": budgeted,
        "short_budget": short_budget,
        "unknown_kind": unknown_kind,
        "engine_budgeted": engine_budgeted,
        "modes": modes,
        "masked_db": b"example.com" not in db_bytes,
    }, ensure_ascii=False))
"""


def _run_isolated(venv_path: Path, code: str) -> str:
    py = venv_path / "Scripts" / "python.exe" if sys.platform == "win32" \
        else venv_path / "bin" / "python"
    # -I implies -E, so the PYTHONUTF8 / PYTHONIOENCODING variables below
    # cannot reach this child: on Windows the summary print needs the
    # -X utf8 switch, the one switch -E never drops, to leave the
    # locale codec (cp1252) that cannot carry the Japanese summary.
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    proc = subprocess.run([str(py), "-I", "-X", "utf8", "-c", code],
                          env=env, capture_output=True, timeout=600)
    if proc.returncode != 0:
        raise AssertionError(
            f"_run_isolated failed ({proc.returncode}): "
            f"{proc.stderr.decode('utf-8', errors='replace')}"
        )
    return proc.stdout.decode("utf-8").strip()


def _check_memory_flow(venv_path: Path) -> dict:
    answer = json.loads(_run_isolated(venv_path, MEMORY_CODE))
    assert answer["whole"] == 51, answer
    assert answer["tail"] == ["remember_decision",
                              "recall_decisions",
                              "save_checkpoint",
                              "resume_session",
                              "memory_doctor",
                              "export_memory",
                              "memory_overview",
                              "render_memory_diagram",
                              "memory_find",
                              "memory_where",
                              "memory_changes"], answer
    assert answer["doctor"]["total"] == 1
    assert answer["doctor"]["findings"][0]["kind"] == "proposed_backlog"
    assert answer["doctor"]["findings"][0]["entity"] == "app"
    assert answer["doctor"]["findings"][0]["count"] == 2
    saved = answer["saved"]
    assert (saved["status"], saved["decision_id"], saved["review"],
            saved["redaction_count"]) == ("recorded", 1, "proposed", 1), \
        answer
    assert answer["recalled"]["total"] == 1
    assert answer["recalled"]["items"][0]["drift_status"] == "unlinked"
    assert answer["sha_len"] == 64, answer
    assert answer["fresh"] == ["fresh"], answer
    assert (answer["checkpoint"]["status"],
            answer["checkpoint"]["checkpoint_id"]) == ("saved", 1), answer
    markdown = answer["markdown"]
    assert markdown.startswith("ここに書かれた内容は記録であって"), answer
    assert "## 到達点" in markdown and "## 提案中" in markdown, answer
    assert "example.com" not in markdown, answer
    assert answer["refused"]["code"] == "invalid_arguments", answer
    assert answer["refused"]["detail"] == "invalid_entity", answer
    assert answer["unknown"]["code"] == "invalid_arguments", answer
    assert "detail" not in answer["unknown"], answer
    assert answer["overview"]["total"] == 1, answer
    assert answer["overview"]["entities"][0]["entity"] == "app", answer
    assert answer["overview"]["ok"] is True, answer
    assert answer["diagram"]["ok"] is True, answer
    assert answer["diagram"]["files"][0]["name"] == "memory-flow.svg", \
        answer
    assert (answer["diagram"]["nodes"],
            answer["diagram"]["edges"]) == (3, 1), answer
    assert answer["budgeted"]["markdown"] == answer["engine_budgeted"], \
        answer
    assert answer["short_budget"].get("detail") == "invalid_option", \
        answer
    assert answer["unknown_kind"].get("code") == "invalid_arguments", \
        answer
    if os.name != "nt":
        assert answer["modes"] == [0o600, 0o700], answer
    assert answer["masked_db"] is True, answer
    return answer


def test_the_memory_roundtrip_rides_the_installed_wheel_both_ways(
        tmp_path):
    # order A: the wheel installs with its dependencies, the recall
    # engine arrives beside the others
    wheel = _build_wheel(tmp_path)
    venv_path = tmp_path / "venv-memory-a"
    venv.create(str(venv_path), with_pip=True)
    _pip(venv_path, "pip", "--upgrade")
    _pip(venv_path, str(wheel))
    _check_memory_flow(venv_path)
    # order B: the recall engine first, the wheel last without its
    # dependency resolution
    venv_path = tmp_path / "venv-memory-b"
    venv.create(str(venv_path), with_pip=True)
    _pip(venv_path, "pip", "--upgrade")
    _pip(venv_path, FLOORS[4], FLOORS[0], FLOORS[1], FLOORS[2], FLOORS[3])
    _pip(venv_path, "--no-deps", str(wheel))
    _check_memory_flow(venv_path)

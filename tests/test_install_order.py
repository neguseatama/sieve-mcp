"""The install order: the wheel installed into a fresh environment
answers with the engines the tools call, whatever order the engines
arrive in - the Word masking route rides the bundled Redact engine,
the external-table match rides the bundled Crowd engine, and the
floored engines alone run the whole flow.  The newest Tray and the
Notes and Referee floors install beside each other in either order,
and the canvas, the Word comparison and the graph render run from the
installed wheel in both orders."""

import json
import subprocess
import sys
import venv
from pathlib import Path

from test_package import _build_wheel

# the floors the server declares (the same four the pyproject carries)
FLOORS = ("sieve-tray==2.37.0", "sieve-notes==0.41.0",
          "sieve-referee==1.8.0", "sieve-probe==0.6.0")

# the newest tray wheel and the floors the calendar render, the task
# tools and the graph tools ride, pinned both ways below (the newest
# tray asks notes>=0.39.0 and bundles none of it, so the pair installs
# in either order)
NEWEST_TRAY = ("sieve-tray==2.49.0", "sieve-notes==0.41.0",
               "sieve-referee==1.8.0", "sieve-probe==0.6.0")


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
}))
"""


def _check_engines(venv_path: Path) -> dict:
    answer = json.loads(_run_code(venv_path, CHECK_CODE))
    assert answer["docx_route"] is True, answer
    assert answer["crowd_link"] is True, answer
    assert answer["redact_version"] == "0.14.0", answer
    assert answer["crowd_version"] == "0.11.0", answer
    assert answer["notes_version"] >= "0.41.0", answer
    assert answer["referee_version"] == "1.8.0", answer
    assert answer["tray_version"] >= "2.37.0", answer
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
    assert versions["sieve-notes"] >= "0.41.0"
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
    _pip(venv_path, FLOORS[3], FLOORS[2], FLOORS[1])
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
        assert answer["notes_version"] == "0.41.0", answer
        assert answer["tray_version"] == "2.49.0", answer
        assert answer["referee_version"] == "1.8.0", answer

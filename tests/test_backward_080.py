"""The 0.9.0 byte-match: the established export flows answer the same
bytes they answered in the published 0.8.0 wheel.

Two servers run side by side over the same fixture root (the wheel
built from this tree, and the published ``sieve-mcp-server`` 0.8.0
wheel), with the same pinned engine versions, and every compared
request line rides both servers: the answer lines must be
byte-identical.  The flows ride the options the 0.8.0 wheel already
carried - the book options without the cover page flag, the print
paper, the syntax color, the footnotes render and the slides split -
and the new options answer this tree alone."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from helpers import (REPO_ROOT, build_deck_fixture,
                     build_footnotes_fixture, build_paper_fixture,
                     build_vault_fixture)

PINNED_ENGINES = ["sieve-notes==0.22.0", "sieve-tray==2.27.0"]

# the scripted requests: the export flows the 0.8.0 wheel answers, in
# one fixed order (the run folders number themselves the same on both
# sides)
STEPS = [
    ("export_notes", {"path": "va2", "format": "epub"}),
    ("export_notes", {"path": "pv", "format": "epub",
                      "author": "著者名", "description": "説明"}),
    ("export_notes", {"path": "pv/paper.md", "format": "html",
                      "theme": "print", "paper": "a4",
                      "orientation": "landscape"}),
    ("export_notes", {"path": "pv/code.md", "format": "html",
                      "highlight": "syntax"}),
    ("export_notes", {"path": "fx/fn.md", "format": "html",
                      "footnotes": "render"}),
    ("export_notes", {"path": "fx", "format": "epub",
                      "footnotes": "render"}),
    ("export_notes", {"path": "fx/fn.md", "format": "slides",
                      "footnotes": "render"}),
    ("export_notes", {"path": "dk/deck.md", "format": "slides",
                      "speaker_notes": "split"}),
    ("export_notes", {"path": "va2", "format": "html",
                      "tag_pages": True}),
]


def _build_wheel(tmp: Path) -> Path:
    dist = tmp / "dist"
    dist.mkdir()
    subprocess.run(
        [sys.executable, "-m", "pip", "wheel", str(REPO_ROOT),
         "--no-deps", "-w", str(dist)],
        capture_output=True, check=True, timeout=600)
    wheels = list(dist.glob("*.whl"))
    assert len(wheels) == 1
    return wheels[0]


def _make_venv(tmp: Path, name: str, packages) -> Path:
    """One fresh venv: the first package (the server wheel) installs
    without the dependency resolution - the pinned engines that follow
    name every engine version the byte-match rides."""
    venv = tmp / name
    subprocess.run([sys.executable, "-m", "venv", str(venv)],
                   capture_output=True, check=True, timeout=300)
    py = venv / "Scripts" / "python.exe" if sys.platform == "win32" \
        else venv / "bin" / "python"
    subprocess.run([str(py), "-m", "pip", "install", "--quiet",
                    "--no-deps", packages[0]],
                   capture_output=True, check=True, timeout=900)
    subprocess.run([str(py), "-m", "pip", "install", "--quiet",
                    *packages[1:]],
                   capture_output=True, check=True, timeout=900)
    return py


def _start(py: Path, root: Path, out: Path):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    return subprocess.Popen(
        [str(py), "-m", "sieve_mcp_server",
         "--root", str(root), "--out", str(out)],
        cwd=str(out),
        env=env,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE)


def _exchange(server, obj) -> bytes:
    line = json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n"
    server.stdin.write(line)
    server.stdin.flush()
    return server.stdout.readline()


def test_the_export_flows_answer_the_080_bytes(tmp_path):
    pytest.importorskip("pip")
    wheel = _build_wheel(tmp_path)
    py_new = _make_venv(tmp_path, "venv-new",
                        [str(wheel), *PINNED_ENGINES, "sieve-probe"])
    py_old = _make_venv(tmp_path, "venv-old",
                        ["sieve-mcp-server==0.8.0", *PINNED_ENGINES,
                         "sieve-probe"])

    root = tmp_path / "root"
    root.mkdir()
    build_vault_fixture(root)
    build_paper_fixture(root)
    build_footnotes_fixture(root)
    build_deck_fixture(root)

    out_new = tmp_path / "out-new"
    out_new.mkdir()
    out_old = tmp_path / "out-old"
    out_old.mkdir()

    server_new = _start(py_new, root, out_new)
    server_old = _start(py_old, root, out_old)
    try:
        init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2025-06-18",
                           "capabilities": {},
                           "clientInfo": {"name": "t", "version": "0"}}}
        init_new = json.loads(_exchange(server_new, init))
        init_old = json.loads(_exchange(server_old, init))
        from sieve_mcp_server import __version__
        assert init_new["result"]["serverInfo"]["version"] == __version__
        assert init_old["result"]["serverInfo"]["version"] == "0.8.0"
        for server in (server_new, server_old):
            _send_initialized = {"jsonrpc": "2.0",
                                 "method": "notifications/initialized"}
            server.stdin.write(json.dumps(
                _send_initialized, ensure_ascii=False).encode("utf-8")
                + b"\n")
            server.stdin.flush()

        listed_new = json.loads(_exchange(
            server_new, {"jsonrpc": "2.0", "id": 2,
                         "method": "tools/list"}))
        listed_old = json.loads(_exchange(
            server_old, {"jsonrpc": "2.0", "id": 2,
                         "method": "tools/list"}))
        names_new = [t["name"] for t in listed_new["result"]["tools"]]
        names_old = [t["name"] for t in listed_old["result"]["tools"]]
        # the sixteen established names ride in order, the page tools
        # and the newer ones answer this tree alone
        assert names_new[:len(names_old)] == names_old
        assert names_new[len(names_old):] == ["rearrange_pdf",
                                              "ocr_pages", "mask_folder",
                                              "verify_anonymization",
                                              "diff_versions",
                                              "link_tables",
                                              "list_properties",
                                              "observe_properties",
                                              "edit_properties",
                                              "list_diagrams",
                                              "render_diagram",
                                              "list_canvases",
                                              "render_canvas",
                                              "list_searches",
                                              "run_search",
                                              "list_views",
                                              "export_view",
                                              "render_graph",
                                              "render_calendar",
                                              "count_tasks",
                                              "render_task_board",
                                              "render_task_flow",
                        "render_task_schedule"]
        request_id = 10
        for name, args in STEPS:
            request = {"jsonrpc": "2.0", "id": request_id,
                       "method": "tools/call",
                       "params": {"name": name, "arguments": args}}
            line_new = _exchange(server_new, request)
            line_old = _exchange(server_old, request)
            assert line_new == line_old, (name, args, line_new[:400],
                                          line_old[:400])
            request_id += 1
    finally:
        for server in (server_new, server_old):
            try:
                server.stdin.close()
            except OSError:
                pass
            server.kill()
            for stream in (server.stdin, server.stdout, server.stderr):
                try:
                    stream.close()
                except OSError:
                    pass

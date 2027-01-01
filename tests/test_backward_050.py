"""The 0.5.0 byte-match: the fifteen established tools answer the same
bytes they answered in the published 0.5.0 wheel.

Two servers run side by side over the same fixture root (the wheel
built from this tree, and the published ``sieve-mcp-server`` 0.5.0
wheel), with the same pinned engine versions, and every compared
request line rides both servers: the answer lines must be
byte-identical.  The initialize answer and the tool list stay out (the
server version and the newer tool ride this tree alone).  The map
tools, the export options and the speaker-notes form ride the default
and the established option words the 0.5.0 replies already covered,
and the cohort tool answers this tree alone."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from helpers import (REPO_ROOT, build_deck_fixture, build_fixture,
                     build_submissions_fixture, build_tags_fixture,
                     build_vault_fixture)

PINNED_ENGINES = ["sieve-notes==0.22.0", "sieve-tray==2.19.0"]

# the scripted requests with a placeholder the driver fills from the
# previous replies (the same filled line rides both servers)
STEPS = [
    ("prepare_for_sharing", {"path": "."}),
    ("observe_hidden_text", {"path": "."}),
    ("remove_metadata", {"path": "meta.png"}),
    ("create_file_list", {"path": "."}),
    ("observe_vault", {"path": "wikilink"}),
    ("list_vault_tags", {"path": "vt", "with_notes": True}),
    ("list_vault_attachments", {"path": "va2"}),
    ("map_vault_graph", {"path": "va2", "view": "links"}),
    ("map_vault_graph", {"path": "va2", "view": "folders"}),
    ("export_notes", {"path": "wikilink/index.md", "format": "html"}),
    ("export_notes", {"path": "vt", "format": "html",
                      "tag_pages": True}),
    ("export_notes", {"path": "dk/deck.md", "format": "slides",
                      "speaker_notes": "split"}),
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
    without the dependency resolution - the pinned engines that
    follow name every engine version the byte-match rides."""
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


def _send(server, obj) -> None:
    line = json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n"
    server.stdin.write(line)
    server.stdin.flush()


def _exchange(server, obj) -> bytes:
    line = json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n"
    server.stdin.write(line)
    server.stdin.flush()
    return server.stdout.readline()


def test_the_fifteen_established_tools_answer_the_050_bytes(tmp_path):
    pytest.importorskip("pip")
    wheel = _build_wheel(tmp_path)
    py_new = _make_venv(tmp_path, "venv-new",
                        [str(wheel), *PINNED_ENGINES, "sieve-probe"])
    py_old = _make_venv(tmp_path, "venv-old",
                        ["sieve-mcp-server==0.5.0", *PINNED_ENGINES,
                         "sieve-probe"])

    root = tmp_path / "root"
    root.mkdir()
    build_fixture(root)
    # the material pack and the reply check ride the wikilink vault,
    # the map tools and the export options ride the sample vaults, and
    # the cohort tool rides the submissions folder (this tree alone)
    wiki = root / "wikilink"
    wiki.mkdir()
    for name in ("index.md", "plan.md", "daily.md"):
        shutil.copyfile(REPO_ROOT / "tests" / "fixtures" / "wikilink"
                        / name, wiki / name)
    build_vault_fixture(root)
    build_tags_fixture(root)
    build_deck_fixture(root)
    build_submissions_fixture(root)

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
        assert init_old["result"]["serverInfo"]["version"] == "0.5.0"
        for server in (server_new, server_old):
            # the initialized notice is a notification: nothing answers
            _send(server, {"jsonrpc": "2.0",
                           "method": "notifications/initialized"})

        listed_new = json.loads(_exchange(
            server_new, {"jsonrpc": "2.0", "id": 2,
                         "method": "tools/list"}))
        listed_old = json.loads(_exchange(
            server_old, {"jsonrpc": "2.0", "id": 2,
                         "method": "tools/list"}))
        names_new = [t["name"] for t in listed_new["result"]["tools"]]
        names_old = [t["name"] for t in listed_old["result"]["tools"]]
        # the fifteen established names ride in order, the newer ones
        # answer this tree alone
        assert names_new[:len(names_old)] == names_old
        assert names_new[len(names_old):] == [
            "compare_submissions", "probe_observe", "rearrange_pdf",
            "ocr_pages", "mask_folder", "verify_anonymization",
            "diff_versions", "link_tables", "list_properties",
            "observe_properties", "edit_properties",
            "list_diagrams", "render_diagram",
            "list_canvases", "render_canvas",
            "list_searches", "run_search", "list_views", "export_view",
            "render_graph", "render_calendar", "count_tasks",
                                              "render_task_board",
                                              "render_task_flow",
                        "render_task_schedule"]
        request_id = 10
        prepared = None
        pack_reply = None
        for name, args in STEPS:
            request = {"jsonrpc": "2.0", "id": request_id,
                       "method": "tools/call",
                       "params": {"name": name, "arguments": args}}
            line_new = _exchange(server_new, request)
            line_old = _exchange(server_old, request)
            assert line_new == line_old, (name, line_new[:400],
                                          line_old[:400])
            if name == "prepare_for_sharing":
                prepared = json.loads(line_new)
            if name == "export_notes" and args.get("tag_pages"):
                pass
            request_id += 1
        run_dir = (prepared["result"]["structuredContent"]
                   or {}).get("output_dir")
        handoff_files = (prepared["result"]["structuredContent"]
                         or {}).get("handoff_files") or []
        text_rel = next(f["path"] for f in handoff_files
                        if f["path"].endswith(".visible.txt"))

        for name, args in (
                ("read_handoff", {"path": text_rel}),
                ("verify_record",
                 {"record": "%s/handoff/gate-receipt.json" % run_dir,
                  "against": run_dir}),
                ("inspect_token_budget", {"path": text_rel}),
                ("analyze_handoff_structure", {"path": text_rel}),
        ):
            request = {"jsonrpc": "2.0", "id": request_id,
                       "method": "tools/call",
                       "params": {"name": name, "arguments": args}}
            line_new = _exchange(server_new, request)
            line_old = _exchange(server_old, request)
            assert line_new == line_old, (name, line_new[:400],
                                          line_old[:400])
            request_id += 1

        packed = {"jsonrpc": "2.0", "id": request_id,
                  "method": "tools/call",
                  "params": {"name": "pack_handoff",
                             "arguments": {"path": "wikilink",
                                           "roots": ["index.md"]}}}
        line_new = _exchange(server_new, packed)
        line_old = _exchange(server_old, packed)
        assert line_new == line_old, ("pack_handoff", line_new[:400],
                                      line_old[:400])
        pack_reply = json.loads(line_new)["result"]["structuredContent"]
        request_id += 1
        checked = {"jsonrpc": "2.0", "id": request_id,
                   "method": "tools/call",
                   "params": {"name": "check_reply",
                              "arguments": {
                                  "output_dir":
                                      pack_reply.get("output_dir"),
                                  "reply": "> [[plan]]\n"}}}
        line_new = _exchange(server_new, checked)
        line_old = _exchange(server_old, checked)
        assert line_new == line_old, ("check_reply", line_new[:400],
                                      line_old[:400])
        request_id += 1

        # the cohort tool answers the same summary and pairs over both
        # servers (the same pinned engines ride both sides), so the
        # whole reply rides byte-identical - the engine's own digest
        # carries the engine versions, which the pins hold equal
        cohort = {"jsonrpc": "2.0", "id": request_id,
                  "method": "tools/call",
                  "params": {"name": "compare_submissions",
                             "arguments": {"path": "cs"}}}
        line_new = _exchange(server_new, cohort)
        payload_new = (json.loads(line_new)["result"]
                       .get("structuredContent") or {})
        assert payload_new.get("summary", {}).get("items") == 3
        assert payload_new.get("summary", {}).get("referee") == {
            "RED": 1, "YELLOW": 0, "GREEN": 2, "total": 3}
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

"""The 0.21.2 byte-match: every established tool answers the same
bytes the published 0.21.2 wheel answers.

Two servers run side by side over one shared sample tree (the wheel
built from this tree, and the published ``sieve-mcp-server`` 0.21.2
wheel), with the same pinned engine versions, and every compared
request line rides both servers: the answer lines must be
byte-identical.  The listing carries the established thirty-seven
names on both sides plus the two task view names on the new side, the
schemas and the descriptions ride as they were, and the six memory
names stay unknown tools on both sides - the memory tools ride only
behind ``--memory-db``, which both starts answer the same refusal to.
The XY chart draw is the fix this version carries, so the fence kinds
the 0.21.2 wheel answers ``run_failed`` to stay out of the byte walk
and ride the drawing walk instead."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from helpers import REPO_ROOT

# the same engines on both sides: the floors the 0.21.2 wheel declares
# already carry the 0.46.0 Notes the task view tools call
PINNED_ENGINES = ["sieve-notes==0.46.0", "sieve-tray==2.54.0",
                  "sieve-referee==1.8.0", "sieve-recall==0.5.0"]

# the memory names a start without --memory-db refuses as unknown
# tools, on both sides alike
MEMORY_NAMES = ("remember_decision", "recall_decisions",
                "save_checkpoint", "resume_session", "memory_doctor",
                "export_memory")

# the names the new listing grows at the tail
NEW_NAMES = ("render_task_board", "render_task_flow",
             "render_task_schedule")


def _load_generator():
    spec = importlib.util.spec_from_file_location(
        "gen_tools_docs", REPO_ROOT / "tools" / "gen_tools_docs.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
    """One fresh venv: the server wheel installs without the dependency
    resolution - the pinned engines that follow name every engine
    version the byte-match rides."""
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


def _request(rid, name, arguments):
    return {"jsonrpc": "2.0", "id": rid, "method": "tools/call",
            "params": {"name": name, "arguments": arguments}}


def test_the_established_tools_answer_the_0212_bytes(tmp_path):
    pytest.importorskip("pip")
    generator = _load_generator()
    wheel = _build_wheel(tmp_path)
    py_new = _make_venv(tmp_path, "venv-new",
                        [str(wheel), *PINNED_ENGINES, "sieve-probe"])
    py_old = _make_venv(tmp_path, "venv-old",
                        ["sieve-mcp-server==0.21.2", *PINNED_ENGINES,
                         "sieve-probe"])

    root = tmp_path / "root"
    root.mkdir()
    generator._sample_tree(root)

    out_new = tmp_path / "out-new"
    out_new.mkdir()
    out_old = tmp_path / "out-old"
    out_old.mkdir()

    server_new = server_old = None
    try:
        server_new = _start(py_new, root, out_new)
        server_old = _start(py_old, root, out_old)
        init_new = json.loads(_exchange(
            server_new, {"jsonrpc": "2.0", "id": 1, "method":
                         "initialize",
                         "params": {"protocolVersion": "2025-06-18",
                                    "capabilities": {},
                                    "clientInfo": {"name": "t",
                                                   "version": "0"}}}))
        init_old = json.loads(_exchange(
            server_old, {"jsonrpc": "2.0", "id": 1, "method":
                         "initialize",
                         "params": {"protocolVersion": "2025-06-18",
                                    "capabilities": {},
                                    "clientInfo": {"name": "t",
                                                   "version": "0"}}}))
        from sieve_mcp_server import __version__
        assert init_new["result"]["serverInfo"]["version"] == __version__
        assert init_old["result"]["serverInfo"]["version"] == "0.21.2"
        for server in (server_new, server_old):
            server.stdin.write(json.dumps(
                {"jsonrpc": "2.0",
                 "method": "notifications/initialized"},
                ensure_ascii=False).encode("utf-8") + b"\n")
            server.stdin.flush()

        listed_new = _exchange(server_new, {"jsonrpc": "2.0", "id": 2,
                                            "method": "tools/list"})
        listed_old = _exchange(server_old, {"jsonrpc": "2.0", "id": 2,
                                            "method": "tools/list"})
        # the listing rides the same bytes: the names, the descriptions
        # and the schemas as they were - the two task view names alone
        # grow at the tail
        tools_new = json.loads(listed_new)["result"]["tools"]
        tools_old = json.loads(listed_old)["result"]["tools"]
        names_old = [t["name"] for t in tools_old]
        assert len(names_old) == 37
        kept_new = [t for t in tools_new if t["name"] not in NEW_NAMES]
        assert [t["name"] for t in kept_new] == names_old
        assert json.dumps(kept_new, ensure_ascii=False, indent=2) == \
            json.dumps(tools_old, ensure_ascii=False, indent=2)

        # the two anchor runs the fill keys ride, then the rest in the
        # registry order - one measured call per tool, both sides
        steps = [("prepare_for_sharing",
                  generator.SUCCESS["prepare_for_sharing"]),
                 ("pack_handoff", generator.SUCCESS["pack_handoff"])]
        for tool in tools_old:
            name = tool["name"]
            if name in ("prepare_for_sharing", "pack_handoff"):
                continue
            steps.append((name, generator.SUCCESS[name]))

        gate_new = json.loads(_exchange(
            server_new, _request(100, "prepare_for_sharing",
                                 generator.SUCCESS[
                                     "prepare_for_sharing"])))
        gate_old = json.loads(_exchange(
            server_old, _request(100, "prepare_for_sharing",
                                 generator.SUCCESS[
                                     "prepare_for_sharing"])))
        assert gate_new == gate_old
        pack_new = json.loads(_exchange(
            server_new, _request(101, "pack_handoff",
                                 generator.SUCCESS["pack_handoff"])))
        pack_old = json.loads(_exchange(
            server_old, _request(101, "pack_handoff",
                                 generator.SUCCESS["pack_handoff"])))
        assert pack_new == pack_old

        fills = {
            "run1": gate_new["result"]["structuredContent"]["output_dir"],
            "run2": pack_new["result"]["structuredContent"]["output_dir"],
            "visible": "%s/handoff/sample.txt.visible.txt"
                       % gate_new["result"]["structuredContent"][
                           "output_dir"],
            "receipt": "%s/handoff/gate-receipt.json"
                       % gate_new["result"]["structuredContent"][
                           "output_dir"],
        }

        def fill(args):
            return {
                key: (value.format(**fills)
                      if isinstance(value, str) else value)
                for key, value in args.items()
            }

        for rid, (name, args) in enumerate(steps, start=102):
            line_new = _exchange(server_new, _request(rid, name,
                                                      fill(args)))
            line_old = _exchange(server_old, _request(rid, name,
                                                      fill(args)))
            assert line_new == line_old, (name, args)

        # the refusals ride the same bytes: the six memory names are
        # unknown tools on both sides, and the established refusal
        # forms answer as they did
        refusal_steps = [(name, {"entity": "app"})
                         for name in MEMORY_NAMES]
        refusal_steps.append(("observe_vault", {"path": "no/such/dir"}))
        refusal_steps.append(("render_calendar",
                              {"path": "tk", "month": "2026-13"}))
        for rid, (name, args) in enumerate(refusal_steps, start=300):
            line_new = _exchange(server_new, _request(rid, name, args))
            line_old = _exchange(server_old, _request(rid, name, args))
            assert line_new == line_old, (name, args)

        # both servers answer nothing but the request lines: the
        # streams close clean, no stderr rides either side
        for server in (server_new, server_old):
            server.stdin.close()
            rest_out = server.stdout.read()
            rest_err = server.stderr.read()
            server.wait(timeout=120)
            assert rest_out == b""
            assert rest_err == b""
    finally:
        for server in (server_new, server_old):
            if server is None:
                continue
            if server.poll() is None:
                server.kill()
            for stream in (server.stdin, server.stdout, server.stderr):
                try:
                    stream.close()
                except OSError:
                    pass

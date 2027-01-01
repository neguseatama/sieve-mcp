"""MC-T15 (the ownership line of the README matches the registry
name), MC-T16 (the server.json file rides the current registry schema
with one version, not a range) and MC-T17 (the runtime dependencies
declare upper bounds)."""

import json
import re

from helpers import REPO_ROOT

REGISTRY_NAME = "io.github.neguseatama/sieve-mcp"


def test_mct15_the_readmes_carry_the_ownership_line_once():
    for name in ("README.md", "README.ja.md"):
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        lines = [ln.strip() for ln in text.splitlines()]
        hits = [ln for ln in lines if ln == "mcp-name: " + REGISTRY_NAME]
        # one independent line per README: the token rides alone, so
        # the registry's README check finds it in the package's
        # description text
        assert len(hits) == 1, name


def test_mct16_server_json_rides_the_registry_shape():
    from sieve_mcp_server import __version__
    doc = json.loads(
        (REPO_ROOT / "server.json").read_text(encoding="utf-8"))
    assert doc["$schema"] == (
        "https://static.modelcontextprotocol.io/schemas/"
        "2025-12-11/server.schema.json")
    # the namespace form the GitHub login requires
    assert re.fullmatch(r"io\.github\.[^/]+/[^/]+", doc["name"])
    assert doc["name"] == REGISTRY_NAME
    assert 1 <= len(doc["description"]) <= 100
    # one version, not a range: the registry publishes one revision of
    # one version
    assert doc["version"] == __version__
    packages = doc["packages"]
    assert len(packages) == 1
    pkg = packages[0]
    assert pkg["registryType"] == "pypi"
    assert pkg["identifier"] == "sieve-mcp-server"
    assert pkg["version"] == __version__
    assert pkg["runtimeHint"] == "uvx"
    assert pkg["transport"] == {"type": "stdio"}
    args = {a["name"]: a for a in pkg["packageArguments"]}
    assert set(args) == {"--root", "--out"}
    for flag in ("--root", "--out"):
        arg = args[flag]
        assert arg["type"] == "named"
        assert arg["isRequired"] is True
        assert arg["format"] == "filepath"
        assert isinstance(arg.get("description"), str) and arg["description"]
    assert isinstance(doc.get("repository"), dict)


def test_mct17_the_dependencies_declare_upper_bounds():
    text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    lines = text.splitlines()
    dep = next(ln for ln in lines
               if ln.strip().startswith("dependencies"))
    # the floor moves with the 2.37.0 Tray (the bundled engines carry
    # the Word masking lane and the external-table match the tools
    # call) and stays inside the 2.x line, so a
    # 3.x rewrite never enters an install of this server unasked; the
    # notes floor rides the 0.49.0 release whose radar diagrams the
    # diagram render draws and whose schedule texts the schedule
    # render calls (the packet and the block diagrams, the task texts,
    # the XY charts, the due-task overlay, the task totals, the month
    # calendar and the calendar date pages run from the 0.47.0 and
    # earlier releases, the journeys, the quadrant charts and the site
    # export from the 0.39.0 release, the canvas lane from the
    # 0.35.0 release), the
    # referee floor rides the 1.8.0 release whose diff lane and
    # document readers the comparison calls, the probe floor rides
    # the 0.6.0 release whose CLI the observation calls, and the
    # recall floor rides the 0.10.0 release whose search, whose note
    # records answer and whose changes answer the memory tools call
    assert '"sieve-tray>=2.37.0,<3"' in dep
    assert '"sieve-notes>=0.49.0,<1"' in dep
    assert '"sieve-probe>=0.6.0,<1"' in dep
    assert '"sieve-referee>=1.8.0,<2"' in dep
    assert '"sieve-recall>=0.10.0,<1"' in dep
    # the runtime side stays the Sieve dependencies without extras
    assert dep.count('"') == 10, dep

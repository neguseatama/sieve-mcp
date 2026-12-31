"""The suite-wide fixtures: fresh root and output folders per test."""

import re
from pathlib import Path

import pytest

from helpers import build_fixture


def _engine_gaps():
    """The names the memory and the calendar features call on the
    engines, checked on the installed versions: a version older than
    the declared floors lacks them and answers scattered failures deep
    in the suite instead of one clear word."""
    gaps = []
    try:
        import sieve_notes
    except ImportError as exc:
        gaps.append("sieve-notes is not importable (%s)" % exc)
    else:
        if not hasattr(sieve_notes, "calendar_year"):
            gaps.append("sieve-notes lacks calendar_year (the floor is "
                        "sieve-notes>=0.45.0,<1)")
        drawn = sieve_notes.render_mermaid('packet-beta\n  0-15: "a"\n')
        if not isinstance(drawn, dict) or drawn.get("svg") is None:
            gaps.append("sieve-notes cannot draw the packet diagrams "
                        "(the floor is sieve-notes>=0.47.0,<1)")
    try:
        import sieve_recall
    except ImportError as exc:
        gaps.append("sieve-recall is not importable (%s)" % exc)
    else:
        for attr in ("RESUME_HISTORY_MAX", "doctor_db", "export_markdown"):
            if not hasattr(sieve_recall, attr):
                gaps.append("sieve-recall lacks %s (the floor is "
                            "sieve-recall>=0.5.0,<1)" % attr)
        for attr in ("overview_db", "render_diagram_text",
                     "RESUME_BUDGET_MIN"):
            if not hasattr(sieve_recall, attr):
                gaps.append("sieve-recall lacks %s (the floor is "
                            "sieve-recall>=0.7.0,<1)" % attr)
    return gaps


def pytest_configure(config):
    gaps = _engine_gaps()
    if gaps:
        raise pytest.UsageError(
            "the installed engines predate the floors the server "
            "declares:\n- %s\n  upgrade the engines and run the suite "
            "again" % "\n- ".join(gaps))
    _require_the_tree_copy()


def _tree_version(init: Path) -> str:
    text = init.read_text(encoding="utf-8")
    found = re.search(r'^__version__ = "([^"]+)"', text, re.M)
    return found.group(1) if found else "?"


def _require_the_tree_copy():
    """The suite tests the repository tree: when a copy installed in
    the environment answers the imports with another version than the
    tree carries, the replies and the expectations split and the
    failures stop pointing at anything.  One clear word asks for the
    reinstall instead."""
    init = (Path(__file__).resolve().parent.parent
            / "sieve_mcp_server" / "__init__.py")
    if not init.exists():
        return
    import sieve_mcp_server
    if Path(sieve_mcp_server.__file__).resolve() == init.resolve():
        return
    installed = sieve_mcp_server.__version__
    tree = _tree_version(init)
    if installed == tree:
        return
    raise pytest.UsageError(
        "the suite imported sieve-mcp-server %s from %s, not the "
        "repository tree's %s:\n  reinstall the tree into the "
        "environment (python -m pip install .) and run the suite "
        "again" % (installed, sieve_mcp_server.__file__, tree))


@pytest.fixture
def root_dir(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_fixture(root)
    return root


@pytest.fixture
def out_dir(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    return out


@pytest.fixture
def anyio_backend():
    return "asyncio"

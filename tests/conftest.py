"""The suite-wide fixtures: fresh root and output folders per test."""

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
    try:
        import sieve_recall
    except ImportError as exc:
        gaps.append("sieve-recall is not importable (%s)" % exc)
    else:
        for attr in ("RESUME_HISTORY_MAX", "doctor_db", "export_markdown"):
            if not hasattr(sieve_recall, attr):
                gaps.append("sieve-recall lacks %s (the floor is "
                            "sieve-recall>=0.5.0,<1)" % attr)
    return gaps


def pytest_configure(config):
    gaps = _engine_gaps()
    if gaps:
        raise pytest.UsageError(
            "the installed engines predate the floors the server "
            "declares:\n- %s\n  upgrade the engines and run the suite "
            "again" % "\n- ".join(gaps))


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

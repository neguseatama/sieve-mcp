"""The generated tool listing stays in step with the running server.

``tools/gen_tools_docs.py`` rebuilds ``docs/tools.md`` and
``docs/tools.ja.md`` from the live registry (the ``tools/list`` names,
the argument schemas) and from one measured call per tool over a
minimal sample tree.  ``--check`` answers 1 when a committed file
drifts from a fresh generation, so a tool change, an engine reply
change or an unregenerated edit turns the suite red.
"""

import subprocess
import sys

from helpers import REPO_ROOT


def _run_generator_check():
    return subprocess.run(
        [sys.executable, "tools/gen_tools_docs.py", "--check"],
        capture_output=True, timeout=600, cwd=str(REPO_ROOT))


def test_the_listing_docs_match_a_fresh_generation():
    proc = _run_generator_check()
    assert proc.returncode == 0, (
        proc.stdout.decode("utf-8", "replace")[-4000:]
        + proc.stderr.decode("utf-8", "replace")[-4000:])


def test_both_listings_name_every_registered_tool():
    from sieve_mcp_server.protocol import TOOL_DEFS
    for doc_name in ("tools.md", "tools.ja.md"):
        text = (REPO_ROOT / "docs" / doc_name).read_text(
            encoding="utf-8")
        for tool in TOOL_DEFS:
            assert ("## %s\n" % tool["name"]) in text, (
                doc_name, tool["name"])

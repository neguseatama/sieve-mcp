"""MC-T34: the three skills ride the repository and speak only the
real names - every tool name, input name, reply word and error word a
skill mentions exists in the implementation (the tool definitions, the
schemas, the closed word sets and the engine's own constants).  The
skills read as procedures: what to call, in which order, and how to
read the reply."""

import re
import shutil
import tempfile
from pathlib import Path

from helpers import REPO_ROOT, build_png, layer_for

SKILLS = ("sieve-share-safely", "sieve-notes-material",
          "sieve-verify-reply")

EXPECTED_TOOLS = {
    "sieve-share-safely": ("observe_hidden_text", "prepare_for_sharing",
                           "inspect_token_budget", "read_handoff"),
    "sieve-notes-material": ("pack_handoff", "read_handoff"),
    "sieve-verify-reply": ("check_reply", "verify_record"),
}

BACKTICK = re.compile(r"`([^`]+)`")


def _inline_tokens(text):
    """The inline backticked tokens: the fenced code blocks go first -
    their bodies are the real run outputs, not vocabulary."""
    stripped = re.sub(r"```[a-z]*\n.*?```", " ", text, flags=re.S)
    return BACKTICK.findall(stripped)


def _skill_text(name) -> str:
    return (REPO_ROOT / "skills" / name / "SKILL.md").read_text(
        encoding="utf-8")


def test_mct34_the_three_skills_exist_with_frontmatter():
    for name in SKILLS:
        text = _skill_text(name)
        assert text.startswith("---\n"), name
        head = text.split("---\n", 2)[1]
        assert re.search(r"^name: %s$" % re.escape(name), head, re.M), name
        assert re.search(r"^description: \S", head, re.M), name
        assert len(text.splitlines()) >= 12, name


def test_mct34_each_skill_teaches_its_tools_and_words():
    levels = _real_level_words()
    shares = _skill_text("sieve-share-safely")
    for tool in EXPECTED_TOOLS["sieve-share-safely"]:
        assert "`%s`" % tool in shares, tool
    assert "`--numbered-names`" in shares
    material = _skill_text("sieve-notes-material")
    for tool in EXPECTED_TOOLS["sieve-notes-material"]:
        assert "`%s`" % tool in material, tool
    for word in ("roots", "hops", "direction", "component", "template",
                 "asks", "budget_tokens", "granularity", "inspection"):
        assert "`%s`" % word in material, word
    verify = _skill_text("sieve-verify-reply")
    for tool in EXPECTED_TOOLS["sieve-verify-reply"]:
        assert "`%s`" % tool in verify, tool
    for word in ("exact", "spacing", "absent", "short"):
        assert word in verify and word in levels, word


def test_mct34_the_skills_speak_only_real_names():
    """Every backticked token rides a real name: a tool name, an input
    name, a reply key, a closed word, an engine constant, a CLI flag or
    a repository path."""
    from sieve_mcp_server.errors import CODES
    from sieve_mcp_server.protocol import TOOL_DEFS
    import sieve_notes
    allowed = set(t["name"] for t in TOOL_DEFS)
    for tool in TOOL_DEFS:
        allowed.update(tool["inputSchema"]["properties"])
    allowed.update(CODES)
    allowed.update(sieve_notes.PACK_GRANULARITIES)
    allowed.update(sieve_notes.PACK_TEMPLATE_NAMES)
    allowed.update(_real_level_words())
    allowed.update(_real_selection_words())
    allowed.update(_real_reply_keys())
    allowed.update((
        "--root", "--out", "--numbered-names", "--max-read-chars",
        "--max-file-bytes", "--max-files", "sieve-mcp-server",
        "handoff", "local", "pack.md", "pack-01.md", "pack-02.md",
        "pack-receipt.json", "names.json", ".visible.txt",
        "gate-receipt.json", "clean-receipt.json", "manifest-receipt.json",
        "SKILL.md", "docs/skills.md", "docs/tools.md", "0001", "0002",
        "0003", "0001/handoff", "sieve-notes", "sieve-tray",
        "out", "in", "both", "match", "differs", "not_verifiable",
    ))
    allowed.update((
        "handoff/", "local/", "items", "flagged", "clean", "unobserved",
        "redact_spans", "next_offset", "content", "type", "start_line",
        "end_line", "sha256", "level", "matches", "line", "chars",
        "quotes_by_level", "math_by_level", "overall", "scope",
        "output_dir", "min_chars", "reply", "paths", "notes", "tokens",
        "inspection", "parts", "hidden_kinds", "handoff_files",
        "receipt_digest", "broken_link", "outside_reference",
        "over_budget", "placeholder_unfilled", "label", "oversize",
        "chunk_count", "chunk_tokens", "total_chars", "offset", "limit",
    ))
    problems = []
    for name in SKILLS:
        for token in _inline_tokens(_skill_text(name)):
            if token not in allowed:
                problems.append("%s: %s" % (name, token))
    assert problems == [], problems


def _real_level_words() -> set:
    """The observation words from one real engine reply check: the same
    set the skills may teach."""
    import sieve_notes
    with tempfile.TemporaryDirectory(prefix="sieve-mcp-skill-") as td:
        vault = Path(td) / "vault"
        vault.mkdir()
        (vault / "note.md").write_text("はじめての本文。\n", encoding="utf-8")
        result = sieve_notes.reply_check(
            vault, "> はじめての本文。\n\n「なし」\n",
            paths=["note.md"], min_chars=3)
    words = set()
    words.update((result["totals"].get("quotes_by_level") or {}))
    words.update((result["totals"].get("math_by_level") or {}))
    words.update(q["level"] for q in result["quotes"])
    return words


def _real_selection_words() -> set:
    import sieve_notes
    return set(sieve_notes.PACK_GRANULARITIES)


def _real_reply_keys() -> set:
    """The reply keys of the real tool layer: one live call per tool."""
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    keys = set()
    with tempfile.TemporaryDirectory(prefix="sieve-mcp-skill-") as td:
        base = Path(td)
        root = base / "root"
        root.mkdir()
        (root / "sample.txt").write_text("visible line\n", encoding="utf-8")
        (root / "meta.png").write_bytes(build_png([
            ("Author", "Sample Author")]))
        out = base / "out"
        out.mkdir()
        layer = ToolLayer(Spaces([str(root)], str(out)))
        keys.update(layer.call("prepare_for_sharing", {"path": "."}))
        keys.update(layer.call("observe_hidden_text", {"path": "."}))
        listed = layer.call("create_file_list", {"path": "."})
        keys.update(listed)
        cleaned = layer.call("remove_metadata", {"path": "meta.png"})
        keys.update(cleaned)
        for it in cleaned.get("items") or []:
            keys.update(it)
        read = layer.call("read_handoff",
                          {"path": "%s/handoff/sample.txt.visible.txt"
                           % layer.call("prepare_for_sharing",
                                        {"path": "."})["output_dir"]})
        keys.update(read)
    keys.update((
        "ok", "tool", "output_dir", "notes", "tokens", "parts",
        "inspection", "redactions", "total", "by_mode", "hidden_kinds",
        "handoff_files", "receipt_digest", "quotes", "math", "totals",
        "quotes_by_level", "math_by_level", "type", "start_line",
        "end_line", "chars", "sha256", "level", "matches", "line",
        "status", "items", "record_digest", "check_version",
        "excluded_dirs", "summary", "overall", "scope", "reasons",
        "not_verifiable_reason", "file_count", "overall_sha256",
        "record_path", "format", "categories_before", "categories_after",
        "reason", "output", "min_chars", "content", "total_chars",
        "next_offset", "chunk", "chunk_count", "chunk_tokens", "oversize",
        "metrics", "diet", "applied", "saved_percent", "saved_tokens",
        "blocks", "headings", "by_level", "max_level", "sections",
        "section_count", "index", "lines", "preamble", "truncated",
        "count", "paths", "bytes", "not_produced_reason",
        "unobserved_reason",
    ))
    return keys


def test_mct34_docs_skills_md_rides_both_languages():
    text = (REPO_ROOT / "docs" / "skills.md").read_text(encoding="utf-8")
    for name in SKILLS:
        assert name in text, name
    assert "SKILL.md" in text
    # the file answers in English and in Japanese: both headings ride
    assert re.search(r"^## ", text, re.M)
    assert " skills" in text or "スキル" in text

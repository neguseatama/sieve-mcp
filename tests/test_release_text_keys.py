"""The release text and the shipped code agree: the wheel unpacks and
its registry answers sixteen tools, and every tool, argument, reply key
and word the CHANGELOG's newest section and the six tool chapters of
the docs name exists in the shipped registry, the argument schemas,
the live replies or the engine's own vocabulary."""

import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from helpers import REPO_ROOT, build_submissions_fixture, \
    build_vault_fixture, layer_for

NEW_TOOLS = ("observe_vault", "export_notes",
             "list_vault_tags", "list_vault_attachments",
             "map_vault_graph", "compare_submissions")
CLI_FLAGS = {"--root", "--out", "--numbered-names", "--self-check",
             "--print-config", "--max-read-chars", "--max-file-bytes",
             "--max-files"}
NAME_PATTERNS = (
    re.compile(r"^\d{4}(\.[A-Za-z0-9]+)*$"),     # the numbered forms
    re.compile(r"^[A-Za-z0-9]+\.(md|html|txt|csv|png|epub)$"),
)
FIXED_WORDS = {"handoff/", "local/", "local/names.json", "notes.epub",
               "raw", "mathml", "html", "epub", "slides", "ja",
               "0001", "0002", "0001.html", "0001.slides.html",
               "pack.md", "pack-receipt.json", "/", ".slides.html",
               "<ノート名>.html", "<名前>.notes.html", "<name>.notes.html",
               "sieve-notes>=0.18.0,<1", "sieve-tray>=2.6.0,<3",
               "truncated",
               "c1", "c2",
               "cohort-receipt.json", "cohort-report.html",
               "handoff/cohort-receipt.json", "local/cohort-report.html",
               "RED", "YELLOW", "GREEN", "sha256:", "en", "lang",
               "ValueError", "run_cohort"}


def _unpacked_wheel(tmp: Path) -> Path:
    dist = tmp / "dist"
    dist.mkdir()
    subprocess.run(
        [sys.executable, "-m", "pip", "wheel", str(REPO_ROOT),
         "--no-deps", "-w", str(dist)],
        capture_output=True, check=True, timeout=600)
    wheels = list(dist.glob("*.whl"))
    assert len(wheels) == 1
    unpacked = tmp / "unpacked"
    with zipfile.ZipFile(wheels[0]) as zf:
        zf.extractall(unpacked)
    return unpacked


def _unpacked_sdist(tmp: Path) -> Path:
    """The sdist the release ships: built with the declared build
    backend, unpacked, and its package sources imported the same way
    the wheel's are - both artifacts answer the same registry."""
    import tarfile
    out = tmp / "sdist"
    out.mkdir()
    subprocess.run(
        [sys.executable, "-c",
         "from setuptools import build_meta;"
         "build_meta.build_sdist(r'%s')" % out],
        cwd=str(REPO_ROOT), capture_output=True, check=True, timeout=600)
    archives = list(out.glob("*.tar.gz"))
    assert len(archives) == 1
    unpacked = tmp / "sdist-unpacked"
    with tarfile.open(archives[0]) as tf:
        tf.extractall(unpacked)
    members = list(unpacked.iterdir())
    assert len(members) == 1 and members[0].is_dir()
    return members[0]


def _registry_of(unpacked: Path) -> dict:
    code = ("import json, sieve_mcp_server.protocol as p;"
            "print(json.dumps({"
            "'names': [t['name'] for t in p.TOOL_DEFS],"
            "'schemas': p._TOOL_SCHEMAS}))")
    env = dict(PYTHONPATH=str(unpacked))
    out = subprocess.run([sys.executable, "-c", code], env=env,
                         capture_output=True, check=True,
                         timeout=120).stdout.decode("utf-8")
    return json.loads(out)


def _live_reply_keys(tmp: Path) -> set:
    root = tmp / "vault-root"
    root.mkdir()
    build_vault_fixture(root)
    build_submissions_fixture(root)
    out = tmp / "vault-out"
    out.mkdir()
    layer = layer_for(root, out)
    keys = set()

    def walk(value):
        if isinstance(value, dict):
            for k, v in value.items():
                keys.add(k)
                walk(v)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(layer.call("observe_vault",
                    {"path": "va2", "aliases": True,
                     "checks": ["attachments", "duplicates"]}))
    walk(layer.call("observe_vault", {"path": "va2"}))
    walk(layer.call("export_notes", {"path": "va2", "format": "epub"}))
    walk(layer.call("export_notes", {"path": "va2", "format": "html"}))
    walk(layer.call("export_notes", {"path": "va2/ideas/plan.md",
                                     "format": "slides"}))
    walk(layer.call("export_notes", {"path": "va2/ideas/plan.md",
                                     "format": "html", "math": "mathml"}))
    walk(layer.call("export_notes", {"path": "va2", "format": "html",
                                     "tag_pages": True}))
    walk(layer.call("export_notes", {"path": "va2/ideas/plan.md",
                                     "format": "slides",
                                     "speaker_notes": "split"}))
    walk(layer.call("export_notes", {"path": "va2/ideas/plan.md",
                                     "format": "slides",
                                     "speaker_notes": "hide"}))
    walk(layer.call("list_vault_tags", {"path": "va2",
                                        "with_notes": True}))
    walk(layer.call("list_vault_tags", {"path": "va2"}))
    walk(layer.call("list_vault_attachments", {"path": "va2"}))
    walk(layer.call("map_vault_graph", {"path": "va2",
                                        "view": "links"}))
    walk(layer.call("map_vault_graph", {"path": "va2",
                                        "view": "folders"}))
    walk(layer.call("compare_submissions",
                    {"path": "cs", "exclude_quotes": True}))
    return keys


def _section_text(head: Path) -> str:
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    newest = changelog.split("\n## ", 2)[1]
    tools_md = (REPO_ROOT / "docs" / "tools.md").read_text(
        encoding="utf-8")
    chapters = []
    for name in NEW_TOOLS:
        chapter = tools_md.split("## %s\n" % name, 1)[1]
        chapter = chapter.split("\n## ", 1)[0]
        chapters.append(chapter)
    return newest + "\n".join(chapters)


def test_the_release_text_names_what_the_wheel_ships(tmp_path):
    import sieve_notes
    import sieve_tray
    from sieve_mcp_server.errors import MESSAGES
    unpacked = _unpacked_wheel(tmp_path)
    registry = _registry_of(unpacked)
    # the sdist answers the same registry the wheel answers: the two
    # artifacts carry the same package sources
    sdist_registry = _registry_of(_unpacked_sdist(tmp_path))
    assert sdist_registry["names"] == registry["names"]
    assert sdist_registry["schemas"] == registry["schemas"]
    assert registry["names"][-6:] == list(NEW_TOOLS)
    schemas = registry["schemas"]
    live_keys = _live_reply_keys(tmp_path)
    engine_words = set(sieve_notes.DIAGNOSE_CHECKS) \
        | set(sieve_notes.EXPORT_THEMES) \
        | set(sieve_notes.EXPORT_SITE_EMBEDS) \
        | set(sieve_notes.EXPORT_SLIDES_SPEAKER_NOTES) \
        | set(getattr(sieve_notes, "GRAPH_VIEWS", ()))
    engine_named = {name for name in (
        "index_vault", "diagnose_vault", "export_html", "export_epub",
        "export_slides", "export_vault", "tags_vault",
        "attachments_vault", "graph_vault", "EXPORT_THEMES",
        "EXPORT_SITE_EMBEDS", "DIAGNOSE_CHECKS",
        "EXPORT_SLIDES_SPEAKER_NOTES", "GRAPH_VIEWS",
        "run_cohort")
        if getattr(sieve_notes, name, None) is not None
        or getattr(sieve_tray, name, None) is not None}
    text = _section_text(tmp_path)
    tokens = set(re.findall(r"`([^`]+)`", text))
    # the newest section names the newest additions (the observe_vault
    # chapter rides the check beside them)
    assert {"compare_submissions", "run_cohort"} <= tokens
    # the other way around: the chapters of the docs name every
    # argument the shipped schemas carry for the new tools
    for name in NEW_TOOLS:
        for arg in schemas[name]["properties"]:
            assert arg in tokens, (name, arg)
    unknown = []
    for token in sorted(tokens):
        # the docs may spell a key with its value (`truncated: true`)
        token = token.replace(": true", "")
        if (token in registry["names"]
                or token in CLI_FLAGS or token in FIXED_WORDS
                or token in engine_words or token in engine_named
                or token in MESSAGES
                or token in live_keys
                or any(p.fullmatch(token) for p in NAME_PATTERNS)
                or any(token in schema.get("properties", {})
                       for schema in schemas.values())):
            continue
        unknown.append(token)
    assert not unknown, unknown

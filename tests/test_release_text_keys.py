"""The release text and the shipped code agree: the wheel unpacks and
its registry answers thirty-nine tools, and every tool, argument,
reply
key and word the CHANGELOG's newest section and the twenty-nine tool
chapters of the docs name exists in the shipped registry, the argument
schemas, the live replies or the engine's own vocabulary."""

import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from helpers import REPO_ROOT, PROPS_OPS, build_footnotes_fixture, \
    build_paper_fixture, build_probe_fixture, build_search_view_fixture, \
    build_submissions_fixture, build_vault_fixture, build_version_fixture, \
    layer_for

PROPS_OPS_LIST = PROPS_OPS

NEW_TOOLS = ("observe_vault", "export_notes",
             "list_vault_tags", "list_vault_attachments",
             "map_vault_graph", "compare_submissions",
             "probe_observe", "rearrange_pdf", "ocr_pages",
             "mask_folder", "verify_anonymization",
             "diff_versions", "link_tables", "list_properties",
             "observe_properties", "edit_properties",
             "list_diagrams", "render_diagram",
             "list_canvases", "render_canvas",
             "list_searches", "run_search", "list_views",
             "export_view", "render_graph", "render_calendar",
             "count_tasks", "render_task_board", "render_task_flow",
             "render_task_schedule")
PAGE_TOOLS = ("rearrange_pdf", "ocr_pages")
CLI_FLAGS = {"--root", "--out", "--numbered-names", "--self-check",
             "--print-config", "--max-read-chars", "--max-file-bytes",
             "--max-files", "--memory-db", "--memory-db PATH", ".mcpb",
             "sieve-recall>=0.5.0,<1"}
NAME_PATTERNS = (
    re.compile(r"^\d{4}(\.[A-Za-z0-9]+)*$"),     # the numbered forms
    re.compile(r"^[A-Za-z0-9]+\.(md|html|txt|csv|png|epub|canvas)$"),
)
FIXED_WORDS = {"handoff/", "local/", "local/names.json", "notes.epub",
               "raw", "mathml", "html", "epub", "slides", "ja",
               "compare", "stability", "coverage", "series",
               "0001", "0002", "0001.html", "0001.slides.html",
               "pack.md", "pack-receipt.json", "/", ".slides.html",
               "<ノート名>.html", "<名前>.notes.html", "<name>.notes.html",
               "sieve-notes>=0.22.0,<1", "sieve-notes>=0.23.0,<1",
               "sieve-tray>=2.6.0,<3",
               "sieve-probe>=0.6.0,<1", "truncated",
               "c1", "c2",
               "cohort-receipt.json", "cohort-report.html",
               "handoff/cohort-receipt.json", "local/cohort-report.html",
               "RED", "YELLOW", "GREEN", "sha256:", "en", "lang",
               "ValueError", "run_cohort",
               "detail", "exit_code", "inputs", "result",
               "format_error", "usage_error", "declared",
               "not_json", "@page", "png", "jpg", "jpeg", "gif",
               "dc:creator", "dc:description", "OEBPS/cover.EXT",
               "dc:publisher", "dc:rights", "OEBPS/cover.xhtml",
               "cover-page",
               # the reply's own keys and the operation words no engine
               # constant names (the same seat the probe's analyses ride)
               "split", "merge", "rotate", "chars", "available",
               # the page tools' fixed output names, the documented
               # range example and the name shapes
               "merged.pdf", "1-2,3-5",
               "<original>_<start>-<end>.pdf", "<original>_rotated.pdf",
               "<元の名前>_<始まり3桁>-<終わり3桁>.pdf",
               "<元の名前>_rotated.pdf", "<元の名前>_p003.txt",
               "<元の名前>.txt",
               "sieve-notes>=0.24.1,<1", "sieve-tray>=2.33.0,<3",
               "sieve-notes>=0.26.2,<1",
               # the mask and the verify chapters' spec spellings and
               # the receipt file name the engine fixes itself
               "builtin:phone-jp:same-value", "receipt.json",
               "鈴木一郎:same-value",
               # the verify judgment words the engine writes into the
               # findings (no constant names them)
               "satisfied", "not_satisfied",
               "PATTERN:MODE", "csv, json, xml and xlsx",
               # the comparison's own spellings: the language words the
               # argument names, the handoff JSON the run writes and
               # the operation document the edit rides
               "auto", "handoff/diff.json", "handoff/props-ops.json",
               "diff.json", "props-ops.json",
               # the newest release's dependency floors
               "sieve-notes>=0.31.0,<1", "sieve-tray>=2.37.0,<3",
               "sieve-referee>=1.7.0,<2",
               # the diagram tools' fixed file name, the fixed detail
               # sentence and the one word that bundles the command
               # names outside the engine's cannot-render list
               "handoff/diagram.svg", "diagram.svg",
               "The output name already exists.",
               "other",
               # the newest release's floor and the four definition
               # tools' fixed file names and the two check words the
               # observation accepts (the engine names no constant for
               # them)
               "sieve-notes>=0.33.0,<1",
               "view.csv", "view.md", "view.html",
               "handoff/view.csv", "handoff/view.md", "handoff/view.html",
               "searches", "views",
               # the canvas render's fixed file name, the file kind
               # the tools read and the newest release's floor
               "canvas.svg", "handoff/canvas.svg", ".canvas",
               "sieve-notes>=0.35.0,<1",
               # the graph render's fixed file name, the document kinds
               # the comparison reads and the newest release's floors
               "graph.svg", "handoff/graph.svg", ".docx", ".odt",
               "html_path", "skipped", "color_by", "focus", "depth",
               "where", "theme", "mark_orphans", "aliases", "tag",
               "folder", "none", "fixed", "currentcolor", "focused",
               "sieve-notes>=0.37.0,<1", "sieve-referee>=1.8.0,<2",
               # the site-graph switches of the folder html export and
               # the newest release's floor
               "graph.html", "local_depth",
               "sieve-notes>=0.39.0,<1",
               # the calendar render's fixed file name, its week-start
               # words and the newest release's floor
               "calendar.svg", "handoff/calendar.svg", "mon", "sun",
               "sieve-notes>=0.40.0,<1",
               # the task view tools' fixed file names and the newest
               # release's floor
               "board.svg", "handoff/board.svg", "flow.svg",
               "handoff/flow.svg",
               "sieve-notes>=0.46.0,<1",
               # the memory tools' drawn file names and the newest
               # release's floors
               "handoff/memory-flow.svg", "memory-flow.svg",
               "memory-timeline.svg", "handoff/memory-timeline.svg",
               "sieve-notes>=0.47.0,<1", "sieve-recall>=0.7.0,<1",
               # the search tools' reply keys and the newest release's
               # floors
               "memory_find", "memory_where", "memory_changes",
               "handoff/gantt.svg", "gantt.svg", "timeline.svg",
               "handoff/timeline.svg", "gantt_none", "timeline_none",
               "sieve-notes>=0.49.0,<1", "sieve-recall>=0.10.0,<1",
               # the task tools' due counts and the newest release's
               # floor
               "tasks_total", "tasks_open", "tasks_done", "tasks_other",
               "due_open", "due_done", "due_other", "bad_due",
               "notes_with_tasks",
               "sieve-notes>=0.41.0,<1",
               # the generated listing's own paths, which the README
               # and the CHANGELOG link
               "docs/tools.md", "docs/tools.ja.md"}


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


def _probe_words() -> set:
    """The closed words of the probe engine, read from the installed
    package (the engine's own constants, no copy here)."""
    import sieve_probe.engine as probe_engine
    import sieve_probe.cli as probe_cli
    words = set()
    for name in ("WITHIN", "BEYOND", "NEAREST_DECLARED", "NEAREST_OTHER",
                 "TOO_FEW", "MEASURED", "DECLARED_SEPARATED",
                 "CONFUSABLE", "OTHER_SEPARATED"):
        words.add(getattr(probe_engine, name))
    for name in ("DECLARED_NOT_IN_REFERENCES", "MISSING_REFERENCE",
                 "DUPLICATE_REFERENCE_NAME", "INVALID_THRESHOLD"):
        words.add(getattr(probe_cli, name))
    return words


def _registry_of(unpacked: Path) -> dict:
    # the shipped registry: the established tools plus the memory
    # tools the wheel carries for the --memory-db starts
    code = ("import json, sieve_mcp_server.protocol as p;"
            "from sieve_mcp_server.memory import MEMORY_TOOL_DEFS;"
            "print(json.dumps({"
            "'names': [t['name'] for t in p.TOOL_DEFS + MEMORY_TOOL_DEFS],"
            "'schemas': dict(p._TOOL_SCHEMAS, **{d['name']: "
            "d['inputSchema'] for d in MEMORY_TOOL_DEFS})}))")
    env = dict(os.environ, PYTHONPATH=str(unpacked), PYTHONUTF8="1")
    proc = subprocess.run([sys.executable, "-c", code], env=env,
                          capture_output=True, timeout=120)
    if proc.returncode != 0:
        raise AssertionError(
            f"_registry_of failed ({proc.returncode}): "
            f"{proc.stderr.decode('utf-8', errors='replace')}"
        )
    out = proc.stdout.decode("utf-8")
    return json.loads(out)


def _live_reply_keys(tmp: Path) -> set:
    root = tmp / "vault-root"
    root.mkdir()
    build_vault_fixture(root)
    build_submissions_fixture(root)
    build_probe_fixture(root)
    build_footnotes_fixture(root)
    build_paper_fixture(root)
    build_version_fixture(root)
    # the page tools ride their own sample: one blank two-page PDF and
    # one pdf-shaped broken file (the refusal walks answer without the
    # OS recognition, so the keys stay the same on every system)
    (root / "sample.pdf").write_bytes(_pdf_bytes([100, 110]))
    (root / "broken.pdf").write_bytes(b"this is not a pdf\n")
    # the mask and the verify sample: the rule folder, the small table
    # and the two configs (one matching, one naming an absent column)
    (root / "mf").mkdir()
    (root / "mf" / "a.txt").write_text("鈴木一郎です。090-1234-5678 まで。\n",
                                       encoding="utf-8")
    (root / "mv").mkdir()
    (root / "mv" / "people.csv").write_text(
        "group,flag\na,甲\na,乙\nb,甲\nb,乙\n", encoding="utf-8")
    (root / "mv" / "crowd.json").write_text(
        '{"k": 2, "columns": {"group": {"role": "qi", '
        '"type": "exact"}, "flag": {"role": "sensitive"}}}',
        encoding="utf-8")
    (root / "mv" / "crowd-mismatch.json").write_text(
        '{"k": 2, "columns": {"group": {"role": "qi", '
        '"type": "exact"}, "flag": {"role": "sensitive"}, '
        '"age": {"role": "qi", "type": "exact"}}}',
        encoding="utf-8")
    out = tmp / "vault-out"
    out.mkdir()
    layer = layer_for(root, out)
    keys = set()
    probe_refs = [{"name": "A", "path": "probe/refA.json"},
                  {"name": "B", "path": "probe/refB.json"}]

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
    walk(layer.call("probe_observe",
                    {"analysis": "compare",
                     "observations": ["probe/obs.json"],
                     "references": probe_refs, "declare": "A",
                     "min_samples": 5, "min_cells": 2, "top": 2}))
    walk(layer.call("probe_observe",
                    {"analysis": "stability",
                     "observations": ["probe/obs2.json"],
                     "min_samples": 5, "min_cells": 2}))
    walk(layer.call("probe_observe",
                    {"analysis": "coverage",
                     "observations": ["probe/obs2.json"],
                     "references": probe_refs}))
    walk(layer.call("probe_observe",
                    {"analysis": "series",
                     "observations": ["probe/obs.json",
                                      "probe/obs2.json"],
                     "references": probe_refs, "declare": "A",
                     "gaps": True}))
    walk(layer.call("export_notes", {"path": "fx/fn.md",
                                     "format": "html",
                                     "footnotes": "render"}))
    walk(layer.call("export_notes", {"path": "fx", "format": "epub",
                                     "footnotes": "render"}))
    walk(layer.call("export_notes", {"path": "fx/fn.md",
                                     "format": "slides",
                                     "footnotes": "render"}))
    walk(layer.call("export_notes", {"path": "pv/paper.md",
                                     "format": "html", "theme": "print",
                                     "paper": "a4",
                                     "orientation": "landscape"}))
    walk(layer.call("export_notes", {"path": "pv/code.md",
                                     "format": "slides",
                                     "highlight": "syntax"}))
    walk(layer.call("export_notes", {"path": "pv", "format": "epub",
                                     "author": "著者名",
                                     "description": "説明",
                                     "cover": "figures/cover.png"}))
    walk(layer.call("export_notes", {"path": "pv/paper.md",
                                     "format": "html",
                                     "margin": "wide"}))
    walk(layer.call("export_notes", {"path": "pv", "format": "epub",
                                     "author": "著者名",
                                     "description": "説明",
                                     "cover": "figures/cover.png",
                                     "publisher": "出版者",
                                     "rights": "権利"}))
    walk(layer.call("rearrange_pdf",
                    {"operation": "split", "path": "sample.pdf",
                     "pages": "1-2"}))
    walk(layer.call("rearrange_pdf",
                    {"operation": "rotate", "path": "sample.pdf",
                     "pages": "1", "angle": 90}))
    walk(layer.call("rearrange_pdf",
                    {"operation": "split", "path": "sample.pdf",
                     "pages": "2-1"}))
    walk(layer.call("rearrange_pdf",
                    {"operation": "split", "path": "broken.pdf",
                     "pages": "1"}))
    # the ocr walks ride the input refusals, which answer without the
    # OS recognition on every system (the same reply shape the other
    # refusals answer)
    walk(layer.call("ocr_pages", {"path": "broken.pdf",
                                  "pages": "1"}))
    walk(layer.call("mask_folder",
                    {"path": "mf", "rules": ["鈴木一郎:same-value"]}))
    walk(layer.call("mask_folder",
                    {"path": "office", "rules": [],
                     "keep_comments": True, "keep_properties": True}))
    walk(layer.call("diff_versions",
                    {"old": "compare/v1.md", "new": "compare/v2.md",
                     "lang": "ja"}))
    walk(layer.call("diff_versions",
                    {"old": "compare/v1.md", "new": "compare/v2.md",
                     "lang": "ja", "review": "review.json"}))
    walk(layer.call("diff_versions",
                    {"old": "compare", "new": "compare",
                     "lang": "auto"}))
    walk(layer.call("link_tables",
                    {"public": "public.csv", "external": "external.csv",
                     "config": "config.json", "columns": ["age", "zip"]}))
    walk(layer.call("link_tables",
                    {"public": "public.csv", "external": "external.csv",
                     "config": "config.json",
                     "columns": ["age=age"]}))
    walk(layer.call("list_properties", {"path": "props"}))
    walk(layer.call("list_properties", {"path": "props",
                                        "with_values": True, "top": 5}))
    walk(layer.call("observe_properties",
                    {"path": "props", "schema": "props/properties.json"}))
    walk(layer.call("observe_properties", {"path": "props"}))
    walk(layer.call("edit_properties",
                    {"path": "props", "notes": ["n1.md"],
                     "ops": PROPS_OPS_LIST}))
    walk(layer.call("edit_properties",
                    {"path": "props",
                     "ops": [{"op": "list_add", "key": "tags",
                              "value": "c"}]}))
    # the diagram tools ride their own sample: one chart fence, one
    # state-diagram fence and one math note
    dg = root / "dg"
    dg.mkdir()
    (dg / "plan.md").write_text(
        "```chart\ntype: bar\nlabels: [a, b]\nvalues: [1, 2]\n```\n\n"
        "```mermaid\nstateDiagram-v2\n[*] --> Idle\nIdle --> [*]\n```\n",
        encoding="utf-8")
    (dg / "broken.md").write_text(
        "```mermaid\ngantt\ndateFormat YYYY-MM-DD\n"
        "Task :2026-13-40, 5d\n```\n", encoding="utf-8")
    (dg / "shapes.md").write_text(
        "```mermaid\nsequenceDiagram\nparticipant A\n"
        "participant B\nA->>B: hello\nB->>A: hi\n```\n\n"
        "```mermaid\nmindmap\nroot(計画)\n  保存\n  出力\n```\n\n"
        "```mermaid\ntimeline\ntitle 歴史\n2020 : 事件A\n"
        "2021 : 事件B\n```\n", encoding="utf-8")
    (dg / "math.md").write_text(
        "Inline $\\frac{a}{b}$ and $\\foo{x}$ here.\n\n$$\n"
        "\\textcolor{red}{x}\n$$\n", encoding="utf-8")
    walk(layer.call("list_diagrams", {"path": "dg"}))
    walk(layer.call("list_diagrams", {"path": "dg/plan.md"}))
    walk(layer.call("render_diagram", {"path": "dg/plan.md"}))
    walk(layer.call("render_diagram", {"path": "dg/plan.md",
                                       "block": 2}))
    walk(layer.call("render_diagram", {"path": "dg/broken.md"}))
    walk(layer.call("render_diagram", {"path": "dg/plan.md",
                                       "lang": "en", "name": "dg-run"}))
    walk(layer.call("render_diagram", {"path": "dg/shapes.md"}))
    walk(layer.call("render_diagram", {"path": "dg/shapes.md",
                                       "block": 2}))
    walk(layer.call("render_diagram", {"path": "dg/shapes.md",
                                       "block": 3}))
    walk(layer.call("list_diagrams", {"path": "dg/shapes.md"}))
    walk(layer.call("observe_vault", {"path": "dg",
                                      "checks": ["math"]}))
    walk(layer.call("export_notes", {"path": "dg", "format": "html",
                                     "diagrams": True}))
    # the canvas tools ride their own sample: the two-node canvas the
    # vault carries, and the canvas whose text no JSON reads
    cv = root / "cv"
    (cv / ".sieve-notes").mkdir(parents=True)
    (cv / "a.md").write_text("# A\n", encoding="utf-8")
    (cv / "c.canvas").write_text(
        '{"nodes":[{"id":"n1","type":"text","text":"t","x":0,"y":0,'
        '"width":240,"height":100},{"id":"n2","type":"file",'
        '"file":"a.md","x":320,"y":0,"width":240,"height":100}],'
        '"edges":[]}', encoding="utf-8")
    (cv / "broken.canvas").write_text("{", encoding="utf-8")
    walk(layer.call("list_canvases", {"path": "cv"}))
    walk(layer.call("render_canvas", {"path": "cv/c.canvas"}))
    walk(layer.call("render_canvas", {"path": "cv/c.canvas",
                                      "lang": "en", "name": "cv-run"}))
    walk(layer.call("render_canvas", {"path": "cv/broken.canvas"}))
    walk(layer.call("observe_vault", {"path": "cv",
                                      "checks": ["canvas"]}))
    # the four definition tools ride their own sample: the saved
    # searches, the saved views, the run and the export (the broken
    # view's ok: false reply rides too)
    build_search_view_fixture(root)
    walk(layer.call("list_searches", {"path": "sv", "counts": True}))
    walk(layer.call("list_searches", {"path": "sv"}))
    walk(layer.call("run_search", {"path": "sv", "name": "下書き"}))
    walk(layer.call("run_search", {"path": "sv", "name": "下書き",
                                   "top": 1}))
    walk(layer.call("list_views", {"path": "sv", "counts": True}))
    walk(layer.call("list_views", {"path": "sv"}))
    walk(layer.call("export_view", {"path": "sv", "name": "一覧",
                                    "format": "csv"}))
    walk(layer.call("export_view", {"path": "sv", "name": "一覧",
                                    "format": "html", "lang": "en"}))
    walk(layer.call("export_view", {"path": "sv", "name": "誤り",
                                    "format": "csv"}))
    walk(layer.call("observe_vault", {"path": "sv",
                                      "checks": ["searches", "views"]}))
    walk(layer.call("pack_handoff", {"path": "sv", "roots": ["a.md"],
                                     "search": "下書き"}))
    walk(layer.call("edit_properties",
                    {"path": "sv", "search": "下書き",
                     "ops": [{"op": "set", "key": "status",
                              "type": "string", "value": "x"}]}))
    # the calendar tools ride their own sample: the four dated notes
    # the month grid counts, and the calendar export's date pages
    cal = root / "cal"
    cal.mkdir()
    (cal / "a.md").write_text("---\ndate: 2026-12-03\n---\n\n# A\n",
                              encoding="utf-8")
    (cal / "b.md").write_text("---\ndate: 2026-12-03\n---\n\n# B\n",
                              encoding="utf-8")
    (cal / "c.md").write_text("---\ndate: 2026-11-30\n---\n\n# C\n",
                              encoding="utf-8")
    (cal / "d.md").write_text("# D\n", encoding="utf-8")
    walk(layer.call("render_calendar", {"path": "cal",
                                        "month": "2026-12"}))
    walk(layer.call("render_calendar", {"path": "cal", "month": "2026-11",
                                        "week_start": "sun"}))
    walk(layer.call("render_calendar", {"path": "cal", "month": "2026-12",
                                        "lang": "en", "name": "cal-run"}))
    walk(layer.call("export_notes", {"path": "cal", "format": "html",
                                     "date_pages": True,
                                     "calendar": True}))
    # the task tools ride their own sample: the seven task lines the
    # design values ride, the dated note beside them
    tk = root / "tk"
    tk.mkdir()
    (tk / "p.md").write_text(
        "# p\n\n"
        "- [ ] 設計 #todo 📅 2026-12-30\n"
        "- [x] 実装 ✅ 2026-12-20\n"
        "- [ ] 検収 due:: 2026-12-31\n"
        "- [-] 中止\n"
        "- [/] 進行中\n"
        "- [x] 提出 📅 2026-12-30\n"
        "- [ ] 無効 📅 2026-02-30\n", encoding="utf-8")
    (tk / "q.md").write_text(
        "---\ndate: 2026-12-30\n---\n\n# Q\n", encoding="utf-8")
    walk(layer.call("count_tasks", {"path": "tk"}))
    walk(layer.call("count_tasks", {"path": "tk",
                                    "due_month": "2026-12"}))
    walk(layer.call("render_calendar", {"path": "tk", "month": "2026-12",
                                        "tasks": True}))
    walk(layer.call("export_notes", {"path": "tk", "format": "html",
                                     "date_pages": True, "calendar": True,
                                     "calendar_tasks": True}))
    # the task view tools ride the same sample: the board and the flow
    # draw the engine's own bytes, and the taskless calendar folder
    # answers the engine's own words
    walk(layer.call("render_task_board", {"path": "tk"}))
    walk(layer.call("render_task_board", {"path": "tk", "lang": "en",
                                          "name": "board-run"}))
    walk(layer.call("render_task_flow", {"path": "tk"}))
    walk(layer.call("render_task_flow", {"path": "tk", "lang": "ja",
                                         "name": "flow-run"}))

    def walk_refusal(call):
        # the refusals ride the raised closed word with the engine's
        # own sentence: the payload the protocol layer builds carries
        # the four frame keys beside it
        try:
            call()
        except Exception:
            keys.update(("code", "detail", "message", "ok"))

    walk_refusal(lambda: layer.call(
        "mask_folder", {"path": "mf", "rules": ["foo"], "name": "mf-run"}))
    walk(layer.call("verify_anonymization",
                    {"path": "mv/people.csv", "config": "mv/crowd.json"}))
    walk(layer.call("verify_anonymization",
                    {"path": "mv/people.csv", "config": "mv/crowd.json",
                     "k": 3}))
    walk_refusal(lambda: layer.call(
        "verify_anonymization",
        {"path": "mv/people.csv", "config": "mv/crowd-mismatch.json"}))
    walk_refusal(lambda: layer.call(
        "verify_anonymization",
        {"path": "mf/a.txt", "config": "mv/crowd.json"}))
    walk_refusal(lambda: layer.call(
        "diff_versions",
        {"old": "compare/v1.md", "new": "compare/v2.md",
         "lang": "guess"}))
    walk_refusal(lambda: layer.call(
        "diff_versions",
        {"old": "missing.md", "new": "compare/v2.md"}))
    walk_refusal(lambda: layer.call(
        "link_tables",
        {"public": "public.csv", "external": "external.csv",
         "config": "config-bad.json", "columns": ["age"]}))
    walk_refusal(lambda: layer.call(
        "observe_properties",
        {"path": "props", "schema": "props/properties-bad.json"}))
    walk_refusal(lambda: layer.call(
        "edit_properties",
        {"path": "props", "notes": ["missing.md"],
         "ops": [{"op": "list_add", "key": "tags",
                  "value": "c"}]}))
    # the diagram refusals: the missing path, the missing block (the
    # engine's own word rides the detail field) and the language word
    walk_refusal(lambda: layer.call(
        "render_diagram", {"path": "dg/missing.md"}))
    walk_refusal(lambda: layer.call(
        "render_diagram", {"path": "dg/plan.md", "block": 9}))
    walk_refusal(lambda: layer.call(
        "render_diagram", {"path": "dg/plan.md", "lang": "fr"}))
    # the task view refusals: the taskless folder answers the engine's
    # own words
    walk_refusal(lambda: layer.call(
        "render_task_board", {"path": "cal"}))
    walk_refusal(lambda: layer.call(
        "render_task_flow", {"path": "cal"}))
    # the definition refusals: the missing name and the broken search
    # (the fixed detail words), the missing folders and the cap above
    # the argument's own maximum
    walk_refusal(lambda: layer.call(
        "run_search", {"path": "sv", "name": "ない"}))
    walk_refusal(lambda: layer.call(
        "run_search", {"path": "sv", "name": "誤り"}))
    walk_refusal(lambda: layer.call(
        "run_search", {"path": "sv", "name": "下書き",
                       "top": 1001}))
    walk_refusal(lambda: layer.call(
        "export_view", {"path": "sv", "name": "ない",
                        "format": "csv"}))
    walk_refusal(lambda: layer.call(
        "export_view", {"path": "sv", "name": "一覧",
                        "format": "tsv"}))
    walk_refusal(lambda: layer.call(
        "list_searches", {"path": "missing"}))
    walk_refusal(lambda: layer.call(
        "list_views", {"path": "missing"}))
    walk_refusal(lambda: layer.call(
        "pack_handoff", {"path": "sv", "roots": ["a.md"],
                         "search": "誤り"}))
    return keys


def _pdf_bytes(page_widths, height=100) -> bytes:
    """A minimal blank-page PDF: one page per written width (points),
    no dates, no document id."""
    bodies = []
    count = len(page_widths)
    kids = " ".join("%d 0 R" % i for i in range(3, 3 + count))
    bodies.append("<< /Type /Catalog /Pages 2 0 R >>")
    bodies.append("<< /Type /Pages /Kids [%s] /Count %d >>"
                  % (kids, count))
    for width in page_widths:
        bodies.append("<< /Type /Page /Parent 2 0 R"
                      " /MediaBox [0 0 %d %d] /Resources << >> >>"
                      % (width, height))
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, body in enumerate(bodies, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % index + body.encode("ascii") + b"\nendobj\n"
    xref_at = len(out)
    out += b"xref\n0 %d\n" % (count + 3)
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += (b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n"
            b"%%%%EOF\n" % (count + 3, xref_at))
    return bytes(out)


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
    import sieve_lens
    import sieve_notes
    import sieve_referee
    import sieve_tray
    import sieve_tray_ocr
    import sieve_tray_pdf
    from sieve_mcp_server.errors import MESSAGES
    unpacked = _unpacked_wheel(tmp_path)
    registry = _registry_of(unpacked)
    # the sdist answers the same registry the wheel answers: the two
    # artifacts carry the same package sources
    sdist_registry = _registry_of(_unpacked_sdist(tmp_path))
    assert sdist_registry["names"] == registry["names"]
    assert sdist_registry["schemas"] == registry["schemas"]
    # the registry's tail carries the eleven memory tools after the
    # schedule render, the two task view tools, the counts tool, the
    # calendar render, the graph render and the four definition tools,
    # the additions before them stay in their own order
    assert registry["names"][-21:-17] == ["list_searches", "run_search",
                                          "list_views", "export_view"]
    assert registry["names"][-17] == "render_graph"
    assert registry["names"][-16] == "render_calendar"
    assert registry["names"][-15] == "count_tasks"
    from sieve_mcp_server.memory import MEMORY_TOOL_NAMES
    assert registry["names"][-11:] == list(MEMORY_TOOL_NAMES)
    assert registry["names"][-23:-21] == ["list_canvases",
                                          "render_canvas"]
    assert registry["names"][-25:-23] == ["list_diagrams",
                                          "render_diagram"]
    assert registry["names"][-30:-25] == ["diff_versions",
                                          "link_tables",
                                          "list_properties",
                                          "observe_properties",
                                          "edit_properties"]
    assert registry["names"][-34:-32] == list(PAGE_TOOLS)
    assert registry["names"][:-34][-7:] == list(NEW_TOOLS[:7])
    assert registry["names"][-15:-12] == ["count_tasks",
                                          "render_task_board",
                                          "render_task_flow"]
    assert registry["names"][-12] == "render_task_schedule"
    schemas = registry["schemas"]
    live_keys = _live_reply_keys(tmp_path)
    engine_words = set(sieve_notes.DIAGNOSE_CHECKS) \
        | set(sieve_notes.EXPORT_THEMES) \
        | set(sieve_notes.EXPORT_SITE_EMBEDS) \
        | set(sieve_notes.EXPORT_SLIDES_SPEAKER_NOTES) \
        | set(sieve_notes.EXPORT_FOOTNOTES) \
        | set(sieve_notes.EXPORT_HIGHLIGHT) \
        | set(sieve_notes.EXPORT_PAPER) \
        | set(sieve_notes.EXPORT_ORIENTATION) \
        | set(sieve_notes.EXPORT_MARGIN) \
        | set(getattr(sieve_notes, "GRAPH_VIEWS", ())) \
        | set(getattr(sieve_notes, "CANVAS_ERROR_WORDS", ())) \
        | set(getattr(sieve_notes, "CANVAS_NOTICE_WORDS", ())) \
        | set(getattr(sieve_notes, "CANVAS_FINDING_KINDS", ())) \
        | set(sieve_notes.PROP_OPS) \
        | set(sieve_notes.PROP_TYPES) \
        | set(sieve_notes.PROP_REJECTS) \
        | set(sieve_notes.PROP_FINDING_KINDS) \
        | set(sieve_notes.PROP_DEF_ERROR_REASONS) \
        | set(getattr(sieve_notes, "VIEW_COLUMN_FORMS", ())) \
        | set(getattr(sieve_notes, "VIEW_ERROR_WORDS", ())) \
        | set(getattr(sieve_notes, "SEARCH_FINDING_KINDS", ())) \
        | set(getattr(sieve_notes, "VIEW_FINDING_KINDS", ())) \
        | set(getattr(sieve_notes, "VIEW_EXPORT_FORMATS", ())) \
        | set(getattr(sieve_notes, "CALENDAR_WEEK_STARTS", ())) \
        | set(getattr(sieve_notes, "CALENDAR_LANGS", ())) \
        | set(getattr(sieve_notes, "CALENDAR_ERROR_WORDS", ())) \
        | set(getattr(sieve_notes, "KANBAN_ERROR_WORDS", ())) \
        | set(getattr(sieve_notes, "SANKEY_ERROR_WORDS", ())) \
        | set(getattr(sieve_notes, "XYCHART_ERROR_WORDS", ())) \
        | _probe_words() \
        | set(sieve_tray_pdf.ERROR_WORDS) \
        | set(sieve_tray_ocr.RESULT_WORDS) \
        | set(sieve_tray_ocr.ROUTE_WORDS) \
        | set(sieve_lens.OFFICE_EVIDENCE_KINDS) \
        | set(sieve_referee.diff_engine.ALL_TAGS) \
        | {str(angle) for angle in sieve_tray_pdf.ANGLE_CHOICES}
    engine_named = {name for name in (
        "index_vault", "diagnose_vault", "export_html", "export_epub",
        "export_slides", "export_vault", "tags_vault",
        "attachments_vault", "graph_vault", "EXPORT_THEMES",
        "EXPORT_SITE_EMBEDS", "DIAGNOSE_CHECKS",
        "EXPORT_SLIDES_SPEAKER_NOTES", "GRAPH_VIEWS",
        "EXPORT_FOOTNOTES", "EXPORT_HIGHLIGHT", "EXPORT_PAPER",
        "EXPORT_ORIENTATION", "EXPORT_MARGIN", "run_cohort",
        "props_inventory_vault", "props_apply_vault",
        "load_properties_definition", "PROPERTIES_DEFINITION_RELPATH",
        "mask_folder_run", "mask_folder_rows", "crowd_verify",
        "crowd_parse_config", "crowd_read_table",
        "read_searches", "searches_vault", "run_search",
        "read_views", "views_vault", "export_view")
        if getattr(sieve_notes, name, None) is not None
        or getattr(sieve_tray, name, None) is not None}
    text = _section_text(tmp_path)
    tokens = set(re.findall(r"`([^`]+)`", text))
    # 0.21.0: the year calendar and the memory additions name their
    # own tokens - the tokens ride the docs' own spellings
    KNOWN_NEW_TOKENS = {"History", "履歴", "handoff/memory",
                        "sieve-notes>=0.45.0,<1",
                        "sieve-recall>=0.5.0,<1", "tools/list",
                        # 0.22.0: the XY chart names its fence header,
                        # the word the engine's own subset rides
                        "xychart-beta"}
    # the previous release's section keeps naming its additions
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    changelog_tokens = set(re.findall(r"`([^`]+)`", changelog))
    # the 0.21.0 section keeps naming its additions
    assert {"render_calendar", "year", "resume_session", "history",
            "memory_doctor", "export_memory", "handoff/memory",
            "include_proposed", "sieve-notes>=0.45.0,<1",
            "sieve-recall>=0.5.0,<1"} <= changelog_tokens
    # the 0.22.0 section keeps naming its additions
    assert {"render_task_board", "render_task_flow", "handoff/board.svg",
            "handoff/flow.svg", "kanban_none",
            "sankey_none", "xychart-beta",
            "sieve-notes>=0.46.0,<1"} <= changelog_tokens
    # the 0.23.0 section keeps naming its additions
    assert {"memory_overview", "render_memory_diagram",
            "handoff/memory-flow.svg", "memory-timeline.svg",
            "sieve-notes>=0.47.0,<1",
            "sieve-recall>=0.7.0,<1"} <= changelog_tokens
    # the 0.24.0 section keeps naming its additions
    assert {"memory_find", "memory_where", "memory_changes",
            "render_task_schedule", "handoff/gantt.svg",
            "sieve-notes>=0.49.0,<1",
            "sieve-recall>=0.10.0,<1"} <= changelog_tokens
    # the calendar's drawn file name rode an earlier section
    assert "handoff/calendar.svg" in changelog_tokens
    # the 0.20.0 section keeps naming its additions
    assert {"--memory-db", "remember_decision", "recall_decisions",
            "save_checkpoint", "resume_session", ".mcpb",
            "--print-config", "sieve-recall>=0.2.0,<1",
            "--self-check"} <= changelog_tokens
    assert {"list_canvases", "render_canvas", "handoff/canvas.svg",
            ".canvas", "sieve-notes>=0.35.0,<1",
            "render_graph", "handoff/graph.svg", ".docx", ".odt",
            "skipped", "html_path", "html",
            "sieve-notes>=0.37.0,<1",
            "sieve-referee>=1.8.0,<2",
            "backlinks", "local_graph", "local_depth",
            "graph_page", "graph_color", "graph.html",
            "sieve-notes>=0.39.0,<1",
            "render_calendar", "handoff/calendar.svg",
            "week_start", "sieve-notes>=0.40.0,<1"} <= changelog_tokens
    # the other way around: the chapters of the docs name every
    # argument the shipped schemas carry for the new tools
    for name in NEW_TOOLS:
        for arg in schemas[name]["properties"]:
            assert arg in tokens, (name, arg)
    unknown = []
    for token in sorted(tokens):
        # the docs may spell a key with its value (`truncated: true`)
        token = token.replace(": true", "")
        if (token in KNOWN_NEW_TOKENS
                or token in registry["names"]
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

"""The thirty-nine tool handlers.

Every handler takes the arguments object, returns the response payload
(a plain dict - the protocol layer sends it as ``structuredContent`` and
as the same JSON text in ``content``).  The vocabulary of every reply is
closed: status words and reason words from the Tray engines, the eight
error words, counts, checksums, digests and relative POSIX paths.  The
hidden text itself, the metadata values, the absolute paths and the
free strings of the input files never enter a reply - a final guard
scans every payload for the roots' and the output folder's absolute
paths and fails closed.  The two measurement tools of the 0.2.0 round
answer with numbers and digests alone: no heading, no keyword and no
body text rides their replies.  The two vault tools of the 0.4.0 round
ride the same rule: the observation carries numbers, words and relative
paths, the export carries the engine's return values and the handoff
file names alone.  The three map tools of the 0.5.0 round answer with
the engine's own numbers, words and relative paths alone: the tag and
attachment shapes rebuild every row to the closed keys, the graph
carries neither the node nor the edge lists nor the rendered figure,
and the tag names ride as they are in every mode.  The cohort tool of
the 0.6.0 round answers with the receipt's summary, the pair rows
rebuilt to the closed keys, the digest and the handoff file names
alone: the body text and the excerpts stay out, and the human report
lands in the run's local/ folder, which no readable tool opens.  The
distribution observation of the 0.7.0 round rides the probe CLI in
this process with both standard-output layers swapped away: the reply
carries the engine's own distances, noise, margin, ranks and room
numbers, the input file names with their checksums, and the engine's
error words alone - the answer strings never leave the engine.  The
two page tools of the 0.10.0 round call the Tray's pdf page and the
Tray's OCR page and carry the engines' own rows and refusal words:
the page operations write the outputs under a run folder's handoff/,
and the recognized text stays in the handoff files alone.  The five
tools of the 0.12.0 round keep the rule: the version comparison
writes the engine's sentence-bearing JSON into the run's handoff/
alone and the reply carries the counts and the tag words, the table
match carries the bucket counts and the column names with no cell
value, the two property readings carry the closed finding words and
the usage numbers, and the property edit writes the engine's own
operation document beside the copies it edits - the copies of the
chosen notes under the run's handoff/, never the originals.  The two
diagram tools of the 0.13.0 round keep the rule: the diagram listing
carries the fence lines, the closed kind words and the per-kind
counts alone, and the render writes the drawn SVG into the run's
handoff/ and answers the engine's own count items and the {kind,
line} rows - the labels and the code lines stay out of every reply,
and the math findings of the observation name the engine's own
cannot-render words or the one `other` word.  The four tools of the
0.14.0 round keep the rule: the two listing tools carry the saved
searches and the saved views as the names, the counts and the closed
reason words alone - a predicate text, a description text and a cell
value never enter a reply - the saved-search run answers the matched
relative paths beside the whole count, the view export writes the
table into the run's handoff/ under the engine's own fixed name and
answers the counts and the file size alone, and the cell values
become readable through the read tool alone.
"""

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

import sieve_notes
import sieve_probe
import sieve_probe.cli
import sieve_tray

from .errors import ToolError
from .isolation import isolated_stdio
from .paths import (Spaces, _finish, _resolve_absolute, _resolve_relative,
                    resolve_any, resolve_data, resolve_out, under_handoff)

# the readable texts of the handoff side: the plain document forms only.
# The JSON receipts carry the run's own recorded paths and stay outside
# the readable set (the tools hand their content to the AI themselves)
READ_SUFFIXES = (".txt", ".md", ".html", ".csv")

# the diagram SVG joins the readable set of the read tool alone: the
# drawn XML text reads back as it is, and the diet and the budget
# pieces stay out of it (they shape prose, not XML)
READ_SVG_SUFFIXES = READ_SUFFIXES + (".svg",)

# the structure tool reads the markdown and the plain text forms only
# (the html and the csv forms carry no block shape it can name)
STRUCTURE_SUFFIXES = (".md", ".txt")

# the section list of the structure reply stops at two hundred entries:
# the reply carries the whole count beside the cut list
SECTION_CAP = 200

# the reply text of the check tool: the character cap the request
# names, the closed word answers above it
REPLY_MAX_CHARS = 200000

# the selection directions of the material pack (the engine's own
# selection words)
PACK_DIRECTIONS = ("out", "in", "both")

# the reply of the vault observation stops at two hundred findings:
# the reply carries the whole counts beside the cut list
OBSERVE_FINDINGS_CAP = 200

# the replies of the map tools stop at two hundred rows per carried
# list: the reply carries the whole totals beside the cut lists
MAP_REPLY_CAP = 200

# the cohort reply stops at two hundred pairs: the receipt's summary
# carries the whole numbers beside the cut list
COHORT_PAIRS_CAP = 200

# the export formats of the export tool (the three engine forms the
# reply names) and the math words (the engine takes them as plain
# strings, the closed pair rides here)
EXPORT_FORMATS = ("html", "epub", "slides")
EXPORT_MATH_WORDS = ("raw", "mathml")

# the export output names the engines fix themselves: they carry no
# original name, so the numbered names leave them as they are
EXPORT_FIXED_OUTPUT_NAMES = ("notes.epub",)

# the languages of the diagram render (the engine's own closed set is
# `ja`/`en`; the omitted word rides the engine's own default, the same
# seat the version comparison's auto rides)
DIAGRAM_LANGS = ("auto", "ja", "en")

# the output file name the diagram render fixes: the drawn SVG lands
# beside the receipts under the run's handoff/ folder
DIAGRAM_OUTPUT_NAME = "diagram.svg"

# the output file names the two task view tools fix: the drawn board
# and flow SVGs land beside the receipts under the run's handoff/
# folder, and the two names ride the listing as one closed pair
BOARD_OUTPUT_NAME = "board.svg"
FLOW_OUTPUT_NAME = "flow.svg"
GANTT_OUTPUT_NAME = "gantt.svg"
TIMELINE_OUTPUT_NAME = "timeline.svg"
TASK_VIEW_TOOL_NAMES = ("render_task_board", "render_task_flow",
                        "render_task_schedule")

# the result headers of the diagram render that never ride the count
# items: the render reply carries them in its own fixed seats (the
# errors and the notices as the {kind, line} rows, the ok as the reply
# word, the exit code as its own key).  Every integer item outside
# these rides the open tail of the count items as it is, under the
# engine's own name
_DIAGRAM_RESULT_HEADERS = frozenset((
    "ok", "errors", "notices", "command", "notes_version",
    "svg", "exit_code", "lang",
))

# the output file name the canvas render fixes: the drawn canvas lands
# in the same seat
CANVAS_OUTPUT_NAME = "canvas.svg"

# the output file name the graph render fixes: the drawn link graph
# lands in the same seat
GRAPH_OUTPUT_NAME = "graph.svg"

# the output file name the calendar render fixes: the drawn month grid
# lands in the same seat
CALENDAR_OUTPUT_NAME = "calendar.svg"

# the one word that bundles every command name outside the engine's
# own cannot-render list: the math findings of the vault observation
# name the engine's words alone, never a name the note wrote
MATH_OTHER_WORD = "other"

# the two definition checks the vault observation accepts beside the
# engine's own diagnose words: the engine carries them as its own
# keyword arguments, no constant names them (the same seat the probe's
# analyses and the pdf operations ride)
VAULT_SEARCH_VIEW_CHECKS = ("searches", "views")

# the languages of the view export (the engine's own closed set is
# `ja`/`en`; the omitted word rides the engine's own default, the same
# seat the diagram render's auto rides)
VIEW_EXPORT_LANGS = ("auto", "ja", "en")

# the export file names the engine fixes per format: the table lands
# under one fixed name in the run's handoff/ folder (the names carry
# no original name, so the numbered names leave them as they are, the
# same seat the epub book rides)
VIEW_EXPORT_FILE_NAMES = {"csv": "view.csv", "md": "view.md",
                          "html": "view.html"}

# the reply cap of the saved-search run: the default two hundred
# paths, the argument's own maximum one thousand - the whole count
# rides beside the cut list, the same seat the map tools ride
RUN_SEARCH_TOP = 200
RUN_SEARCH_TOP_MAX = 1000


def _math_refused_words():
    """The engine's own closed cannot-render words (the commands and
    the environments), read at call time - no copy here."""
    return set(sieve_notes.MATH_REFUSED_COMMANDS) \
        | set(sieve_notes.MATH_REFUSED_ENVS)


def _definition_finding_kinds():
    """The engine's own saved-search and saved-view finding kinds,
    read at call time - no copy here (an engine without the saved
    searches carries none)."""
    return set(getattr(sieve_notes, "SEARCH_FINDING_KINDS", ())) \
        | set(getattr(sieve_notes, "VIEW_FINDING_KINDS", ()))


def _canvas_finding_kinds():
    """The engine's own canvas finding kinds, read at call time - no
    copy here (an engine without the canvas findings carries none)."""
    return set(getattr(sieve_notes, "CANVAS_FINDING_KINDS", ()))


# the analyses of the distribution observation (the closed set the
# probe CLI answers; the engine names no constant for them)
PROBE_ANALYSES = ("compare", "stability", "coverage", "series")

# the probe's own words ride the reply's detail field alone: the
# prefixes its error lines carry
PROBE_FORMAT_PREFIX = "format_error: "
PROBE_USAGE_PREFIX = "usage_error: "

# the page operations of the pdf tool (the words the Tray's pdf page
# rides; the engine names no constant for them, like the probe's
# analyses)
PDF_OPERATIONS = ("split", "merge", "rotate")

# the merged file's name: the engine adds the .pdf suffix when it is
# missing
MERGE_OUTPUT_NAME = "merged"

# the languages of the version comparison (the engine's own closed set;
# the omitted word rides the engine's auto resolution)
DIFF_LANGS = ("auto", "ja", "en")

# the document kinds the version comparison reads (the two text forms
# the Tray's compare page names; the engine itself takes the texts)
DIFF_SUFFIXES = (".txt", ".md")

# the document kinds the version comparison reads as single files
# through the engine's own readers: a folder's walk stays with the two
# text kinds
DIFF_DOC_SUFFIXES = (".docx", ".odt")

# the Office kinds the observation's reply carries (the engine's own
# closed vocabulary, read at call time - no copy here)
def _office_kinds():
    import sieve_lens
    return set(sieve_lens.OFFICE_EVIDENCE_KINDS)


def _office_suffixes():
    """The document kinds whose observation carries the office kinds:
    the suffixes the engine's own kind words name (docx_comment rides
    .docx, xlsx_hidden_sheet rides .xlsx, pptx_note rides .pptx)."""
    return {"." + word.split("_", 1)[0] for word in _office_kinds()}


def _suffix_of(path_str) -> str:
    if not isinstance(path_str, str) or not path_str:
        return ""
    return Path(path_str).suffix.lower()


def _import_lens():
    """The observation engine, read at call time (the same seat the
    canon import rides)."""
    import sieve_lens
    return sieve_lens


def _import_diff_engine():
    """The diff module of the version comparison, read at call time."""
    from sieve_referee import diff_engine
    return diff_engine


def _import_diff_doc_input():
    """The document-input module of the version comparison, read at
    call time: the Word and the ODF readers and the closed word sets
    ride the engine's own vocabulary - no copy here."""
    from sieve_referee import doc_input
    return doc_input


def _import_diff_html():
    """The html report renderer of the version comparison, read at
    call time."""
    from sieve_referee import diff_html
    return diff_html


def _import_crowd_link():
    """The table match module, read at call time (the engine's own
    lazy seat - the run and the plan never pull it in)."""
    from sieve_crowd import link
    return link


class _ObserveOnce:
    """The observe-once seat: the check route's own judge reads the
    observation through this seat, which caches it, so the Office kind
    counts of the same observation ride the reply without a second
    read of the file."""

    def __init__(self, engine, path: Path):
        self._engine = engine
        self._path = str(path)
        self.obs = None

    def observe(self, _path) -> object:
        if self.obs is None:
            self.obs = self._engine.observe(self._path)
        return self.obs


def _import_tray_pdf():
    """The Tray's pdf page module, read at call time (the server also
    starts beside the older engines the byte-match tests pin, so the
    import waits for the two tools that call it)."""
    import sieve_tray_pdf
    return sieve_tray_pdf


def _import_tray_ocr():
    """The Tray's OCR page module, read at call time (the same seat
    the canon import rides)."""
    import sieve_tray_ocr
    return sieve_tray_ocr


def _numbered_mapping(outdir: Path, tool: str, pairs: dict) -> None:
    """The numbered-names mapping (the four-digit form to the original
    relative path): it lands ONLY under the run's local/ folder, never
    under handoff/ - the handoff side carries the numbered files and
    the receipts alone."""
    local = outdir / "local"
    local.mkdir(exist_ok=True)
    doc = {"version": 1, "tool": tool, "names": dict(sorted(pairs.items()))}
    (local / "names.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True)
        + "\n", encoding="utf-8")


def _index_path_of(item: dict):
    """The reply's path field of one receipt item: the receipt's own
    relative path as it is, or the receipt's four-digit index when the
    numbered names ride (the no-paths receipts carry the index and no
    path)."""
    index = item.get("index")
    if isinstance(index, int) and not isinstance(index, bool):
        return "%04d" % index
    return item.get("path")


def _map_numbers(paths) -> dict:
    """The per-reply numbering of the map tools: one counter over the
    sorted paths the reply carries (deterministic, the sorted order),
    the four-digit forms only.  The write-free tools keep no mapping
    table, like the observation."""
    seen = {p for p in paths if isinstance(p, str)}
    return {p: "%04d" % (i + 1) for i, p in enumerate(sorted(seen))}


TOOL_NAMES = (
    "prepare_for_sharing",
    "read_handoff",
    "observe_hidden_text",
    "verify_record",
    "remove_metadata",
    "create_file_list",
    "inspect_token_budget",
    "analyze_handoff_structure",
    "pack_handoff",
    "check_reply",
    "observe_vault",
    "export_notes",
    "list_vault_tags",
    "list_vault_attachments",
    "map_vault_graph",
    "compare_submissions",
    "probe_observe",
    "rearrange_pdf",
    "ocr_pages",
    "mask_folder",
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
)


def _req_str(args, key) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value:
        raise ToolError("invalid_arguments")
    return value


def _opt_str(args, key):
    value = args.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolError("invalid_arguments")
    return value


def _opt_int(args, key):
    value = args.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ToolError("invalid_arguments")
    return value


def _opt_int_min1(args, key):
    """An optional integer of one and above (the booleans never pass)."""
    value = args.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ToolError("invalid_arguments")
    return value


def _opt_bool(args, key):
    value = args.get(key)
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ToolError("invalid_arguments")
    return value


def _opt_str_list(args, key):
    value = args.get(key)
    if value is None:
        return None
    if not isinstance(value, list) or any(
            not isinstance(item, str) for item in value):
        raise ToolError("invalid_arguments")
    return value


def _opt_str_map(args, key):
    value = args.get(key)
    if value is None:
        return None
    if not isinstance(value, dict) or any(
            not isinstance(k, str) or not isinstance(v, str)
            for k, v in value.items()):
        raise ToolError("invalid_arguments")
    return value


def _reject_unknown(args, allowed) -> None:
    for key in args:
        if key not in allowed:
            raise ToolError("invalid_arguments")


def _payload_leaks(value, spaces: Spaces, extra_paths=()) -> bool:
    """True when any string in the payload carries one of the areas'
    absolute paths (raw or POSIX form), or one of the extra paths'
    forms (the memory tools add the database file).  Fail closed."""
    forms = []
    for p in list(spaces.roots) + [spaces.out]:
        forms.append(str(p))
        forms.append(p.as_posix())
    for p in extra_paths:
        forms.append(str(p))
        forms.append(Path(p).as_posix())
    if isinstance(value, str):
        return any(form and form in value for form in forms)
    if isinstance(value, dict):
        return any(_payload_leaks(v, spaces, extra_paths)
                   for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(_payload_leaks(v, spaces, extra_paths) for v in value)
    return False


def _run_engine(fn):
    """One engine run with both standard-output layers swapped away.
    Every failure becomes the closed run_failed word - the engine's own
    exception text never leaves the server."""
    try:
        with isolated_stdio():
            return fn()
    except ToolError:
        raise
    except Exception:  # noqa: BLE001 - the closed word carries it
        raise ToolError("run_failed") from None


def _run_probe(argv):
    """One probe CLI run inside this process, with both standard-output
    layers swapped away: the protocol channel keeps its reserved
    descriptor the whole time, and the CLI's own writes land in the
    sinks (its ``emit`` goes through ``sys.stdout.buffer``, so the
    sink's buffer is the vessel the answer is read back from).
    Returns (exit code, output bytes, error bytes); every failure -
    including the argument parser's own exit - becomes the closed
    run_failed word."""
    try:
        with isolated_stdio() as (out_sink, err_sink):
            code = sieve_probe.cli.main(list(argv))
            return (code, out_sink.buffer.value(),
                    err_sink.buffer.value())
    except (Exception, SystemExit):  # noqa: BLE001 - the closed word
        raise ToolError("run_failed") from None


def _count_folder_files(target: Path, *, exclude_vault: bool) -> int:
    # the Tray walk is the same scan the engines run - the vault
    # folders are pruned by the Gate's ingest flag, never by a local list
    files = sieve_tray._gate_walk(target, exclude_vault_dirs=exclude_vault)
    return len(files)


def _sum_gate_receipt(receipt: dict) -> tuple:
    """The run-level hidden kinds and redaction counts over one gate
    receipt's items - the same join the sharing reply rides."""
    hidden = {}
    red_total = 0
    red_by_mode = {}
    for it in receipt.get("items") or []:
        for word, count in (it.get("removed_invisible") or {}).items():
            hidden[word] = hidden.get(word, 0) + count
        redact = it.get("redact") or {}
        spans = redact.get("spans") or 0
        red_total += int(spans)
        for word, count in (redact.get("by_mode") or {}).items():
            red_by_mode[word] = red_by_mode.get(word, 0) + count
    return hidden, red_total, red_by_mode


class ToolLayer:
    """The six handlers over one validated Spaces object."""

    def __init__(self, spaces: Spaces):
        self.spaces = spaces
        # the numbered names: the replies carry the four-digit forms,
        # the mapping rides each run's local/ folder only
        self.numbered = bool(getattr(spaces, "numbered_names", False))

    def call(self, name, args) -> dict:
        if not isinstance(args, dict):
            raise ToolError("invalid_arguments")
        handlers = {
            "prepare_for_sharing": self.prepare_for_sharing,
            "read_handoff": self.read_handoff,
            "observe_hidden_text": self.observe_hidden_text,
            "verify_record": self.verify_record,
            "remove_metadata": self.remove_metadata,
            "create_file_list": self.create_file_list,
            "inspect_token_budget": self.inspect_token_budget,
            "analyze_handoff_structure": self.analyze_handoff_structure,
            "pack_handoff": self.pack_handoff,
            "check_reply": self.check_reply,
            "observe_vault": self.observe_vault,
            "export_notes": self.export_notes,
            "list_vault_tags": self.list_vault_tags,
            "list_vault_attachments": self.list_vault_attachments,
            "map_vault_graph": self.map_vault_graph,
            "compare_submissions": self.compare_submissions,
            "probe_observe": self.probe_observe,
            "rearrange_pdf": self.rearrange_pdf,
            "ocr_pages": self.ocr_pages,
            "mask_folder": self.mask_folder,
            "verify_anonymization": self.verify_anonymization,
            "diff_versions": self.diff_versions,
            "link_tables": self.link_tables,
            "list_properties": self.list_properties,
            "observe_properties": self.observe_properties,
            "edit_properties": self.edit_properties,
            "list_diagrams": self.list_diagrams,
            "render_diagram": self.render_diagram,
            "list_canvases": self.list_canvases,
            "render_canvas": self.render_canvas,
            "render_graph": self.render_graph,
            "render_calendar": self.render_calendar,
            "count_tasks": self.count_tasks,
            "render_task_board": self.render_task_board,
            "render_task_flow": self.render_task_flow,
            "render_task_schedule": self.render_task_schedule,
            "list_searches": self.list_searches,
            "run_search": self.run_search,
            "list_views": self.list_views,
            "export_view": self.export_view,
        }
        handler = handlers.get(name)
        if handler is None:
            raise ToolError("invalid_arguments")
        payload = handler(args)
        if _payload_leaks(payload, self.spaces):
            raise ToolError("run_failed")
        return payload

    # --- prepare_for_sharing -------------------------------------------

    def prepare_for_sharing(self, args) -> dict:
        _reject_unknown(args, {"path", "name", "same_value"})
        path_arg = _req_str(args, "path")
        name = _opt_str(args, "name")
        same_value = _opt_bool(args, "same_value") or False
        target, rel = resolve_data(path_arg, self.spaces)
        if target.is_dir():
            count = _count_folder_files(target, exclude_vault=True)
        else:
            count = 1
        if count > self.spaces.max_files:
            raise ToolError("too_large")
        outdir = self.spaces.next_output_dir(name)
        redact_mode = "same-value" if same_value else "label"
        # the numbered names ride the Gate's own no-paths mode: the
        # handoff files and the receipt carry the four-digit forms, and
        # the mapping repeats the Gate's sorted walk below
        include_paths = not self.numbered
        if target.is_dir():
            receipt = _run_engine(
                lambda: sieve_tray.run_gate(
                    target, outdir, redact_mode=redact_mode,
                    include_paths=include_paths))
        else:
            if target.stat().st_size > self.spaces.max_file_bytes:
                raise ToolError("too_large")
            # the Gate's ingest is folder-only: a single file rides a
            # scratch staging folder outside the output tree, removed
            # when the run ends
            receipt = _run_engine(lambda: self._gate_one_file(
                target, outdir, redact_mode, include_paths))
        if self.numbered:
            _numbered_mapping(outdir, "prepare_for_sharing",
                              self._gate_pairs(target, rel))
        return self._gate_payload(receipt, outdir)

    @staticmethod
    def _gate_pairs(target: Path, rel: str) -> dict:
        # the same walk and the same sorted order the Gate rides, so
        # the reply's four-digit forms and the receipt's indexes match
        # the original paths one to one
        if target.is_dir():
            rels = sieve_tray._gate_walk(target, exclude_vault_dirs=True)
        else:
            rels = [rel]
        return {"%04d" % (i + 1): walk_rel
                for i, walk_rel in enumerate(rels)}

    @staticmethod
    def _gate_one_file(target: Path, outdir: Path, redact_mode: str,
                       include_paths: bool = True) -> dict:
        with tempfile.TemporaryDirectory(prefix="sieve-mcp-stage-") as td:
            stage = Path(td) / "staging"
            stage.mkdir()
            shutil.copyfile(target, stage / target.name)
            return sieve_tray.run_gate(stage, outdir,
                                       redact_mode=redact_mode,
                                       include_paths=include_paths)

    def _gate_payload(self, receipt: dict, outdir: Path) -> dict:
        out_rel = outdir.name
        items = []
        hidden = {}
        red_total = 0
        red_by_mode = {}
        for it in receipt.get("items") or []:
            entry = {"path": _index_path_of(it), "status": it.get("status")}
            reason = (it.get("not_produced_reason")
                      or it.get("unobserved_reason"))
            if reason:
                entry["reason"] = reason
            # the replacement count of this file: the receipt's own
            # integer and the per-word counts of the modes, joined over
            # the run at the top of the reply - never a replaced value
            redact = it.get("redact") or {}
            spans = redact.get("spans") or 0
            entry["redact_spans"] = int(spans)
            red_total += entry["redact_spans"]
            for word, count in (redact.get("by_mode") or {}).items():
                red_by_mode[word] = red_by_mode.get(word, 0) + count
            items.append(entry)
            for word, count in (it.get("removed_invisible") or {}).items():
                hidden[word] = hidden.get(word, 0) + count
        handoff_files = []
        handoff_dir = outdir / "handoff"
        if handoff_dir.is_dir():
            for p in sorted(handoff_dir.iterdir(), key=lambda q: q.name):
                if p.is_file() and not p.is_symlink():
                    handoff_files.append({
                        "path": "%s/handoff/%s" % (out_rel, p.name),
                        "bytes": p.stat().st_size,
                    })
        return {
            "ok": True,
            "tool": "prepare_for_sharing",
            "output_dir": out_rel,
            "items": items,
            "hidden_kinds": {k: hidden[k] for k in sorted(hidden)},
            "redactions": {
                "total": red_total,
                "by_mode": {k: red_by_mode[k]
                            for k in sorted(red_by_mode)},
            },
            "handoff_files": handoff_files,
            "record_digest": receipt.get("digest"),
        }

    # --- read_handoff ---------------------------------------------------

    def read_handoff(self, args) -> dict:
        _reject_unknown(args, {"path", "offset", "limit", "chunk",
                               "max_tokens", "diet"})
        path_arg = _req_str(args, "path")
        offset = _opt_int(args, "offset")
        limit = _opt_int(args, "limit")
        chunk = _opt_int_min1(args, "chunk")
        max_tokens = _opt_int_min1(args, "max_tokens")
        diet = _opt_bool(args, "diet") or False
        # the pairing rules answer before any file is read: the budget
        # pieces ride the two arguments together, and the pieces and
        # the slice arguments never mix
        if (chunk is None) != (max_tokens is None):
            raise ToolError("invalid_arguments")
        if chunk is not None and (offset is not None or limit is not None):
            raise ToolError("invalid_arguments")
        real, rel, text = self._load_handoff_text(path_arg,
                                                  READ_SVG_SUFFIXES)
        if real.suffix.lower() == ".svg":
            # the drawn diagram reads back as the XML text it is: the
            # diet and the budget pieces shape prose, not XML, so they
            # stay out of the SVG reads (the arguments ride ignored)
            diet = False
            chunk = None
            max_tokens = None
        if real.suffix.lower() == ".csv" and text.startswith("\ufeff"):
            # the byte-order mark rides the csv exports (the engine
            # writes it for the spreadsheet readers): the read hands
            # the text without it - the mark is the file's transport
            # detail, not one of its characters
            text = text[1:]
        if diet:
            # the diet runs over the text in memory only - the file
            # itself stays byte-identical
            text = _run_engine(
                lambda: sieve_notes.diet_text(text)["text"])
        if chunk is not None:
            return self._read_chunk(text, rel, chunk, max_tokens)
        total = len(text)
        if offset is not None and offset > total:
            raise ToolError("invalid_arguments")
        start = offset or 0
        cap = limit if limit else self.spaces.max_read_chars
        cap = min(cap, self.spaces.max_read_chars)
        piece = text[start:start + cap]
        end = start + len(piece)
        next_offset = end if end < total else None
        return {
            "ok": True,
            "tool": "read_handoff",
            "path": rel,
            "content": piece,
            "total_chars": total,
            "next_offset": next_offset,
        }

    def _read_chunk(self, text: str, rel: str, chunk: int,
                    max_tokens: int) -> dict:
        # one budget piece of the real text: a piece larger than the
        # read cap is refused, never cut mid-way (a cut would break the
        # structure the budget split preserves)
        pieces = _run_engine(lambda: sieve_notes.chunks(text, max_tokens))
        if chunk > len(pieces):
            raise ToolError("invalid_arguments")
        piece = pieces[chunk - 1]
        content = piece["text"]
        if len(content) > self.spaces.max_read_chars:
            raise ToolError("invalid_arguments")
        return {
            "ok": True,
            "tool": "read_handoff",
            "path": rel,
            "content": content,
            "total_chars": len(text),
            "next_offset": None,
            "chunk": chunk,
            "chunk_count": len(pieces),
            "chunk_tokens": piece["tokens"],
            "oversize": bool(piece.get("oversize")),
        }

    def _load_handoff_text(self, path_arg: str, suffixes) -> tuple:
        """The shared read path of the handoff-side tools: the handoff
        rule answers first, then the file kind, the suffix set, the
        size cap and the strict UTF-8 decode.  Returns (real, rel,
        text)."""
        real, rel = resolve_out(path_arg, self.spaces, need="either")
        if not under_handoff(rel):
            raise ToolError("read_not_allowed")
        if _lstat_kind_of(real) != "file":
            raise ToolError("not_a_regular_file")
        if real.suffix.lower() not in suffixes:
            raise ToolError("unsupported_type")
        if real.stat().st_size > self.spaces.max_file_bytes:
            raise ToolError("too_large")
        data = real.read_bytes()
        try:
            text = data.decode("utf-8", "strict")
        except UnicodeDecodeError:
            raise ToolError("unsupported_type") from None
        return real, rel, text

    # --- inspect_token_budget --------------------------------------------

    def inspect_token_budget(self, args) -> dict:
        _reject_unknown(args, {"path", "max_tokens"})
        path_arg = _req_str(args, "path")
        max_tokens = _opt_int_min1(args, "max_tokens")
        _real, rel, text = self._load_handoff_text(path_arg, READ_SUFFIXES)
        # the reply rides numbers only: the size, the estimated tokens,
        # the diet effect and (with max_tokens) the chunk plan of the
        # file's own text - no heading, no keyword, no body text
        budget = {}
        if max_tokens is not None:
            pieces = _run_engine(
                lambda: sieve_notes.chunks(text, max_tokens))
            budget["chunks"] = {
                "count": len(pieces),
                "oversize_count": sum(1 for p in pieces
                                      if p.get("oversize")),
                "tokens": [p["tokens"] for p in pieces],
            }
        diet_result = _run_engine(lambda: sieve_notes.diet_text(text))
        budget["diet"] = {
            "applied": {word: count for word, count
                        in sorted((diet_result.get("applied") or {})
                                  .items())},
            "saved_percent": diet_result["saved_percent"],
            "saved_tokens": diet_result["saved_tokens"],
            "tokens": diet_result["after"]["tokens"],
        }
        metrics = _run_engine(lambda: sieve_notes.text_metrics(text))
        budget["metrics"] = {
            "bytes": metrics["bytes"],
            "chars": metrics["chars"],
            "lines": metrics["lines"],
            "tokens": metrics["tokens"],
        }
        budget["ok"] = True
        budget["path"] = rel
        budget["tool"] = "inspect_token_budget"
        return budget

    # --- analyze_handoff_structure ----------------------------------------

    def analyze_handoff_structure(self, args) -> dict:
        _reject_unknown(args, {"path"})
        path_arg = _req_str(args, "path")
        _real, rel, text = self._load_handoff_text(path_arg,
                                                   STRUCTURE_SUFFIXES)
        return _run_engine(lambda: structure_of(text, rel))

    # --- pack_handoff -----------------------------------------------------

    def pack_handoff(self, args) -> dict:
        """The material of a notes selection: the engine packs the
        original notes (read-only), the pack text rides the Gate's own
        strip and masking into a fresh run folder, and the reply carries
        the counts, the token estimates and the digests alone."""
        _reject_unknown(args, {"path", "roots", "hops", "direction",
                               "component", "where", "exclude",
                               "granularity", "template", "asks", "goal",
                               "constraints", "budget_tokens", "diet",
                               "search"})
        path_arg = _req_str(args, "path")
        vault, _vault_rel = resolve_data(path_arg, self.spaces, need="dir")
        roots = self._pack_roots(args, vault)
        options = self._pack_options(args)
        search = _opt_str(args, "search")
        if search is not None:
            # the saved search's predicates ride the where list first
            # (AND, the engine's own combined-condition order): the
            # engine's own reader and its own grammar judge answer
            # before anything runs
            options["where"] = self._saved_search_where(vault, search) \
                + list(options.get("where") or [])
        result = _run_engine(lambda: sieve_notes.pack_vault(
            vault, roots=roots, **options))
        if (not isinstance(result, dict) or result.get("error")
                or not isinstance(result.get("text"), str)):
            raise ToolError("run_failed")
        outdir = self.spaces.next_output_dir()
        return self._pack_payload(result, outdir)

    def _saved_search_where(self, vault: Path, name: str) -> list:
        """The predicates of one saved search (the engine's own reader,
        the exact name): the two fixed detail words answer when the
        definition file does not read cleanly, the name misses or a
        predicate breaks - the reply carries the words, never a
        predicate text."""
        read = _run_engine(lambda: sieve_notes.read_searches(str(vault)))
        if read.get("errors"):
            raise ToolError("invalid_arguments", detail="search_invalid")
        row = next((item for item in read.get("searches") or []
                    if item.get("name") == name), None)
        if row is None:
            raise ToolError("invalid_arguments",
                            detail="name_not_found")
        if sieve_notes._search_where_defect(row["where"]) is not None:
            raise ToolError("invalid_arguments", detail="search_invalid")
        return list(row["where"])

    def _pack_roots(self, args, vault: Path) -> list:
        """Every selection root must be an existing regular file inside
        the vault - the closed words answer before the engine runs."""
        raw = args.get("roots")
        if not isinstance(raw, list) or not raw:
            raise ToolError("invalid_arguments")
        out = []
        for item in raw:
            if not isinstance(item, str) or not item:
                raise ToolError("invalid_arguments")
            real, base, rel = (
                _resolve_relative(item, [vault])
                if not Path(item).is_absolute()
                else _resolve_absolute(item, [vault]))
            _finish(real, base, rel, "file")
            out.append(item)
        return out

    def _pack_options(self, args) -> dict:
        """Only the provided selections ride.  The word sets are the
        engine's own constants, read at call time - no copies here."""
        options = {}
        hops = _opt_int(args, "hops")
        if hops is not None:
            options["hops"] = hops
        direction = _opt_str(args, "direction")
        if direction is not None:
            if direction not in PACK_DIRECTIONS:
                raise ToolError("invalid_arguments")
            options["direction"] = direction
        component = _opt_bool(args, "component")
        if component is not None:
            options["component"] = component
        where = _opt_str_list(args, "where")
        if where is not None:
            options["where"] = where
        exclude = _opt_str_list(args, "exclude")
        if exclude is not None:
            options["exclude"] = exclude
        granularity = _opt_str(args, "granularity")
        if granularity is not None:
            if granularity not in sieve_notes.PACK_GRANULARITIES:
                raise ToolError("invalid_arguments")
            options["default_granularity"] = granularity
        template = _opt_str(args, "template")
        if template is not None:
            if template not in sieve_notes.PACK_TEMPLATE_NAMES:
                raise ToolError("invalid_arguments")
            options["template"] = template
        asks = _opt_str_map(args, "asks")
        if asks is not None:
            options["values"] = asks
        goal = _opt_str(args, "goal")
        if goal is not None:
            options["goal"] = goal
        constraints = _opt_str(args, "constraints")
        if constraints is not None:
            options["constraints"] = constraints
        budget = _opt_int_min1(args, "budget_tokens")
        if budget is not None:
            options["budget_tokens"] = budget
        diet = _opt_bool(args, "diet")
        if diet is not None:
            options["diet"] = diet
        return options

    def _pack_payload(self, result: dict, outdir: Path) -> dict:
        text = result["text"]
        engine_parts = result.get("parts") or []
        receipt_obj = result.get("receipt") or {}
        if engine_parts:
            pieces = [(p["text"], int(p["tokens"]))
                      for p in engine_parts]
        else:
            tokens = (receipt_obj.get("output") or {}).get("tokens")
            if isinstance(tokens, bool) or not isinstance(tokens, int):
                tokens = sieve_notes.estimate_tokens(text)
            pieces = [(text, tokens)]
        names = (["pack.md"] if len(pieces) == 1
                 else ["pack-%02d.md" % (i + 1)
                       for i in range(len(pieces))])
        out_rel = outdir.name
        handoff = outdir / "handoff"
        handoff.mkdir()
        local = outdir / "local"
        local.mkdir()
        with tempfile.TemporaryDirectory(prefix="sieve-mcp-pack-") as td:
            stage = Path(td) / "stage"
            stage.mkdir()
            for name, (piece, _tokens) in zip(names, pieces):
                (stage / name).write_text(piece, encoding="utf-8",
                                          newline="")
            gate_out = Path(td) / "gate"
            gate_out.mkdir()
            gate_receipt = _run_engine(lambda: sieve_tray.run_gate(
                stage, gate_out, redact_mode="label"))
            handoff_files = []
            for name in names:
                blob = (gate_out / "handoff"
                        / (name + ".visible.txt")).read_bytes()
                (handoff / name).write_bytes(blob)
                handoff_files.append({
                    "path": "%s/handoff/%s" % (out_rel, name),
                    "bytes": len(blob)})
            self._carry_local_records(gate_out, local)
        receipt_bytes = (json.dumps(receipt_obj, ensure_ascii=False,
                                    indent=1, sort_keys=True)
                         + "\n").encode("utf-8")
        (handoff / "pack-receipt.json").write_bytes(receipt_bytes)
        handoff_files.append({
            "path": "%s/handoff/pack-receipt.json" % out_rel,
            "bytes": len(receipt_bytes)})
        handoff_files.sort(key=lambda entry: entry["path"])
        hidden, red_total, red_by_mode = _sum_gate_receipt(gate_receipt)
        inspection = {}
        for kind, entry in sorted((result.get("inspection") or {}).items()):
            count = (entry or {}).get("count")
            inspection[kind] = int(count) if isinstance(count, int) else 0
        return {
            "ok": True,
            "tool": "pack_handoff",
            "output_dir": out_rel,
            "notes": len(result.get("notes") or []),
            "tokens": int((result.get("totals") or {}).get("tokens", 0)),
            "parts": [{"path": "%s/handoff/%s" % (out_rel, name),
                       "tokens": tokens}
                      for name, (_piece, tokens) in zip(names, pieces)],
            "inspection": inspection,
            "redactions": {
                "total": red_total,
                "by_mode": {k: red_by_mode[k]
                            for k in sorted(red_by_mode)},
            },
            "hidden_kinds": {k: hidden[k] for k in sorted(hidden)},
            "handoff_files": handoff_files,
            "receipt_digest": "sha256:" + hashlib.sha256(
                receipt_bytes).hexdigest(),
        }

    @staticmethod
    def _carry_local_records(gate_out: Path, local: Path) -> None:
        """The stage run's own records ride the run's local/ folder -
        the same shape the sharing runs keep."""
        gate_local = gate_out / "local"
        if gate_local.is_dir():
            for src in sorted(gate_local.rglob("*")):
                if src.is_file() and not src.is_symlink():
                    dest = local / src.relative_to(gate_local)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, dest)
        gate_receipt = gate_out / "handoff" / "gate-receipt.json"
        if gate_receipt.is_file():
            shutil.copyfile(gate_receipt, local / "gate-receipt.json")

    # --- check_reply ------------------------------------------------------

    def check_reply(self, args) -> dict:
        """The quote and math observations of one reply text against
        the material of a previous run - the rows ride the engine's own
        shapes, the link observations stay out."""
        _reject_unknown(args, {"output_dir", "paths", "reply",
                               "min_chars"})
        output_dir_arg = _req_str(args, "output_dir")
        reply = _req_str(args, "reply")
        if len(reply) > REPLY_MAX_CHARS:
            raise ToolError("invalid_arguments")
        min_chars = _opt_int(args, "min_chars")
        run_dir, run_rel = resolve_out(output_dir_arg, self.spaces,
                                       need="dir")
        handoff_dir = run_dir / "handoff"
        paths_arg = args.get("paths")
        if paths_arg is None:
            rels = self._default_material_paths(handoff_dir)
            if not rels:
                raise ToolError("invalid_arguments")
        else:
            if not isinstance(paths_arg, list) or not paths_arg:
                raise ToolError("invalid_arguments")
            rels = []
            for item in paths_arg:
                if not isinstance(item, str) or not item:
                    raise ToolError("invalid_arguments")
                rels.append(item)
        materials = {}
        for item in rels:
            _real, _rel, text = self._load_material_text(
                run_rel, handoff_dir, item)
            materials[item] = text
        options = {"paths": rels, "buffers": materials}
        if min_chars is not None:
            options["min_chars"] = min_chars
        result = _run_engine(lambda: sieve_notes.reply_check(
            handoff_dir, reply, **options))
        if not isinstance(result, dict) or "quotes" not in result:
            raise ToolError("run_failed")
        totals = result.get("totals") or {}
        return {
            "ok": True,
            "tool": "check_reply",
            "quotes": result.get("quotes") or [],
            "math": result.get("math") or [],
            "totals": {
                "quotes": int(totals.get("quotes", 0)),
                "quotes_by_level": {
                    k: int(v) for k, v in sorted((totals.get(
                        "quotes_by_level") or {}).items())},
                "math": int(totals.get("math", 0)),
                "math_by_level": {
                    k: int(v) for k, v in sorted((totals.get(
                        "math_by_level") or {}).items())},
            },
        }

    def _load_material_text(self, run_rel: str, handoff_dir: Path,
                            item: str) -> tuple:
        """One material file: the shared handoff read rules answer on
        the joined path, and the file must sit inside THIS run's
        handoff folder."""
        if Path(item).is_absolute():
            real, rel, text = self._load_handoff_text(item, READ_SUFFIXES)
        else:
            real, rel, text = self._load_handoff_text(
                "%s/handoff/%s" % (run_rel, item), READ_SUFFIXES)
        if not real.resolve().is_relative_to(handoff_dir.resolve()):
            raise ToolError("path_not_allowed")
        return real, rel, text

    @staticmethod
    def _default_material_paths(handoff_dir: Path) -> list:
        """The default material set: the pack parts first, then every
        visible text the sharing copies carry - both sorted."""
        if not handoff_dir.is_dir():
            return []
        packs = [p for p in handoff_dir.iterdir()
                 if p.is_file() and not p.is_symlink()
                 and p.name.startswith("pack") and p.suffix == ".md"]
        if packs:
            return sorted(p.name for p in packs)
        visibles = [p for p in handoff_dir.rglob("*.visible.txt")
                    if p.is_file() and not p.is_symlink()]
        return sorted(p.relative_to(handoff_dir).as_posix()
                      for p in visibles)

    # --- observe_vault ----------------------------------------------------

    def observe_vault(self, args) -> dict:
        """The vault observation: the index and the diagnose run over a
        note folder, the reply rides their numbers, words and relative
        paths alone - no link name, no heading and no note text ever
        enters it.  The observation writes nothing (the write-free
        tools keep no mapping table, like the hidden-text one)."""
        _reject_unknown(args, {"path", "aliases", "checks"})
        path_arg = _req_str(args, "path")
        aliases = _opt_bool(args, "aliases") or False
        checks = _opt_str_list(args, "checks")
        if checks is not None:
            # the check words ride the engine's own constant, read at
            # call time - no copy here; the two definition words ride
            # beside it (the engine carries them as its own keyword
            # arguments, no constant names them)
            allowed = tuple(sieve_notes.DIAGNOSE_CHECKS) \
                + VAULT_SEARCH_VIEW_CHECKS
            for word in checks:
                if word not in allowed:
                    raise ToolError("invalid_arguments")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        if _count_folder_files(target,
                               exclude_vault=True) > self.spaces.max_files:
            raise ToolError("too_large")
        caps = {"max_file_bytes": self.spaces.max_file_bytes,
                "max_files": self.spaces.max_files}
        index = _run_engine(lambda: sieve_notes.index_vault(
            target, aliases=aliases, **caps))
        checks_ridden = tuple(checks) if checks is not None else ()
        core = tuple(word for word in checks_ridden
                     if word in sieve_notes.DIAGNOSE_CHECKS)
        # the definition checks ride only when they are asked: the
        # engine's own keyword arguments answer the two words, an
        # engine without the saved searches answers nothing extra
        definition = {"searches": True} if "searches" in checks_ridden \
            else {}
        if "views" in checks_ridden:
            definition["views"] = True
        diagnose = _run_engine(lambda: sieve_notes.diagnose_vault(
            target, aliases=aliases, checks=core, **definition, **caps))
        if not isinstance(index, dict) or not isinstance(diagnose, dict) \
                or "error" in index or "error" in diagnose:
            raise ToolError("run_failed")
        totals_src = index.get("totals") or {}
        # the numeric keys of the index totals ride as they are, the
        # link states and the counts ride as their own objects
        totals = {key: value
                  for key, value in sorted(totals_src.items())
                  if isinstance(value, int) and not isinstance(value, bool)}
        counts = {key: value
                  for key, value in sorted((diagnose.get("counts")
                                            or {}).items())}
        link_states = {key: value
                       for key, value in sorted((totals_src.get(
                           "link_states") or {}).items())}
        findings_raw = diagnose.get("findings") or []
        numbers = (self._observe_numbers(index, findings_raw)
                   if self.numbered else None)
        findings = []
        for row in findings_raw[:OBSERVE_FINDINGS_CAP]:
            entry = {"kind": row.get("kind"), "line": row.get("line")}
            if row.get("kind") == "duplicate_note_content":
                # the duplicate groups name their members and their
                # content checksum - the one finding shape that may
                entry["name"] = row.get("name")
                entry["note"] = self._observe_note(row.get("note"), numbers)
                entry["paths"] = [self._observe_note(p, numbers)
                                  for p in (row.get("paths") or [])]
            elif row.get("kind") == "math_not_rendered":
                # the math findings carry the reason word and the
                # command name the engine decided: the name rides only
                # when the engine's own cannot-render list carries it,
                # every other name bundles into the one `other` word -
                # a name the note wrote never enters the reply
                entry["reason"] = row.get("reason")
                command = self._math_command_word(row.get("command"))
                if command is not None:
                    entry["command"] = command
                entry["note"] = self._observe_note(row.get("note"), numbers)
            elif row.get("kind") in _canvas_finding_kinds():
                # the canvas findings ride the canvas file's relative
                # path: the missing-file rows answer the node's
                # one-based number (the engine's own node id maps to
                # it, the id itself never rides) and the invalid rows
                # answer the engine's word instead of a number
                if row.get("kind") == "canvas_file_missing":
                    entry = {"index": self._canvas_node_index(
                                 target, row.get("note"), row.get("name")),
                             "kind": row.get("kind"),
                             "path": self._observe_note(row.get("note"),
                                                        numbers)}
                else:
                    entry = {"kind": row.get("kind"),
                             "path": self._observe_note(row.get("note"),
                                                        numbers),
                             "word": row.get("name")}
            elif row.get("kind") in _definition_finding_kinds():
                # the saved search and the saved view findings carry
                # the file position (the line field) and the reason
                # word the engine judged, and the name rides the note
                # field - the grammar word rides when the engine names
                # one, the empty findings carry none
                if row.get("reason") is not None:
                    entry["reason"] = row.get("reason")
                entry["note"] = self._observe_note(row.get("note"),
                                                   numbers)
            else:
                # the link findings' own name field (the link text)
                # stays out - the reply carries the note, the line and
                # the kind word alone
                entry["note"] = self._observe_note(row.get("note"), numbers)
            findings.append(entry)
        payload = {
            "counts": counts,
            "findings": findings,
            "link_states": link_states,
            "path": rel,
            "totals": totals,
        }
        if len(findings_raw) > OBSERVE_FINDINGS_CAP:
            payload["truncated"] = True
        return payload

    @staticmethod
    def _observe_numbers(index: dict, findings_raw: list) -> dict:
        """The per-call numbering of the vault observation: one counter
        over the sorted union of the indexed notes and every path the
        findings name (deterministic, the walk's sorted order)."""
        paths = set()
        for row in index.get("notes") or []:
            p = row.get("path")
            if isinstance(p, str):
                paths.add(p)
        for row in findings_raw:
            p = row.get("note")
            if isinstance(p, str):
                paths.add(p)
            for q in (row.get("paths") or []):
                if isinstance(q, str):
                    paths.add(q)
        return {p: "%04d" % (i + 1) for i, p in enumerate(sorted(paths))}

    def _observe_note(self, value, numbers):
        """One path of the observation reply: as it is, or the
        four-digit form when the numbered names ride (a path outside
        the numbering fails closed)."""
        if not isinstance(value, str):
            raise ToolError("run_failed")
        if numbers is None:
            return value
        form = numbers.get(value)
        if form is None:
            raise ToolError("run_failed")
        return form

    @staticmethod
    def _math_command_word(command):
        """The command name of one math finding: the engine's own
        cannot-render word (read at call time), or the one `other`
        word - and nothing when no command stopped the render."""
        if not isinstance(command, str) or not command:
            return None
        if command in _math_refused_words():
            return command
        return MATH_OTHER_WORD

    # --- export_notes -----------------------------------------------------

    def export_notes(self, args) -> dict:
        """The readable export: the Notes engine renders a note folder
        or one note as html, epub or slides into a fresh run folder's
        handoff/.  The exports land as the engine wrote them - the
        strip and the masking of the material pack do not ride (they
        would turn the html into visible text, drop the epub and break
        the sha256 the reply carries).  The print paper and the
        orientation ride the html forms, the syntax color rides the
        html and the slides forms, the print margin rides every form
        on the engine's own judgment (the engine refuses it outside
        the html forms), and the book options (the author, the
        description, the cover, the publisher and the rights) ride
        the epub form.  The reply carries the engine's return numbers
        and words, the output folder and the handoff file names with
        sizes alone.  The `diagrams` switch asks the html and the epub
        forms to draw the mermaid and the chart fences as the inline
        SVGs (the slides form takes none).  The site-graph switches
        ride the html folder form alone: the backlinks section, the
        neighborhood figure of every page with its depth, the
        whole-site graph page and the figure coloring - the reply
        carries the engine's own numbers and words as they are, the
        graph page's name rides the manifest and the file list, and
        the note names, the bodies and the tag names stay out.  The
        calendar switch draws the month grid at the top of every date
        page (the date pages on, the folder html form alone), and the
        calendar-tasks switch overlays the due tasks on that grid (the
        calendar switch on)."""
        _reject_unknown(args, {"path", "format", "aliases", "theme",
                               "math", "embeds", "toc", "name",
                               "tag_pages", "date_pages",
                               "speaker_notes", "footnotes",
                               "highlight", "paper", "orientation",
                               "margin", "author", "description",
                               "cover", "publisher", "rights",
                               "diagrams", "backlinks", "local_graph",
                               "local_depth", "graph_page",
                               "graph_color", "calendar",
                               "calendar_tasks"})
        path_arg = _req_str(args, "path")
        fmt = _req_str(args, "format")
        if fmt not in EXPORT_FORMATS:
            raise ToolError("invalid_arguments")
        diagrams = _opt_bool(args, "diagrams") or False
        backlinks = _opt_bool(args, "backlinks") or False
        local_graph = _opt_bool(args, "local_graph") or False
        local_depth = _opt_int(args, "local_depth")
        graph_page = _opt_bool(args, "graph_page") or False
        graph_color = _opt_str(args, "graph_color")
        calendar = _opt_bool(args, "calendar") or False
        calendar_tasks = _opt_bool(args, "calendar_tasks") or False
        aliases = _opt_bool(args, "aliases") or False
        theme = _opt_str(args, "theme")
        if theme is not None and theme not in sieve_notes.EXPORT_THEMES:
            raise ToolError("invalid_arguments")
        math = _opt_str(args, "math")
        if math is not None and math not in EXPORT_MATH_WORDS:
            raise ToolError("invalid_arguments")
        embeds = _opt_str(args, "embeds")
        if embeds is not None \
                and embeds not in sieve_notes.EXPORT_SITE_EMBEDS:
            raise ToolError("invalid_arguments")
        footnotes = _opt_str(args, "footnotes")
        if footnotes is not None \
                and footnotes not in sieve_notes.EXPORT_FOOTNOTES:
            raise ToolError("invalid_arguments")
        toc = _opt_bool(args, "toc")
        tag_pages = _opt_bool(args, "tag_pages")
        date_pages = _opt_bool(args, "date_pages")
        speaker_notes = _opt_str(args, "speaker_notes")
        if speaker_notes is not None:
            # the speaker-notes word rides the engine's own constant,
            # read at call time - no copy here
            if speaker_notes not in sieve_notes.EXPORT_SLIDES_SPEAKER_NOTES:
                raise ToolError("invalid_arguments")
        highlight = _opt_str(args, "highlight")
        if highlight is not None \
                and highlight not in sieve_notes.EXPORT_HIGHLIGHT:
            raise ToolError("invalid_arguments")
        paper = _opt_str(args, "paper")
        if paper is not None and paper not in sieve_notes.EXPORT_PAPER:
            raise ToolError("invalid_arguments")
        orientation = _opt_str(args, "orientation")
        if orientation is not None \
                and orientation not in sieve_notes.EXPORT_ORIENTATION:
            raise ToolError("invalid_arguments")
        margin = _opt_str(args, "margin")
        if margin is not None \
                and margin not in sieve_notes.EXPORT_MARGIN:
            raise ToolError("invalid_arguments")
        author = _opt_str(args, "author")
        description = _opt_str(args, "description")
        cover = _opt_str(args, "cover")
        publisher = _opt_str(args, "publisher")
        rights = _opt_str(args, "rights")
        # the combinations the engine cannot honor answer before any
        # run: the epub takes no theme word, the slides form takes no
        # embeds word (the engine's slides lane carries none), the toc
        # rides the html forms alone, the tag and the date pages ride
        # the html folder form, and the speaker notes ride the slides
        # form alone.  The print paper and the orientation ride the
        # html forms alone, the syntax color rides every form but the
        # epub book, the print margin rides the engine's own judgment
        # on every form (the engine refuses it outside the html
        # forms), and the book options ride the epub form alone.
        if theme is not None and fmt == "epub":
            raise ToolError("invalid_arguments")
        if embeds is not None and fmt == "slides":
            raise ToolError("invalid_arguments")
        if toc is not None and fmt != "html":
            raise ToolError("invalid_arguments")
        if speaker_notes is not None and fmt != "slides":
            raise ToolError("invalid_arguments")
        if (tag_pages is not None or date_pages is not None) \
                and fmt != "html":
            raise ToolError("invalid_arguments")
        if (paper is not None or orientation is not None) \
                and fmt != "html":
            raise ToolError("invalid_arguments")
        if highlight is not None and fmt == "epub":
            raise ToolError("invalid_arguments")
        if (author is not None or description is not None
                or cover is not None or publisher is not None
                or rights is not None) and fmt != "epub":
            raise ToolError("invalid_arguments")
        if diagrams and fmt == "slides":
            # the slides form carries no diagram switch - the engine's
            # slides lane renders no mermaid or chart fence
            raise ToolError("invalid_arguments")
        # the site-graph switches ride the html folder form alone - the
        # form that exports the whole vault as the interlinked site
        graph_switches = (backlinks or local_graph
                          or local_depth is not None
                          or graph_page or graph_color is not None)
        if graph_switches and fmt != "html":
            raise ToolError("invalid_arguments")
        # the color word rides the engine's own closed set, read at
        # call time - no copy here; the combination the engine cannot
        # honor answers here, before any run, so no output folder
        # appears and the engine's own usage word stays inside
        if graph_color is not None:
            if graph_color not in sieve_notes.GRAPH_COLOR_KEYS:
                raise ToolError("invalid_arguments")
            if not graph_page and not local_graph:
                raise ToolError("invalid_arguments")
        if local_depth is not None and not local_graph:
            raise ToolError("invalid_arguments")
        if local_depth is not None and not 1 <= local_depth <= 3:
            raise ToolError("invalid_arguments")
        # the calendar switch rides the date pages of the folder html
        # form alone - the combination the engine cannot honor answers
        # here, before any run, so no output folder appears and the
        # engine's own usage word stays inside (the same seat the
        # color word rides)
        if calendar and (fmt != "html" or not date_pages):
            raise ToolError("invalid_arguments")
        # the calendar-tasks switch rides the calendar grid: the same
        # seat the calendar switch rides, refused here before any run
        # so no output folder appears and the engine's own usage word
        # stays inside
        if calendar_tasks and (fmt != "html" or not date_pages
                               or not calendar):
            raise ToolError("invalid_arguments")
        name = _opt_str(args, "name")
        target, rel = resolve_data(path_arg, self.spaces)
        if target.is_dir():
            if fmt == "slides":
                # the slides export renders one note - a folder rides
                # the html or the epub form
                raise ToolError("invalid_arguments")
            if _count_folder_files(target,
                                   exclude_vault=True) \
                    > self.spaces.max_files:
                raise ToolError("too_large")
        else:
            if (tag_pages is not None or date_pages is not None
                    or calendar or calendar_tasks or graph_switches):
                # the tag and the date pages, the calendar and the
                # calendar-tasks switches and the site-graph switches
                # are folder pages - the single-note export takes none
                # of them
                raise ToolError("invalid_arguments")
            if target.stat().st_size > self.spaces.max_file_bytes:
                raise ToolError("too_large")
        outdir = self.spaces.next_output_dir(name)
        with tempfile.TemporaryDirectory(prefix="sieve-mcp-export-") as td:
            stage = Path(td) / "stage"
            stage.mkdir()
            result = self._export_engine_run(target, fmt, stage, aliases,
                                             theme, math, embeds, toc,
                                             tag_pages, date_pages,
                                             speaker_notes, footnotes,
                                             highlight, paper, orientation,
                                             margin, author, description,
                                             cover, publisher, rights,
                                             diagrams, backlinks,
                                             local_graph, local_depth,
                                             graph_page, graph_color,
                                             calendar, calendar_tasks)
            if result.get("error"):
                # the engine judged the request invalid (the cover
                # bytes, the book texts): its own word rides the closed
                # eight, anything outside the set becomes run_failed
                raise ToolError(str(result["error"]))
            handoff = outdir / "handoff"
            handoff.mkdir()
            renames = self._export_place(stage, handoff)
        if self.numbered:
            _numbered_mapping(outdir, "export_notes",
                              {v: k for k, v in renames.items()})
        files = []
        for p in sorted(handoff.rglob("*")):
            if p.is_file() and not p.is_symlink():
                files.append({"name": p.relative_to(handoff).as_posix(),
                              "bytes": p.stat().st_size})
        files.sort(key=lambda e: e["name"])
        return {"ok": True, "tool": "export_notes",
                "output_dir": outdir.name,
                **self._export_carried(result, renames), "files": files}

    def _export_engine_run(self, target: Path, fmt: str, stage: Path,
                           aliases: bool, theme, math, embeds, toc,
                           tag_pages, date_pages, speaker_notes,
                           footnotes, highlight, paper, orientation,
                           margin, author, description, cover,
                           publisher, rights, diagrams=False,
                           backlinks=False, local_graph=False,
                           local_depth=None, graph_page=False,
                           graph_color=None, calendar=False,
                           calendar_tasks=False) -> dict:
        """One engine export into the stage folder: a folder rides the
        vault forms, one note rides the note forms (the note's own
        folder is the vault, so the produced name is the note's).
        Only the provided options ride; the footnotes and the syntax
        color words ride every form they fit, and the diagram switch
        rides the html and the epub forms alone.  The site-graph
        switches, the calendar switch and the calendar-tasks switch
        ride the html folder form alone (the caller refuses the other
        shapes and the broken combinations first)."""
        if target.is_dir():
            vault = target
            if fmt == "html":
                options = {}
                if theme is not None:
                    options["theme"] = theme
                if math is not None:
                    options["math"] = math
                if embeds is not None:
                    options["embeds"] = embeds
                if toc is not None:
                    options["toc"] = toc
                if tag_pages is not None:
                    options["tag_pages"] = tag_pages
                if date_pages is not None:
                    options["date_pages"] = date_pages
                if footnotes is not None:
                    options["footnotes"] = footnotes
                if highlight is not None:
                    options["highlight"] = highlight
                if paper is not None:
                    options["paper"] = paper
                if orientation is not None:
                    options["orientation"] = orientation
                if margin is not None:
                    options["margin"] = margin
                if diagrams:
                    options["diagrams"] = True
                if backlinks:
                    options["backlinks"] = True
                if local_graph:
                    options["local_graph"] = True
                if local_depth is not None:
                    options["local_depth"] = local_depth
                if graph_page:
                    options["graph_page"] = True
                if graph_color is not None:
                    options["graph_color"] = graph_color
                if calendar:
                    options["calendar"] = True
                if calendar_tasks:
                    options["calendar_tasks"] = True
                return _run_engine(lambda: sieve_notes.export_vault(
                    vault, stage, aliases=aliases, **options))
            options = {}
            if math is not None:
                options["math"] = math
            if footnotes is not None:
                options["footnotes"] = footnotes
            if author is not None:
                options["author"] = author
            if description is not None:
                options["description"] = description
            if cover is not None:
                options["cover"] = cover
            if publisher is not None:
                options["publisher"] = publisher
            if rights is not None:
                options["rights"] = rights
            if margin is not None:
                options["margin"] = margin
            if diagrams:
                options["diagrams"] = True
            return _run_engine(lambda: sieve_notes.export_epub(
                vault, stage / "notes.epub", aliases=aliases, **options))
        vault = target.parent
        note_rel = target.name
        if fmt == "html":
            options = {}
            if theme is not None:
                options["theme"] = theme
            if math is not None:
                options["math"] = math
            if embeds is not None:
                options["embeds"] = embeds
            if toc is not None:
                options["toc"] = toc
            if footnotes is not None:
                options["footnotes"] = footnotes
            if highlight is not None:
                options["highlight"] = highlight
            if paper is not None:
                options["paper"] = paper
            if orientation is not None:
                options["orientation"] = orientation
            if margin is not None:
                options["margin"] = margin
            if diagrams:
                options["diagrams"] = True
            return _run_engine(lambda: sieve_notes.export_html(
                vault, note_rel, stage, aliases=aliases, **options))
        if fmt == "slides":
            options = {}
            if theme is not None:
                options["theme"] = theme
            if math is not None:
                options["math"] = math
            if speaker_notes is not None:
                options["speaker_notes"] = speaker_notes
            if footnotes is not None:
                options["footnotes"] = footnotes
            if highlight is not None:
                options["highlight"] = highlight
            if margin is not None:
                options["margin"] = margin
            return _run_engine(lambda: sieve_notes.export_slides(
                vault, note_rel, stage, aliases=aliases, **options))
        options = {}
        if math is not None:
            options["math"] = math
        if footnotes is not None:
            options["footnotes"] = footnotes
        if author is not None:
            options["author"] = author
        if description is not None:
            options["description"] = description
        if cover is not None:
            options["cover"] = cover
        if publisher is not None:
            options["publisher"] = publisher
        if rights is not None:
            options["rights"] = rights
        if margin is not None:
            options["margin"] = margin
        if diagrams:
            options["diagrams"] = True
        return _run_engine(lambda: sieve_notes.export_epub(
            vault, stage / "notes.epub", aliases=aliases, **options))

    def _export_place(self, stage: Path, handoff: Path) -> dict:
        """Place the stage's produced files into the run's handoff/
        folder: as the engine wrote them, or under the numbered names
        (one counter over the produced files' sorted order, the last
        suffix kept, the fixed names left alone).  Returns the produced
        name to the final handoff name."""
        produced = []
        for p in sorted(stage.rglob("*")):
            if p.is_file() and not p.is_symlink():
                produced.append(p.relative_to(stage).as_posix())
        renames = {}
        counter = 0
        for rel_name in produced:
            if rel_name in EXPORT_FIXED_OUTPUT_NAMES:
                final = rel_name
            elif self.numbered:
                counter += 1
                final = "%04d%s" % (counter, Path(rel_name).suffix.lower())
                renames[rel_name] = final
            else:
                final = rel_name
            dest = handoff / final
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(stage / rel_name, dest)
        return renames

    def _export_carried(self, result: dict, renames: dict) -> dict:
        """The engine's return values ride as they are: the numbers and
        the words, the output paths rewritten to the final handoff
        names (the slides file and, with the split speaker notes, the
        notes file), the engine's own file list left out (the reply's
        files object carries the names and the sizes), the manifest's
        paths under the numbered names."""
        carried = {}
        for key, value in result.items():
            if key == "files":
                continue
            if key in ("path", "notes_path") and isinstance(value, str):
                value = renames.get(value, value)
            carried[key] = value
        if self.numbered and isinstance(carried.get("manifest"), list):
            fixed = []
            for row in carried["manifest"]:
                if isinstance(row, dict) and isinstance(row.get("path"),
                                                        str):
                    p = row["path"]
                    if p not in renames \
                            and p not in EXPORT_FIXED_OUTPUT_NAMES:
                        raise ToolError("run_failed")
                    entry = {}
                    for k, v in row.items():
                        entry[k] = renames.get(v, v) if k == "path" else v
                    fixed.append(entry)
                else:
                    fixed.append(row)
            carried["manifest"] = fixed
        return carried

    # --- list_vault_tags --------------------------------------------------

    def list_vault_tags(self, args) -> dict:
        """The tag map: the engine's tag aggregation over a note folder
        - the reply rebuilds every row to the closed keys (name, counts
        and the per-kind splits) and rides the tag names as they are in
        every mode (the tool's purpose).  The per-note table rides only
        when the caller asks for it, and the observation writes
        nothing."""
        _reject_unknown(args, {"path", "with_notes"})
        path_arg = _req_str(args, "path")
        with_notes = _opt_bool(args, "with_notes") or False
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        if _count_folder_files(target,
                               exclude_vault=True) > self.spaces.max_files:
            raise ToolError("too_large")
        result = _run_engine(lambda: sieve_notes.tags_vault(
            target, with_notes=with_notes))
        if not isinstance(result, dict) or "error" in result:
            raise ToolError("run_failed")
        totals = self._numeric_totals(result)
        tags_raw = result.get("tags") or []
        tags = []
        for row in tags_raw[:MAP_REPLY_CAP]:
            tags.append({"name": row.get("name"),
                         "notes": row.get("notes"),
                         "occurrences": row.get("occurrences"),
                         "inline": row.get("inline"),
                         "frontmatter": row.get("frontmatter")})
        note_tags_raw = result.get("note_tags") or []
        cut = len(tags_raw) > MAP_REPLY_CAP \
            or len(note_tags_raw) > MAP_REPLY_CAP
        if with_notes:
            numbers = (_map_numbers(row.get("path")
                                    for row in note_tags_raw)
                       if self.numbered else None)
            note_tags = []
            for row in note_tags_raw[:MAP_REPLY_CAP]:
                note_tags.append({
                    "path": self._observe_note(row.get("path"), numbers),
                    "tags": [{"name": t.get("name"),
                              "occurrences": t.get("occurrences")}
                             for t in (row.get("tags") or [])
                             [:MAP_REPLY_CAP]],
                })
            payload = {"note_tags": note_tags, "path": rel, "tags": tags,
                       "totals": totals}
        else:
            payload = {"path": rel, "tags": tags, "totals": totals}
        if cut:
            payload["truncated"] = True
        return payload

    # --- list_vault_attachments -------------------------------------------

    def list_vault_attachments(self, args) -> dict:
        """The attachment map: which files the notes reference, which
        ride alone, and which share the same bytes - the reply rebuilds
        every attachment row to the closed keys and carries the
        duplicate groups in the engine's own shape.  The observation
        writes nothing."""
        _reject_unknown(args, {"path"})
        path_arg = _req_str(args, "path")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        if _count_folder_files(target,
                               exclude_vault=True) > self.spaces.max_files:
            raise ToolError("too_large")
        caps = {"max_file_bytes": self.spaces.max_file_bytes,
                "max_files": self.spaces.max_files}
        result = _run_engine(lambda: sieve_notes.attachments_vault(
            target, **caps))
        if not isinstance(result, dict) or "error" in result:
            raise ToolError("run_failed")
        totals = self._numeric_totals(result)
        att_raw = result.get("attachments") or []
        dup_raw = result.get("duplicates") or []
        cut = len(att_raw) > MAP_REPLY_CAP or len(dup_raw) > MAP_REPLY_CAP
        numbers = (_map_numbers(
            [row.get("path") for row in att_raw]
            + [p for group in dup_raw for p in group])
            if self.numbered else None)
        attachments = []
        for row in att_raw[:MAP_REPLY_CAP]:
            attachments.append({
                "path": self._observe_note(row.get("path"), numbers),
                "bytes": row.get("bytes"),
                "sha256": row.get("sha256"),
                "referenced_by": row.get("referenced_by"),
                "state": row.get("state"),
            })
        duplicates = [[self._observe_note(p, numbers) for p in group]
                      for group in dup_raw[:MAP_REPLY_CAP]]
        payload = {"attachments": attachments, "duplicates": duplicates,
                   "path": rel, "totals": totals}
        if cut:
            payload["truncated"] = True
        return payload

    # --- map_vault_graph ----------------------------------------------------

    def map_vault_graph(self, args) -> dict:
        """The link map: the shape of the folder's connections without
        the lists that draw them - the totals, the connected
        components, the cycles and the isolated notes ride, the node
        and the edge lists and the rendered figure stay inside this
        function.  The view word rides the engine's own constant, read
        at call time - no copy here."""
        _reject_unknown(args, {"path", "view", "aliases"})
        path_arg = _req_str(args, "path")
        view = _req_str(args, "view")
        if view not in sieve_notes.GRAPH_VIEWS:
            raise ToolError("invalid_arguments")
        aliases = _opt_bool(args, "aliases") or False
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        if _count_folder_files(target,
                               exclude_vault=True) > self.spaces.max_files:
            raise ToolError("too_large")
        # the node cap rides the server's own per-run file count: the
        # graph lists can then reach the reply cap and the reply cuts
        # them with the whole totals beside
        result = _run_engine(lambda: sieve_notes.graph_vault(
            target, view=view, fmt="json", aliases=aliases,
            max_nodes=self.spaces.max_files))
        if not isinstance(result, dict) or "error" in result:
            raise ToolError("run_failed")
        totals = self._numeric_totals(result)
        comp_raw = result.get("components") or []
        cycles_raw = result.get("cycles") or []
        iso_raw = result.get("isolated") or []
        cut = (len(comp_raw) > MAP_REPLY_CAP
               or len(cycles_raw) > MAP_REPLY_CAP
               or len(iso_raw) > MAP_REPLY_CAP)
        numbers = (_map_numbers(
            [p for row in comp_raw for p in (row.get("paths") or [])]
            + [p for row in cycles_raw for p in (row.get("paths") or [])]
            + list(iso_raw))
            if self.numbered else None)
        # the reply keys ride in the ascending order, so the links-only
        # shapes come before the path, the totals and the view word
        payload = {}
        if "components" in result:
            payload["components"] = [
                {"id": row.get("id"), "size": row.get("size"),
                 "paths": [self._observe_note(p, numbers)
                           for p in (row.get("paths") or [])
                           [:MAP_REPLY_CAP]]}
                for row in comp_raw[:MAP_REPLY_CAP]]
        if "cycles" in result:
            payload["cycles"] = [
                {"id": row.get("id"), "size": row.get("size"),
                 "paths": [self._observe_note(p, numbers)
                           for p in (row.get("paths") or [])
                           [:MAP_REPLY_CAP]]}
                for row in cycles_raw[:MAP_REPLY_CAP]]
        if "isolated" in result:
            payload["isolated"] = [self._observe_note(p, numbers)
                                   for p in iso_raw[:MAP_REPLY_CAP]]
        payload["path"] = rel
        payload["totals"] = totals
        payload["view"] = view
        if cut:
            payload["truncated"] = True
        return payload

    @staticmethod
    def _numeric_totals(result: dict) -> dict:
        """The numeric keys of the engine's totals, in the ascending
        key order - the nested objects (the link states and the skip
        reasons) stay out of the map replies."""
        totals_src = result.get("totals") or {}
        return {key: value for key, value in sorted(totals_src.items())
                if isinstance(value, int) and not isinstance(value, bool)}

    # --- compare_submissions ---------------------------------------------

    def compare_submissions(self, args) -> dict:
        """The submission comparison: the Tray cohort over one folder -
        which pairs of documents, code files and text files resemble
        each other, answered without the body text.  The reply carries
        the receipt's summary, the pair rows rebuilt to the closed
        keys, the digest and the handoff file names with sizes alone;
        the engine's human report lands in the run's local/ folder,
        which no readable tool opens.  The engine's own language rides
        the server's call (English), not a tool argument."""
        _reject_unknown(args, {"path", "exclude_quotes",
                               "exclude_bibliography", "name"})
        path_arg = _req_str(args, "path")
        exclude_quotes = _opt_bool(args, "exclude_quotes") or False
        exclude_bibliography = (_opt_bool(args, "exclude_bibliography")
                                or False)
        name = _opt_str(args, "name")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        # the cohort's walk keeps seeing the vault folders (the engine's
        # own scope), so the file count runs over the whole folder
        if _count_folder_files(target,
                               exclude_vault=False) > self.spaces.max_files:
            raise ToolError("too_large")
        outdir = self.spaces.next_output_dir(name)
        # the numbered names ride the engine's no-paths flow: the
        # receipt carries the indexes, the reply carries the four-digit
        # forms, the mapping repeats the engine's own walk below
        include_paths = not self.numbered
        receipt = _run_engine(
            lambda: sieve_tray.run_cohort(
                target, outdir, exclude_quotes=exclude_quotes,
                exclude_bibliography=exclude_bibliography,
                include_paths=include_paths, lang="en"))
        if not isinstance(receipt, dict) or "error" in receipt:
            raise ToolError("run_failed")
        if self.numbered:
            _numbered_mapping(outdir, "compare_submissions",
                              self._cohort_pairs(target))
        return self._cohort_payload(receipt, outdir)

    @staticmethod
    def _cohort_pairs(target: Path) -> dict:
        # the same walk and the same sorted order the cohort rides, so
        # the reply's four-digit forms and the receipt's indexes match
        # the original paths one to one
        rels = sieve_tray._gate_walk(target)
        return {"%04d" % (i + 1): walk_rel
                for i, walk_rel in enumerate(rels)}

    @staticmethod
    def _cohort_endpoint(value):
        """One pair endpoint of the reply: the engine's index (the
        no-paths flow) rides the four-digit form, the recorded path as
        it is."""
        if isinstance(value, int) and not isinstance(value, bool):
            return "%04d" % value
        return value

    def _cohort_payload(self, receipt: dict, outdir: Path) -> dict:
        pairs_src = receipt.get("pairs") or []
        pairs = []
        for row in pairs_src[:COHORT_PAIRS_CAP]:
            referee = row.get("referee") or {}
            spans = row.get("spans") or {}
            entry = {
                "a": self._cohort_endpoint(row.get("a")),
                "b": self._cohort_endpoint(row.get("b")),
                "referee": {"class": referee.get("class"),
                            "mask": referee.get("mask")},
                "spans": {"count": spans.get("count"),
                          "total_length": spans.get("total_length")},
            }
            for word in ("scope", "generic"):
                if word in row:
                    entry[word] = row[word]
            pairs.append(entry)
        handoff_files = []
        handoff_dir = outdir / "handoff"
        if handoff_dir.is_dir():
            for p in sorted(handoff_dir.iterdir(), key=lambda q: q.name):
                if p.is_file() and not p.is_symlink():
                    handoff_files.append({
                        "path": "%s/handoff/%s" % (outdir.name, p.name),
                        "bytes": p.stat().st_size,
                    })
        payload = {
            "digest": receipt.get("digest"),
            "handoff_files": handoff_files,
            "ok": True,
            "output_dir": outdir.name,
            "pairs": pairs,
            "summary": receipt.get("summary") or {},
            "tool": "compare_submissions",
        }
        if len(pairs_src) > COHORT_PAIRS_CAP:
            payload["truncated"] = True
        return payload

    # --- probe_observe ----------------------------------------------------

    def probe_observe(self, args) -> dict:
        """The distribution observation: the probe CLI answers how
        close a recording's one-word answers stay to declared
        reference recordings, and the reply carries the engine's own
        distances, noise, margin, ranks and room numbers, the input
        file names with their checksums and the exit code alone - the
        answer strings never enter the reply.  Nothing is written:
        the observation and the reference files keep their bytes."""
        _reject_unknown(args, {"analysis", "observations", "references",
                               "declare", "min_samples", "min_cells",
                               "top", "gaps"})
        analysis = _req_str(args, "analysis")
        if analysis not in PROBE_ANALYSES:
            raise ToolError("invalid_arguments")
        observations = _opt_str_list(args, "observations")
        if not observations:
            raise ToolError("invalid_arguments")
        # the count the analysis takes: the compare, the coverage and
        # the stability ride one recording, the series rides two or more
        if analysis == "series":
            if len(observations) < 2:
                raise ToolError("invalid_arguments")
        elif len(observations) != 1:
            raise ToolError("invalid_arguments")
        references = args.get("references")
        ref_specs = None
        if references is not None:
            if not isinstance(references, list) or not references:
                raise ToolError("invalid_arguments")
            ref_specs = []
            seen_names = set()
            for entry in references:
                if not isinstance(entry, dict) \
                        or set(entry.keys()) != {"name", "path"}:
                    raise ToolError("invalid_arguments")
                ref_name = entry["name"]
                ref_path = entry["path"]
                if not isinstance(ref_name, str) or not ref_name \
                        or "=" in ref_name \
                        or not isinstance(ref_path, str) or not ref_path:
                    raise ToolError("invalid_arguments")
                if ref_name in seen_names:
                    raise ToolError("invalid_arguments")
                seen_names.add(ref_name)
                ref_specs.append((ref_name, ref_path))
        declare = _opt_str(args, "declare")
        min_samples = _opt_int_min1(args, "min_samples")
        min_cells = _opt_int_min1(args, "min_cells")
        top = _opt_int_min1(args, "top")
        gaps = _opt_bool(args, "gaps")
        # the combinations the analyses do not take answer before any
        # run: the declared name rides the compare and the series
        # forms, the references ride every form but the stability, the
        # thresholds ride every form but the coverage, the top cells
        # ride the compare form, the room rows ride the series form
        if (declare is not None) != (analysis in ("compare", "series")):
            raise ToolError("invalid_arguments")
        if analysis == "stability":
            if ref_specs is not None:
                raise ToolError("invalid_arguments")
        elif ref_specs is None:
            raise ToolError("invalid_arguments")
        if min_samples is not None or min_cells is not None:
            if analysis == "coverage":
                raise ToolError("invalid_arguments")
        if top is not None and analysis != "compare":
            raise ToolError("invalid_arguments")
        if gaps is not None and analysis != "series":
            raise ToolError("invalid_arguments")
        # the paths answer before the engine runs: every recording
        # must sit inside a root as a regular file
        observation_reals = []
        for raw in observations:
            real, _rel = resolve_data(raw, self.spaces, need="file")
            if real.stat().st_size > self.spaces.max_file_bytes:
                raise ToolError("too_large")
            observation_reals.append(real)
        reference_reals = []
        for _ref_name, ref_path in (ref_specs or []):
            real, _rel = resolve_data(ref_path, self.spaces, need="file")
            if real.stat().st_size > self.spaces.max_file_bytes:
                raise ToolError("too_large")
            reference_reals.append(real)
        argv = [analysis]
        argv.extend(str(real) for real in observation_reals)
        for (ref_name, _ref_path), real in zip(ref_specs or [],
                                               reference_reals):
            argv.extend(["--reference", "%s=%s" % (ref_name, real)])
        if declare is not None:
            argv.extend(["--declare", declare])
        if min_samples is not None:
            argv.extend(["--min-samples", str(min_samples)])
        if min_cells is not None:
            argv.extend(["--min-cells", str(min_cells)])
        if top is not None:
            argv.extend(["--top", str(top)])
        if gaps:
            argv.append("--gaps")
        argv.extend(["--format", "json"])
        code, out_bytes, err_bytes = _run_probe(argv)
        document = self._probe_document(code, out_bytes, err_bytes)
        reply = {
            "analysis": analysis,
            "exit_code": code,
            "inputs": self._probe_inputs(document, analysis,
                                         observation_reals,
                                         reference_reals),
            "result": self._probe_result(document, analysis),
        }
        if self.numbered:
            self._probe_number(reply, analysis, observation_reals,
                               reference_reals)
        return reply

    @staticmethod
    def _probe_document(code, out_bytes, err_bytes) -> dict:
        """The probe's JSON answer, or the closed word its own error
        line carries: a format or a usage error maps to the fixed
        invalid-arguments word, and the engine's word rides the detail
        field alone (the file content stays out)."""
        out_text = out_bytes.decode("utf-8", "replace")
        try:
            document = json.loads(out_text)
        except ValueError:
            document = None
        if isinstance(document, dict) \
                and "probe_version" in document:
            return document
        word = None
        for line in out_text.splitlines():
            if line.startswith(PROBE_FORMAT_PREFIX):
                word = line[len(PROBE_FORMAT_PREFIX):].strip()
        for line in err_bytes.decode("utf-8", "replace").splitlines():
            if line.startswith(PROBE_USAGE_PREFIX):
                word = line[len(PROBE_USAGE_PREFIX):].strip()
        if word:
            raise ToolError("invalid_arguments", detail=word)
        raise ToolError("run_failed")

    def _probe_inputs(self, document, analysis, observation_reals,
                      reference_reals) -> list:
        """The input rows of the reply: the engine's own checksum
        rows, the stability's single input riding as a one-row list."""
        if analysis == "stability":
            rows = [document.get("input") or {}]
        else:
            rows = list(document.get("inputs") or [])
        return rows

    def _probe_result(self, document, analysis) -> dict:
        """The rebuilt result: the keys the reply carries, the engine's
        own numbers as its strings gave them."""
        if analysis == "compare":
            result = {"status": document["status"],
                      "nearest": document["nearest"],
                      "common_cells": document["common_cells"]}
            if document["status"] == "too_few_samples":
                return result
            result["s_obs"] = document["s_obs"]
            if "margin" in document:
                result["margin"] = document["margin"]
            result["references"] = [
                {"name": row["name"], "rank": row["rank"],
                 "distance": row["distance"], "s_ref": row["s_ref"]}
                for row in document["references"]]
            result["per_cell"] = document["per_cell"]
            if "top_cells" in document:
                result["top_cells"] = document["top_cells"]
            return result
        if analysis == "stability":
            result = {"status": document["status"]}
            if "noise" in document:
                result["noise"] = document["noise"]
            result["cells"] = document["cells"]
            result["per_cell"] = document["per_cell"]
            return result
        if analysis == "coverage":
            return {"references": [
                {"name": row["name"], "samples": row["samples"],
                 "unseen_samples": row["unseen_samples"],
                 "unseen_share": row["unseen_share"],
                 "per_cell": row["per_cell"]}
                for row in document["references"]]}
        # series
        rows = []
        for row in document["rows"]:
            entry = {"index": row["index"], "file": row["file"],
                     "label": row["label"],
                     "collected_on": row["collected_on"],
                     "status": row["status"], "nearest": row["nearest"]}
            if "margin" in row:
                entry["margin"] = row["margin"]
            if "distance" in row:
                entry["distance"] = row["distance"]
                entry["s_obs"] = row["s_obs"]
                entry["s_ref"] = row["s_ref"]
            if "room" in row:
                entry["room"] = row["room"]
                entry["room_change"] = row["room_change"]
            rows.append(entry)
        return {"declared": document["declared"], "rows": rows}

    def _probe_number(self, reply, analysis, observation_reals,
                      reference_reals) -> None:
        """The numbered names of the observation reply: one counter
        over the files in the inputs' order (the observations first,
        the references after, the same file keeping its number), the
        four-digit forms riding the inputs and the series rows, the
        user-given reference names staying as they are."""
        numbers = {}
        counter = 0
        for real in list(observation_reals) + list(reference_reals):
            if real not in numbers:
                counter += 1
                numbers[real] = "%04d" % counter
        for row, real in zip(reply["inputs"],
                             list(observation_reals)
                             + list(reference_reals)):
            if isinstance(row, dict) and isinstance(row.get("file"), str):
                row["file"] = numbers[real]
            # the series' observation rows name the recording twice:
            # the name carries the file's number too, the compare's
            # name rides the engine's own constant and stays
            if (analysis == "series" and isinstance(row, dict)
                    and isinstance(row.get("name"), str)
                    and row.get("role") == "observation"):
                row["name"] = numbers[real]
        if analysis == "series":
            for row in reply["result"]["rows"]:
                position = row["index"] - 1
                if 0 <= position < len(observation_reals):
                    real = observation_reals[position]
                    row["file"] = numbers[real]
                    if row["label"] is not None:
                        row["label"] = numbers[real]

    # --- observe_hidden_text --------------------------------------------

    def observe_hidden_text(self, args) -> dict:
        _reject_unknown(args, {"path", "only_hidden"})
        path_arg = _req_str(args, "path")
        only_hidden = _opt_bool(args, "only_hidden") or False
        target, rel = resolve_data(path_arg, self.spaces)
        if target.is_dir():
            count = _count_folder_files(target, exclude_vault=True)
        else:
            count = 1
        if count > self.spaces.max_files:
            raise ToolError("too_large")
        result = _run_engine(
            lambda: sieve_tray.check_paths([str(target)],
                                           only_hidden=only_hidden))
        # the Office documents ride the engine's own office kinds: the
        # check route's reply does not carry them yet, so the item of
        # every Office file is rebuilt through the route's own judge
        # and the counts join the kinds (no second read: the seat
        # caches the observation).  The summary counts the same items
        # the reply carries, so a rebuilt item rides its own status
        # there too (the recount answers the engine's own numbers when
        # no Office file rode the run).
        suffixes = _office_suffixes()
        office = [item for item in result.get("items") or []
                  if item.get("status") != "unobservable"
                  and _suffix_of(item.get("path")) in suffixes]
        if office:
            engine = _run_engine(sieve_tray._gate_build_engine)
            for item in result["items"]:
                path_str = item.get("path")
                if (isinstance(path_str, str) and item.get("status")
                        != "unobservable"
                        and _suffix_of(path_str) in suffixes):
                    rebuilt = self._office_item(
                        engine, Path(path_str), path_str, only_hidden)
                    item.clear()
                    item.update(rebuilt)
            counters = {"found": 0, "clean": 0, "unobservable": 0,
                        "not_applicable": 0}
            for item in result.get("items") or []:
                counters[item.get("status")] = \
                    counters.get(item.get("status"), 0) + 1
            result["summary"] = counters
        # check_paths echoes the given path back into the items - the
        # reply carries the root-relative POSIX form, or the four-digit
        # per-reply form when the numbered names ride (the observation
        # writes nothing, so it keeps no mapping table)
        target_str = str(target)
        for position, item in enumerate(result.get("items") or [], start=1):
            p = item.get("path")
            if isinstance(p, str):
                if self.numbered:
                    item["path"] = "%04d" % position
                else:
                    item["path"] = self._relativize(p, target_str, rel)
        return result

    @staticmethod
    def _office_item(engine, real: Path, display: str,
                     only_hidden: bool) -> dict:
        """One Office file's reply item: the check route's own judge
        over the cached observation, plus the engine's office kind
        counts joined into the kinds (the words the route's reply does
        not carry yet).  No body text, no position text, no value."""
        lens = _import_lens()

        def run():
            seat = _ObserveOnce(engine, real)
            item = sieve_tray._check_observe(seat, real, only_hidden)
            obs = seat.obs
            words = set(lens.OFFICE_EVIDENCE_KINDS)
            diag = {word: int(count)
                    for word, count
                    in (getattr(obs, "diagnostics", None) or {}).items()
                    if word in words and count}
            return item, diag

        item, diag = _run_engine(run)
        if diag and item.get("status") in ("clean", "found"):
            counts = {}
            pages = {}
            for kind in item["hidden_text"]["kinds"]:
                counts[kind["word"]] = counts.get(kind["word"], 0) \
                    + kind["count"]
                for page in kind.get("pages") or []:
                    pages.setdefault(kind["word"], set()).add(int(page))
            for word, count in diag.items():
                counts[word] = counts.get(word, 0) + count
            item["hidden_text"] = {
                "count": sum(counts.values()),
                "kinds": [{"word": word, "count": counts[word],
                           "pages": sorted(pages.get(word, set()))}
                          for word in sorted(counts,
                                             key=lambda w: w.encode("utf-8"))],
            }
            if item["hidden_text"]["count"] \
                    or item["invisible"]["kinds"]:
                item["status"] = "found"
            else:
                item["status"] = "clean"
        item["path"] = display
        return item

    @staticmethod
    def _relativize(path_str: str, target_str: str, rel: str) -> str:
        if path_str == target_str:
            return rel
        for sep in ("/", os.sep):
            prefix = target_str + sep
            if path_str.startswith(prefix):
                rest = path_str[len(prefix):].replace("\\", "/")
                if rel in ("", "."):
                    return rest
                return "%s/%s" % (rel, rest)
        return path_str

    # --- verify_record ----------------------------------------------------

    def verify_record(self, args) -> dict:
        _reject_unknown(args, {"record", "against"})
        record_arg = _req_str(args, "record")
        against_arg = _req_str(args, "against")
        record_real, record_rel = resolve_out(record_arg, self.spaces)
        if not under_handoff(record_rel):
            raise ToolError("read_not_allowed")
        if record_real.suffix.lower() != ".json":
            raise ToolError("unsupported_type")
        if record_real.stat().st_size > self.spaces.max_file_bytes:
            raise ToolError("too_large")
        try:
            obj = json.loads(
                record_real.read_bytes().decode("utf-8", "strict"))
        except (UnicodeDecodeError, ValueError):
            return self._verify_payload("not_verifiable", None, [],
                                        "receipt_unreadable")
        kind = obj.get("kind") if isinstance(obj, dict) else None
        against_real, _against_rel = resolve_any(against_arg, self.spaces)
        serial_dir = record_real.parent.parent
        if kind == "sieve-gate":
            if against_real != serial_dir:
                raise ToolError("invalid_arguments")
            v = _run_engine(lambda: sieve_tray.verify_gate(
                record_real, output_dir=record_real.parent))
        elif kind == "sieve-clean":
            if against_real != serial_dir:
                raise ToolError("invalid_arguments")
            v = _run_engine(lambda: sieve_tray.verify_gate(
                record_real, input_dir=record_real.parent))
        elif kind == "sieve-manifest":
            v = _run_engine(lambda: sieve_tray.verify_gate(
                record_real, input_dir=against_real))
        else:
            return self._verify_payload("not_verifiable", None, [],
                                        "receipt_version_unsupported")
        reasons = v.get("items") or []
        return self._verify_payload(
            v.get("overall"), v.get("scope"), reasons,
            v.get("not_verifiable_reason"))

    @staticmethod
    def _verify_payload(overall, scope, reasons, not_verifiable_reason) -> dict:
        payload = {
            "ok": True,
            "tool": "verify_record",
            "overall": overall,
            "scope": scope,
            "reasons": reasons,
        }
        if not_verifiable_reason:
            payload["not_verifiable_reason"] = not_verifiable_reason
        return payload

    # --- remove_metadata ---------------------------------------------------

    def remove_metadata(self, args) -> dict:
        _reject_unknown(args, {"path", "name"})
        path_arg = _req_str(args, "path")
        name = _opt_str(args, "name")
        target, rel = resolve_data(path_arg, self.spaces)
        if target.is_dir():
            # the clean scan is Tray's own (the vault folders stay, as
            # in every other Tray lane)
            count = _count_folder_files(target, exclude_vault=False)
            if count > self.spaces.max_files:
                raise ToolError("too_large")
        else:
            if target.stat().st_size > self.spaces.max_file_bytes:
                raise ToolError("too_large")
        outdir = self.spaces.next_output_dir(name)
        # the numbered names ride the clean lane's no-paths mode: the
        # copies land as 0001.png and the receipt carries the indexes
        receipt = _run_engine(
            lambda: _import_canon().run_clean(target, outdir,
                                              no_paths=self.numbered))
        out_rel = outdir.name
        items = []
        for it in receipt.get("items") or []:
            entry = {
                "path": (self._clean_item_path(it, target, rel)
                         if not self.numbered else _index_path_of(it)),
                "status": it.get("status"),
                "format": it.get("format"),
                "categories_before": it.get("categories_before"),
                "categories_after": it.get("categories_after"),
            }
            if it.get("reason"):
                entry["reason"] = it["reason"]
            if it.get("content_checksum_match") is not None:
                entry["content_checksum_match"] = it["content_checksum_match"]
            if it.get("output_name"):
                entry["output"] = "%s/handoff/%s" % (out_rel,
                                                     it["output_name"])
            items.append(entry)
        if self.numbered:
            _numbered_mapping(outdir, "remove_metadata",
                              self._clean_pairs(target, rel))
        return {
            "ok": True,
            "tool": "remove_metadata",
            "output_dir": out_rel,
            "items": items,
            "record_path": "%s/handoff/clean-receipt.json" % out_rel,
            "record_digest": receipt.get("digest"),
        }

    @staticmethod
    def _clean_item_path(it: dict, target: Path, rel: str):
        """The clean receipt carries the folder-relative path (a folder
        run) or the bare file name (a file run) - the reply carries the
        root-relative POSIX form."""
        p = it.get("path")
        if p is None:
            return None
        if target.is_dir():
            if rel in ("", "."):
                return p.replace("\\", "/")
            return rel + "/" + p.replace("\\", "/")
        return rel

    @staticmethod
    def _clean_pairs(target: Path, rel: str) -> dict:
        # the clean lane enumerates with the manifest scan (regular
        # files only), one-based, in the scan's sorted order
        if target.is_dir():
            scanned, _skipped = sieve_tray._seal_manifest_scan(target)
            rels = [it.get("path") for it in scanned]
        else:
            rels = [rel]
        return {"%04d" % (i + 1): scan_rel
                for i, scan_rel in enumerate(rels)}

    # --- create_file_list ---------------------------------------------------

    def create_file_list(self, args) -> dict:
        _reject_unknown(args, {"path", "name"})
        path_arg = _req_str(args, "path")
        name = _opt_str(args, "name")
        target, rel = resolve_data(path_arg, self.spaces)
        if target.is_dir():
            count = _count_folder_files(target, exclude_vault=True)
        else:
            count = 1
        if count > self.spaces.max_files:
            raise ToolError("too_large")
        outdir = self.spaces.next_output_dir(name)
        if target.is_dir():
            receipt = _run_engine(lambda: self._manifest_tree(target, outdir))
        else:
            if target.stat().st_size > self.spaces.max_file_bytes:
                raise ToolError("too_large")
            receipt = _run_engine(lambda: self._manifest_one_file(
                target, outdir))
        if self.numbered:
            _numbered_mapping(outdir, "create_file_list",
                              self._manifest_pairs(target, rel))
        summary = receipt.get("summary") or {}
        out_rel = outdir.name
        return {
            "ok": True,
            "tool": "create_file_list",
            "output_dir": out_rel,
            "file_count": summary.get("items"),
            "overall_sha256": summary.get("overall_sha256"),
            "record_path": "%s/handoff/manifest-receipt.json" % out_rel,
        }

    def _manifest_stage_plan(self, target: Path) -> list:
        """The staged copies of the list run: the mirrored relative
        names, or the flat numbered names when the numbered names ride
        (one counter over the walk's sorted order, symlinks skipped as
        before).  Returns (source, staged_name, original_rel) triples."""
        plan = []
        for rel_file in sieve_tray._gate_walk(target,
                                              exclude_vault_dirs=True):
            src = target / rel_file
            if src.is_symlink():
                continue
            if self.numbered:
                staged = "%04d%s" % (len(plan) + 1, src.suffix.lower())
            else:
                staged = rel_file
            plan.append((src, staged, rel_file))
        return plan

    def _manifest_tree(self, target: Path, outdir: Path) -> dict:
        # the folder list skips the two vault folders with the Tray
        # walk (the Gate's ingest flag) and lists the rest byte-exact:
        # the manifest runs over a staging copy under the run's local/
        # side (kept, so the record stays verifiable); symlinks never
        # get copied
        stage = outdir / "local" / "staging"
        stage.mkdir(parents=True)
        for src, staged, _rel in self._manifest_stage_plan(target):
            dest = stage / staged
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        return sieve_tray.run_manifest(stage, outdir)

    def _manifest_one_file(self, target: Path, outdir: Path) -> dict:
        # one file rides the same local staging shape, so the record
        # stays verifiable against the run folder
        stage = outdir / "local" / "staging"
        stage.mkdir(parents=True)
        staged = ("%04d%s" % (1, target.suffix.lower())
                  if self.numbered else target.name)
        shutil.copyfile(target, stage / staged)
        return sieve_tray.run_manifest(stage, outdir)

    def _manifest_pairs(self, target: Path, rel: str) -> dict:
        # the same plan the staging rode, so the receipt's paths and
        # the verify reasons match the mapping one to one
        if target.is_dir():
            return {"%04d" % (i + 1): rel_file
                    for i, (_src, _staged, rel_file)
                    in enumerate(self._manifest_stage_plan(target))}
        return {"0001": rel}

    # --- rearrange_pdf ----------------------------------------------------

    def rearrange_pdf(self, args) -> dict:
        """The page operations: the Tray's pdf page splits, merges and
        rotates a PDF into a fresh run folder's handoff/ with the
        engine's own output names and rows - no local processing.  The
        reply carries the output file names with their page counts and
        digests and the operation word alone; the refusals ride the
        engine's own words."""
        _reject_unknown(args, {"operation", "path", "paths", "pages",
                               "angle", "name"})
        operation = _req_str(args, "operation")
        pdf = _import_tray_pdf()
        if operation not in PDF_OPERATIONS:
            raise ToolError("invalid_arguments")
        pages = _opt_str(args, "pages")
        angle = _opt_int(args, "angle")
        name = _opt_str(args, "name")
        if operation == "merge":
            # the merge reads its own ordered list; the arguments of
            # the other two operations never ride
            if args.get("path") is not None or pages is not None \
                    or angle is not None:
                raise ToolError("invalid_arguments")
            paths = _opt_str_list(args, "paths")
            if not paths or any(not item for item in paths):
                raise ToolError("invalid_arguments")
            sources = [resolve_data(item, self.spaces, need="file")[0]
                       for item in paths]

            def run(handoff: Path) -> dict:
                return pdf.run_merge(
                    [str(p) for p in sources], str(handoff),
                    MERGE_OUTPUT_NAME)
        else:
            if args.get("paths") is not None:
                raise ToolError("invalid_arguments")
            path_arg = _req_str(args, "path")
            source, _rel = resolve_data(path_arg, self.spaces,
                                        need="file")
            if operation == "rotate":
                # the angle rides the engine's own closed set, read at
                # call time
                if angle is None \
                        or angle not in pdf.ANGLE_CHOICES:
                    raise ToolError("invalid_arguments")

                def run(handoff: Path) -> dict:
                    return pdf.run_rotate(
                        str(source), str(handoff), pages, angle)
            else:
                if angle is not None:
                    raise ToolError("invalid_arguments")

                def run(handoff: Path) -> dict:
                    return pdf.run_split(
                        str(source), str(handoff), pages)
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        result = _run_engine(lambda: run(handoff))
        word = result.get("error")
        if word:
            if word in pdf.ERROR_WORDS:
                return {"error": word, "ok": False, "operation":
                        operation, "tool": "rearrange_pdf"}
            raise ToolError("run_failed")
        return self._page_files_payload(result.get("rows") or [],
                                        outdir, "rearrange_pdf",
                                        operation=operation)

    # --- ocr_pages --------------------------------------------------------

    def ocr_pages(self, args) -> dict:
        """The OS text recognition: the Tray's OCR page reads a PDF's
        pages or a PNG/JPEG image into text files in a fresh run
        folder's handoff/ - the recognized text never rides the reply,
        which read_handoff reads back.  The reply carries the route
        word, the OS version, the language and the per-page char
        counts with file names and digests alone."""
        _reject_unknown(args, {"path", "pages", "language", "name"})
        path_arg = _req_str(args, "path")
        pages = _opt_str(args, "pages")
        language = _opt_str(args, "language")
        if language is not None and not language.strip():
            raise ToolError("invalid_arguments")
        ocr = _import_tray_ocr()
        pdf = _import_tray_pdf()
        if pages is not None and not pages.strip():
            raise ToolError("invalid_arguments")
        name = _opt_str(args, "name")
        source, _rel = resolve_data(path_arg, self.spaces, need="file")
        system = ocr.current_system()
        # the PDF or the image decision rides the engine's own suffix
        # set; the page ranges ride the PDFs alone
        is_image = source.suffix.lower() in ocr.IMAGE_INPUT_EXTS
        if pages is not None and is_image:
            raise ToolError("invalid_arguments")
        if not is_image:
            if pages is None:
                raise ToolError("invalid_arguments")
            # the input check rides the engine's own reader (the closed
            # input words ride the refusal), the range check rides the
            # engine's own parser (the range words stay with the pdf
            # tool and answer the closed invalid-arguments word here)
            reader = self._ocr_open_source(source)
            if isinstance(reader, str):
                return self._ocr_refusal(reader, None, system, None)
            try:
                pdf.parse_ranges(pages, len(reader.pages))
            except ValueError:
                raise ToolError("invalid_arguments") from None
        langs = _run_engine(
            lambda: ocr.list_languages(system))
        tags = []
        if isinstance(langs, dict) and langs.get("ok"):
            tags = [str(tag) for tag in langs.get("languages") or []]
        else:
            word = (langs or {}).get("error")
            if word not in ocr.RESULT_WORDS:
                raise ToolError("run_failed")
            return self._ocr_refusal(word, None, system, None)
        # the language rides the engine's own pick; the omitted word is
        # the OS's own default (the first tag of the OS's own order)
        if language is not None:
            picked = ocr.pick_language(language, tags)
        else:
            picked = tags[0] if tags else ocr.LANGUAGE_MISSING
        if picked == ocr.LANGUAGE_MISSING:
            return self._ocr_refusal("language_missing", None, system,
                                     None, available=tags)
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        job = {"op": "ocr", "src": str(source), "out_dir": str(handoff),
               "ranges_text": pages or "", "language": picked}
        runner = ocr.OcrRunner(job, system=system)
        result = _run_engine(runner.run)
        word = result.get("word")
        if word:
            if word in ocr.RESULT_WORDS:
                available = tags if word == "language_missing" else None
                return self._ocr_refusal(word, result.get("route"),
                                         system, result.get("language"),
                                         available=available)
            raise ToolError("run_failed")
        return self._page_files_payload(result.get("rows") or [],
                                        outdir, "ocr_pages",
                                        route=result.get("route"),
                                        system_version=result.get(
                                            "system_version"),
                                        language=result.get("language"))

    @staticmethod
    def _ocr_open_source(source: Path):
        """The engine's own reader over one source, or the closed input
        word it refuses with: the run keeps both standard-output
        layers swapped away, and the engine's own words survive the
        isolation."""
        ocr = _import_tray_ocr()
        word = None

        def read():
            nonlocal word
            try:
                return ocr._open_pdf(source)
            except ValueError as error:
                word = str(error)
                return None

        reader = _run_engine(read)
        if reader is None:
            return word if word in ocr.RESULT_WORDS else "failed"
        return reader

    @staticmethod
    def _ocr_refusal(word, route, system, language,
                     available=None) -> dict:
        """The refusal reply: the engine's own word rides the error
        field beside the route, the OS version and the language - the
        same shape every refusal of the tool answers."""
        ocr = _import_tray_ocr()
        reply = {"error": word, "language": language, "ok": False,
                 "route": route,
                 "system_version": ocr.system_version(system),
                 "tool": "ocr_pages"}
        if available is not None:
            reply["available"] = list(available)
        return reply

    def _page_files_payload(self, rows, outdir: Path, tool: str,
                            **frame) -> dict:
        """The reply of the two page tools: the engine's own rows over
        the closed keys (the file name replaced by the numbered form
        under the flag), the output folder and the frame words - the
        file bodies never ride."""
        files = []
        pairs = {}
        for index, row in enumerate(rows, start=1):
            original = row.get("file")
            entry = dict(row)
            entry["file"] = original
            if self.numbered:
                entry["file"] = "%04d%s" % (index,
                                            Path(str(original))
                                            .suffix.lower())
                pairs[entry["file"]] = original
            files.append(entry)
        if self.numbered:
            _numbered_mapping(outdir, tool, pairs)
        reply = {"files": files, "ok": True,
                 "output_dir": outdir.name, "tool": tool}
        reply.update(frame)
        return reply

    # --- mask_folder -----------------------------------------------------

    def mask_folder(self, args) -> dict:
        """The folder-wide masking: the Tray's mask page folder lane
        runs the Redact engine over one folder and writes the masked
        tree into a fresh run folder's handoff/ - the reply carries the
        receipt's totals, symbols and per-file rows over the engine's
        own names, the Word documents' comment and property counts
        over the engine's own receipt keys, and never a file path, a
        body text or a masked value.  The two keep choices ride the
        engine's own flags and leave the properties and the comments
        in the output when they are on."""
        _reject_unknown(args, {"path", "rules", "keep_comments",
                               "keep_properties", "name"})
        path_arg = _req_str(args, "path")
        rules = args.get("rules")
        if not isinstance(rules, list) or any(
                not isinstance(item, str) for item in rules):
            raise ToolError("invalid_arguments")
        keep_comments = _opt_bool(args, "keep_comments") or False
        keep_properties = _opt_bool(args, "keep_properties") or False
        name = _opt_str(args, "name")
        target, _rel = resolve_data(path_arg, self.spaces, need="dir")
        count = _count_folder_files(target, exclude_vault=True)
        if count > self.spaces.max_files:
            raise ToolError("too_large")
        config_text = self._mask_config_text(rules)
        outdir = self.spaces.next_output_dir(name)
        # the engine creates its own output folder and refuses an
        # existing one, so the handoff folder starts absent and the
        # run's tree begins with what the engine wrote
        handoff = outdir / "handoff"
        with tempfile.TemporaryDirectory(prefix="sieve-mcp-mask-") as td:
            # the scratch config: the engine reads its own line grammar
            # from a file, the file dies with the run
            config_path = Path(td) / "rules.txt"
            config_path.write_text(config_text, encoding="utf-8")
            result = _run_engine(
                lambda: sieve_tray.mask_folder_run(
                    target, config_path, handoff,
                    keep_properties=keep_properties,
                    keep_comments=keep_comments))
        if result.get("config_error"):
            # the kind-level sentences embed the scratch config's own
            # path, so the closed word answers alone - the entry checks
            # above leave this seat unreachable
            raise ToolError("invalid_arguments")
        if not result.get("ok"):
            # the usage words (the engine's exit 2) ride the config's
            # own sentences; the read, the write and the strict exits
            # stay run failures
            line = result.get("stderr_line")
            if result.get("rc") == 2 and line and "\n" not in line:
                raise ToolError("invalid_arguments", detail=line)
            raise ToolError("run_failed")
        receipt = result.get("receipt") or {}
        rows = sieve_tray.mask_folder_rows(receipt)
        totals = {}
        for key, value in rows.get("totals") or []:
            totals[key] = value
        # the Word documents' own counts, summed over the receipt's
        # files with the engine's own receipt keys (zeros when no Word
        # document rode the run)
        docx = {"removed_comments": 0, "emptied_properties": 0}
        for record in receipt.get("files") or []:
            item = record.get("docx") or {}
            docx["removed_comments"] += int(item.get("removed_comments")
                                            or 0)
            docx["emptied_properties"] += int(
                item.get("emptied_properties") or 0)
        reply = {
            "docx": docx,
            "files": rows.get("files") or [],
            "ok": True,
            "output_dir": outdir.name,
            "symbols": rows.get("symbols") or [],
            "tool": "mask_folder",
            "totals": totals,
        }
        return reply

    @staticmethod
    def _mask_config_text(rules) -> str:
        """The Tray config text the rules array rides: one line per
        entry, the builtin kind behind its own prefix, the rest the
        rule kind - the engine's own line grammar, no interpretation
        added here."""
        lines = []
        for entry in rules:
            if "\n" in entry or "\r" in entry or not entry.strip():
                raise ToolError("invalid_arguments")
            if entry.startswith("builtin:"):
                rest = entry[len("builtin:"):]
                if not rest.strip():
                    raise ToolError("invalid_arguments")
                lines.append("builtin " + rest)
            else:
                lines.append("rule " + entry)
        return "\n".join(lines) + ("\n" if lines else "")

    # --- verify_anonymization ---------------------------------------------

    def verify_anonymization(self, args) -> dict:
        """The anonymized table's final check: the Tray's crowd verify
        lane judges the table against the config (the k and l overrides
        ride the engine's own parse) and the reply carries the engine's
        findings and reason words alone - no cell value, and nothing
        is written."""
        _reject_unknown(args, {"path", "config", "k", "l"})
        path_arg = _req_str(args, "path")
        config_arg = _req_str(args, "config")
        k = _opt_int(args, "k")
        l = _opt_int(args, "l")
        table, rel = resolve_data(path_arg, self.spaces, need="file")
        config_path, _config_rel = resolve_data(config_arg, self.spaces,
                                                need="file")
        if config_path.stat().st_size > self.spaces.max_file_bytes:
            raise ToolError("too_large")
        try:
            config_text = config_path.read_bytes().decode("utf-8",
                                                          "strict")
        except UnicodeDecodeError:
            raise ToolError("unsupported_type") from None
        if table.stat().st_size > self.spaces.max_file_bytes:
            raise ToolError("too_large")
        header, rows = self._crowd_table(table)
        overrides = {}
        if k is not None:
            overrides["k"] = k
        if l is not None:
            overrides["l"] = l

        def run():
            try:
                cfg = sieve_tray.crowd_parse_config(config_text,
                                                    **overrides)
            except _crowd_config_error() as exc:
                return {"sentence": str(exc)}
            verdict = sieve_tray.crowd_verify(header, rows, cfg)
            if isinstance(verdict, dict) and verdict.get("error"):
                return {"sentence": verdict["error"]}
            return {"findings": verdict.get("findings") or {},
                    "reasons": list(verdict.get("reasons") or [])}

        result = _run_engine(run)
        if "sentence" in result:
            raise ToolError("invalid_arguments",
                            detail=result["sentence"])
        body = dict(result.get("findings") or {})
        body["ok"] = True
        body["path"] = rel
        body["reasons"] = result.get("reasons") or []
        body["tool"] = "verify_anonymization"
        return {key: body[key] for key in sorted(body)}

    @staticmethod
    def _crowd_table(table: Path) -> tuple:
        """The table through the Tray's crowd input lane: the engine's
        own format detection and encoding policy answer, and the
        refusals ride the closed word with the engine's own line."""
        from sieve_crowd.model import InputError, InputRefused
        box = {}

        def read():
            try:
                header, rows, _notices = sieve_tray.crowd_read_table(table)
            except (InputError, InputRefused) as exc:
                box["refusal"] = str(exc)
                return None
            return header, rows

        read_out = _run_engine(read)
        if read_out is None:
            raise ToolError("invalid_arguments", detail=box["refusal"])
        return read_out

    # --- diff_versions -----------------------------------------------------

    def diff_versions(self, args) -> dict:
        """The version comparison: the diff engine lines up two
        versions of one document (the two text kinds, the two Word or
        ODF documents in either mix, or the two folders' text files in
        name order) and answers which sentences changed.  The reply
        carries the change counts, the tag words with their counts and
        the items still to confirm - the engine's own JSON, the
        sentence texts included, rides the run's handoff/ alone, which
        read_handoff reads back.  The `html` switch writes the engine's
        own self-contained report beside the JSON (its path rides the
        reply as `html_path`), and a Word or an ODF input that carries
        kinds the extraction did not take answers them as the `skipped`
        words."""
        _reject_unknown(args, {"old", "new", "lang", "review", "name",
                               "html"})
        old_arg = _req_str(args, "old")
        new_arg = _req_str(args, "new")
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in DIFF_LANGS:
            raise ToolError("invalid_arguments")
        review_arg = _opt_str(args, "review")
        html = _opt_bool(args, "html") or False
        name = _opt_str(args, "name")
        old, _old_rel = resolve_data(old_arg, self.spaces, need="either")
        new, _new_rel = resolve_data(new_arg, self.spaces, need="either")
        if old.is_dir() != new.is_dir():
            raise ToolError("invalid_arguments")
        text_suffixes = DIFF_SUFFIXES
        doc_suffixes = DIFF_SUFFIXES + DIFF_DOC_SUFFIXES
        if old.is_file():
            if old.suffix.lower() not in doc_suffixes \
                    or new.suffix.lower() not in doc_suffixes:
                raise ToolError("unsupported_type")
        else:
            for folder in (old, new):
                if not any(name.lower().endswith(text_suffixes)
                           for name in os.listdir(folder)
                           if (folder / name).is_file()):
                    raise ToolError("unsupported_type")
        review_entries = None
        if review_arg is not None:
            review_real, _review_rel = resolve_any(review_arg, self.spaces,
                                                   need="file")
            if review_real.stat().st_size > self.spaces.max_file_bytes:
                raise ToolError("too_large")
            review_entries = self._diff_review(review_real)
        result = _run_engine(lambda: self._diff_run(
            old, new, lang or DIFF_LANGS[0], review_entries))
        payload = result["payload"]
        skip_kinds = self._diff_skip_kinds(result["old_notices"],
                                           result["new_notices"])
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        json_bytes = (json.dumps(payload, ensure_ascii=False, indent=1,
                                 sort_keys=True) + "\n").encode("utf-8")
        (handoff / "diff.json").write_bytes(json_bytes)
        if html:
            diff_html = _import_diff_html()
            html_text = diff_html.render_diff_html(
                result["result"], old.name, new.name,
                result["old_notices"], result["new_notices"])
            (handoff / "diff.html").write_bytes(
                html_text.encode("utf-8"))
        counts = payload.get("counts") or {}
        pending = sum(1 for row in payload.get("changes") or []
                      if row.get("status") == "pending")
        reply = {
            "counts": {key: int(counts.get(key) or 0)
                       for key in ("replaced", "added", "removed",
                                   "moved", "unchanged")},
        }
        if html:
            reply["html_path"] = "%s/handoff/diff.html" % outdir.name
        reply["json_path"] = "%s/handoff/diff.json" % outdir.name
        reply["ok"] = True
        reply["output_dir"] = outdir.name
        reply["pending"] = pending
        if skip_kinds:
            reply["skipped"] = list(skip_kinds)
        reply["tags"] = dict((counts.get("tags") or {}))
        reply["tool"] = "diff_versions"
        return reply

    @staticmethod
    def _diff_review(review_real: Path) -> dict:
        """The confirmation record through the engine's own two
        readers: the review state first, then the confirmation record,
        whose sentences arrive as checked.  A file in neither shape
        answers the closed word (the engine's own text never
        leaves)."""
        diff_engine = _import_diff_engine()
        box = {}

        def read():
            first = None
            try:
                return diff_engine.load_review_file(str(review_real))
            except diff_engine.DiffInputError as error:
                first = error
            try:
                return diff_engine.audit_entries_as_review(
                    diff_engine.load_diff_audit_tags(str(review_real)))
            except (diff_engine.DiffInputError,
                    diff_engine.TagFileError):
                box["reason"] = str(first)
                return None

        entries = _run_engine(read)
        if entries is None:
            raise ToolError("invalid_arguments")
        return entries

    @staticmethod
    def _diff_run(old: Path, new: Path, lang: str,
                  review_entries) -> dict:
        """One comparison over the engine's own diff lane: the two
        inputs read as text (the byte-order mark accepted, a Word or an
        ODF document through the engine's own reader), the engine
        called once.  The inputs are only read."""
        diff_engine = _import_diff_engine()
        old_documents, old_shas, old_is_dir, old_notices = \
            _diff_bundle(old)
        new_documents, new_shas, new_is_dir, new_notices = \
            _diff_bundle(new)
        result = diff_engine.diff_documents(
            old_documents, new_documents,
            lang=lang,
            directory_mode=old_is_dir,
            review_entries=review_entries or None,
            order="position",
            old_sha256=(old_shas if old_is_dir
                        else list(old_shas.values())[0]),
            new_sha256=(new_shas if new_is_dir
                        else list(new_shas.values())[0]),
            version=_diff_version())
        return {"payload": result.payload,
                "review_out": result.review_out,
                "old_sentence_count": result.old_sentence_count,
                "new_sentence_count": result.new_sentence_count,
                "result": result,
                "old_notices": tuple(old_notices),
                "new_notices": tuple(new_notices)}

    @staticmethod
    def _diff_skip_kinds(old_notices: tuple, new_notices: tuple) -> tuple:
        """The kinds both document inputs did not hand over, in the
        engine's own declaration order - the closed words ride the
        engine's own vocabulary, read at call time.  A line outside the
        engine's own words fails closed."""
        doc_input = _import_diff_doc_input()
        order = {kind: index for index, kind
                 in enumerate(doc_input.DOC_SKIPPED_KINDS)}
        words = set()
        for line in tuple(old_notices) + tuple(new_notices):
            word = line.split(" ", 1)[1].strip() if " " in line else ""
            if word not in order:
                raise ToolError("run_failed")
            words.add(word)
        return tuple(sorted(words, key=lambda kind: order[kind]))

    # --- link_tables -------------------------------------------------------

    def link_tables(self, args) -> dict:
        """The external-table match: the engine observes how many rows
        of the published table match the rows of one external table on
        the matched columns.  The reply carries the bucket counts, the
        per-mille share and the leave-one-out counts beside the column
        names - no cell value ever enters the reply, and nothing is
        written."""
        _reject_unknown(args, {"public", "external", "config",
                               "columns", "name"})
        public_arg = _req_str(args, "public")
        external_arg = _req_str(args, "external")
        config_arg = _req_str(args, "config")
        columns = args.get("columns")
        if not isinstance(columns, list) or not columns or any(
                not isinstance(item, str) or not item
                for item in columns):
            raise ToolError("invalid_arguments")
        # the name is part of the argument set; the observation writes
        # nothing, so no folder is made and the value stays unread
        _opt_str(args, "name")
        public, public_rel = resolve_data(public_arg, self.spaces,
                                          need="file")
        external, external_rel = resolve_data(external_arg, self.spaces,
                                              need="file")
        config_path, _config_rel = resolve_data(config_arg, self.spaces,
                                                need="file")
        if config_path.stat().st_size > self.spaces.max_file_bytes:
            raise ToolError("too_large")
        try:
            config_text = config_path.read_bytes().decode("utf-8",
                                                          "strict")
        except UnicodeDecodeError:
            raise ToolError("unsupported_type") from None
        header, rows = self._crowd_table(public)
        ext_header, ext_rows = self._crowd_table(external)
        link = _import_crowd_link()

        def run():
            try:
                cfg = sieve_tray.crowd_parse_config(config_text)
            except _crowd_config_error() as exc:
                return {"sentence": str(exc)}
            try:
                return link.link_table(header, rows, ext_header,
                                       ext_rows, cfg, columns)
            except _crowd_config_error() as exc:
                return {"sentence": str(exc)}

        result = _run_engine(run)
        if "sentence" in result:
            raise ToolError("invalid_arguments",
                            detail=result["sentence"])
        return {
            "external": external_rel,
            "external_records": int(result.get("external_records") or 0),
            "leave_one_out": [{"without": row.get("without"),
                               "single_match": int(row.get("single_match")
                                                    or 0)}
                              for row in result.get("leave_one_out") or []],
            "matches": dict(result.get("matches") or {}),
            "ok": True,
            "on": [{"table": pair.get("table"),
                    "external": pair.get("external")}
                   for pair in result.get("on") or []],
            "one_match_permille": int(result.get("one_match_permille")
                                      or 0),
            "path": public_rel,
            "public_records": int(result.get("public_records") or 0),
            "tool": "link_tables",
        }

    # --- list_properties ---------------------------------------------------

    def list_properties(self, args) -> dict:
        """The property inventory of a note folder, read-only: the key
        words with their usage counts and types, the key variant pairs
        and, when asked, the top values with their counts - the note
        bodies stay out."""
        _reject_unknown(args, {"path", "with_values", "top"})
        path_arg = _req_str(args, "path")
        with_values = _opt_bool(args, "with_values") or False
        top = _opt_int_min1(args, "top")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        result = _run_engine(
            lambda: sieve_notes.props_inventory_vault(
                str(target), top=top if top is not None else 20))
        if result.get("error"):
            raise ToolError("invalid_arguments")
        keys = []
        for row in result.get("keys") or []:
            entry = {"key": row.get("key"),
                     "notes": int(row.get("notes") or 0),
                     "types": list(row.get("types") or [])}
            if with_values:
                entry["values"] = [{"value": item.get("value"),
                                    "count": int(item.get("count") or 0)}
                                   for item in row.get("values") or []]
            keys.append(entry)
        totals = result.get("totals") or {}
        return {
            "key_variants": [list(pair) for pair
                             in result.get("key_variants") or []],
            "keys": keys,
            "ok": True,
            "path": rel,
            "totals": {"notes": int(totals.get("notes") or 0),
                       "keys": int(totals.get("keys") or 0),
                       "key_variants": int(totals.get("key_variants")
                                           or 0)},
            "tool": "list_properties",
        }

    # --- observe_properties ------------------------------------------------

    def observe_properties(self, args) -> dict:
        """The property findings of a note folder against the
        definition file, read-only: the finding kind words with their
        counts and the per-note findings with the key names - the
        property values never enter the reply."""
        _reject_unknown(args, {"path", "schema"})
        path_arg = _req_str(args, "path")
        schema_arg = _opt_str(args, "schema")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        schema_real = None
        if schema_arg is not None:
            schema_real, _schema_rel = resolve_data(schema_arg,
                                                    self.spaces,
                                                    need="file")
            if schema_real.stat().st_size > self.spaces.max_file_bytes:
                raise ToolError("too_large")
        result = _run_engine(
            lambda: sieve_notes.diagnose_vault(
                str(target), properties=True,
                properties_schema=(str(schema_real)
                                   if schema_real is not None else None)))
        if result.get("error"):
            # the definition file's own reason word (the engine's
            # closed set) rides the detail field
            raise ToolError("invalid_arguments",
                            detail=(result.get("reason") or "-"))
        kinds = set(sieve_notes.PROP_FINDING_KINDS)
        counts = {word: int((result.get("counts") or {}).get(word) or 0)
                  for word in sieve_notes.PROP_FINDING_KINDS}
        notes = []
        for finding in result.get("findings") or []:
            if finding.get("kind") not in kinds:
                continue
            row = {"kind": finding.get("kind")}
            if finding.get("name") is not None:
                row["name"] = finding.get("name")
            if notes and notes[-1]["note"] == finding.get("note"):
                notes[-1]["findings"].append(row)
            else:
                notes.append({"note": finding.get("note"),
                              "findings": [row]})
        return {
            "counts": counts,
            "notes": notes,
            "ok": True,
            "path": rel,
            "tool": "observe_properties",
        }

    # --- edit_properties ---------------------------------------------------

    def edit_properties(self, args) -> dict:
        """The property edit: the chosen notes' copies are made into a
        fresh run folder's handoff/ and the operations apply to the
        copies only - the originals never change.  The reply carries
        the changed and the rejected note counts with the engine's own
        reason words and the per-note line counts; the engine's own
        operation document rides the run's handoff/ beside the
        copies."""
        _reject_unknown(args, {"path", "ops", "notes", "name",
                               "search"})
        path_arg = _req_str(args, "path")
        ops = args.get("ops")
        if not isinstance(ops, list) or any(
                not isinstance(item, dict) for item in ops):
            raise ToolError("invalid_arguments")
        name = _opt_str(args, "name")
        search = _opt_str(args, "search")
        vault, _vault_rel = resolve_data(path_arg, self.spaces, need="dir")
        rels = self._props_note_rels(args, vault)
        where = ()
        if search is not None:
            # the saved search's predicates ride the engine's where
            # list (AND, the engine's own combined-condition order):
            # the refusals answer before the output folder exists, and
            # the predicates judge the copies (byte-identical to the
            # originals), so the matched notes alone take the ops
            where = self._saved_search_where(vault, search)
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        local = outdir / "local"
        local.mkdir()
        for rel in rels:
            source = vault.joinpath(*rel.split("/"))
            dest = handoff.joinpath(*rel.split("/"))
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        # the engine's own operation document rides the run's handoff/
        # (the same shape the engine's --ops file carries)
        ops_bytes = (json.dumps({"schema": 1, "ops": ops},
                                ensure_ascii=False, indent=1,
                                sort_keys=True) + "\n").encode("utf-8")
        (handoff / "props-ops.json").write_bytes(ops_bytes)
        result = _run_engine(
            lambda: sieve_notes.props_apply_vault(
                str(handoff), ops=ops, notes=(), where=where,
                execute=True,
                undo_log_path=str(local / "undo.json")))
        if result.get("error"):
            raise ToolError("invalid_arguments")
        if result.get("blocked"):
            raise ToolError("run_failed")
        reject_words = {}
        notes_rows = []
        for row in result.get("notes") or []:
            entry = {"path": row.get("path"),
                     "changed_lines": len(row.get("changes") or [])}
            for reject in row.get("rejects") or []:
                word = reject.get("word")
                reject_words[word] = reject_words.get(word, 0) + 1
                entry["reject"] = word
            notes_rows.append(entry)
        totals = result.get("totals") or {}
        return {
            "changed": int(totals.get("changed") or 0),
            "notes": notes_rows,
            "ok": True,
            "output_dir": outdir.name,
            "reject_words": {word: reject_words[word]
                             for word in sorted(reject_words)},
            "rejected": int(totals.get("rejected") or 0),
            "tool": "edit_properties",
        }

    def _props_note_rels(self, args, vault: Path) -> list:
        """The chosen notes' relative paths: the given paths resolved
        inside the vault, or the engine's own note enumeration when no
        path rides.  Every rel is a vault-relative POSIX form."""
        raw = args.get("notes")
        if raw is None or raw == []:
            result = _run_engine(
                lambda: sieve_notes.index_vault(str(vault)))
            if result.get("error"):
                raise ToolError("invalid_arguments")
            return [row.get("path") for row in result.get("notes") or []]
        if not isinstance(raw, list) or any(
                not isinstance(item, str) or not item for item in raw):
            raise ToolError("invalid_arguments")
        rels = []
        for item in raw:
            real, _base, rel = (
                _resolve_relative(item, [vault])
                if not Path(item).is_absolute()
                else _resolve_absolute(item, [vault]))
            _finish(real, _base, rel, "file")
            rels.append(rel.as_posix())
        return rels

    # --- list_diagrams ------------------------------------------------------

    def list_diagrams(self, args) -> dict:
        """The diagram listing: the ` ```mermaid ` and ` ```chart `
        fences of one note or a note folder, numbered the engine's own
        way (one 1-based number over both kinds in the note's order,
        the same count the diagram command's `block` argument rides).
        The reply carries the fence lines, the closed kind words, the
        `ok` word of each block and the per-kind notice and error
        counts alone - the code lines and the labels stay out.  The
        listing writes nothing."""
        _reject_unknown(args, {"path"})
        path_arg = _req_str(args, "path")
        target, rel = resolve_data(path_arg, self.spaces, need="either")
        if target.is_dir():
            if _count_folder_files(target,
                                   exclude_vault=True) \
                    > self.spaces.max_files:
                raise ToolError("too_large")
            note_rels = [item for item in sieve_notes._walk_vault(
                target, False)[0] if item.lower().endswith(".md")]
            cut = len(note_rels) > MAP_REPLY_CAP
            numbers = (_map_numbers(note_rels) if self.numbered else None)
            rows = []
            for item in note_rels[:MAP_REPLY_CAP]:
                rows.append(self._diagram_row_of_note(
                    target / item, item, numbers))
            note_count = len(note_rels)
        else:
            if target.suffix.lower() != ".md":
                raise ToolError("unsupported_type")
            cut = False
            numbers = (_map_numbers([rel]) if self.numbered else None)
            rows = [self._diagram_row_of_note(target, rel, numbers)]
            note_count = 1
        total_blocks = sum((row.get("blocks_total")
                            if row.get("blocks_total") is not None
                            else len(row.get("blocks") or []))
                           for row in rows)
        cut = cut or any(row.get("truncated") for row in rows)
        payload = {
            "notes": rows,
            "ok": True,
            "path": rel,
            "tool": "list_diagrams",
            "totals": {"blocks": total_blocks, "notes": note_count},
        }
        if cut:
            payload["truncated"] = True
        return payload

    def _diagram_row_of_note(self, path: Path, rel: str, numbers) -> dict:
        """One note's diagram rows: the fences found and rendered, or
        the engine's own skip word when the note does not read (the
        same words the engine's index answers)."""
        note = self._observe_note(rel, numbers)
        data, reason = sieve_notes._read_note_bytes(
            path, self.spaces.max_file_bytes)
        if reason is not None:
            return {"note": note, "state": reason}
        text, decode_reason = sieve_notes._decode_policy(data)
        if decode_reason is not None:
            return {"note": note, "state": decode_reason}
        blocks = [dict(row, lang="mermaid")
                  for row in sieve_notes.find_mermaid_blocks(text)]
        blocks += [dict(row, lang="chart")
                   for row in sieve_notes.find_chart_blocks(text)]
        blocks.sort(key=lambda row: row["start"])
        whole = len(blocks)
        rows = []
        for index, block in enumerate(blocks[:MAP_REPLY_CAP], start=1):
            if block["lang"] == "chart":
                result = _run_engine(
                    lambda body=block["body"]: sieve_notes.render_chart(body))
            else:
                result = _run_engine(
                    lambda body=block["body"]: sieve_notes.render_mermaid(body))
            notices = {}
            for row in result["notices"]:
                word = row["kind"]
                notices[word] = notices.get(word, 0) + 1
            errors = {}
            for row in result["errors"]:
                word = row["word"]
                errors[word] = errors.get(word, 0) + 1
            rows.append({
                "end": block["end"],
                "errors": {word: errors[word] for word in sorted(errors)},
                "index": index,
                "lang": block["lang"],
                "notices": {word: notices[word]
                            for word in sorted(notices)},
                "ok": not result["errors"],
                "start": block["start"],
            })
        if whole > MAP_REPLY_CAP:
            # the whole count rides beside the cut list, the same seat
            # the observation's totals ride
            return {"blocks": rows, "blocks_total": whole, "note": note,
                    "truncated": True}
        return {"blocks": rows, "note": note}

    # --- render_diagram -----------------------------------------------------

    def render_diagram(self, args) -> dict:
        """The diagram render: one ` ```mermaid ` or ` ```chart ` block
        of one note (or one bare code file) drawn as the deterministic
        SVG into a fresh run folder's handoff/diagram.svg - the
        originals never change.  The reply carries the engine's own
        count items, the {kind, line} notice and error rows and the
        drawn file's name with its size alone; the labels and the code
        lines stay out.  A render the errors stop writes nothing, and
        the reply answers ok: false with the exit code the engine's
        own command answers to the same input."""
        _reject_unknown(args, {"path", "block", "lang", "name"})
        path_arg = _req_str(args, "path")
        block = _opt_int_min1(args, "block")
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in DIAGRAM_LANGS:
            raise ToolError("invalid_arguments")
        name = _opt_str(args, "name")
        target, rel = resolve_data(path_arg, self.spaces, need="file")
        data, reason = sieve_notes._read_note_bytes(
            target, self.spaces.max_file_bytes)
        if reason == "too_large":
            raise ToolError("too_large")
        if reason is not None:
            raise ToolError("run_failed")
        text, decode_reason = sieve_notes._decode_policy(data)
        if decode_reason is not None:
            raise ToolError("unsupported_type")
        code, kind = self._diagram_block_code(text, block or 1)
        options = {} if lang in (None, "auto") else {"lang": lang}
        if kind == "chart":
            result = _run_engine(
                lambda: sieve_notes.render_chart(code, **options))
        else:
            result = _run_engine(
                lambda: sieve_notes.render_mermaid(code, **options))
        notices = [{"kind": row["kind"], "line": row["line"]}
                   for row in result["notices"]]
        errors = [{"kind": row["word"], "line": row["line"]}
                  for row in result["errors"]]
        exit_code = 0 if not result["errors"] and not result["notices"] \
            else 1
        payload = {
            "errors": errors,
            "exit_code": exit_code,
            "notices": notices,
            "ok": result["svg"] is not None,
            "tool": "render_diagram",
        }
        payload.update(self._diagram_count_items(result))
        if result["svg"] is None:
            return payload
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        svg_bytes = result["svg"].encode("utf-8")
        final_name = DIAGRAM_OUTPUT_NAME
        if self.numbered:
            final_name = "0001.svg"
        (handoff / final_name).write_bytes(svg_bytes)
        if self.numbered:
            _numbered_mapping(outdir, "render_diagram",
                              {final_name: DIAGRAM_OUTPUT_NAME})
        payload["files"] = [{"bytes": len(svg_bytes), "name": final_name}]
        payload["output_dir"] = outdir.name
        return payload

    @staticmethod
    def _diagram_block_code(text: str, block: int) -> tuple:
        """The code and the kind of the block the `block` argument
        names, counted the engine's own way: one 1-based number over
        the ` ```mermaid ` and ` ```chart ` fences in the file's order;
        a file with no fence rides as the bare code (the first
        non-blank line names the notation, the same rule the engine's
        diagram command answers)."""
        blocks = [dict(row, lang="mermaid")
                  for row in sieve_notes.find_mermaid_blocks(text)]
        blocks += [dict(row, lang="chart")
                   for row in sieve_notes.find_chart_blocks(text)]
        blocks.sort(key=lambda row: row["start"])
        if blocks:
            if block < 1 or block > len(blocks):
                raise ToolError("invalid_arguments",
                                detail="block_not_found")
            return blocks[block - 1]["body"], blocks[block - 1]["lang"]
        nodes, _lines = sieve_notes._parse_document(
            sieve_notes._normalize_text(text))
        if any(node["type"] == "code" and not node.get("indented")
               for node in nodes):
            raise ToolError("invalid_arguments", detail="block_not_found")
        first = ""
        for raw in text.split("\n"):
            if raw.strip():
                first = raw.strip()
                break
        return text, ("chart" if first.startswith("type:") else "mermaid")

    @staticmethod
    def _diagram_count_items(result: dict) -> dict:
        """The engine's own count items (the `--json` field names, one
        pair per diagram shape; the timeline answers before the gantt,
        whose `sections` key it shares, and the journey answers before
        the gantt too, whose `actors` key only the journey carries).
        The XY chart answers the series count beside the label count,
        the chart fence and the pie answer it beside the point count,
        so the pairs ride the point count first and the label count
        second.  The open tail takes every integer item the engine
        answered as it is, under the engine's own name, with the known
        headers aside - a shape this version does not name a pair for
        rides whole instead of turning the render into a failure."""
        if "events" in result:
            return {"events": result["events"],
                    "periods": result["periods"],
                    "sections": result["sections"]}
        if "actors" in result:
            return {"sections": result["sections"],
                    "tasks": result["tasks"],
                    "actors": result["actors"]}
        if "sections" in result:
            return {"sections": result["sections"],
                    "tasks": result["tasks"]}
        if "messages" in result:
            return {"messages": result["messages"],
                    "participants": result["participants"]}
        if "entities" in result:
            return {"entities": result["entities"],
                    "relations": result["relations"]}
        if "depth" in result:
            return {"depth": result["depth"], "nodes": result["nodes"]}
        if "series" in result and "points" in result:
            return {"series": result["series"], "points": result["points"]}
        if "series" in result and "labels" in result:
            return {"series": result["series"],
                    "labels": result["labels"]}
        return {key: value for key, value in result.items()
                if isinstance(value, int)
                and key not in _DIAGRAM_RESULT_HEADERS}

    # --- list_canvases ------------------------------------------------------

    def list_canvases(self, args) -> dict:
        """The canvas listing: the `.canvas` files of a vault or a
        folder, read-only, one row per canvas in the walk order (the
        folders that start with a dot ride out, the same walk the
        engine's own listing runs).  The reply carries the
        vault-relative path, the node, edge, file-node and missing
        counts and the status word of each canvas (the first error
        word, or the read reason, or `ok`) and the totals alone - no
        node text, no label, no file path of a `file` node, no link
        address and no node or edge id ever enters it."""
        _reject_unknown(args, {"path"})
        path_arg = _req_str(args, "path")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        if _count_folder_files(target,
                               exclude_vault=True) > self.spaces.max_files:
            raise ToolError("too_large")
        data = _run_engine(lambda: sieve_notes.list_canvases(str(target)))
        if not isinstance(data, dict) or "error" in data \
                or not isinstance(data.get("canvases"), list):
            raise ToolError("run_failed")
        numbers = (_map_numbers([row.get("path") for row in data["canvases"]])
                   if self.numbered else None)
        rows = []
        for row in data["canvases"]:
            rows.append({
                "edges": row.get("edges"),
                "files": row.get("files"),
                "missing": row.get("missing"),
                "nodes": row.get("nodes"),
                "path": self._observe_note(row.get("path"), numbers),
                "status": row.get("status"),
            })
        return {"canvases": rows, "ok": True, "path": rel,
                "tool": "list_canvases", "totals": data.get("totals") or {}}

    # --- render_canvas ------------------------------------------------------

    def render_canvas(self, args) -> dict:
        """The canvas render: one `.canvas` file drawn as the
        deterministic SVG into a fresh output folder's
        handoff/canvas.svg - the original never changes.  The `file`
        nodes resolve against the file's own vault (the first parent
        that carries the vault folders, the same rule the engine's
        canvas command runs).  The reply carries the node, edge and
        group counts, the {kind, target, index} notice and error rows
        (the node or edge position of the defect; an id never rides)
        and the drawn file's name with its size alone - the node
        texts, the labels and the link addresses ride the SVG file
        alone, which read_handoff reads back.  A render the errors
        stop writes nothing and answers ok: false."""
        _reject_unknown(args, {"path", "lang", "name"})
        path_arg = _req_str(args, "path")
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in DIAGRAM_LANGS:
            raise ToolError("invalid_arguments")
        name = _opt_str(args, "name")
        target, rel = resolve_data(path_arg, self.spaces, need="file")
        if target.suffix.lower() != ".canvas":
            raise ToolError("unsupported_type")
        data, reason = sieve_notes._read_note_bytes(
            target, self.spaces.max_file_bytes)
        if reason == "too_large":
            raise ToolError("too_large")
        if reason is not None:
            raise ToolError("run_failed")
        text, decode_reason = sieve_notes._decode_policy(data)
        if decode_reason is not None:
            raise ToolError("unsupported_type")
        vault = sieve_notes._canvas_default_vault(target)
        options = {} if lang in (None, "auto") else {"lang": lang}
        result = _run_engine(
            lambda: sieve_notes.render_canvas(text, vault=vault, **options))
        # the notices carry the engine's own node id; the closed reply
        # turns it into the one-based node number (a fresh parse of
        # the same text maps the ids - a notice only rides when the
        # parse carried no error, so the array positions are the
        # engine's own)
        index_of = None
        if result["notices"]:
            st = sieve_notes._canvas_parse(text, vault)
            index_of = {node["id"]: node["index"] for node in st.nodes}
        notices = []
        for row in result["notices"]:
            index = index_of.get(row.get("id")) \
                if isinstance(index_of, dict) else None
            if not isinstance(index, int):
                raise ToolError("run_failed")
            notices.append({"index": index, "kind": row.get("kind"),
                            "target": "node"})
        errors = []
        for row in result["errors"]:
            entry = {"kind": row.get("word")}
            if row.get("kind") is not None and row.get("index") is not None:
                entry = {"index": row.get("index"), "kind": row.get("word"),
                         "target": row.get("kind")}
            errors.append(entry)
        payload = {
            "edges": result["edges"],
            "errors": errors,
            "groups": result["groups"],
            "nodes": result["nodes"],
            "notices": notices,
            "ok": result["svg"] is not None,
            "tool": "render_canvas",
        }
        if result["svg"] is None:
            return payload
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        svg_bytes = result["svg"].encode("utf-8")
        final_name = CANVAS_OUTPUT_NAME
        if self.numbered:
            final_name = "0001.svg"
        (handoff / final_name).write_bytes(svg_bytes)
        if self.numbered:
            _numbered_mapping(outdir, "render_canvas",
                              {final_name: CANVAS_OUTPUT_NAME})
        payload["files"] = [{"bytes": len(svg_bytes), "name": final_name}]
        payload["output_dir"] = outdir.name
        return payload

    # --- render_graph -------------------------------------------------------

    def render_graph(self, args) -> dict:
        """The graph render: the link graph of a note folder drawn as
        the deterministic SVG into a fresh run folder's
        handoff/graph.svg - the originals never change.  The reply
        carries the drawn graph's counts alone: the node, edge and
        component counts, the color groups with their colors when the
        run colors by tag or folder, and the focused word when the run
        narrowed to one note's neighborhood (a saved search's name and
        the `where` predicates narrow the drawn notes beside the
        focus).  The note names ride the SVG file alone, which
        read_handoff reads back.  A focus that names no note and a
        filter that keeps no note answer the engine's own closed words,
        and nothing is written."""
        _reject_unknown(args, {"path", "focus", "depth", "search",
                               "where", "color_by", "theme",
                               "mark_orphans", "aliases", "name"})
        path_arg = _req_str(args, "path")
        focus = _opt_str(args, "focus")
        depth = _opt_int(args, "depth")
        if depth is not None and focus is None:
            # the neighborhood depth shapes one note's surroundings; a
            # depth without a focus narrows nothing
            raise ToolError("invalid_arguments")
        if depth is not None and not 1 <= depth <= 5:
            raise ToolError("invalid_arguments")
        search = _opt_str(args, "search")
        where = _opt_str_list(args, "where") or []
        color_by = _opt_str(args, "color_by")
        if color_by is not None \
                and color_by not in sieve_notes.GRAPH_COLOR_KEYS:
            raise ToolError("invalid_arguments")
        theme = _opt_str(args, "theme")
        if theme is not None and theme not in sieve_notes.GRAPH_THEMES:
            raise ToolError("invalid_arguments")
        mark_orphans = _opt_bool(args, "mark_orphans") or False
        aliases = _opt_bool(args, "aliases") or False
        name = _opt_str(args, "name")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        if _count_folder_files(target,
                               exclude_vault=True) > self.spaces.max_files:
            raise ToolError("too_large")
        # the node cap rides the server's own per-run file count, the
        # same seat the link map draws with
        result = _run_engine(lambda: sieve_notes.graph_vault(
            target, view="links", fmt="svg", depth=depth,
            max_nodes=self.spaces.max_files, aliases=aliases,
            focus=focus, search=search, where=where,
            color_by=color_by or "none", theme=theme or "fixed",
            mark_orphans=mark_orphans))
        if not isinstance(result, dict) or "error" in result:
            word = result.get("error") if isinstance(result, dict) \
                else None
            if word in sieve_notes.GRAPH_ERROR_WORDS:
                raise ToolError("invalid_arguments", detail=word)
            raise ToolError("run_failed")
        svg_text = result.get("output_text")
        if not isinstance(svg_text, str) or not svg_text:
            raise ToolError("run_failed")
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        svg_bytes = svg_text.encode("utf-8")
        final_name = GRAPH_OUTPUT_NAME
        if self.numbered:
            final_name = "0001.svg"
        (handoff / final_name).write_bytes(svg_bytes)
        if self.numbered:
            _numbered_mapping(outdir, "render_graph",
                              {final_name: GRAPH_OUTPUT_NAME})
        groups = result.get("groups")
        payload = {
            "components": len(result.get("components") or []),
            "edges": len(result.get("edges") or []),
            "files": [{"bytes": len(svg_bytes), "name": final_name}],
        }
        if focus is not None:
            payload["focused"] = True
        if isinstance(groups, list):
            payload["groups"] = [{"color": row.get("color"),
                                  "count": row.get("count"),
                                  "key": row.get("key")}
                                 for row in groups
                                 if isinstance(row, dict)]
        payload["nodes"] = len(result.get("nodes") or [])
        payload["ok"] = True
        payload["output_dir"] = outdir.name
        payload["tool"] = "render_graph"
        return payload

    # --- render_calendar ----------------------------------------------------

    def render_calendar(self, args) -> dict:
        """The calendar render: the dated notes of one month draw as
        the deterministic month grid into a fresh run folder's
        handoff/calendar.svg - the originals never change.  The date
        of a note follows the engine's own date-pages rule (the
        frontmatter `date` first, else a `YYYY-MM-DD` file stem), the
        week start and the weekday words shape the drawn grid, and the
        grid draws even for a month without dated notes.  With the
        `tasks` switch the due tasks of the month ride the drawn grid
        beside the dated notes (the engine's own marks), and the reply
        carries the due-task counts per day with the month total
        beside.  The reply carries the calendar's numbers alone: the
        asked month, the week start, the row count, the month total
        and the per-day counts (the zero days stay out) - no note
        name, no heading, no task text and no second month enters the
        reply, and the drawn file reads back through read_handoff.  A
        month outside the closed form answers the engine's own word,
        and nothing is written."""
        _reject_unknown(args, {"path", "month", "year", "week_start",
                               "lang", "aliases", "name", "tasks"})
        path_arg = _req_str(args, "path")
        month = _opt_str(args, "month")
        year = _opt_int(args, "year")
        week_start = _opt_str(args, "week_start")
        if week_start is not None \
                and week_start not in sieve_notes.CALENDAR_WEEK_STARTS:
            raise ToolError("invalid_arguments")
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in sieve_notes.CALENDAR_LANGS:
            raise ToolError("invalid_arguments")
        aliases = _opt_bool(args, "aliases") or False
        tasks = _opt_bool(args, "tasks") or False
        name = _opt_str(args, "name")
        # 0.21.0: exactly one of the month and the year rides - both or
        # neither answer invalid_arguments, and the year carries no
        # tasks overlay (the engine's year call takes none)
        if year is not None:
            if month is not None:
                raise ToolError("invalid_arguments")
            if tasks:
                raise ToolError("invalid_arguments")
            if year < 1900 or year > 2999:
                raise ToolError("invalid_arguments", detail="bad_year")
        elif month is None:
            raise ToolError("invalid_arguments")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        if _count_folder_files(target,
                               exclude_vault=True) > self.spaces.max_files:
            raise ToolError("too_large")
        if year is not None:
            result = _run_engine(lambda: sieve_notes.calendar_year(
                target, year, week_start=week_start or "mon", fmt="svg",
                lang=lang or "auto", aliases=aliases))
            if not isinstance(result, dict) or "error" in result:
                word = result.get("error") if isinstance(result, dict) \
                    else None
                if word in sieve_notes.CALENDAR_ERROR_WORDS:
                    raise ToolError("invalid_arguments", detail=word)
                raise ToolError("run_failed")
            return self._calendar_year_reply(result, name)
        result = _run_engine(lambda: sieve_notes.calendar_month(
            target, month, week_start=week_start or "mon", fmt="svg",
            lang=lang or "auto", aliases=aliases, tasks=tasks))
        if not isinstance(result, dict) or "error" in result:
            word = result.get("error") if isinstance(result, dict) \
                else None
            if word in sieve_notes.CALENDAR_ERROR_WORDS:
                raise ToolError("invalid_arguments", detail=word)
            raise ToolError("run_failed")
        svg_text = result.get("output_text")
        if not isinstance(svg_text, str) or not svg_text:
            raise ToolError("run_failed")
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        svg_bytes = svg_text.encode("utf-8")
        final_name = CALENDAR_OUTPUT_NAME
        if self.numbered:
            final_name = "0001.svg"
        (handoff / final_name).write_bytes(svg_bytes)
        if self.numbered:
            _numbered_mapping(outdir, "render_calendar",
                              {final_name: CALENDAR_OUTPUT_NAME})
        days = []
        for row in (result.get("days") or []):
            if not isinstance(row, dict):
                continue
            # the engine's own field names ride as they are: a field
            # the row does not carry stays out (the plain rows carry
            # the count alone, the task fields ride the days with due
            # tasks)
            entry = {"day": row.get("day")}
            if "count" in row:
                entry["count"] = row.get("count")
            if tasks:
                for key in ("tasks", "tasks_open", "tasks_done",
                            "tasks_other"):
                    if key in row:
                        entry[key] = row.get(key)
            days.append(entry)
        payload = {
            "days": days,
            "files": [{"bytes": len(svg_bytes), "name": final_name}],
            "month": result.get("month"),
            "ok": True,
            "output_dir": outdir.name,
        }
        if tasks:
            payload["tasks_total"] = result.get("tasks_total")
        payload["tool"] = "render_calendar"
        payload["total"] = result.get("total")
        payload["week_start"] = result.get("week_start")
        payload["weeks"] = result.get("weeks")
        return payload

    def _calendar_year_reply(self, result, name):
        """The year render's reply (0.21.0): the month reply's own
        shapes with the `year` in the month's place - the asked year,
        the week start, the row count, the year total, the count of
        the months that carry a dated note and the dated days (the
        zero days stay out).  No note name, no heading and no month
        table enters the reply."""
        svg_text = result.get("output_text")
        if not isinstance(svg_text, str) or not svg_text:
            raise ToolError("run_failed")
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        svg_bytes = svg_text.encode("utf-8")
        final_name = CALENDAR_OUTPUT_NAME
        if self.numbered:
            final_name = "0001.svg"
        (handoff / final_name).write_bytes(svg_bytes)
        if self.numbered:
            _numbered_mapping(outdir, "render_calendar",
                              {final_name: CALENDAR_OUTPUT_NAME})
        days = []
        for row in (result.get("days") or []):
            if not isinstance(row, dict):
                continue
            entry = {"date": row.get("date"), "count": row.get("count")}
            days.append(entry)
        return {
            "days": days,
            "files": [{"bytes": len(svg_bytes), "name": final_name}],
            "year": result.get("year"),
            "ok": True,
            "output_dir": outdir.name,
            "tool": "render_calendar",
            "total": result.get("total"),
            "week_start": result.get("week_start"),
            "weeks": result.get("weeks"),
            "months": sum(1 for month in result.get("months") or []
                          if month.get("total")),
        }

    # --- count_tasks --------------------------------------------------------

    def count_tasks(self, args) -> dict:
        """The task counts: the task items of a note folder counted
        the engine's own way, without writing anything - the reply
        carries the sums alone (the engine's own totals names), and
        with `due_month` the month's due counts and the bad due forms
        ride beside them.  The per-note breakdown (the names and the
        line numbers) stays inside this function, and no note name, no
        task text and no date text ever enters the reply.  A month
        outside the closed form answers the engine's own word."""
        _reject_unknown(args, {"path", "due_month", "aliases"})
        path_arg = _req_str(args, "path")
        due_month = _opt_str(args, "due_month")
        aliases = _opt_bool(args, "aliases") or False
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        if _count_folder_files(target,
                               exclude_vault=True) > self.spaces.max_files:
            raise ToolError("too_large")
        result = _run_engine(lambda: sieve_notes.tasks_vault(
            target, due_month=due_month,
            max_file_bytes=self.spaces.max_file_bytes,
            max_files=self.spaces.max_files))
        if not isinstance(result, dict) or "error" in result:
            word = result.get("error") if isinstance(result, dict) \
                else None
            if word in sieve_notes.CALENDAR_ERROR_WORDS:
                raise ToolError("invalid_arguments", detail=word)
            raise ToolError("run_failed")
        # the sums ride the engine's own totals names, as they are -
        # the per-note rows the engine answers stay out (the same seat
        # the link map's node lists ride)
        return {key: value for key, value in (result.get("totals")
                                              or {}).items()
                if isinstance(value, int)
                and not isinstance(value, bool)}

    # --- the task view tools ------------------------------------------------

    def render_task_board(self, args) -> dict:
        """The task board render: the task items of a note folder drawn
        as the kanban board's deterministic SVG into a fresh output
        folder's handoff/board.svg - the originals never change.  The
        board text is the engine's own (`tasks_kanban_text`, the
        `lang` word picks the column names), the draw is the engine's
        own mermaid render, and the reply carries the engine's own
        column and card counts, the truncated flag, the {kind, line}
        notice and error rows and the drawn file's name with its size
        alone; the card texts and the note names ride the SVG file
        alone, which read_handoff reads back.  A folder without tasks
        answers the engine's own word and writes nothing, and a draw
        the errors stop writes nothing and answers ok: false."""
        _reject_unknown(args, {"path", "lang", "name"})
        path_arg = _req_str(args, "path")
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in DIAGRAM_LANGS:
            raise ToolError("invalid_arguments")
        name = _opt_str(args, "name")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        if _count_folder_files(target,
                               exclude_vault=True) > self.spaces.max_files:
            raise ToolError("too_large")
        board_lang = "ja" if lang in (None, "auto") else lang
        text = _run_engine(lambda: sieve_notes.tasks_kanban_text(
            target, lang=board_lang,
            max_file_bytes=self.spaces.max_file_bytes,
            max_files=self.spaces.max_files))
        if not isinstance(text, dict) or "error" in text \
                or not isinstance(text.get("text"), str):
            word = text.get("error") if isinstance(text, dict) else None
            if word == "kanban_none":
                raise ToolError("invalid_arguments", detail=word)
            raise ToolError("run_failed")
        result = _run_engine(lambda: sieve_notes.render_mermaid(
            text["text"], board_lang))
        notices = [{"kind": row["kind"], "line": row["line"]}
                   for row in result["notices"]]
        errors = [{"kind": row["word"], "line": row["line"]}
                  for row in result["errors"]]
        payload = {
            "cards": result["cards"],
            "columns": result["columns"],
            "errors": errors,
            "exit_code": 0 if not result["errors"]
            and not result["notices"] else 1,
            "notices": notices,
            "ok": result["svg"] is not None,
            "tool": "render_task_board",
            "truncated": bool(text["truncated"]),
        }
        if result["svg"] is None:
            return payload
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        svg_bytes = result["svg"].encode("utf-8")
        final_name = BOARD_OUTPUT_NAME
        if self.numbered:
            final_name = "0001.svg"
        (handoff / final_name).write_bytes(svg_bytes)
        if self.numbered:
            _numbered_mapping(outdir, "render_task_board",
                              {final_name: BOARD_OUTPUT_NAME})
        payload["files"] = [{"bytes": len(svg_bytes), "name": final_name}]
        payload["output_dir"] = outdir.name
        return payload

    def render_task_flow(self, args) -> dict:
        """The task flow render: the task items of a note folder drawn
        as the flow diagram's deterministic SVG into a fresh output
        folder's handoff/flow.svg - the originals never change.  The
        flow text is the engine's own (`tasks_sankey_text`, the
        `lang` word picks the state names), the draw is the engine's
        own mermaid render, and the reply carries the engine's own
        node and link counts, the truncated flag, the {kind, line}
        notice and error rows and the drawn file's name with its size
        alone; the note names and the state names ride the SVG file
        alone, which read_handoff reads back.  A folder without tasks
        answers the engine's own word and writes nothing, and a draw
        the errors stop writes nothing and answers ok: false."""
        _reject_unknown(args, {"path", "lang", "name"})
        path_arg = _req_str(args, "path")
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in DIAGRAM_LANGS:
            raise ToolError("invalid_arguments")
        name = _opt_str(args, "name")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        if _count_folder_files(target,
                               exclude_vault=True) > self.spaces.max_files:
            raise ToolError("too_large")
        flow_lang = "ja" if lang in (None, "auto") else lang
        text = _run_engine(lambda: sieve_notes.tasks_sankey_text(
            target, lang=flow_lang,
            max_file_bytes=self.spaces.max_file_bytes,
            max_files=self.spaces.max_files))
        if not isinstance(text, dict) or "error" in text \
                or not isinstance(text.get("text"), str):
            word = text.get("error") if isinstance(text, dict) else None
            if word == "sankey_none":
                raise ToolError("invalid_arguments", detail=word)
            raise ToolError("run_failed")
        result = _run_engine(lambda: sieve_notes.render_mermaid(
            text["text"], flow_lang))
        notices = [{"kind": row["kind"], "line": row["line"]}
                   for row in result["notices"]]
        errors = [{"kind": row["word"], "line": row["line"]}
                  for row in result["errors"]]
        payload = {
            "errors": errors,
            "exit_code": 0 if not result["errors"]
            and not result["notices"] else 1,
            "links": result["links"],
            "nodes": result["nodes"],
            "notices": notices,
            "ok": result["svg"] is not None,
            "tool": "render_task_flow",
            "truncated": bool(text["truncated"]),
        }
        if result["svg"] is None:
            return payload
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        svg_bytes = result["svg"].encode("utf-8")
        final_name = FLOW_OUTPUT_NAME
        if self.numbered:
            final_name = "0001.svg"
        (handoff / final_name).write_bytes(svg_bytes)
        if self.numbered:
            _numbered_mapping(outdir, "render_task_flow",
                              {final_name: FLOW_OUTPUT_NAME})
        payload["files"] = [{"bytes": len(svg_bytes), "name": final_name}]
        payload["output_dir"] = outdir.name
        return payload

    def render_task_schedule(self, args) -> dict:
        """The schedule render: the due tasks of a note folder drawn
        as the gantt's or the timeline's deterministic SVG into a
        fresh output folder's handoff/gantt.svg (or timeline.svg) -
        the originals never change.  The schedule text is the engine's
        own (`tasks_gantt_text` or `tasks_timeline_text`, the `kind`
        word picks the shape and the `lang` word picks the fixed
        words), the draw is the engine's own mermaid render, and the
        reply carries the engine's own section and task counts (the
        period and event counts for the timeline), the truncated
        flag, the {kind, line} notice and error rows and the drawn
        file's name with its size alone; the task texts and the note
        names ride the SVG file alone, which read_handoff reads back.
        A folder without due tasks answers the engine's own word and
        writes nothing, and a draw the errors stop writes nothing and
        answers ok: false."""
        _reject_unknown(args, {"path", "kind", "lang", "name"})
        path_arg = _req_str(args, "path")
        kind = _req_str(args, "kind")
        if kind not in ("gantt", "timeline"):
            raise ToolError("invalid_arguments")
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in DIAGRAM_LANGS:
            raise ToolError("invalid_arguments")
        name = _opt_str(args, "name")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        if _count_folder_files(target,
                               exclude_vault=True) > self.spaces.max_files:
            raise ToolError("too_large")
        schedule_lang = "ja" if lang in (None, "auto") else lang
        if kind == "gantt":
            text = _run_engine(lambda: sieve_notes.tasks_gantt_text(
                target, lang=schedule_lang,
                max_file_bytes=self.spaces.max_file_bytes,
                max_files=self.spaces.max_files))
        else:
            text = _run_engine(lambda: sieve_notes.tasks_timeline_text(
                target, lang=schedule_lang,
                max_file_bytes=self.spaces.max_file_bytes,
                max_files=self.spaces.max_files))
        if not isinstance(text, dict) or "error" in text \
                or not isinstance(text.get("text"), str):
            word = text.get("error") if isinstance(text, dict) else None
            if word in ("gantt_none", "timeline_none"):
                raise ToolError("invalid_arguments", detail=word)
            raise ToolError("run_failed")
        result = _run_engine(lambda: sieve_notes.render_mermaid(
            text["text"], schedule_lang))
        notices = [{"kind": row["kind"], "line": row["line"]}
                   for row in result["notices"]]
        errors = [{"kind": row["word"], "line": row["line"]}
                  for row in result["errors"]]
        payload = {
            "errors": errors,
            "exit_code": 0 if not result["errors"]
            and not result["notices"] else 1,
            "notices": notices,
            "ok": result["svg"] is not None,
            "tool": "render_task_schedule",
            "truncated": bool(text["truncated"]),
        }
        if kind == "gantt":
            payload["sections"] = result["sections"]
            payload["tasks"] = result["tasks"]
        else:
            payload["periods"] = result["periods"]
            payload["events"] = result["events"]
        if result["svg"] is None:
            return payload
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        svg_bytes = result["svg"].encode("utf-8")
        final_name = (GANTT_OUTPUT_NAME if kind == "gantt"
                      else TIMELINE_OUTPUT_NAME)
        if self.numbered:
            final_name = "0001.svg"
        (handoff / final_name).write_bytes(svg_bytes)
        if self.numbered:
            _numbered_mapping(outdir, "render_task_schedule",
                              {final_name: final_name})
        payload["files"] = [{"bytes": len(svg_bytes), "name": final_name}]
        payload["output_dir"] = outdir.name
        return payload

    def _canvas_node_index(self, root: Path, rel, node_id) -> int:
        """The one-based node number of one canvas node id: a fresh
        parse of the canvas the finding names maps the engine's own id
        to its array position.  Anything off fails closed - no id and
        no file path of a node ever rides the reply."""
        path = root.joinpath(*str(rel).split("/"))
        data, reason = sieve_notes._read_note_bytes(
            path, self.spaces.max_file_bytes)
        if reason is not None or data is None:
            raise ToolError("run_failed")
        text, decode_reason = sieve_notes._decode_policy(data)
        if decode_reason is not None:
            raise ToolError("run_failed")
        st = sieve_notes._canvas_parse(text, root)
        for node in st.nodes:
            if node.get("id") == node_id:
                return node["index"]
        raise ToolError("run_failed")

    # --- list_searches ------------------------------------------------------

    def list_searches(self, args) -> dict:
        """The saved searches of a note folder, read-only: one row per
        well-formed search with the predicate count, the description
        flag and, when asked, the note count the search matches in the
        current vault - a predicate text and a description text never
        enter the reply, and a search whose predicate breaks answers
        the engine's own reason word instead of a count.  The
        definition file's own defect records ride the `errors` field
        when the file carries one.  The listing writes nothing."""
        _reject_unknown(args, {"path", "counts"})
        path_arg = _req_str(args, "path")
        counts = _opt_bool(args, "counts") or False
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        read = _run_engine(lambda: sieve_notes.read_searches(str(target)))
        rows = read.get("searches") or []
        errors = read.get("errors") or []
        # the evaluation rides the engine's own listing (one vault
        # index serves every search): the file's own defects refuse it,
        # so the rows answer their counts only when the file reads
        # cleanly
        evaluated = {}
        if not errors:
            result = _run_engine(
                lambda: sieve_notes.searches_vault(
                    str(target), counts=counts,
                    max_file_bytes=self.spaces.max_file_bytes,
                    max_files=self.spaces.max_files))
            if not result.get("error"):
                for item in result.get("searches") or []:
                    evaluated[item.get("name")] = item
        searches = []
        for row in rows:
            entry = {"has_description": row.get("description") is not None}
            state = evaluated.get(row.get("name"))
            if state is not None:
                if state.get("invalid"):
                    entry["invalid"] = state.get("reason")
                elif counts:
                    entry["notes"] = int(state.get("matches") or 0)
            entry["name"] = row.get("name")
            entry["where_count"] = len(row.get("where") or [])
            searches.append(entry)
        payload = {
            "ok": True,
            "path": rel,
            "searches": searches,
            "tool": "list_searches",
            "totals": {"searches": len(searches)},
        }
        if errors:
            payload["errors"] = errors
        return payload

    # --- run_search ---------------------------------------------------------

    def run_search(self, args) -> dict:
        """Run one saved search of a note folder, read-only: the
        matched notes' relative paths (the engine's own `find`
        interpretation), cut at the `top` cap with the whole count
        beside the list - no note text enters the reply.  The name
        matches exactly; a name the definition file does not carry and
        a search the grammar refuses answer the closed words."""
        _reject_unknown(args, {"path", "name", "top"})
        path_arg = _req_str(args, "path")
        name = _req_str(args, "name")
        top = _opt_int_min1(args, "top")
        if top is not None and top > RUN_SEARCH_TOP_MAX:
            raise ToolError("invalid_arguments")
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        result = _run_engine(lambda: sieve_notes.run_search(
            str(target), name,
            max_file_bytes=self.spaces.max_file_bytes,
            max_files=self.spaces.max_files))
        if result.get("error"):
            if result.get("error") == "name_not_found":
                raise ToolError("invalid_arguments",
                                detail="name_not_found")
            # every other refusal of the definition file (the whole
            # file's defect, a broken predicate) rides the one fixed
            # word - the engine's own position fields stay out
            raise ToolError("invalid_arguments", detail="search_invalid")
        cap = top if top is not None else RUN_SEARCH_TOP
        total = int((result.get("totals") or {}).get("notes") or 0)
        paths = [row.get("path") for row in result.get("notes") or []]
        payload = {
            "notes": paths[:cap],
            "ok": True,
            "path": rel,
            "tool": "run_search",
            "totals": {"notes": total},
        }
        if cap < total:
            payload["truncated"] = True
        return payload

    # --- list_views ---------------------------------------------------------

    def list_views(self, args) -> dict:
        """The saved views of a note folder, read-only: one row per
        well-formed view with the column forms as they are written
        (the closed forms the definition file carries) and, when asked,
        the row count the view builds against the current vault - a
        condition text and a description text never enter the reply,
        and a view whose conditions refuse answer the engine's own
        word instead of a count.  The definition file's own defect
        records ride the `errors` field when the file carries one.
        The listing writes nothing."""
        _reject_unknown(args, {"path", "counts"})
        path_arg = _req_str(args, "path")
        counts = _opt_bool(args, "counts") or False
        target, rel = resolve_data(path_arg, self.spaces, need="dir")
        read = _run_engine(lambda: sieve_notes.read_views(str(target)))
        rows = read.get("views") or []
        errors = read.get("errors") or []
        evaluated = {}
        if not errors:
            result = _run_engine(
                lambda: sieve_notes.views_vault(
                    str(target), counts=counts,
                    max_file_bytes=self.spaces.max_file_bytes,
                    max_files=self.spaces.max_files))
            if not result.get("error"):
                for item in result.get("views") or []:
                    evaluated[item.get("name")] = item
        views = []
        for row in rows:
            entry = {"columns": list(row.get("columns") or [])}
            state = evaluated.get(row.get("name"))
            if state is not None:
                if state.get("invalid"):
                    entry["invalid"] = state.get("reason")
                elif counts:
                    entry["rows"] = int(state.get("rows") or 0)
            entry["name"] = row.get("name")
            views.append(entry)
        payload = {
            "ok": True,
            "path": rel,
            "tool": "list_views",
            "totals": {"views": len(views)},
            "views": views,
        }
        if errors:
            payload["errors"] = errors
        return payload

    # --- export_view --------------------------------------------------------

    def export_view(self, args) -> dict:
        """Export the table of one saved view into a fresh output
        folder's handoff/ under the engine's own fixed name (the csv,
        the markdown or the html form; the originals never change).
        The reply carries the row and column counts, the output folder
        and the written file's name with its size alone - a cell value
        never enters the reply, the table reads back through the read
        tool.  A name the definition file does not carry refuses; a
        view whose conditions refuse answers ok: false with the
        engine's own word, and no output folder is made (the table
        builds before anything is written)."""
        _reject_unknown(args, {"path", "name", "format", "lang",
                               "name_out"})
        path_arg = _req_str(args, "path")
        name = _req_str(args, "name")
        fmt = _req_str(args, "format")
        if fmt not in sieve_notes.VIEW_EXPORT_FORMATS:
            raise ToolError("invalid_arguments")
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in VIEW_EXPORT_LANGS:
            raise ToolError("invalid_arguments")
        name_out = _opt_str(args, "name_out")
        vault, rel = resolve_data(path_arg, self.spaces, need="dir")
        final_name = VIEW_EXPORT_FILE_NAMES[fmt]
        # the table builds into a staging folder outside the output
        # tree first: a refusal leaves no output folder, the same
        # order the diagram render rides
        options = {} if lang in (None, "auto") else {"lang": lang}
        with tempfile.TemporaryDirectory(
                prefix="sieve-mcp-stage-") as td:
            stage = Path(td)
            result = _run_engine(
                lambda: sieve_notes.export_view(
                    str(vault), name, fmt, str(stage / final_name),
                    max_file_bytes=self.spaces.max_file_bytes,
                    max_files=self.spaces.max_files, **options))
            if result.get("error"):
                if result.get("error") == "name_not_found":
                    raise ToolError("invalid_arguments",
                                    detail="name_not_found")
                if result.get("error") == "write_failed":
                    raise ToolError("run_failed")
                # the view's own refusal (the conditions, the file's
                # own defect): the closed words ride the reply, no
                # file and no output folder exist
                payload = {"error": result.get("error"), "ok": False,
                           "path": rel, "tool": "export_view"}
                for key in ("predicate", "reason", "view"):
                    if result.get(key) is not None:
                        payload[key] = result.get(key)
                return payload
            outdir = self.spaces.next_output_dir(name_out)
            handoff = outdir / "handoff"
            handoff.mkdir()
            data = (stage / final_name).read_bytes()
            (handoff / final_name).write_bytes(data)
        columns = 0
        read = _run_engine(lambda: sieve_notes.read_views(str(vault)))
        for row in read.get("views") or []:
            if row.get("name") == name:
                columns = len(row.get("columns") or [])
                break
        payload = {
            "columns": columns,
            "files": [{"bytes": len(data), "name": final_name}],
            "format": fmt,
            "ok": True,
            "output_dir": outdir.name,
            "path": rel,
            "rows": int((result.get("totals") or {}).get("rows") or 0),
            "tool": "export_view",
        }
        if result.get("truncated"):
            payload["truncated"] = True
        return payload


def _crowd_config_error():
    """The crowd config error class, read at call time (the server
    keeps no copy of the engine's own exception names)."""
    from sieve_crowd import ConfigError
    return ConfigError


def _diff_version() -> str:
    import sieve_referee
    return sieve_referee.__version__


def _diff_bundle(path: Path) -> tuple:
    """One comparison input as (name -> text, name -> sha256, is_dir,
    notice lines): a single file arrives under its own name, a folder's
    text files in the folder's own listing order (the match survives a
    case-insensitive file system).  The text is UTF-8, the byte-order
    mark accepted; a non-UTF-8 input answers the closed word.  A Word
    or an ODF document rides the engine's own reader, whose notice
    lines name the kinds the extraction did not take and whose closed
    error words answer a document that cannot be read.  The inputs are
    only read."""
    if path.is_dir():
        documents = {}
        shas = {}
        names = sorted(name for name in os.listdir(path)
                       if name.lower().endswith(DIFF_SUFFIXES)
                       and (path / name).is_file())
        for name in names:
            raw = (path / name).read_bytes()
            documents[name] = _diff_text(raw, name)
            shas[name] = hashlib.sha256(raw).hexdigest()
        return documents, shas, True, ()
    raw = path.read_bytes()
    name = path.name
    if path.suffix.lower() in DIFF_DOC_SUFFIXES:
        doc_input = _import_diff_doc_input()
        try:
            text, notices = doc_input.read_document_text(
                raw, name, path.suffix.lower())
        except doc_input.DiffInputError as error:
            word = str(error).split(":", 1)[0].strip()
            if word not in doc_input.DOC_ERROR_WORDS:
                raise ToolError("run_failed") from None
            raise ToolError("invalid_arguments", detail=word) from None
        return {name: text}, {name: hashlib.sha256(raw).hexdigest()}, \
            False, tuple(notices)
    return {name: _diff_text(raw, name)}, \
        {name: hashlib.sha256(raw).hexdigest()}, False, ()


def _diff_text(raw: bytes, _name: str) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ToolError("unsupported_type") from None


def split_sections(text: str) -> list:
    """The section split the structure tool rides: one part per heading
    line (the heading line through the line before the next heading, at
    any level), one preamble part when text precedes the first heading
    (or the whole text when no heading exists).  The parts join back to
    the original text byte for byte; no heading text leaves this
    function."""
    blocks = sieve_notes.parse_blocks(text, "markdown")
    heading_rows = [(depth + 1, start_line)
                    for kind, depth, start_line, _end_line in blocks
                    if kind == "heading"]
    return _cut_sections(text, heading_rows)


def _cut_sections(text: str, heading_rows) -> list:
    line_offsets = []
    offset = 0
    for line in text.split("\n"):
        line_offsets.append(offset)
        offset += len(line) + 1
    cuts = [(level, line_offsets[start_line - 1])
            for level, start_line in heading_rows]
    parts = []
    if cuts:
        pre = text[:cuts[0][1]]
        if pre:
            parts.append({"level": 0, "preamble": True, "text": pre})
        for index, (level, start_off) in enumerate(cuts):
            end_off = (cuts[index + 1][1]
                       if index + 1 < len(cuts) else len(text))
            parts.append({"level": level, "preamble": False,
                          "text": text[start_off:end_off]})
    elif text:
        parts.append({"level": 0, "preamble": True, "text": text})
    return parts


def structure_of(text: str, rel: str) -> dict:
    """The structure reply body (the ``ok``/``tool`` frame included):
    the block kinds, the headings and the per-section digests only -
    the section texts stay inside this function."""
    blocks = sieve_notes.parse_blocks(text, "markdown")
    block_counts = {}
    heading_rows = []
    for kind, depth, start_line, _end_line in blocks:
        block_counts[kind] = block_counts.get(kind, 0) + 1
        if kind == "heading":
            heading_rows.append((depth + 1, start_line))
    parts = _cut_sections(text, heading_rows)
    by_level = {}
    for level, _line in heading_rows:
        by_level[level] = by_level.get(level, 0) + 1
    entries = []
    for index, part in enumerate(parts[:SECTION_CAP], start=1):
        entry = {
            "index": index,
            "level": part["level"],
            "lines": len(part["text"].splitlines()),
        }
        if part["preamble"]:
            entry["preamble"] = True
        entry["sha256"] = hashlib.sha256(
            part["text"].encode("utf-8")).hexdigest()
        entry["tokens"] = sieve_notes.estimate_tokens(part["text"])
        entries.append(entry)
    body = {}
    body["blocks"] = {k: block_counts[k] for k in sorted(block_counts)}
    body["headings"] = {
        "by_level": {str(level): by_level[level]
                     for level in sorted(by_level)},
        "count": len(heading_rows),
        "max_level": max(by_level) if by_level else 0,
    }
    body["ok"] = True
    body["path"] = rel
    body["section_count"] = len(parts)
    body["sections"] = entries
    body["tool"] = "analyze_handoff_structure"
    if len(parts) > len(entries):
        body["truncated"] = True
    return body


def _lstat_kind_of(p: Path) -> str:
    import os
    import stat as stat_module
    st = os.lstat(p)
    if stat_module.S_ISREG(st.st_mode):
        return "file"
    if stat_module.S_ISDIR(st.st_mode):
        return "dir"
    return "special"


def _import_canon():
    import sieve_canon
    return sieve_canon

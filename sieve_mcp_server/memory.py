"""The memory tools: the six sieve-recall operations ride one SQLite
file the operator points at with ``--memory-db``.

The file is the third area of the server beside the roots and the
output folder: the startup refuses a placement inside either of the
two, and the memory tools are the only writes outside the output
folder.  The caller is always the AI (``actor = "ai"``), so its
records stay ``proposed`` until a human confirms them with the
sieve-recall CLI - the confirm, the forget and the checkpoint status
operations never ride a tool here.  The replies carry the engine's own
words and numbers; every engine refusal becomes ``invalid_arguments``
with the engine's closed word in the ``detail`` field, and the note
bodies never enter a reply (the engine reads a linked note only for
the change-detection hash).  The database location never rides a
reply either - the leak check below watches for it.
"""

import re

import sieve_notes
import sieve_recall

from .errors import ToolError
from .isolation import isolated_stdio
from .paths import _check_output_name, resolve_data
from .tools import (_opt_bool, _opt_int, _opt_str, _payload_leaks,
                    _reject_unknown, _req_str)

MEMORY_TOOL_NAMES = (
    "remember_decision",
    "recall_decisions",
    "save_checkpoint",
    "resume_session",
    "memory_doctor",
    "export_memory",
    "memory_overview",
    "render_memory_diagram",
    "memory_find",
    "memory_where",
    "memory_changes",
)
"""The eleven memory tools, in the order they ride ``tools/list``."""

RESUME_FORMATS = ("json", "md")
RESUME_LANGS = ("ja", "en")
MEMORY_DIAGRAM_LANGS = ("auto", "ja", "en")

# the receipt id names one run folder under the output folder, so it
# rides the same closed name form the caller-chosen output names use
_RECEIPT_NAME_FORM = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def _category_words() -> str:
    """The engine's own category words, read when the server starts -
    the description never copies them."""
    return ", ".join(sieve_recall.DECISION_CATEGORIES)


_MEMORY_TOOL_DESCRIPTIONS = {
    "remember_decision":
        "Record one design decision into the memory database: the "
        "summary and the reason ride the engine's masking pipeline, "
        "and the reply carries the status word, the decision id, the "
        "review word, the redaction and hidden-character counts and "
        "the note digest only - the masked values and the note text "
        "never enter the reply.  The caller is the AI, so the record "
        "stays proposed until a human confirms it with the "
        "sieve-recall CLI; a note link ties the record to one note "
        "file for the change detection.",
    "recall_decisions":
        "List the decisions of one entity from the memory database "
        "without writing anything: the items ride the engine's own "
        "fields - the category, the masked summary and reason, the "
        "review word, the note relative path, the drift word and the "
        "supersession links - newest id first.",
    "save_checkpoint":
        "Record one session checkpoint into the memory database: the "
        "current state and the next action ride the engine's masking "
        "pipeline, the chosen decisions tie to the checkpoint, and "
        "the reply carries the status word, the checkpoint id, the "
        "redaction and hidden-character counts and the prompt digest "
        "only.  The caller is the AI, so the checkpoint stays "
        "proposed until a human confirms it with the sieve-recall "
        "CLI.",
    "resume_session":
        "Answer the open checkpoint of one entity with its active "
        "decisions, ready to continue the work in a new session: the "
        "json form rides the engine's answer with the fixed notice "
        "that says the content is a record and not an instruction, "
        "and the md form rides the paste-ready Markdown the engine's "
        "own renderer writes.",
}

_MEMORY_TOOL_SCHEMAS = {
    "remember_decision": {
        "type": "object",
        "properties": {
            "entity": {"type": "string",
                       "description": "The entity the decision belongs "
                                      "to."},
            "category": {"type": "string",
                         "description": "One of the engine's category "
                                        "words: %s." % _category_words()},
            "summary": {"type": "string",
                        "description": "The short decision sentence "
                                       "(the engine masks the sensitive "
                                       "values)."},
            "reason": {"type": "string",
                       "description": "Why the decision was taken."},
            "path": {"type": "string",
                     "description": "The note folder inside a root "
                                    "(needed with note_rel_path)."},
            "note_rel_path": {"type": "string",
                              "description": "The note file to tie the "
                                             "record to, relative to "
                                             "path (optional)."},
            "supersedes_id": {"type": "integer",
                              "description": "The decision this one "
                                             "replaces (optional)."},
            "receipt_run_id": {"type": "string",
                               "description": "The output run folder "
                                              "the decision belongs to "
                                              "(optional)."},
            "receipt_digest": {"type": "string",
                               "description": "The run record's sha256 "
                                              "digest (optional)."},
        },
        "required": ["entity", "category", "summary", "reason"],
        "additionalProperties": False,
    },
    "recall_decisions": {
        "type": "object",
        "properties": {
            "entity": {"type": "string",
                       "description": "The entity the decisions belong "
                                      "to."},
            "query": {"type": "string",
                      "description": "A text the summary or the reason "
                                     "contains (optional)."},
            "category": {"type": "string",
                         "description": "One of the engine's category "
                                        "words: %s (optional)."
                                        % _category_words()},
            "include_superseded": {"type": "boolean",
                                   "description": "List the decisions "
                                                  "other decisions "
                                                  "replace too "
                                                  "(optional)."},
            "limit": {"type": "integer",
                      "description": "How many items to answer at most "
                                     "(optional)."},
            "path": {"type": "string",
                     "description": "The note folder inside a root, "
                                    "for the change detection "
                                    "(optional)."},
        },
        "required": ["entity"],
        "additionalProperties": False,
    },
    "save_checkpoint": {
        "type": "object",
        "properties": {
            "entity": {"type": "string",
                       "description": "The entity the checkpoint "
                                      "belongs to."},
            "session_label": {"type": "string",
                              "description": "The short session label."},
            "current_state": {"type": "string",
                              "description": "Where the work stands "
                                             "(the engine masks the "
                                             "sensitive values)."},
            "next_action": {"type": "string",
                            "description": "What continues the work."},
            "path": {"type": "string",
                     "description": "The note folder inside a root "
                                    "(needed with prompt_note_path)."},
            "prompt_note_path": {"type": "string",
                                 "description": "The note file to tie "
                                                "the checkpoint to, "
                                                "relative to path "
                                                "(optional)."},
            "pack_template_name": {"type": "string",
                                   "description": "The pack template "
                                                  "the session used "
                                                  "(optional)."},
            "decision_ids": {"type": "array",
                             "items": {"type": "integer"},
                             "description": "The decisions the "
                                            "checkpoint carries "
                                            "(optional)."},
            "close_previous": {"type": "boolean",
                               "description": "Close the same label's "
                                              "open checkpoints first "
                                              "(optional)."},
            "receipt_run_id": {"type": "string",
                               "description": "The output run folder "
                                              "the checkpoint belongs "
                                              "to (optional)."},
            "receipt_digest": {"type": "string",
                               "description": "The run record's sha256 "
                                              "digest (optional)."},
        },
        "required": ["entity", "session_label", "current_state",
                     "next_action"],
        "additionalProperties": False,
    },
    "resume_session": {
        "type": "object",
        "properties": {
            "entity": {"type": "string",
                       "description": "The entity to resume."},
            "session_label": {"type": "string",
                              "description": "The session label to "
                                             "resume (optional; the "
                                             "newest open checkpoint "
                                             "answers without it)."},
            "history": {"type": "integer",
                        "description": "The past checkpoints of the "
                                       "same entity to attach, newest "
                                       "first (0 to 10; 0, the "
                                       "default, rides none)."},
            "path": {"type": "string",
                     "description": "The note folder inside a root, "
                                    "for the change detection "
                                    "(optional)."},
            "lang": {"type": "string",
                     "description": "ja or en - the Markdown heading "
                                    "words of the md form (optional)."},
            "format": {"type": "string",
                       "description": "json or md - the paste-ready "
                                      "Markdown rides the md form "
                                      "(optional, json by default)."},
            "budget": {"type": "integer",
                       "description": "The character budget of the md "
                                      "form (100 to 20000, optional; "
                                      "the md form only)."},
        },
        "required": ["entity"],
        "additionalProperties": False,
    },
}

_MEMORY_TOOL_DESCRIPTIONS["memory_doctor"] = (
    "Answer the memory's health findings (read-only; the memory is "
    "never written): the proposed backlog per entity (the proposed "
    "decisions and checkpoints together), the open checkpoints past "
    "the engine's cap, the unreplaced decisions that share the entity, "
    "category and summary, and - with a note folder - the linked notes "
    "that changed or disappeared.  The reply carries the finding kinds, "
    "the entity names and the counts or ids alone; no note text and no "
    "decision text enters the reply."
)
_MEMORY_TOOL_DESCRIPTIONS["export_memory"] = (
    "Write the memory out as Markdown files into a fresh run folder's "
    "handoff/memory/ - the index, one file per entity's decisions and "
    "the checkpoints.  The proposed records stay out unless the "
    "include_proposed switch rides, and the reply carries the counts "
    "and the file names alone - no decision text enters the reply."
)
_MEMORY_TOOL_DESCRIPTIONS["memory_overview"] = (
    "Answer every entity's present state from the memory database in "
    "one call without writing anything: the decision count, the "
    "proposed count, the open checkpoint count and the newest open "
    "checkpoint (its id, its session label and its next action) per "
    "entity, with the whole entity count and the truncated flag "
    "beside.  The reply carries the engine's own overview rows alone - "
    "the summaries, the reasons and the state bodies stay out."
)
_MEMORY_TOOL_DESCRIPTIONS["render_memory_diagram"] = (
    "Draw one entity's decisions and checkpoints as the flow diagram "
    "or the timeline of a deterministic SVG into a fresh run folder's "
    "handoff/memory-flow.svg (or memory-timeline.svg): the confirmed "
    "records only on request, the record cap shapes the drawing, and "
    "the same records always draw the same bytes.  The reply carries "
    "the record and drawing counts and the truncated flag alone - the "
    "labels and the record texts ride the SVG file alone, which "
    "read_handoff reads back."
)
_MEMORY_TOOL_DESCRIPTIONS["memory_find"] = (
    "Search the decisions and the checkpoints of the memory database "
    "for one text without writing anything: the casefolded substring "
    "rides the summaries, the reasons, the session labels, the states "
    "and the next actions, and the reply carries the kind, the id, "
    "the entity, the category or the status, the title and the "
    "matched field names per item, with the whole count beside the "
    "cut - the body texts never ride the reply."
)
_MEMORY_TOOL_DESCRIPTIONS["memory_where"] = (
    "Answer the decisions and the checkpoints that stand on one note "
    "without writing anything - the replaced ones included, ascending "
    "by id - each with the drift word the note rides now (the missing "
    "note answers missing) and the drift counts beside.  The reply is "
    "what a note edit would touch, seen before the edit happens."
)
_MEMORY_TOOL_DESCRIPTIONS["memory_changes"] = (
    "Answer what was recorded since one point as the paste-ready "
    "Markdown the engine's own renderer writes: the decisions and the "
    "checkpoints of one entity or every entity since a day or a "
    "checkpoint, the proposed and the replaced ones included, ready "
    "to open the next session.  The reply carries the Markdown text "
    "alone."
)
_MEMORY_TOOL_SCHEMAS["memory_doctor"] = {
    "type": "object",
    "properties": {
        "path": {"type": "string",
                 "description": "The note folder inside a root, for the "
                                "change detection (optional)."},
    },
    "required": [],
    "additionalProperties": False,
}
_MEMORY_TOOL_SCHEMAS["export_memory"] = {
    "type": "object",
    "properties": {
        "include_proposed": {"type": "boolean",
                             "description": "Write the proposed records "
                                            "beside the confirmed ones "
                                            "(optional; the proposed "
                                            "stay out by default)."},
        "lang": {"type": "string",
                 "description": "ja or en - the heading words of the "
                                "written files (optional)."},
        "name": {"type": "string",
                 "description": "The output folder name (optional)."},
    },
    "required": [],
    "additionalProperties": False,
}
_MEMORY_TOOL_SCHEMAS["memory_overview"] = {
    "type": "object",
    "properties": {},
    "required": [],
    "additionalProperties": False,
}
_MEMORY_TOOL_SCHEMAS["render_memory_diagram"] = {
    "type": "object",
    "properties": {
        "entity": {"type": "string",
                   "description": "The entity to draw."},
        "kind": {"type": "string",
                 "description": "flow or timeline - the diagram shape "
                                "to draw."},
        "confirmed_only": {"type": "boolean",
                           "description": "Draw the confirmed records "
                                          "only (optional; the proposed "
                                          "ride too by default)."},
        "limit": {"type": "integer",
                  "description": "The newest records the drawing rides "
                                 "(1 to 100, optional, 40 by default)."},
        "lang": {"type": "string",
                 "description": "auto, ja or en - the fixed words of "
                                "the drawn figure (optional)."},
        "name": {"type": "string",
                 "description": "The output folder name (optional)."},
    },
    "required": ["entity", "kind"],
    "additionalProperties": False,
}
_MEMORY_TOOL_SCHEMAS["memory_find"] = {
    "type": "object",
    "properties": {
        "text": {"type": "string",
                 "description": "The text to search for (at least one "
                                "character; the case makes no "
                                "difference)."},
        "entity": {"type": "string",
                   "description": "The entity to narrow the answer "
                                  "to (optional)."},
        "kind": {"type": "string",
                 "description": "decision or checkpoint - the record "
                                "kind to answer (optional)."},
        "include_superseded": {"type": "boolean",
                               "description": "Answer the replaced "
                                              "decisions too "
                                              "(optional; they stay out "
                                              "by default)."},
        "limit": {"type": "integer",
                  "description": "The newest records the answer rides "
                                 "(1 to 100, optional, 50 by "
                                 "default)."},
    },
    "required": ["text"],
    "additionalProperties": False,
}
_MEMORY_TOOL_SCHEMAS["memory_where"] = {
    "type": "object",
    "properties": {
        "note": {"type": "string",
                 "description": "The note's relative path inside the "
                                "note folder."},
        "path": {"type": "string",
                 "description": "The note folder inside a root, for "
                                "the drift observation."},
    },
    "required": ["note", "path"],
    "additionalProperties": False,
}
_MEMORY_TOOL_SCHEMAS["memory_changes"] = {
    "type": "object",
    "properties": {
        "entity": {"type": "string",
                   "description": "The entity to narrow the answer "
                                  "to (optional)."},
        "since": {"type": "string",
                  "description": "The day the answer rides from "
                                 "(YYYY-MM-DD; exactly one of the "
                                 "since arguments rides)."},
        "since_checkpoint": {"type": "integer",
                             "description": "The checkpoint the answer "
                                            "rides after (its id; "
                                            "exactly one of the since "
                                            "arguments rides)."},
        "limit": {"type": "integer",
                  "description": "The newest records the answer rides "
                                 "(optional)."},
        "path": {"type": "string",
                 "description": "The note folder inside a root, for "
                                "the drift observation (optional)."},
        "lang": {"type": "string",
                 "description": "ja or en - the heading words of the "
                                "Markdown (optional)."},
    },
    "required": [],
    "additionalProperties": False,
}

MEMORY_TOOL_DEFS = [
    {
        "name": name,
        "description": _MEMORY_TOOL_DESCRIPTIONS[name],
        "inputSchema": _MEMORY_TOOL_SCHEMAS[name],
    }
    for name in MEMORY_TOOL_NAMES
]


def _run_recall(fn):
    """One engine call with both standard-output layers swapped away.
    Every engine refusal becomes ``invalid_arguments`` with the
    engine's closed word in the ``detail`` field - the same word for
    every tool, so the mapping the docs carry holds by construction;
    everything else becomes the closed run_failed word."""
    try:
        with isolated_stdio():
            return fn()
    except sieve_recall.RecallError as e:
        raise ToolError("invalid_arguments", detail=e.word) from None
    except ToolError:
        raise
    except Exception:  # noqa: BLE001 - the closed word carries it
        raise ToolError("run_failed") from None


def _opt_int_range(args, key, low, high, *, detail=None):
    """An optional integer bounded 0..high inclusive: an out-of-range
    value answers invalid_arguments with the detail (the engine's own
    word), so the reply carries the reason."""
    value = args.get(key)
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolError("invalid_arguments", detail=detail)
    if value < low or value > high:
        raise ToolError("invalid_arguments", detail=detail)
    return value


def _opt_int_list(args, key):
    """An optional list of decision ids (the booleans never pass)."""
    value = args.get(key)
    if value is None:
        return None
    if not isinstance(value, list) or any(
            isinstance(item, bool) or not isinstance(item, int)
            for item in value):
        raise ToolError("invalid_arguments")
    return value


class MemoryLayer:
    """The memory handlers over one memory database file."""

    def __init__(self, spaces, db_path):
        self.spaces = spaces
        self.db = str(db_path)
        # the client name the initialize handshake carried, cut to the
        # engine's own label cap - empty when no name rode
        self.source_client = ""

    def handles(self, name) -> bool:
        return name in MEMORY_TOOL_NAMES

    def call(self, name, args) -> dict:
        if not isinstance(args, dict):
            raise ToolError("invalid_arguments")
        handlers = {
            "remember_decision": self.remember_decision,
            "recall_decisions": self.recall_decisions,
            "save_checkpoint": self.save_checkpoint,
            "resume_session": self.resume_session,
            "memory_doctor": self.memory_doctor,
            "export_memory": self.export_memory,
            "memory_overview": self.memory_overview,
            "render_memory_diagram": self.render_memory_diagram,
            "memory_find": self.memory_find,
            "memory_where": self.memory_where,
            "memory_changes": self.memory_changes,
        }
        handler = handlers.get(name)
        if handler is None:
            raise ToolError("invalid_arguments")
        payload = handler(args)
        if _payload_leaks(payload, self.spaces,
                          extra_paths=(self.db,)):
            raise ToolError("run_failed")
        return payload

    def _note_root(self, args):
        """The resolved note folder inside a root, or None - the same
        resolution the read-only tools use (no ``..``, no symbolic
        link, a folder only)."""
        path_arg = _opt_str(args, "path")
        if path_arg is None:
            return None
        target, _rel = resolve_data(path_arg, self.spaces, need="dir")
        return target

    def _receipt_run_id(self, args):
        """The optional receipt id: one closed name form, so it can
        only name a folder under the output folder."""
        value = _opt_str(args, "receipt_run_id")
        if value is None or value == "":
            return None
        if not _RECEIPT_NAME_FORM.fullmatch(value):
            raise ToolError("invalid_arguments")
        return value

    # --- remember_decision ---------------------------------------------

    def remember_decision(self, args) -> dict:
        _reject_unknown(args, {"entity", "category", "summary",
                               "reason", "path", "note_rel_path",
                               "supersedes_id", "receipt_run_id",
                               "receipt_digest"})
        entity = _req_str(args, "entity")
        category = _req_str(args, "category")
        summary = _req_str(args, "summary")
        reason = _req_str(args, "reason")
        root = self._note_root(args)
        note_rel_path = _opt_str(args, "note_rel_path")
        supersedes_id = _opt_int(args, "supersedes_id")
        receipt_run_id = self._receipt_run_id(args)
        receipt_digest = _opt_str(args, "receipt_digest")
        return _run_recall(lambda: sieve_recall.remember_decision(
            self.db, entity, category, summary, reason,
            actor="ai", source_client=self.source_client,
            root=root, note_rel_path=note_rel_path,
            receipt_run_id=receipt_run_id, receipt_digest=receipt_digest,
            out_dir=self.spaces.out, supersedes_id=supersedes_id))

    # --- recall_decisions ----------------------------------------------

    def recall_decisions(self, args) -> dict:
        _reject_unknown(args, {"entity", "query", "category",
                               "include_superseded", "limit", "path"})
        entity = _req_str(args, "entity")
        query = _opt_str(args, "query")
        category = _opt_str(args, "category")
        include_superseded = (_opt_bool(args, "include_superseded")
                              or False)
        limit = _opt_int(args, "limit")
        root = self._note_root(args)
        return _run_recall(lambda: sieve_recall.recall_decisions(
            self.db, entity, query=query, category=category,
            include_superseded=include_superseded,
            limit=50 if limit is None else limit, root=root))

    # --- save_checkpoint ------------------------------------------------

    def save_checkpoint(self, args) -> dict:
        _reject_unknown(args, {"entity", "session_label",
                               "current_state", "next_action", "path",
                               "prompt_note_path", "pack_template_name",
                               "decision_ids", "close_previous",
                               "receipt_run_id", "receipt_digest"})
        entity = _req_str(args, "entity")
        session_label = _req_str(args, "session_label")
        current_state = _req_str(args, "current_state")
        next_action = _req_str(args, "next_action")
        root = self._note_root(args)
        prompt_note_path = _opt_str(args, "prompt_note_path")
        pack_template_name = _opt_str(args, "pack_template_name")
        decision_ids = _opt_int_list(args, "decision_ids")
        close_previous = _opt_bool(args, "close_previous") or False
        receipt_run_id = self._receipt_run_id(args)
        receipt_digest = _opt_str(args, "receipt_digest")
        return _run_recall(lambda: sieve_recall.save_checkpoint(
            self.db, entity, session_label, current_state, next_action,
            actor="ai", source_client=self.source_client,
            root=root, prompt_note_path=prompt_note_path,
            pack_template_name=pack_template_name,
            decision_ids=() if decision_ids is None else decision_ids,
            close_previous=close_previous,
            receipt_run_id=receipt_run_id, receipt_digest=receipt_digest,
            out_dir=self.spaces.out))

    # --- resume_session -------------------------------------------------

    def resume_session(self, args) -> dict:
        _reject_unknown(args, {"entity", "session_label", "history",
                               "path", "lang", "format", "budget"})
        entity = _req_str(args, "entity")
        session_label = _opt_str(args, "session_label")
        history = _opt_int_range(args, "history", 0,
                                 sieve_recall.RESUME_HISTORY_MAX,
                                 detail="invalid_history")
        root = self._note_root(args)
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in RESUME_LANGS:
            raise ToolError("invalid_arguments")
        fmt = _opt_str(args, "format")
        if fmt is None:
            fmt = "json"
        if fmt not in RESUME_FORMATS:
            raise ToolError("invalid_arguments")
        budget = args.get("budget")
        if budget is not None:
            # the engine CLI's own option rule: the budget rides the md
            # form only, inside the closed range - the word is the
            # engine's own, the reply carries it in the detail field
            if isinstance(budget, bool) or not isinstance(budget, int):
                raise ToolError("invalid_arguments")
            if (budget < sieve_recall.RESUME_BUDGET_MIN
                    or budget > sieve_recall.RESUME_BUDGET_MAX):
                raise ToolError("invalid_arguments",
                                detail="invalid_option")
            if fmt != "md":
                raise ToolError("invalid_arguments",
                                detail="invalid_option")
        result = _run_recall(lambda: sieve_recall.resume_session(
            self.db, entity, session_label=session_label, root=root,
            history=history))
        if fmt == "md":
            return {"markdown": _run_recall(
                lambda: sieve_recall.render_resume_md(
                    result, "ja" if lang is None else lang,
                    budget=budget))}
        return result

    # --- memory_doctor --------------------------------------------------

    def memory_doctor(self, args) -> dict:
        """The memory's health findings (read-only; 0.21.0): the
        engine's own `doctor_db` answer rides the reply as it is - the
        finding kinds, the entity names and the counts or ids alone.
        The memory is never written."""
        _reject_unknown(args, {"path"})
        root = self._note_root(args)
        return _run_recall(lambda: sieve_recall.doctor_db(
            self.db, root=root))

    # --- export_memory --------------------------------------------------

    def export_memory(self, args) -> dict:
        """The markdown export (0.21.0): the engine's own
        `export_markdown` writes the records into a fresh run folder's
        handoff/memory/ - the proposed records stay out unless the
        switch rides, and the reply carries the counts and the file
        names alone."""
        _reject_unknown(args, {"include_proposed", "lang", "name"})
        include_proposed = (_opt_bool(args, "include_proposed")
                            or False)
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in RESUME_LANGS:
            raise ToolError("invalid_arguments")
        name = _opt_str(args, "name")
        outdir = self.spaces.next_output_dir(name)
        folder = outdir / "handoff" / "memory"
        folder.mkdir(parents=True)
        result = _run_recall(lambda: sieve_recall.export_markdown(
            self.db, folder, include_proposed=include_proposed,
            lang=lang))
        return {
            "checkpoints": result.get("checkpoints"),
            "decisions": result.get("decisions"),
            "files": len(result.get("files") or []),
            "ok": True,
            "output_dir": outdir.name,
            "tool": "export_memory",
        }

    # --- memory_overview ------------------------------------------------

    def memory_overview(self, args) -> dict:
        """The memory's present state in one answer (read-only): the
        engine's own `overview_db` rows ride the reply as they are,
        with the `ok` and `tool` words the writes' replies carry - the
        entity names, the counts, the proposed counts, the open
        checkpoint counts and the newest open checkpoint's id, session
        label and next action (the short masked records) alone.  The
        memory is never written."""
        _reject_unknown(args, set())
        result = _run_recall(lambda: sieve_recall.overview_db(self.db))
        result["ok"] = True
        result["tool"] = "memory_overview"
        return result

    # --- render_memory_diagram ------------------------------------------

    def render_memory_diagram(self, args) -> dict:
        """One entity's memory as the drawn SVG (0.23.0): the engine's
        own `render_diagram_text` writes the mermaid text and the
        notes engine draws it into a fresh run folder's
        handoff/memory-flow.svg (or memory-timeline.svg) - the reply
        carries the record counts, the drawn counts, the truncated
        flag and the {kind, line} notice and error rows alone; the
        labels and the record texts ride the SVG file alone.  A render
        the errors stop writes nothing."""
        _reject_unknown(args, {"entity", "kind", "confirmed_only",
                               "limit", "lang", "name"})
        entity = _req_str(args, "entity")
        kind = _req_str(args, "kind")
        if kind not in sieve_recall.DIAGRAM_KINDS:
            raise ToolError("invalid_arguments")
        confirmed_only = _opt_bool(args, "confirmed_only") or False
        raw_limit = args.get("limit")
        if raw_limit is None:
            limit = sieve_recall.DIAGRAM_DEFAULT_LIMIT
        else:
            limit = _opt_int_range(args, "limit", 1,
                                   sieve_recall.DIAGRAM_LIMIT_MAX,
                                   detail="invalid_history")
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in MEMORY_DIAGRAM_LANGS:
            raise ToolError("invalid_arguments")
        name = _opt_str(args, "name")
        result = _run_recall(lambda: sieve_recall.render_diagram_text(
            self.db, entity, kind, confirmed_only=confirmed_only,
            limit=limit))
        options = {} if lang in (None, "auto") else {"lang": lang}
        drawn = _run_recall(
            lambda: sieve_notes.render_mermaid(result["text"], **options))
        notices = [{"kind": row["kind"], "line": row["line"]}
                   for row in drawn["notices"]]
        errors = [{"kind": row["word"], "line": row["line"]}
                  for row in drawn["errors"]]
        payload = {
            "errors": errors,
            "notices": notices,
            "ok": drawn["svg"] is not None,
            "tool": "render_memory_diagram",
            "truncated": result["truncated"],
        }
        if kind == "flow":
            payload["decisions"] = result["decisions"]
            payload["checkpoints"] = result["checkpoints"]
            payload["edges"] = result["edges"]
            payload["nodes"] = drawn["nodes"]
        else:
            payload["dates"] = result["dates"]
            payload["periods"] = drawn["periods"]
            payload["events"] = drawn["events"]
        if drawn["svg"] is None:
            return payload
        outdir = self.spaces.next_output_dir(name)
        handoff = outdir / "handoff"
        handoff.mkdir()
        svg_bytes = drawn["svg"].encode("utf-8")
        final_name = "memory-flow.svg" if kind == "flow" \
            else "memory-timeline.svg"
        (handoff / final_name).write_bytes(svg_bytes)
        payload["files"] = [{"bytes": len(svg_bytes), "name": final_name}]
        payload["output_dir"] = outdir.name
        return payload

    # --- memory_find ----------------------------------------------------

    def memory_find(self, args) -> dict:
        """The memory's text search (read-only; 0.24.0): the engine's
        own `find_records` answer rides the reply as it is - the kind,
        the id, the entity, the category or the checkpoint status, the
        title and the matched field names per item, the whole count
        beside the cut.  The body texts never ride the reply."""
        _reject_unknown(args, {"text", "entity", "kind",
                               "include_superseded", "limit"})
        raw_text = args.get("text")
        if isinstance(raw_text, str) and not raw_text.strip():
            raise ToolError("invalid_arguments", detail="invalid_option")
        text = _req_str(args, "text")
        entity = _opt_str(args, "entity")
        kind = _opt_str(args, "kind")
        if kind is not None and kind not in ("decision", "checkpoint"):
            raise ToolError("invalid_arguments", detail="invalid_option")
        include_superseded = (_opt_bool(args, "include_superseded")
                              or False)
        raw_limit = args.get("limit")
        if raw_limit is None:
            limit = sieve_recall.FIND_LIMIT_DEFAULT
        else:
            if isinstance(raw_limit, bool) or not isinstance(raw_limit,
                                                             int):
                raise ToolError("invalid_arguments",
                                detail="invalid_option")
            if (raw_limit < 1
                    or raw_limit > sieve_recall.FIND_LIMIT_MAX):
                raise ToolError("invalid_arguments",
                                detail="invalid_option")
            limit = raw_limit
        return _run_recall(lambda: sieve_recall.find_records(
            self.db, text, entity=entity, kind=kind,
            include_superseded=include_superseded, limit=limit))

    # --- memory_where ---------------------------------------------------

    def memory_where(self, args) -> dict:
        """The records of one note (read-only; 0.24.0): the engine's
        own `where_note` answer rides the reply as it is - the
        replaced decisions included, ascending by id, each with the
        drift word the note rides now and the drift counts beside."""
        _reject_unknown(args, {"note", "path"})
        note = _req_str(args, "note")
        root = self._note_root(args)
        return _run_recall(lambda: sieve_recall.where_note(
            self.db, note, root=root))

    # --- memory_changes -------------------------------------------------

    def memory_changes(self, args) -> dict:
        """What was recorded since one point (read-only; 0.24.0): the
        engine's own `changes_since` answer rides the engine's own
        Markdown renderer, and the reply carries the paste-ready text
        alone - the `resume_session` reply's shape."""
        _reject_unknown(args, {"entity", "since", "since_checkpoint",
                               "limit", "path", "lang"})
        entity = _opt_str(args, "entity")
        since = _opt_str(args, "since")
        since_checkpoint = _opt_int(args, "since_checkpoint")
        if (since is None) == (since_checkpoint is None):
            raise ToolError("invalid_arguments", detail="invalid_option")
        lang = _opt_str(args, "lang")
        if lang is not None and lang not in RESUME_LANGS:
            raise ToolError("invalid_arguments")
        raw_limit = args.get("limit")
        if raw_limit is None:
            limit = 100
        else:
            if isinstance(raw_limit, bool) or not isinstance(raw_limit,
                                                             int):
                raise ToolError("invalid_arguments")
            limit = raw_limit
        result = _run_recall(lambda: sieve_recall.changes_since(
            self.db, entity=entity, since_date=since,
            since_checkpoint=since_checkpoint, limit=limit))
        return {"markdown": sieve_recall.render_changes_md(
            result, "ja" if lang is None else lang)}


__all__ = ["MEMORY_TOOL_NAMES", "MEMORY_TOOL_DEFS", "MemoryLayer"]

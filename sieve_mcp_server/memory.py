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
)
"""The six memory tools, in the order they ride ``tools/list``."""

RESUME_FORMATS = ("json", "md")
RESUME_LANGS = ("ja", "en")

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
    """The four memory handlers over one memory database file."""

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
                               "path", "lang", "format"})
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
        result = _run_recall(lambda: sieve_recall.resume_session(
            self.db, entity, session_label=session_label, root=root,
            history=history))
        if fmt == "md":
            return {"markdown": sieve_recall.render_resume_md(
                result, "ja" if lang is None else lang)}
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


__all__ = ["MEMORY_TOOL_NAMES", "MEMORY_TOOL_DEFS", "MemoryLayer"]

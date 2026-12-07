"""The six tool handlers.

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
body text rides their replies.
"""

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

import sieve_notes
import sieve_tray

from .errors import ToolError
from .isolation import isolated_stdio
from .paths import (Spaces, resolve_any, resolve_data, resolve_out,
                    under_handoff)

# the readable texts of the handoff side: the plain document forms only.
# The JSON receipts carry the run's own recorded paths and stay outside
# the readable set (the tools hand their content to the AI themselves)
READ_SUFFIXES = (".txt", ".md", ".html", ".csv")

# the structure tool reads the markdown and the plain text forms only
# (the html and the csv forms carry no block shape it can name)
STRUCTURE_SUFFIXES = (".md", ".txt")

# the section list of the structure reply stops at two hundred entries:
# the reply carries the whole count beside the cut list
SECTION_CAP = 200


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

TOOL_NAMES = (
    "prepare_for_sharing",
    "read_handoff",
    "observe_hidden_text",
    "verify_record",
    "remove_metadata",
    "create_file_list",
    "inspect_token_budget",
    "analyze_handoff_structure",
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


def _reject_unknown(args, allowed) -> None:
    for key in args:
        if key not in allowed:
            raise ToolError("invalid_arguments")


def _payload_leaks(value, spaces: Spaces) -> bool:
    """True when any string in the payload carries one of the areas'
    absolute paths (raw or POSIX form).  Fail closed."""
    forms = []
    for p in list(spaces.roots) + [spaces.out]:
        forms.append(str(p))
        forms.append(p.as_posix())
    if isinstance(value, str):
        return any(form and form in value for form in forms)
    if isinstance(value, dict):
        return any(_payload_leaks(v, spaces) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(_payload_leaks(v, spaces) for v in value)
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


def _count_folder_files(target: Path, *, exclude_vault: bool) -> int:
    # the Tray walk is the same scan the engines run - the vault
    # folders are pruned by the Gate's ingest flag, never by a local list
    files = sieve_tray._gate_walk(target, exclude_vault_dirs=exclude_vault)
    return len(files)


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
        real, rel, text = self._load_handoff_text(path_arg, READ_SUFFIXES)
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

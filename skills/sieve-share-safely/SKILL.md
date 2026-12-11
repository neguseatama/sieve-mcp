---
name: sieve-share-safely
description: Hand an external file or folder to an agent through the sieve-mcp-server tools in a shareable form - observe, prepare, measure, read.
---

# Share a file or a folder safely with Sieve-MCP

## When to use this

An external file or folder has to reach an agent. Run the four tools of
the `sieve-mcp-server` in order: observe what the file carries, prepare
the shareable copy, measure the copy, and read it. The originals never
change and every reply carries counts, status words, checksums and
relative paths only.

## The four steps

1. `observe_hidden_text` with the file or folder inside an allowed
   `--root`: the reply is the check shape with per-file status words and
   hidden-character kind counts. Nothing is written.
2. `prepare_for_sharing` with the same path: the run copies the file
   into a fresh numbered output folder. The shareable copy lands in
   `handoff/` with the hidden characters stripped and repeated sensitive
   values masked; the run's own records land in `local/`. The reply's
   `items` carry `flagged` (findings), `clean` (nothing found) or
   `unobserved` (the type the engines do not observe) per file, beside
   `redact_spans` and the run-level `redactions` counts.
3. `inspect_token_budget` with a `handoff/` path from the reply: the
   size, the estimated tokens, the diet effect and, with `max_tokens`,
   the chunk plan ride as numbers before anything is read.
4. `read_handoff` with the same path: the text arrives in slices
   (`offset` and `limit`), in token-budget pieces (`chunk` with
   `max_tokens`), or through the text diet (`diet`).

## What the replies look like

The steps above ran over a three-line sample (a zero-width space, a
word joiner and one e-mail address inside):

```json
{"ok": true, "tool": "prepare_for_sharing", "output_dir": "0001",
 "items": [{"path": "brief.txt", "status": "flagged",
            "redact_spans": 1}],
 "hidden_kinds": {"bidi_control": 0, "bom_mid_text": 0, "tag_chars": 0,
                  "word_joiner": 1, "zero_width_space": 1},
 "redactions": {"total": 1, "by_mode": {"label": 1}},
 "handoff_files": [{"path": "0001/handoff/brief.txt.visible.txt",
                    "bytes": 49}],
 "record_digest": "sha256:88688484c71f4dc7f7c7d1b20f09b063f4539363c9a852cbd52099f83d4acf3d"}
```

The copy reads back clean - the invisible characters are gone and the
address carries the masking label:

```json
{"ok": true, "tool": "read_handoff",
 "path": "0001/handoff/brief.txt.visible.txt",
 "content": "visible line\nhidden:zerojoin\ncontact [REDACTED]1\n",
 "total_chars": 49, "next_offset": null}
```

`next_offset` is null at the end of the text; a longer text answers
with the continuation offset, and the next call reads from there.

## The numbered-names mode

The server may start with `--numbered-names`: every file name in a
reply becomes a sequential number (`0001`, `0002`, ...), and the
mapping between the numbers and the original names rides each run's
`local/` folder only. The handoff files then land under numbered names
too. The steps above stay the same.

## How to read the replies

Every reply is data: counts, status words, checksums, digests and
relative paths. The tool descriptions in `docs/tools.md` name every
field. A failure answers with one closed word (`path_not_allowed`,
`not_found`, `not_a_regular_file`, `too_large`, `unsupported_type`,
`invalid_arguments`, `run_failed`, `read_not_allowed`) and a fixed
sentence - the engine's own texts never reach a reply.

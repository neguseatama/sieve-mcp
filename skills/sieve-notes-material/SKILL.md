---
name: sieve-notes-material
description: Turn a selection of the vault's notes into a shareable material with the pack_handoff tool - choose the range, split under a token budget, read the parts.
---

# Turn the vault's notes into a material with Sieve-MCP

## When to use this

The notes inside an allowed `--root` folder have to reach an agent as
one material. `pack_handoff` runs the engine's pack over the original
notes (read-only) and writes the shareable form into a fresh run
folder: the material rides the same hidden-character strip and value
masking as every sharing copy, and the reply carries counts, token
estimates, the inspection counts and the receipt digest alone.

## Choosing the range

- `path` names the notes folder inside a `--root`; `roots` names the
  notes where the selection starts, relative to `path` (at least one).
- `hops` follows the wiki links one or more steps away from the roots,
  `direction` picks which links to follow (`out`, `in` or `both`), and
  `component` takes the whole connected component of the roots.
- `where` and `exclude` pass the engine's own selection filters and the
  notes to leave out.
- `granularity` picks the note shape (`full`, `sections`, `outline` or
  `info`); `template` picks one of the engine's bundled task templates
  (`basic`, `check`, `transform`, `rewrite`, `research`, `design`,
  `triage`, `summarize`, `document`, `math_verify`, `fix_from_diff`)
  and `asks` carries the template's question answers, with `goal` and
  `constraints` beside them.
- `budget_tokens` splits the material into numbered parts that each
  stay under the budget; `diet` applies the engine's text diet at pack
  time.

## What the reply carries

The run wrote the three notes of one link step:

```json
{"ok": true, "tool": "pack_handoff", "output_dir": "0002",
 "notes": 3, "tokens": 236,
 "parts": [{"path": "0002/handoff/pack.md", "tokens": 293}],
 "inspection": {"broken_link": 1, "outside_reference": 0,
                "over_budget": 0, "placeholder_unfilled": 0},
 "redactions": {"total": 0, "by_mode": {}},
 "hidden_kinds": {"bidi_control": 0, "bom_mid_text": 0, "tag_chars": 0,
                  "word_joiner": 0, "zero_width_space": 0},
 "handoff_files": [{"path": "0002/handoff/pack-receipt.json",
                    "bytes": 919},
                   {"path": "0002/handoff/pack.md", "bytes": 871}],
 "receipt_digest": "sha256:74001cad6c6702b76b430c0bc6e45622f30238fed767cbd6437dc8eca8b461d7"}
```

`notes` counts the notes inside the material, `tokens` rides the
engine's own estimate over the notes, and `inspection` carries the
engine's inspection counts per kind: `outside_reference` (links that
point outside the selection), `broken_link`, `placeholder_unfilled`
(template questions without an answer) and `over_budget` (parts that
could not stay under the budget). `handoff_files` names the material
and the pack receipt with their sizes, and `receipt_digest` covers the
receipt bytes.

## Reading a split material

With `budget_tokens` the parts land as numbered files, each with its
own token estimate:

```json
{"parts": [{"path": "0003/handoff/pack-01.md", "tokens": 85},
           {"path": "0003/handoff/pack-02.md", "tokens": 77},
           {"path": "0003/handoff/pack-03.md", "tokens": 79},
           {"path": "0003/handoff/pack-04.md", "tokens": 54}]}
```

Read one part with `read_handoff`; with `max_tokens` the `chunk`
argument reads one token-budget piece of the part:

```json
{"ok": true, "tool": "read_handoff",
 "path": "0003/handoff/pack-01.md", "total_chars": 197,
 "next_offset": null, "chunk": 1, "chunk_count": 1,
 "chunk_tokens": 85, "oversize": false}
```

`oversize` marks a piece that could not respect the budget. The
receipt in the run's `handoff/` folder (`pack-receipt.json`) stays
with the material, so the engine can reproduce the run from it later.

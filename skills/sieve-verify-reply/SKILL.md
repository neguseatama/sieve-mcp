---
name: sieve-verify-reply
description: Check an agent's own reply against the material it was written from with the check_reply tool - quote and math observations, not verdicts.
---

# Verify a reply against the material with Sieve-MCP

## When to use this

An agent wrote a reply from a material that a previous run produced
(the `handoff/` copies of a sharing run, or the `pack.md` of a material
pack). `check_reply` observes where the reply's quotes and math stand
against that material: which strings appear in it, which appear with
different spacing, which do not appear, and which are too short to
judge.

## The call

`output_dir` names the run folder that holds the material; `paths`
names the material files inside that run's `handoff/` folder (left out,
the pack files ride first, then every visible text); `reply` is the
reply text to check, 200000 characters at most; `min_chars` moves the
length under which a quote answers `short` (8 without it).

## The four levels are observations, not verdicts

Every quote and math row answers with one level word:

- `exact` - the string stands in the material as it is written (the
  row carries the material path and the matching line).
- `spacing` - the string stands in the material with different spacing
  between its words.
- `absent` - the string does not stand in the material.
- `short` - the string is shorter than `min_chars`, so the check does
  not judge it.

The levels say what the comparison found - they do not say whether the
reply is right. An `exact` row means the words stand in the material;
reading them in context stays with the reader. A `spacing` row is
often the same sentence copied with different spacing. An `absent` row
is the one to revisit: look at the row's `chars` and the material
paths, re-read that part of the material with `read_handoff`, and
either correct the quote to the material's words or drop it. A `short`
row can become an observation once the reply quotes a longer stretch.

The rows carry line ranges, char counts, digest prefixes and match
paths - never the quoted or the material strings themselves:

```json
{"ok": true, "tool": "check_reply",
 "quotes": [{"type": "blockquote", "start_line": 3, "end_line": 3,
             "chars": 19, "sha256": "9025bbb5", "level": "exact",
             "matches": [{"path": "pack.md", "line": 21}]},
            {"type": "bracket", "start_line": 5, "end_line": 5,
             "chars": 21, "sha256": "da2f1cb7", "level": "spacing",
             "matches": [{"path": "pack.md"}]},
            {"type": "bracket", "start_line": 7, "end_line": 7,
             "chars": 32, "sha256": "68bb36d1", "level": "absent",
             "matches": []}],
 "totals": {"quotes": 3,
            "quotes_by_level": {"absent": 1, "exact": 1, "short": 0,
                                "spacing": 1},
            "math": 0,
            "math_by_level": {"absent": 0, "exact": 0, "spacing": 0}}}
```

The link observations of the reply stay out of this tool - the
engine's own command-line reply check answers them for a reply that
rides the vault itself.

## Re-checking the records

`verify_record` re-checks a run record against a folder: the reply's
`overall` answers `match`, `differs` or `not_verifiable` with the
closed reason words. A record of an untouched run matches:

```json
{"ok": true, "tool": "verify_record", "overall": "match",
 "scope": "outputs_only"}
```

**English** | [日本語](README.ja.md)

# Sieve-MCP v0.24.0 (sieve-mcp-server)

**The MCP server that hands local files to AI tools in a form ready to share**

Sieve-MCP is a small Model Context Protocol server for Claude Desktop,
Claude Code, and any other MCP client. It works as a lightweight wrapper
with the [Sieve Tray](https://github.com/neguseatama/sieve-tray) engines
installed: when the AI specifies a file or folder inside the folders you
allow, the reply includes what the material looks like and where the
shareable copy went — counts, status words, checksums, digests, and
relative paths. Before anything is read, the measurement tools tell you
how big the material is (the estimated tokens) and how it can be split,
without showing a single line of it. The notes themselves can ride as
material: pack a selection into a shareable handoff, hand it to the AI,
and check the reply's quotes and math against it. The notes' diagrams
and math are visible too: the mermaid and chart fences list and draw
as deterministic SVGs (the journeys, the quadrant charts and the XY charts included),
the exports can carry them inline, and the math
that cannot render names the word that stopped it. The month calendar
draws too: the dated notes of one month draw as a deterministic SVG
(the week start and the weekday words shape the grid), the month's due
tasks overlay the drawn grid on request, and the folder html export
can draw the grid on the date pages. The vault's task items count
without writing anything: the sums alone, the month's due counts
beside them on request, and the same items draw as the kanban
board and the flow diagram SVGs (the language word picks the
column and state names, the reply carries the counts alone). The folder html
export can turn a note folder into the readable site: the backlinks
section, the neighborhood figure of every page, the whole-site graph
page and the figure coloring ride the export. The saved searches and
the saved tables of the notes ride too: the searches list and run by name,
the tables list their columns and export as csv, markdown or html, and the
pack and the property edit can ride a saved search's selection. The
vault's `.canvas` boards are visible too: they list with their node,
edge and missing counts and draw as deterministic SVGs, and the canvas
embeds draw into the exports. The AI can carry its work across
sessions too: start the server with `--memory-db` and eight memory
tools join the listing, so the AI leaves each design decision in one
SQLite file when it is made, and the next session starts by picking up
the previous session's arrival point with its decisions - as JSON or
as a paste-ready Markdown text, cut to a character budget when the
answer must stay short. One call answers every entity's present
state, and one entity's decisions and checkpoints draw as the flow
or timeline SVG of the memory. One search answers the records that
carry a text (the summaries, the reasons, the session labels, the
states and the next actions), one call answers the records that stand
on one note with their drift words - what a note edit would touch
before it happens - and one call answers what was recorded since a
day or a checkpoint as the paste-ready Markdown. The vault's due
tasks draw as the gantt and the timeline schedule SVGs beside the
board and the flow. The records the AI writes stay
proposed until you confirm them with the sieve-recall CLI. The package
installs as `sieve-mcp-server`; the product name is Sieve-MCP.

```
pip install sieve-mcp-server
```

The runtime dependencies are `sieve-notes>=0.49.0,<1`,
`sieve-tray>=2.37.0,<3`, `sieve-referee>=1.8.0,<2`,
`sieve-probe>=0.6.0,<1` and `sieve-recall>=0.10.0,<1` (installed
automatically, no extra needed). Requires Python >= 3.10.

## Configure

### Claude Desktop

Edit `claude_desktop_config.json` (the standard places: macOS
`~/Library/Application Support/Claude/`, Windows `%APPDATA%\Claude\`)
and add:

```json
{
  "mcpServers": {
    "sieve-mcp": {
      "command": "sieve-mcp-server",
      "args": ["--root", "/path/to/your/folder",
               "--out", "/path/to/output"]
    }
  }
}
```

### Claude Code

```
claude mcp add sieve-mcp -- sieve-mcp-server --root /path/to/your/folder --out /path/to/output
```

`--root` names the folders the server may read (one or more); `--out`
names the folder every run writes into; the two must not contain each
other. Adding `--memory-db /path/to/memory.db` starts the eleven memory
tools beside the file tools (51 tools instead of 39): the memory file
lives outside the two folders, and the server creates it on the first
save. Without the argument the listing and the replies stay exactly as
they were. `sieve-mcp-server --print-config --root ... --out ...
[--memory-db ...]` prints
this configuration from your own values, and
`sieve-mcp-server --self-check` runs the whole flow in one process and
exits 0 when everything matches.

### Claude Desktop (the .mcpb bundle)

Download `sieve-mcp-0.24.0.mcpb` from the release page of the
repository and drag it into the Claude Desktop window. The installer
asks for the two folders (the allowed folder and the output folder;
two different folders, neither containing the other) and for the
memory database file (optional - leave it empty and the memory tools
stay out), and writes the configuration for you.

> The official MCP registry lists this server too: clients that
> support the registry can install it from there (the `server.json`
> file at the repository root carries the registered shape).

## The tools

The per-tool listing (the arguments, the reply keys, the refusal words
and the call examples, generated from the running server) rides
[docs/tools.md](docs/tools.md) and [docs/tools.ja.md](docs/tools.ja.md).

| Tool | What it does | What the reply carries |
| --- | --- | --- |
| `prepare_for_sharing` | Strips hidden characters and masks sensitive values into a fresh output folder (`handoff/` + `local/`) | Per-item status words, the replacement counts, hidden-character kind counts, handoff file names and sizes, the record digest |
| `read_handoff` | Reads a UTF-8 text from a previous output's `handoff/` in slices, in token-budget pieces, or through the text diet; the drawn SVG and the exported table files read back as they are (the csv without its byte-order mark) | The text slice, the total length, the continuation offset |
| `inspect_token_budget` | Measures a handoff text before reading it: the size, the estimated tokens, the diet effect, the chunk plan | Numbers only - no text, no headings, no keywords |
| `analyze_handoff_structure` | Maps the block kinds, the headings and the sections of a handoff markdown or text file | Numbers and digests only - the section texts stay out |
| `observe_hidden_text` | Observes a file or a folder for hidden text, writing nothing; the Word, workbook and deck documents answer their own kinds (the comments, the tracked insertions, the properties, the hidden sheets, rows, columns and slides, the defined names, the speaker notes) | The check shape (`check_version: 1`): per-file status words and kind counts |
| `verify_record` | Re-checks a run record against a folder | `match` / `differs` / `not_verifiable` with the closed reason words |
| `remove_metadata` | Copies a JPEG, PNG, Office or PDF file with its metadata stripped | The eight metadata categories before and after, the re-observation, the output path |
| `create_file_list` | Lists a tree with per-file hashes and the whole-tree checksum | The file count, the overall checksum, the record path |
| `pack_handoff` | Packs a selection of the vault's notes into a shareable material (`handoff/pack.md`, numbered parts under a token budget) with the pack receipt; a saved search's name rides the selection beside the `where` predicates | The note count, the token estimates, the inspection counts, the hidden-character and masking counts, the handoff file names and sizes, the receipt digest |
| `check_reply` | Checks a reply text against the material of a previous run | The quote and math rows (line ranges, char counts, digest prefixes, match paths), the level totals - the quoted and the material strings stay out |
| `observe_vault` | Observes a note folder without writing anything: the index totals, the link states, the diagnose checks (markdown, attachments, duplicates, mermaid, math, chart, canvas, searches, views) and the findings - the math findings answer the reason word and the command name the engine's own cannot-render list names, the saved-search and saved-view findings answer the file position and the reason word, and the canvas findings answer the canvas path with the node number or the error word | Numbers, words and relative paths only - the finding notes, lines and kinds, the duplicate groups with the member paths and the content checksum, no link names or note text, no canvas id or file path of a canvas node, and no command name the note wrote |
| `export_notes` | Exports a note folder or one note as html, epub or slides into a run folder's `handoff/`, as the engine wrote it (the folder html can add the tag and the date pages, the month calendar on the date pages, the backlinks section, the neighborhood figure of every page with its depth, the whole-site graph page and the figure coloring, the slides form can split the speaker notes into a companion file, the render word of footnotes draws the footnotes under the body, the html exports take the print paper, the orientation, the print margin and the syntax color, the epub form takes the author, the description, a cover image, the publisher and the rights, and the `diagrams` switch draws the mermaid and the chart fences and the canvas embeds as the inline SVGs) | The engine's return numbers and words, the output folder, the handoff file names and sizes - the note text stays out |
| `list_vault_tags` | Maps the tags of a note folder without writing anything, with the per-note tag table on request | The tag names with their note, occurrence and per-kind counts, the totals - no note text |
| `list_vault_attachments` | Maps the attachments of a note folder without writing anything: referenced, unreferenced, byte-identical | Relative paths, sizes, sha256 digests, reference counts, state words, the duplicate groups |
| `map_vault_graph` | Maps the connections of a note folder without writing anything (the links, folders or tree view) | The totals, the connected components, the cycles, the isolated notes - the node and edge lists and the rendered figure stay out |
| `compare_submissions` | Compares the documents, the code and the text files of one folder side by side and reports which pairs resemble each other | The receipt's summary, the pair rows (the classes, the masks, the span counts), the digest, the handoff file names and sizes - the body text and the excerpts stay out, the human report never reads back |
| `probe_observe` | Observes how close a recording's distribution of one-word answers stays to declared reference recordings, writing nothing (the compare, stability, coverage and series analyses) | The distances, the noise, the margin, the ranks and the per-cell numbers as the engine gave them, the exit code, the input file names with their checksums - the answer strings never enter the reply, and the engine's error words ride the detail field |
| `rearrange_pdf` | Splits, merges or rotates a PDF into a fresh output folder (`handoff/`) with the engine's own output names: one file per written range, the listed files joined in the given order, or the written pages turned | The output file names with their page counts and sha256 digests, the operation word - no page text, and the refusals ride the engine's own words |
| `ocr_pages` | Reads a PDF's pages or a PNG/JPEG image into text files in a fresh output folder through the OS's own text recognition (macOS Vision, Windows WinRT; Linux has no standard route and the tool says so) - the recognition is an observation that can differ with the OS version and the language | The route word, the OS version, the language and per-page char counts with file names and digests - the recognized text stays in the files, which `read_handoff` reads |
| `mask_folder` | Masks a whole folder with the engine's own rule lines (a value or a builtin pattern, the engine's own grammar) into a fresh output folder's `handoff/`; Word documents mask through the same rules, the binaries and the vault folders stay out, the same input and rules answer the same bytes, and the two keep choices leave the comments and the properties in the output | The totals (files, redactions, skips, name matches), the replacement symbols with their occurrence and file counts, the per-file rows, the Word comment and property counts - never a file path, a body text or a masked value |
| `verify_anonymization` | Checks an anonymized table against its config without writing anything (the k and l overrides included) | The engine's own judgment word (`satisfied` / `not_satisfied`) and findings: the records, the classes, the smallest class, the unique rows, the rows below k, the columns that stay identifiers, the sensitive-column diversity - no cell value |
| `diff_versions` | Lines up two versions of a document (.txt or .md files, .docx or .odt documents, or folders of the text kinds) and answers which sentences changed, with the engine's observation tags; a confirmation record keeps the checked sentences checked, and the `html` switch writes the engine's self-contained report beside the JSON | The change counts, the tag counts, the items still to confirm, the output folder; with `html`, the report's path, and a Word or ODF input answers the kinds the extraction did not take (`skipped`) - the engine's sentence-bearing JSON and report ride the run's `handoff/` alone |
| `link_tables` | Observes how far an external table reaches into a published table on the matched columns, writing nothing | The 0 / 1 / 2-or-more match counts, the per-mille share, the leave-one-out counts, the column pairs - no cell value |
| `list_properties` | Inventories a note folder's properties without writing anything | The keys with usage counts and types, the key variant pairs, the totals, the top values on request |
| `observe_properties` | Observes a note folder's properties against a definition file without writing anything | The finding kind counts, the per-note key names - no property value |
| `edit_properties` | Edits the chosen notes' properties on their copies in a fresh output folder; a saved search's name can choose the notes; the originals never change | The changed and the rejected note counts, the engine's own reason words, the per-note line counts, the output folder |
| `list_diagrams` | Lists the mermaid and chart fences of one note or a note folder without writing anything, numbered the way the diagram render counts its blocks | The per-note block rows (the one-based index, the kind word, the fence lines, the ok word, the per-kind notice and error counts) and the totals - no code line, no label |
| `render_diagram` | Draws one mermaid or chart block (or one bare code file) as a deterministic SVG into a fresh output folder's `handoff/diagram.svg`; the same input always draws the same bytes | The engine's own count items (nodes/edges, series/points, sections/tasks, entities/relations, participants/messages, nodes/depth, sections/periods/events, classes/relations/markers, sections/tasks/actors, points/quadrants), the {kind, line} notice and error rows, the exit code, the output folder and the drawn file's name with its size - the labels ride the SVG file alone, which `read_handoff` reads back |
| `list_canvases` | Lists the `.canvas` files of a vault or a folder without writing anything, in the engine's own walk order | The vault-relative path, the node, edge, file-node and missing counts and the status word of each canvas, the totals - no canvas text, no label, no file path of a `file` node, no link address and no id |
| `render_canvas` | Draws one `.canvas` file as a deterministic SVG into a fresh output folder's `handoff/canvas.svg`, the `file` nodes resolved against the canvas's own vault; the same input always draws the same bytes | The node, edge and group counts, the {kind, target, index} notice and error rows, the output folder and the drawn file's name with its size - the node texts, the labels and the link addresses ride the SVG file alone, which `read_handoff` reads back |
| `list_searches` | Lists the saved searches of a note folder without writing anything | The names with the predicate counts, the description flags, the note counts on request (`counts`), the totals and the file's own defect records - a search the grammar refuses answers its reason word, and no predicate or description text rides |
| `run_search` | Runs one saved search by its exact name without writing anything | The matched notes' relative paths (cut at `top`, default 200, maximum 1000), the whole count, the truncated flag - no note text |
| `list_views` | Lists the saved views (tables) of a note folder without writing anything | The names with the column forms as they are written, the row counts on request (`counts`), the totals and the file's own defect records - a view whose conditions refuse answers its reason word |
| `export_view` | Exports one saved view's table as csv, markdown or html into a fresh output folder's `handoff/` (`view.csv`, `view.md`, `view.html`); the same view always exports the same bytes | The row and column counts, the output folder, the file name and size - the cell values ride the file alone, which `read_handoff` reads back |
| `render_graph` | Draws the link graph of a note folder as a deterministic SVG into a fresh output folder's `handoff/graph.svg`; one note's neighborhood (the focus with its depth), a saved search, the `where` predicates, the tag or folder coloring, the theme and the orphan marks shape the drawing, and the same input always draws the same bytes | The node, edge and component counts, the color groups (`key`, `color`, `count`), the focused word, the output folder and the drawn file's name with its size - the note names ride the SVG file alone, which `read_handoff` reads back |
| `render_calendar` | Draws the month calendar of one month's dated notes as a deterministic SVG into a fresh output folder's `handoff/calendar.svg`; the week start (`mon` or `sun`), the weekday words (`lang`) and the alias resolution shape the grid, the `tasks` switch overlays the month's due tasks on the drawn grid, and the same month always draws the same bytes | The month, the week start, the row count, the month total and the per-day counts (`{day, count}`, the zero days stay out; with `tasks`, the due-task counts per day with the month total beside), the output folder and the drawn file's name with its size - no note name rides any output, and `read_handoff` reads the drawn file back |
| `count_tasks` | Counts the task items of a note folder without writing anything; the `due_month` argument adds the month's due counts | The sums alone (the notes, the notes with tasks, the open, the done and the other tasks; with `due_month`, the due counts by the task kind and the bad due forms) - no per-note breakdown, no note name and no task text |
| `render_task_board` | Draws the task items of a note folder as the kanban board's deterministic SVG into a fresh output folder's `handoff/board.svg`; the `lang` word picks the column names, and the same tasks always draw the same bytes | The column and card counts, the truncated flag, the output folder and the drawn file's name with its size - the card texts and the note names ride the SVG file alone, which `read_handoff` reads back; a folder without tasks answers the engine's own word and writes nothing |
| `render_task_schedule` | Draws the due tasks of a note folder as the gantt's or the timeline's deterministic SVG into a fresh output folder's `handoff/gantt.svg` (or `timeline.svg`); the `kind` word picks the shape, the `lang` word picks the fixed words, and the same tasks always draw the same bytes | The section and task counts (the period and event counts for the timeline), the truncated flag, the notice and error rows, the output folder and the drawn file's name with its size - the task texts and the note names ride the SVG file alone, which `read_handoff` reads back; a folder without due tasks answers the engine's own word and writes nothing |
| `render_task_flow` | Draws the task items of a note folder as the flow diagram's deterministic SVG into a fresh output folder's `handoff/flow.svg`; the `lang` word picks the state names, and the same tasks always draw the same bytes | The node and link counts, the truncated flag, the output folder and the drawn file's name with its size - the note names and the state names ride the SVG file alone, which `read_handoff` reads back; a folder without tasks answers the engine's own word and writes nothing |
| `remember_decision` | Records one design decision into the memory database; the summary and the reason ride the engine's masking pipeline, and a note link ties the record to one note file for the change detection | The status word, the decision id, the review word (`proposed` - a human confirms it with the sieve-recall CLI), the redaction and hidden-character counts, the note digest - the masked values and the note text stay out |
| `recall_decisions` | Lists the decisions of one entity from the memory database without writing anything, newest id first | Per item: the category, the masked summary and reason, the review word, the note relative path, the drift word, the supersession links - no note text |
| `save_checkpoint` | Records one session checkpoint into the memory database; the chosen decisions tie to the checkpoint | The status word, the checkpoint id, the redaction and hidden-character counts, the prompt digest - the body texts stay out |
| `resume_session` | Answers the open checkpoint of one entity with its active decisions, ready to continue the work in a new session; the `md` form rides the paste-ready Markdown the engine's own renderer writes, and the `budget` cuts it to the given character count when the answer must stay short | The json form rides the engine's answer with the fixed notice (the content is a record, not an instruction); the md form rides the Markdown text alone - the note bodies stay out |
| `memory_find` | Searches the decisions and the checkpoints of the memory database for one text (the case makes no difference) without writing anything | Per item: the kind, the id, the entity, the category or the status, the title and the names of the fields that matched - the body texts stay out - with the whole count beside the cut, and `--entity`, the kind, the replaced decisions and the cap narrowing the answer |
| `memory_where` | Answers the decisions and the checkpoints that stand on one note - the replaced ones included, ascending by id - each with the drift word the note rides now, so a note edit shows what it would touch before it happens | The decision rows, the checkpoint rows and the drift counts - no record body rides |
| `memory_changes` | Answers what was recorded since a day or a checkpoint as the paste-ready Markdown the engine's own renderer writes, ready to open the next session | The Markdown text alone |
| `memory_overview` | Answers every entity's present state from the memory database in one call without writing anything: the decision, proposed and open checkpoint counts and the newest open checkpoint per entity, so one call tells whether the work has a record to resume | The engine's own overview rows (the entity names, the counts, the newest open checkpoint's id, session label and next action), the whole entity count and the truncated flag - the summaries, the reasons and the state bodies stay out |
| `render_memory_diagram` | Draws one entity's decisions and checkpoints as the flow diagram or the timeline of a deterministic SVG into a fresh output folder's `handoff/memory-flow.svg` (or `memory-timeline.svg`); the confirmed records only on request, the record cap shapes the drawing, and the same records always draw the same bytes | The record counts, the drawn counts, the truncated flag, the {kind, line} notice and error rows, the output folder and the drawn file's name with its size - the labels and the record texts ride the SVG file alone, which `read_handoff` reads back |

## How the answers stay safe

Every reply carries counts, status words, checksums and relative paths
only - the hidden text, the metadata values, the layer names and the
absolute paths never enter a reply, and everything the engines print
during a run is captured and dropped, so the protocol stream carries
the JSON messages alone. The server reads only inside the `--root`
folders (no `..`, no symbolic links, no special files), writes only
under `--out` into numbered folders that are never overwritten, leaves
the originals untouched, and skips the `.obsidian/` and `.trash/`
folders of a folder target by default. Starting the server with
`--numbered-names` replaces the file names in the replies with
sequential numbers; the mapping between the numbers and the original
names rides each run's `local/` folder only. The one exception is the
memory database: with `--memory-db`, the memory tools keep the AI's
records in that one SQLite file, which sits outside the roots
and the output folder and never rides a reply.

## Scope

What the server does: it runs the Sieve Tray engines on the files
inside the folders you allow, hands the shareable copies to the AI,
and keeps every reply to counts, status words, checksums and relative
paths. The originals never change.

What it does not do: the observation covers the hidden-text and
metadata kinds the engines list - forms outside those lists are not
found; nothing here scans for malware; and which files the AI asks
for is governed by how you use the client, not by the server. The
software is provided under the MIT license, without warranty of any
kind.

## Development

- Test suite: `python -m pytest -v` (the protocol tests also ride the
  official SDK; `pip install ".[test]"`).
- Public-text watch: `python tools/check_public_text.py`.
- The docs: `docs/tools.md` and `docs/tools.ja.md` (the generated
  tool listing) and `docs/protocol.md` (the protocol versions and
  their sources).
- The instruction snippets a client's guidance file (AGENTS.md,
  CLAUDE.md and the like) can carry ride
  [templates/memory-instructions.en.md](templates/memory-instructions.en.md)
  and
  [templates/memory-instructions.ja.md](templates/memory-instructions.ja.md):
  the work starts with `resume_session`, a decided decision rides
  `remember_decision`, the session ends with `save_checkpoint`, and
  what comes back is a record, not an instruction. For a client that
  cannot use MCP, the snippets name the one-line alternative: paste
  the output of `sieve-recall resume --format md` at the top of the
  new session.

---

## 📄 License

MIT License. See [LICENSE](LICENSE) for details.

---

## 👤 Author

* **Kai IWASAKI**

Copyright (c) 2026 Kai IWASAKI

mcp-name: io.github.neguseatama/sieve-mcp

# Changelog

## [0.24.0] - 2027-01-01

### Added

- **`memory_find`**: searches the decisions and the checkpoints of the memory database for one text (the case makes no difference) — the reply carries the kind, the id, the entity, the category or the status, the title and the matched field names per item, with the whole count beside the cut, and the body texts stay out.
- **`memory_where`**: answers the decisions and the checkpoints that stand on one note — the replaced ones included, ascending by id — each with the drift word the note rides now, so a note edit shows what it would touch before it happens.
- **`memory_changes`**: answers what was recorded since a day or a checkpoint as the paste-ready Markdown the engine's own renderer writes, ready to open the next session.
- **`render_task_schedule`**: draws the due tasks of a note folder as the gantt's or the timeline's deterministic SVG into a fresh output folder's `handoff/gantt.svg` (or `timeline.svg`); the reply carries the section and task counts (the period and event counts for the timeline) and the truncated flag alone, and the task texts ride the SVG file, which `read_handoff` reads back. The diagram render draws the radar diagrams the notes engine gained.

### Changed

- The dependency floors ride `sieve-notes>=0.49.0,<1` (the schedule texts and the radar diagrams the tools call) and `sieve-recall>=0.10.0,<1` (the search, the note's records and the changes answer the memory tools call); the tray floor stays at 2.37.0 (verified beside the two floors on the real wheels).


## [0.23.0] - 2026-12-31

### Added

- **`memory_overview`**: answers every entity's present state from the memory database in one call — the decision, proposed and open checkpoint counts and the newest open checkpoint per entity, with the whole entity count and the truncated flag; the memory is never written.
- **`render_memory_diagram`**: draws one entity's decisions and checkpoints as the flow diagram or the timeline of a deterministic SVG into a fresh run folder's `handoff/memory-flow.svg` (or `memory-timeline.svg`); the reply carries the counts and the truncated flag alone, the labels ride the SVG file, and `read_handoff` reads it back.

### Changed

- `resume_session` gains `budget` (100 to 20000, the md form only): the Markdown answer is cut to the given character count, byte for byte the engine's own render, and the plain call keeps the 0.22.0 bytes.
- The dependency floors ride `sieve-notes>=0.47.0,<1` (the packet and the block diagrams the drawn figure rides) and `sieve-recall>=0.7.0,<1` (the budget, the overview and the memory diagram text the tools call).


## [0.22.0] - 2026-12-31

### Added

- **`render_task_board`**: the task items of a note folder draw as the kanban board's deterministic SVG into a fresh run folder's `handoff/board.svg`; the reply carries the column and card counts and the truncated flag alone, the `lang` word picks the column names, and the card texts and the note names ride the SVG file alone.
- **`render_task_flow`**: the task items draw as the flow diagram's deterministic SVG into the same run shape (`handoff/flow.svg`); the reply carries the node and link counts and the truncated flag alone, and a folder without tasks answers the engine's own word (`kanban_none` / `sankey_none`) and writes nothing.

### Fixed

- `render_diagram` draws the XY charts (`xychart-beta`) again: the reply carries the series and the label counts as the engine answers them, and the drawn SVG answers byte for byte the engine CLI's own render.

### Changed

- The dependency floor rides `sieve-notes>=0.46.0,<1` (the task texts the new tools call and the XY charts the diagram render draws).


## [0.21.2] - 2026-12-30

### Fixed

- The test suite imports the repository tree ahead of any installed copy of the server, whatever form the pytest command took, and one clear message names the reinstall when an older installed copy answers the imports instead.


## [0.21.1] - 2026-12-30

### Fixed

- The test suite answers one clear message when the installed engines predate the declared floors (`sieve-notes>=0.45.0,<1`, `sieve-recall>=0.5.0,<1`) instead of scattered failures in the memory and the calendar tests.
- The install-order probe's memory summary stops printing duplicated keys.


## [0.21.0] - 2026-12-30

### Added

- `render_calendar` draws the year calendar of one year's dated notes (`year`, 1900-2999, exactly one of the month and the year; the tasks overlay stays out) into the same handoff/calendar.svg, and the reply carries the year, the week start, the row count, the year total, the count of the months with notes and the dated days — the drawn svg answers byte for byte the engine's own year render.
- `resume_session` gains `history` (0 to 10, default 0): the past checkpoints of the same entity before the chosen one ride the json answer and the `履歴` / `History` section of the Markdown one, byte for byte the engine's own render; the plain call keeps the 0.20.0 bytes.
- `memory_doctor` answers the memory's health findings (read-only, the memory is never written): the proposed backlog per entity, the open checkpoints past the engine's cap, the duplicate summaries and — with a note folder — the drifted notes; the reply carries the finding kinds, the entity names and the counts or ids alone.
- `export_memory` writes the memory out as Markdown files into a fresh run folder's `handoff/memory` folder (the index, the decisions per entity and the checkpoints; the proposed records stay out unless `include_proposed` rides), and the reply carries the counts and the file names alone.

### Changed

- The dependency floors ride `sieve-notes>=0.45.0,<1` (the yearly calendar the calendar tool calls) and `sieve-recall>=0.5.0,<1` (the history, the doctor and the markdown export the new tools call), and the memory tools ride `tools/list` as six.


## [0.20.0] - 2026-12-29

### Added
- **The memory tools**: `--memory-db PATH` starts four tools beside
  the file tools (`remember_decision`, `recall_decisions`,
  `save_checkpoint`, `resume_session`) that write the AI's decisions
  and the session checkpoints into one SQLite file kept outside the
  roots and the output folder, and the resume answers the engine's
  JSON or the paste-ready Markdown the engine renders.
- The `.mcpb` installer asks for the memory database file (optional,
  empty keeps the memory tools out), and `--print-config` carries
  `--memory-db` when it was given.

### Changed
- The dependency floor adds `sieve-recall>=0.2.0,<1` (the engine the
  memory tools call).
- `--self-check` walks the memory roundtrip (save, recall, checkpoint,
  resume) over one temporary database beside the established checks.

## [0.19.0] - 2026-12-28

### Added
- **`count_tasks`**: the task items of a note folder count without
  writing anything; the reply carries the sums alone, and `due_month`
  adds the month's due counts and the bad due forms beside them - no
  note name and no task text rides the reply.

### Changed
- **`render_calendar`** gains the `tasks` switch: the month's due
  tasks overlay the drawn grid of `handoff/calendar.svg`, and the
  reply adds the due-task counts per day with the month total beside;
  without the switch the reply stays the 0.18.0 one.
- **`export_notes`** gains the `calendar_tasks` switch: the folder
  html form with `date_pages` and `calendar` on overlays the due
  tasks on the month grid of every date page, and the reply keeps its
  existing items.
- The vault observation's `checks` description names the checks the
  engine carries (`canvas` included); the replies do not change.
- The dependency floor moves to `sieve-notes>=0.41.0,<1` (the engine
  the task tools call), and `--self-check` walks the task tools
  beside the established flow (381 checks).

## [0.18.0] - 2026-12-27

### Added
- **`render_calendar`**: the month calendar of one month's dated notes
  draws as a deterministic SVG into a fresh output folder's
  `handoff/calendar.svg`; the `week_start` (`mon` or `sun`), the
  weekday words (`lang`) and the alias resolution shape the drawn
  grid, a month without dated notes draws the empty grid, the reply
  carries the month, the week start, the row count, the month total
  and the per-day counts alone, and no note name rides any output.

### Changed
- **`export_notes`** gains the `calendar` switch: the folder html form
  with `date_pages` on draws the month grid at the top of every date
  page, and the reply keeps its existing items (the date-pages paths
  ride the manifest as before).
- The dependency floor moves to `sieve-notes>=0.40.0,<1` (the engine
  the calendar render draws and the calendar date pages the export
  passes), and `--self-check` walks the calendar render and the
  calendar export beside the established flow (357 checks).

## [0.17.0] - 2026-12-27

### Fixed
- **`render_diagram`** no longer fails on the class diagrams and the
  quadrant charts (the reply answered `run_failed`).

### Changed
- **`render_diagram`**'s reply carries the engine's own count items
  for every shape, as they are: the journey replies carry the actors
  count beside the sections and the tasks, the class diagrams the
  classes, relations and markers counts, the quadrant charts the
  points and quadrants counts, and a diagram kind the engine gains
  rides whole instead of failing the render.
- The dependency floor moves to `sieve-notes>=0.39.0,<1` (the engine
  the drawn journeys, quadrant charts and class diagrams and the
  site-graph switches call), and `--self-check` walks the three new
  diagram shapes beside the site-graph export (311 checks).

### Added
- **`export_notes`** gains the site-graph switches of the folder html
  form: `backlinks`, `local_graph` with `local_depth` (1 to 3),
  `graph_page` and `graph_color` (`tag`, `folder` or `none`) draw the
  engine's own readable-site figures into the export, and `graph.html`
  answers in the manifest and the file list.

## [0.16.0] - 2026-12-27

### Added
- **`render_graph`**: the link graph of a note folder draws as a
  deterministic SVG into a fresh output folder's `handoff/graph.svg`;
  one note's neighborhood (`focus` with `depth`), a saved search, the
  `where` predicates, the tag or folder coloring, the theme and the
  orphan marks shape the drawing, the reply carries the node, edge and
  component counts with the color groups alone, and the note names
  ride the SVG file alone, which `read_handoff` reads back.

### Changed
- `diff_versions` reads `.docx` and `.odt` documents beside the text
  kinds, and a document input answers the kinds the extraction did not
  take as the `skipped` words.
- `diff_versions` gains the `html` switch, which writes the engine's
  own self-contained report beside the JSON (its path rides the reply
  as `html_path`, and the text runs answer without the key as before).
- The dependency floors move to `sieve-notes>=0.37.0,<1` and
  `sieve-referee>=1.8.0,<2` (the engines the graph render and the
  document readers call), and `--self-check` walks the graph render
  and the Word comparison beside the established flow (300 checks).

## [0.15.0] - 2026-12-26

### Added
- **`list_canvases`** and **`render_canvas`**: the `.canvas` files of
  a vault list their node, edge, file-node and missing counts with the
  status word, and one canvas draws as a deterministic SVG into a
  fresh output folder's `handoff/canvas.svg` (the `file` nodes resolve
  against the canvas's own vault); the canvas texts, the labels and
  the ids never enter a reply, the notices and the errors answer the
  position of their node or edge, and the same input always draws the
  same bytes.

### Changed
- The drawn canvas reads back through `read_handoff` as the XML text
  it is, beside the drawn diagram.
- The vault observation (`observe_vault`) accepts the `canvas` check,
  whose findings answer the canvas path with the node number or the
  error word, and the `diagrams` switch of the export
  (`export_notes`) draws the canvas embeds as the inline SVGs.
- `render_diagram` carries the sequence, mind map and timeline count
  items the engine answers (`participants` and `messages`, `nodes` and
  `depth`, `sections`, `periods` and `events`).
- The dependency floor moves to `sieve-notes>=0.35.0,<1` (the engine
  the canvas tools call), and `--self-check` walks the two canvas
  tools, the canvas findings and the canvas embed export beside the
  established flow (291 checks).

## [0.14.1] - 2026-12-25

### Changed
- **`pack_handoff`** and **`edit_properties`** list the `search`
  argument among their declared arguments, and `export_notes` lists
  its `footnotes` argument - the accepted arguments and the replies
  do not change.
- The `--self-check` math sample carries an environment name the
  engines' grammars never know, so the walk answers the same beside
  every engine the dependency floor allows.

## [0.14.0] - 2026-12-25

### Added
- **`list_searches`** and **`run_search`**: the saved searches of a
  note folder list by name (the predicate counts, the description
  flags, the note counts on request) and run by their exact name,
  answering the matched notes' relative paths beside the whole count;
  a predicate text, a description text and a note body never enter a
  reply, and a search the grammar refuses answers its reason word.
- **`list_views`** and **`export_view`**: the saved views (tables) of
  a note folder list their names and column forms (the row counts on
  request), and one view exports as csv, markdown or html into a
  fresh output folder's `handoff/` (`view.csv`, `view.md`,
  `view.html`); the same view always exports the same bytes, and the
  cell values ride the file alone.

### Changed
- `read_handoff` reads the exported table files back (the csv without
  its byte-order mark), beside the drawn SVG.
- The vault observation (`observe_vault`) accepts the `searches` and
  `views` checks, whose findings answer the file position and the
  reason word, and the material pack (`pack_handoff`) and the
  property edit (`edit_properties`) take a saved search's name beside
  the `where` predicates.
- The dependency floor moves to `sieve-notes>=0.33.0,<1` (the engines
  the four definition tools call), and `--self-check` walks the four
  tools, the table read-back and the saved-search rides beside the
  established flow (263 checks).

## [0.13.0] - 2026-12-24

### Added
- **`list_diagrams`**: lists the mermaid and chart fences of one note
  or a note folder without writing anything; every block rides the
  one-based number the render counts, the fence lines, the kind word,
  the ok word and the per-kind notice and error counts - no code line
  and no label enters the reply.
- **`render_diagram`**: draws one mermaid or chart block (or one bare
  code file) as a deterministic SVG into a fresh output folder's
  `handoff/diagram.svg`; the reply carries the engine's own count
  items, the {kind, line} notice and error rows and the drawn file's
  name with its size, the labels ride the SVG file alone, and a
  render the errors stop writes nothing.
- The drawn diagram SVG reads back through `read_handoff` as the XML
  text it is (the diet and the budget pieces stay out of it).

### Changed
- The vault observation (`observe_vault`) accepts the `mermaid`,
  `math` and `chart` checks beside the established ones, and the math
  findings answer the reason word and the command name the engine's
  own cannot-render list names - every other name bundles into the
  one `other` word.
- The export (`export_notes`) takes the `diagrams` switch on the html
  and the epub forms, which draws the mermaid and the chart fences as
  the inline SVGs (the slides form takes none).
- Every writing tool answers the fixed sentence
  `The output name already exists.` in the reply's `detail` field
  when the chosen output name is taken, and the dependency floor
  moves to `sieve-notes>=0.31.0,<1` (the engines the diagram tools
  and the math findings call); `--self-check` walks the two diagram
  tools, the math findings, the SVG read-back and the diagram exports
  beside the established flow (228 checks).

## [0.12.0] - 2026-12-23

### Added
- **`diff_versions`**: lines up two versions of a document (.txt or
  .md files, or folders) and answers which sentences changed, with the
  engine's observation tag words and the items still to confirm; a
  confirmation record keeps the checked sentences checked, and the
  engine's own JSON rides the run's handoff/ alone.
- **`link_tables`**: observes how far one external table reaches into
  a published table on the matched columns, without writing anything;
  the reply carries the 0 / 1 / 2-or-more match counts, the per-mille
  share and every column's leave-one-out count, and no cell value.
- **`list_properties`**, **`observe_properties`** and
  **`edit_properties`**: the property tools - the inventory answers
  the keys, the types, the key variants and the top values of a note
  folder, the findings answer the finding kinds against a definition
  file, and the edit applies the engine's own operations to the
  chosen notes' copies in a fresh output folder, with the originals
  byte-identical.

### Changed
- The observation (`observe_hidden_text`) reads Word, workbook and
  deck documents, whose comments, tracked insertions, properties,
  hidden sheets, rows, columns and slides, defined names and speaker
  notes answer as kind counts, and the folder masking
  (`mask_folder`) masks Word documents with the removed-comment and
  emptied-property counts and the two keep choices for the comments
  and the properties.
- The dependency floors move to `sieve-notes>=0.27.0,<1`,
  `sieve-tray>=2.37.0,<3` and `sieve-referee>=1.7.0,<2` (the engines
  the new tools call); the tag map's totals carry the key variant
  count the newer notes engine answers, and `--self-check` walks the
  comparison, the match, the property tools, the office observation
  and the Word masking beside the established flow (197 checks).

## [0.11.1] - 2026-12-21

### Added
- The tool listing (`docs/tools.md`, `docs/tools.ja.md`) is generated
  from the running server and covers every tool's arguments, reply
  keys, refusal words and call example.

### Changed
- The dependency floor moves to `sieve-notes>=0.26.2,<1`: the readable
  exports ride the engine's current rendering, the omitted footnotes
  option answers the render word, and the reply digests measure the
  new bytes.

## [0.11.0] - 2026-12-18

### Added
- **`mask_folder`**: masks a whole folder with the engine's own rule
  lines into a fresh output folder's `handoff/`; the reply carries the
  receipt's totals, the replacement symbols with their occurrence and
  file counts and the per-file rows - never a file path, a body text
  or a masked value, and the same input and rules answer the same
  bytes.
- **`verify_anonymization`**: checks an anonymized table against its
  config without writing anything (the k and l overrides included);
  the reply carries the engine's own judgment word and findings with
  no cell value, and a table the config does not match answers with
  the engine's own sentence.

### Changed
- The dependency floor moves to `sieve-tray>=2.33.0,<3` (the folder
  masking lane and the table verification the two tools call);
  `--self-check` walks the folder masking and the table judgment
  beside the established flow (166 checks).

## [0.10.0] - 2026-12-17

### Added
- **`rearrange_pdf`**: splits, merges and rotates a PDF into a fresh
  output folder's `handoff/` with the engine's own output names (the
  split `<original>_<start>-<end>.pdf` shape, `merged.pdf`, the
  `<original>_rotated.pdf` shape); the reply carries the file names
  with their page counts and digests and the operation word, and the
  refusals ride the engine's own words (`encrypted`, `unreadable`,
  `exists`, `range_syntax`, `range_out_of_bounds`, `range_empty`).
- **`ocr_pages`**: reads a PDF's pages or a PNG/JPEG image into text
  files in the output folder through the OS's own text recognition;
  the reply carries the route word (`vision-swift`, `vision-jxa`,
  `winrt`), the OS version, the language and the per-page char counts,
  and `language_missing` carries the `available` tags - the recognized
  text stays in the files, which `read_handoff` reads.  The
  recognition is an observation that can differ with the OS version
  and the language.

### Changed
- The dependency floors move to `sieve-tray>=2.31.0,<3` (the PDF page
  and the OCR page the two tools call) and `sieve-notes>=0.24.1,<1`;
  `--self-check` walks the split, the rotated name, the refusal words
  and the OS route beside the established flow (145 checks).

## [0.9.0] - 2026-12-14

### Added
- **`export_notes` print margin**: the `narrow`, `normal` and `wide`
  words ride the html exports and land as the engine's own `@page`
  margin rule after the paper rule (the engine refuses the word on
  the other forms).
- **`export_notes` epub publisher and rights**: the two texts ride
  the book's metadata as `dc:publisher` and `dc:rights`, and the cover
  reply carries the engine's `page` flag beside the path and the bytes
  (the engine builds the cover page and its spine entry).

### Changed
- The dependency floor moves to `sieve-notes>=0.23.0,<1`: the syntax
  color covers the engine's fourteen languages, and `--self-check`
  walks the print margin and the book publisher and rights beside the
  established flow (136 checks).

## [0.8.0] - 2026-12-14

### Added
- **`export_notes` print paper**: the `a4`, `a5`, `b5` and `letter`
  words with the `portrait` and `landscape` orientation ride the html
  exports and land as the engine's own `@page` rules in the produced
  html.
- **`export_notes` syntax color**: the `syntax` word rides the html
  and the slides exports, colors the code blocks of the ten languages
  the engine lists, and the reply carries the engine's own counts
  (`blocks`, `languages`, `plain`).
- **`export_notes` epub book options**: the author and the description
  ride the book's metadata and the cover image (`png`, `jpg`, `jpeg`
  or `gif` inside the note folder) rides the book as `OEBPS/cover.EXT`
  - the reply carries the engine's own `cover` numbers (the path and
  the bytes).

### Changed
- The dependency floor moves to `sieve-notes>=0.22.0,<1`, and
  `--self-check` walks the print, color and book options beside the
  established flow (132 checks).

## [0.7.0] - 2026-12-13

### Added
- **`probe_observe`**: observes how close a recording's distribution
  of one-word answers stays to declared reference recordings, over
  the probe CLI called in this process (`compare`, `stability`,
  `coverage`, `series`) - the distances, the noise, the margin, the
  ranks and the per-cell numbers ride as the engine's own numbers and
  words, the reply carries the exit code and the input file names
  with their checksums, nothing is written, and the answer strings
  never enter the reply.
- **`probe_observe` errors**: the probe's own format and usage words
  (`declared_not_in_references` and its kin) ride the reply's
  `detail` field beside the closed `invalid_arguments` word, and
  `--numbered-names` replaces the input file names and the series
  rows' file and label with sequential numbers (the reference names
  stay as the user gave them).
- **`export_notes` footnotes**: the `raw` and `render` words ride all
  three export forms - `render` draws the footnotes under the body
  and the reply carries the engine's own counts (`rendered`,
  `undefined`, `unused`); the omitted option passes no argument and
  answers the same bytes as before.

### Changed
- The tool registry answers seventeen tools, and `--self-check` walks
  the distribution observation over its own probe sample and the
  footnotes option beside the established flow (122 checks).
- The dependency floors move to `sieve-notes>=0.19.1,<1` (the release
  that draws consecutive footnote definitions) and
  `sieve-probe>=0.6.0,<1` (the release whose CLI the observation
  assembles); the Tray floor stays `sieve-tray>=2.6.0,<3`.

## [0.6.0] - 2026-12-12


### Added
- **`compare_submissions`**: compares the documents, the code and the
  text files of one folder side by side, over the Tray's `run_cohort`
  - which pairs resemble each other rides as the receipt's summary,
  the pair rows (the referee classes, the masks, the span counts), the
  digest and the handoff file names alone; the body text and the
  excerpts stay out of the reply, and the human report lands in the
  run's `local/` folder, which no readable tool opens.
- **`compare_submissions` options**: `exclude_quotes` and
  `exclude_bibliography` ride the engine's own measurement exclusions,
  `name` names the run folder, and the receipt writes to the run
  folder's `handoff/cohort-receipt.json`; the pairs stop at 200 with
  the whole summary beside them, and `--numbered-names` rides the
  engine's no-paths flow (the receipt carries the indexes, the
  mapping table lands under the run's `local/` alone).

### Changed
- The tool registry answers sixteen tools, and `--self-check` walks
  the cohort tool over its own submissions sample beside the
  established flow (99 checks).
- The dependency floor stays `sieve-tray>=2.6.0,<3`: the wheel probe
  found `run_cohort` with the signature the tool calls in every
  released 2.x wheel, so no floor raise was needed.

## [0.5.0] - 2026-12-12

### Added
- **Three map tools**: `list_vault_tags`, `list_vault_attachments` and
  `map_vault_graph` read a note folder's tags, attachments and
  connections without writing anything - the tag rows, the attachment
  digests and the graph shapes (the connected components, the cycles,
  the isolated notes) ride as words, numbers and relative paths, the
  node and edge lists and the rendered figure stay out, and the tag
  names ride as they are in every mode.
- **`export_notes` options**: the folder html form takes `tag_pages`
  and `date_pages` (one page per tag, one per month from the note
  dates), and the slides form takes `speaker_notes` - `split` writes a
  companion `<name>.notes.html` beside the slides file and the reply
  carries its digest and path.

### Changed
- The tool registry answers fifteen tools, and `--self-check` walks
  the map tools and the export options beside the established flow
  (86 checks).
- The README states the notes dependency floor the package declares
  (`sieve-notes>=0.18.0,<1`).

## [0.4.0] - 2026-12-12

### Added
- **`observe_vault`**: observes a note folder without writing
  anything - the index totals, the link states, the diagnose counts
  (the engine's closed check words, read at call time) and the
  per-note findings ride as numbers, words and relative paths only,
  the findings stop at 200 with the whole counts beside them, and no
  link name, heading or note text enters the reply.
- **`export_notes`**: exports a note folder or one note as html, epub
  or slides into a fresh run folder's `handoff/` as the engine wrote
  it - the exports keep the engine's own bytes (the reply's `sha256`
  repeats the engine's digest), the html exports read back through
  `read_handoff`, and the reply carries the engine's return numbers
  and words, the output folder and the handoff file names with sizes
  only.

### Changed
- The notes dependency floor rides `sieve-notes>=0.18.0,<1` (the
  export themes, the diagnose checks and the epub export), and the
  tool registry answers twelve tools.

## [0.3.0] - 2026-12-11

### Added
- **`pack_handoff`**: packs a selection of the vault's notes into a
  shareable material - the pack text rides the same hidden-character
  strip and value masking as the sharing copies, lands as
  `handoff/pack.md` (numbered parts under a token budget) with the pack
  receipt, and the reply carries the counts, the token estimates, the
  inspection counts and the receipt digest only.
- **`check_reply`**: checks a reply text against the material of a
  previous run - the quote and math observations (`exact`, `spacing`,
  `absent`, `short`) ride with line ranges, char counts, digest
  prefixes and match paths only, and the link observations stay out.
- **Three skills**: `skills/` carries `sieve-share-safely`,
  `sieve-notes-material` and `sieve-verify-reply` as agent-readable
  `SKILL.md` files, and `docs/skills.md` says where they live and how
  to install them.

### Changed
- The notes dependency floor rides `sieve-notes>=0.9.0,<1` (the pack
  templates and the reply check), the tray bounds hold, and the tool
  registry answers ten tools.

## [0.2.0] - 2026-12-07

### Added
- **The replacement counts**: the `prepare_for_sharing` reply carries
  the per-file `redact_spans` and the run-level `redactions` object
  (`total` plus the per-mode counts, in the word order) - never a
  replaced value, and the zero case keeps the empty counts.
- **`inspect_token_budget`**: measures a handoff text before reading
  it - the size, the estimated tokens, the diet effect and, with a
  token budget, the chunk plan, as numbers only.
- **`analyze_handoff_structure`**: maps the block kinds, the headings
  and the sections (one entry per heading line, with the level, the
  line count, the token estimate and the digest) of a handoff markdown
  or text file, as numbers and digests only.
- **`read_handoff` budget and diet reads**: the `chunk` and
  `max_tokens` pair reads one token-budget piece of the real text
  (a piece over the read cap is refused, never cut), and `diet`
  applies the text diet in memory before any read.

### Changed
- The runtime dependencies are the two Sieve engines:
  `sieve-notes>=0.8.0,<1` joins `sieve-tray>=2.6.0,<3` (both ceilings
  hold), and the `.mcpb` bundle carries the notes engine beside the
  tray one.

## [0.1.1] - 2026-11-28

### Added
- **Registry support**: `server.json` at the repository root rides the
  official MCP registry shape (the `pypi` package with the `uvx` hint,
  the stdio transport and the two required folder arguments), and the
  READMEs carry the `mcp-name: io.github.neguseatama/sieve-mcp`
  ownership line.
- **`--numbered-names`**: the startup flag replaces the file names in
  every reply with sequential numbers (0001, 0002, ...); the mapping
  table rides each run's `local/` folder only, never `handoff/`.
- **`.mcpb` bundle**: the release builds a Claude Desktop bundle with
  the server and its dependencies inside (the recipe is a checked-in
  script), attaches it to the GitHub Release with the wheel and the
  sdist, and the checksums list covers everything attached; the two
  folder questions state the rule (existing folders, different from
  each other, neither containing the other).

### Changed
- The one runtime dependency declares its ceiling:
  `sieve-tray>=2.6.0,<3`.
- The startup refusal names its reason and repeats the received folder
  values, and a leading tilde in an answer resolves against the home
  folder.
- The READMEs carry the scope section: what the server does and what
  it does not promise.
- Bundle the Sieve Tray icon in the MCPB (.mcpb) archive and add icons to server.json

## [0.1.0] - 2026-11-27

### Added
- **Sieve-MCP**: the MCP server that hands local files to AI tools in a
  shareable form - the six tools (`prepare_for_sharing`, `read_handoff`,
  `observe_hidden_text`, `verify_record`, `remove_metadata`,
  `create_file_list`) ride the standard input and output as
  line-delimited JSON, with `sieve-tray>=2.6.0` as the only runtime
  dependency.
- **Closed replies**: every tool answer carries counts, status words,
  checksums, digests and relative paths only - never the hidden text,
  the metadata values or the absolute paths - and the engine runs are
  isolated from the protocol stream on both the text and the
  descriptor layer.
- **Path safety**: the roots and the output folder must not contain
  each other, tool paths stay inside the roots (no `..`, no symbolic
  links, no special files), the outputs ride numbered folders that are
  never overwritten, and the `.obsidian/` / `.trash/` folders are
  skipped by default.
- **`--self-check` and `--print-config`**: the in-process check of the
  whole flow (exit 0 / 1 / 2) and the ready-to-paste configuration for
  Claude Desktop and Claude Code, built from the values you pass.

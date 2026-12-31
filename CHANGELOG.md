# Changelog

Notable changes to the `carve-lang` distribution (import name `carve`).

The engine is carve-rs, embedded at the revision recorded in `Cargo.lock`, so an
engine bump can change rendering without a line of Python changing. Engine bumps
therefore get an entry of their own.

## [Unreleased]

## [0.2.4] - 2026-12-31

Native renderers, transforms and configured extensions now follow the same rules as the other calls, and some calls that used to hide a problem raise instead. Built on carve-rs 0.2.5 (#182, #185).

### Breaking

- `render` and `to_html` with a callback, a transform or a configured extension raise `carve.CarveError` when `strictLosses` refuses the document. They used to return an empty string. Catch the error, or call `render(..., diagnostics=True)` to get the losses as a list (#177).
- Invalid options on the same calls, and on every `render_with_host` call, raise `CarveError` instead of being ignored, for example an unknown social placeholder or a renderer for an extension that is not enabled. Correct or remove the option (#179).
- `render_with_host` refuses a tree with a `"required": True` extension that no renderer registers. It used to render the fallback. Register the extension in `renderers`, with its version alone if only a transform handles it (#178).
- `to_html` adds the `renderers` argument to the `renderers` option on every path. Without a transform or callback, the argument used to replace the option. Remove selections from the option that should no longer apply (#181).
- One render expands at most 1,000 includes, and `include-budget` reports the rest. Split a document that needs more (#185, markup-carve/carve-rs#6330).
- The lint `rules` option refuses ids that are not lint codes, such as `include-budget`. Remove them (#185, markup-carve/carve-rs#6069).
- `write` refuses an option that its target does not read, such as `alignTables` for HTML. Remove the option that the error names (#185, markup-carve/carve-rs#6091).
- Enabling `carve.spoiler` or `carve.spoilerBlock` now enables both, and one without a renderer shows its content without the spoiler wrapper. Give both a renderer, for example `"renderers": {"carve.spoiler": "standard", "carve.spoilerBlock": "standard"}` (#182, markup-carve/carve-rs#6097).

### Fixes

- `render_with_host` with both a tree and a transform returns. It used to hang (#174).
- Host callbacks accept documents with up to 200 nested blocks. From about 62 levels on, a supplied tree raised an error and a transform was dropped (#174).
- Calls with a callback, a transform or a configured extension accept `idPrefix`, `xrefDisplay`, an empty `urlPolicy`, and `carve.tab` next to `carve.tabs`. They also apply the settings of the standard `carve.smartQuotes` and `carve.codeGroup` renderers (#176).
- The new include limit `count` also works on calls with a callback, a transform or a configured extension (#184).
- A `codeBlockRenderer` template no longer replaces `{syntax}` inside the inserted code (#176).
- `write` passes on the engine's message for an unknown option. It used to say that the writer was not available (#175).
- The type stub declares `suppressedDiagnostics` on the results of `lint` and `write` (#185).
- A straight quote behind a colon or an equals sign closes when a space, the end of the text or closing punctuation follows, so `"Note:"` no longer ends in an opening quote. Compare stored HTML that has such quotes (#182).
- `fmt`, `to_carve` and `write` add a backslash only where the text needs one, keep more content, and report each loss at its own place. Compare stored `fmt` output (#182).
- `carve.call` reads the `layout` of a `write` request. It used to ignore it (#182).
- The `carve.source` field of an imported document names the format it came from. It used to say `html` for every import (#182).

### Improvements

- `carve.tableChart` draws a bar, line or pie chart from a pipe table and keeps the table. Its options `table` and `summary` can fold the table into a `<details>` (#185).
- The new lint rule `markdown-table-separator-row`, on by default, reports the separator row of a pasted Markdown table (#182).
- Long runs of openers, attributes and short blocks are read, written and linted in linear time (#182).
- `CarveError` always has `name`, `category` and `status`, and adds `path`, `reason`, `option` and `diagnostics` where the engine gives them (#175).
- The guide lists the output nodes a renderer can return, the stack size a thread needs and the include limits (#174, #181).

## [0.2.3] - 2026-12-19

Built on carve 0.2.3 (#168).

### Fixes

- The bundled pyo3 and serde_json move past RUSTSEC-2026-0176, RUSTSEC-2026-0177, RUSTSEC-2026-0649, RUSTSEC-2026-0650 and RUSTSEC-2026-0659, including a stack overflow on untrusted JSON (#169).
- Diagnostics from `parse`, `render`, `lint` and `fmt` point at the exact place in the source, also behind a byte-order mark, a NUL or CRLF line ends (#168).
- `to_carve` and `fmt` keep underlines that end in a tag or mention, literal carets before hard breaks, table cell wraps in footnotes and multiline image alt text (#168).
- `from_html` keeps code spans with line breaks and writes stanzas inside quotes and list items with the right prefix on every line (#168).
- An empty `urlPolicy` option applies the default deny list instead of being refused (#168).

### Improvements

- Style lint checks are opt-in: nine checks, such as `heading-marker-mixed` and `table-column-arity`, run only when the `rules` option turns them on (#168).
- Code and div fence openers accept attributes on the opening line, and HTML round trips keep frontmatter (#168).

## [0.2.2] - 2026-12-15

Built on carve 0.2.2 (#167).

### Fixes

- Markdown export escapes a literal exclamation point before a link so the link stays a link when read back (#167).
- Markdown import preserves escaped brackets in footnote labels (#167).

### Improvements

- The embedded engine does less work when looking up JSON node kinds and reporting parser diagnostics (#167).

## [0.2.1] - 2026-12-14

Built on carve 0.2.1. Republishes the withdrawn 0.3.0 under the 0.2 line it belongs to; the package contents are the same as 0.3.0. Parsed trees use AST 3.0, which readers of AST 2.0 must update for.

### Breaking

- Parsed trees use AST 3.0, with node identity in the core `id` field. AST 2.x input is refused by the new engine.
- Arrow parsing follows the 0.2.1 spelling table: `<=>` is text, while the six long-arrow spellings produce long-arrow nodes. Code that matches every smart punctuation kind must handle them.

### Fixes

- Host renderer callbacks work with the engine's typed extension nodes and keep their Python dictionary input (#160).
- The binding imports engine functionality through its public `api` paths (#161).

### Improvements

- Standard extension options and native render callbacks follow the typed 0.2.1 engine API.

## [0.2.0] - 2026-12-04

The Python binding moves to the Carve 0.2 engine. Trees, diagnostics and options take the 0.2 shapes.

### Breaking

- The binding runs the Carve 0.2 engine through its public JSON API. Render, parse and lint return 0.2 result records and take 0.2 option dictionaries; raw HTML is off by default (#129, #131).
- Building from source needs Rust 1.89 or newer, matching the engine (#135).

### Improvements

- Typed render, parse, lint, format, import, write and generic call functions cover the 0.2 API (#129, #131).
- `carve.fmt`, `carve.to_carve`, `carve.import_document` and `carve.from_html` use the engine's canonical writer and HTML importer, and the Markdown, plain-text and ANSI writers are bound (#131).
- `carve.extensions()` lists every standard extension the engine enables, the navigation extensions included; `carve.to_html(extensions=..., renderers=...)` selects them, with options in camelCase or snake_case (#141, #143, #144, #146).
- `carve.to_html` takes callable `renderers` and ordered `transforms`, and `carve.render_with_host` renders through Python extension hosts (#133).
- `render()` and `to_html()` accept the `headingShift` option (#149).
- `carve.select_include_region` and Markdown import are available again (#152).

## [0.1.13] - 2026-11-12

The Python binding moves to the published carve-rs 0.1.14 engine and the 0.1.14 spec: one attach rule for `+`, comment lines erased before layout, braced table alignment, and a canonical writer that writes `***` and native `|=` headers.

### Breaking

- Update to carve-rs 0.1.14. Block layout, `+` continuation markers, comment lines and lazy lines follow the 0.1.14 spec, so some documents parse differently (#124, #126).
- HTML import reads only `data-carve-*` roundtrip carriers; `data-djot-*` is no longer read. Lint configuration and suppression directives accept only `heading-level-skip`, not `a11y/heading-jump` (markup-carve/carve#5735).
- Lint reports a refused own-line `+` after a block as `refused-continuation-marker` instead of `continuation-marker-refused` (markup-carve/carve-rs#4201).
- `to_carve` writes every thematic break as `***` and table headers as native `|=` cells.

### Improvements

- `carve.decision_trace(source)` returns the block decision trace as JSON lines, and `carve.lint(..., caption_hints=True)` turns on the opt-in caption hint (#123).
- Table cell alignment reads the braced form (`|={<}`, `|={~}`, `|={>}`); lint reports the 0.1.13 prefixes as `deprecated-cell-alignment`.

## [0.1.12] - 2026-10-25

Task lists carry progress and blocked states through the Python binding. Rendering and import follow the 0.1.13 engine fixes.

### Fixes

- List items stay open after line comments. Empty link destinations keep literal tabs, and Markdown destinations keep escaped parentheses (#118).
- HTML import preserves header rowspans and empty header alignment. Markdown export reports a dropped title on a fence without a language (#118).

### Improvements

- Progress `[/]` and blocked `[!]` tasks render and round trip; `[_]` is accepted as an open task alias (#118).

**Full Changelog**: https://github.com/markup-carve/carve-py/compare/v0.1.11...v0.1.12

## [0.1.11] - 2026-10-24

### Improvements

- Update to the published carve-rs 0.1.12 engine. Table spans, wrapped attributes, and continuation markers follow the latest spec rules. Markdown output reports four new loss codes: `markdown-container-flattened`, `markdown-caption-flattened`, `markdown-attributes-dropped`, and `raw-html-escaped` (#115).

## [0.1.10] - 2026-10-23

### Breaking

- `render_with_includes(safe=True)` no longer expands includes: no file is read and every directive stays literal, as with carve-rs `--safe` (#113, markup-carve/carve-rs#2911).
- Update to carve-rs 0.1.11. Quote-prefixed `+` continuation markers need a space after each `>`, and continuation markers, fences and lazy lines in nested containers follow the spec's ownership rules, so some documents parse differently (markup-carve/carve-rs#3065, markup-carve/carve#3421).
- Lint reports new rule ids, such as `unclosed-code-fence`, ordered-list column traps and refused `+` markers. A check that fails on unknown ids has to list them (markup-carve/carve-rs#2905, markup-carve/carve-rs#3080).

### Improvements

- `carve.to_carve(source, align_tables=True)` pads table cells into aligned columns (#112).
- `carve.select_include_region(source, name, mode)` resolves an `@region` with the engine's marker rules in `"carve"` and `"code"` mode, raising `IncludeRegionError` with the rule id (#112).
- `carve.lint(source, include_root=..., source_path=...)` also lints included Carve files and reports literal include directives; every finding gains `file` and `includedBy` keys (#112).
- An include that is not valid UTF-8 warns as `include-non-text` (#112).

## [0.1.9] - 2026-10-18

### Breaking

- Empty link and image destinations now parse as links and images; AST contract 1.2 adds root and node fields (#109, markup-carve/carve-rs#2851).
- New render-loss codes for table spans and headers may need to be added to strict consumers (#109, markup-carve/carve-rs#2800).

### Fixes

- Replace lone surrogates in Python input with U+FFFD during parsing; valid pairs stay intact (#109).

### Improvements

- Update to carve-rs 0.1.10 for CSV and TSV table fences, list continuation indentation in plain text (#109).

## [0.1.8] - 2026-10-14

### Breaking

- The engine is the published `carve-lang` 0.1.9 crate, so its AST follows contract 1.1: a cell joined across lines holds a `cell_wrap` node between its text halves, a table carries `separatorWidths`, and `delim` and `bulletChar` appear only for `)` and `*` (#106, markup-carve/carve-rs#2482).
- New loss codes such as `carrier-attribute-dropped`, `list-style-dropped` and `frontmatter-synthesized`. A check that fails on unknown codes has to list them (#106, markup-carve/carve-rs#2523).
- Image alt text and quoted include paths decode ASCII punctuation escapes, so double a literal backslash. Include rename warnings use the rule id `include-id-rename` instead of `include-heading-id-rename` (markup-carve/carve-rs#2365, markup-carve/carve#2772).
- Markdown import reports carry construct assessments beside losses. Filter on `severity` or `fidelity`; both import reports gain `schema_version` and `source_format` (#102).

### Fixes

- A Markdown writer refusal raises `ValueError` instead of `EnginePanicError` (#102).
- `render_ast_json` writes a row of blank table cells instead of refusing it (#106).
- Adjacent alphabetic and Roman ordered lists stay separate through HTML import and formatting (#103).
- Under the article profile, denied raw blocks become code blocks that keep their payload (#103).

### Improvements

- Ordered lists keep a `)` delimiter as `data-delim` in HTML and through Markdown import (#103).

## [0.1.7] - 2026-10-07

- `to_carve` takes a keyword-only `strict`. With it, a writer refusal raises
  `ValueError` instead of returning the source as authored, which a caller
  could not tell from a document that was already canonical (#90).
- An engine panic raises `carve.EnginePanicError`, an `Exception` subclass, so
  the `except Exception` a host writes catches one. PyO3 raised its own
  `PanicException`, which derives from `BaseException` and is not configurable,
  so the handler missed it; the binding now converts the unwind itself. The
  message carries the panic text and its location, and the stderr panic report
  is unchanged. **Breaking only** for a caller that named
  `pyo3_runtime.PanicException`: those calls now raise `EnginePanicError`
  instead. `except BaseException` keeps working (#94).
- Add `render_ast_json` to validate interchange trees and write source through
  the native engine.
- The engine is the published `carve-lang` 0.1.8 crate, up from 0.1.7. That
  revision pins spec `c61b0d5f`, so the wheel renders the corpus by the rules
  the spec declares at that commit rather than the ones 0.1.7 carried. It also
  ends a crash: `to_html("|{.r}")` raised `PanicException` on the 0.1.7 engine
  the 0.1.6 wheel shipped (markup-carve/carve-rs#2341).
- **Breaking for a crossref author:** heading cross-references, glossary terms
  and include selectors compare names case-exactly, so `</#mixed-case>` no
  longer reaches a heading whose id is `Mixed-Case` and stays literal
  (markup-carve/carve-rs#2320, markup-carve/carve-rs#2325).

## [0.1.6] - 2026-09-29

### Changed

- The engine is the published `carve-lang` 0.1.7 crate, up from 0.1.6. The wheel
  renders all 2134 corpus documents spec main declares byte-identically, where
  the 0.1.5 wheel rendered 158 of them by a superseded rule (#78).
- **Breaking for a `parse` consumer:** a footnote reference node spells its target
  as `label`, where it spelled it `id`. PART 12 section 25 settles that name on
  the definition, and every node also carries `attrs["id"]` for an authored
  `{#x}`, so the old name stood for two unrelated values on one object.
  `attrs["id"]` is untouched (markup-carve/carve-rs#1853).
- **Breaking for a `parse` consumer:** a code block's `content` is the literal
  payload text, so `a`, `a\n` and `a\n\n` stay distinct in the tree where they
  collapsed to one shape, and an empty fence holds no newline. Rendered HTML is
  unchanged (markup-carve/carve-rs#2191, markup-carve/carve-rs#2195).
- **Breaking for a `to_markdown` consumer:** the Markdown target follows PART 11
  section 11 for a GFM reader. A heading takes no `{#id}` suffix, and a resolved
  cross-reference is written with the heading's GFM slug, so
  `lowercase_heading_ids` no longer changes that anchor - the slug is the one a
  GFM reader computes for itself. `to_html` still answers to the option
  (markup-carve/carve-rs#2014).

## [0.1.5] - 2026-09-21

### Changed

- The engine comes from the published `carve-lang` 0.1.6 crate on crates.io
  instead of a carve-rs git revision. Building the sdist no longer fetches from
  GitHub. The engine code is the same carve-rs 0.1.6 the previous release
  pinned by revision (#75).

## [0.1.4] - 2026-09-19

### Added

- `carve.render_with_includes(source, include_root, ...)` renders a file-backed
  document with its `{{ path }}` includes expanded, contained to a root the
  caller names. It returns `output`, `dependencies` and `warnings` rather than a
  string, so a build can watch what it touched and see what degraded. `target`
  selects `html`, `markdown`, `plain` or `ansi`; spec I15 excludes the Carve
  writer, because inlining a child into the formatter's output rewrites the
  author's document instead of formatting it. The string entry points are
  unchanged: no root, no expansion, and a caller who never opts in never touches
  the filesystem (#70, #71).

### Changed

- Embed released carve-rs 0.1.6 (`d7837249`) instead of 0.1.5 (`56cb3536`). A
  substitution node in the tree carries `old` and `new` as arrays of inline
  nodes where it carried the strings `oldText` and `newText`, which is breaking
  for a caller reading that node (markup-carve/carve-rs#1756).

### Fixed

- The same bump brings the carve-rs 0.1.6 writer and parser fixes. The Markdown
  and Carve writers escape what would reopen a construct on the way back in: a
  literal tilde, an underscore pair the line would pair, a leading hash, a
  heading's trailing hash run, a caret before a bracket node, and the colon of a
  trailing `:name`. Parsing tightens around braced inlines, forced closers,
  escaped markers, adjacent links, blank table rows and a code span's closer.
  HTML over the spec corpus is unchanged: 1740/1740 documents byte-identical.

## [0.1.3] - 2026-09-08

### Fixed

- Embed released carve-rs 0.1.5 (`56cb3536`) instead of 0.1.4 (`2e9c43f2`): a
  lone `|` line no longer panics (an unauthenticated one-byte DoS for an
  embedder rendering untrusted Carve), and a lone pipe opens no table row
  (markup-carve/carve-rs#1554).
- The same bump brings the carve-rs 0.1.5 parity fixes: nested and below-column
  fences, comment fences and nested definitions are placed by their content
  column instead of leaking, an all-blank standard-table row is no longer a
  table, and a link or image destination title fills the HTML `title` slot.

## [0.1.2] - 2026-08-27

### Added

- `carve.from_html()` and `carve.from_markdown()` expose migration with a
  consistent `{value, report}` result.
- `carve.to_carve(source)` exposes the canonical Carve target alongside HTML,
  Markdown, plain text, ANSI and the AST, so every core render target the
  engine understands is reachable from Python (#59).

- **`carve.lint`** reports constructs that parse and render but not the way the
  author meant - an unattached `{#id .cls}` above a blank line attaches to
  nothing, so the id and the class vanish silently. The engine has always been
  able to report these; no Python caller could reach the report. Each warning
  carries `line`, `column`, `rule`, `message`, `start` and `end`, and
  `source[start:end]` is the offending text (#58).

  The offsets are CODEPOINTS, converted from the byte offsets the Rust API
  reports. Passing those through unconverted mis-slices any document with a
  non-ASCII character before a warning; a test pins it with a prefix that makes
  the two units differ by ten.

- Keyword-only `extension_options` on every rendering function that accepts
  `extensions`, exposing all thirteen configurable engine extensions with
  strict extension-name, option-key, type and enum validation (#55).
- The engine's own `lowercase_heading_ids`, `positions`, `sections`,
  `source_lines`, `mention_url`, `tag_url` and `profile_base_host` as
  keyword-only arguments on the HTML and AST entry points. An omitted argument
  keeps what the function did before: the engine's default for `to_html`, and
  positions ON for `parse` and `parse_json`, which have always returned spans
  (#54).
- Those same seven options on `to_markdown`, `to_plain_text` and `to_ansi`,
  which hardcoded the engine's defaults and so reached none of them.
  `lowercase_heading_ids` changes what all three emit, through the heading
  crossref index their renderers share with the HTML one (#53, #56).
- Wheels for manylinux aarch64, musllinux x86_64, musllinux aarch64 and macOS
  x86_64, each built and gated on its own architecture. `pip install
  carve-lang` previously fell back to the sdist on Alpine, on ARM Linux and on
  an Intel Mac, which needs a Rust toolchain at install time (#52).

### Changed

- Embed released carve-rs 0.1.4 (`2e9c43f2`) instead of the stale
  `3a663339` revision. This adds typed citation items, published block-image
  promotion, the `{empty}` spelling for an empty definition body, and the
  definition/footnote/list continuation-column fixes included in that release.
- The built wheel renders all 1538 mandatory corpus documents byte-identically
  against both the engine-pinned spec and current spec `main`; the full AST and
  non-HTML target sweeps pass through the installed artifact.

## 0.1.1 - 2026-08-18

### Security

- A list-valued URL attribute is probed at every candidate, not at its head
  (PART 9 section 25, markup-carve/carve#1320). The sanitizer read only the
  leading scheme of the value, which vouches for the whole value only where the
  whole value is one URL, so `srcset="safe.png 1x, javascript:alert(1) 2x"`
  passed on its second entry. `srcset`, `imagesrcset`, `ping` and `attributionsrc` are
  now split and every candidate is read. The engine embedded in `0.1.0`
  predates the fix, so every wheel published so far carries the defect.

### Everything else

- Take the extension list from the engine's registry instead of a hand-written
  copy. Twelve extensions that carve-rs already had become reachable from
  Python: glossary, index, table of contents (and `::: toc` placement), heading
  numbers, heading references, heading level shift, code groups, the img fence,
  color swatches, smart quotes, and tabs. `extensions()` now reports 31 names
  rather than 19.
- Registry keys are kebab-case (`math-block`), and the snake_case spellings this
  binding has always taken (`math_block`) keep working, so existing
  configuration is unaffected.
- Embed carve-rs `0.1.3` (`a33c42ad`). Rendering changes an existing document can see:
  a table header cell now carries `scope` (`col` in the leading header-row run,
  `row` below it, PART 10 SST9); the nine compact semantic names on an inline
  span render as the element that spells them; a caption on a quote is a
  figure caption again rather than an attribution; an abbreviation expands
  inside a span and inside any inline container; an attribute needs a separator
  before the next one, and a value-less attribute writes as a boolean; a
  reference resolves inside an inline note, and a footnote inside an unresolved
  reference stays a footnote; `attrs.keyValues` in the exported AST serializes
  in the author's source order.
- Composite figures (PART 9 section 4c). A **bare** `::: figure` fence is one
  figure of ordered panels: it renders `<figure class="carve-figure-group">`
  wrapping a `<div class="carve-figure-panels">`, each panel a
  `<figure class="carve-figure-panel">`, and a `^ ` line after the closer
  becomes the group's `<figcaption>` instead of an ordinary paragraph. A fence
  carrying a title or a `[label]` is unaffected and stays a generic container.
- A table cell's attribute block binds after its kind and alignment markers, so
  `{...}` following a cell's `=` marker is read as attributes rather than
  rendered as cell text.

## 0.1.0 - 2026-08-12

First release.

- Embed carve-rs `4ddc24a0`, 40 commits ahead of the previous pin. Brings the
  exact AST span extents, fence trailing-blank fixes, and locale-aware smart
  quotes, and clears the last 5 corpus divergences. A `+`-continued table cell
  no longer reports a `pos`, which is what PART 12 requires of a reassembled
  node.
- Convert Carve source to HTML, Markdown, plain text, and ANSI
  (`to_html`, `to_markdown`, `to_plain_text`, `to_ansi`), byte-identical to
  carve-rs for the same input.
- Enable opt-in extensions by name (`extensions=[...]`, `to_html_with_extensions`,
  and `extensions()` for the supported list).
- Render statically with `mode="static"` and optional build-time `renderers` for
  diagram fences and math; a missing or failing renderer degrades to the
  construct's source rather than to nothing.
- Map `:name:` symbols with `symbols={...}`. Values are inserted as trusted raw
  output in the target format, so a symbols map must never be built from
  untrusted input.
- Restrict input with `profile=` (`full`, `article`, `comment`, `minimal`) and
  escape `=html` raw passthrough with `safe=True`. A profile rejection raises
  rather than returning the engine's empty string, which a caller could not
  distinguish from a document that legitimately rendered to nothing.
- Export the PART 12 AST (`parse`, `parse_json`), the interchange shape every
  Carve engine publishes.
- Read provenance markers written by `carve fmt --stamp` (`read_stamp`) and
  answer whether a document predates the targeted spec version (`needs_review`);
  an unstamped document answers "needs review".
- Ship abi3 wheels (`abi3-py38`), so one wheel per platform covers CPython 3.8+,
  with `carve.pyi` type stubs.

[Unreleased]: https://github.com/markup-carve/carve-py/compare/v0.1.9...HEAD
[0.1.9]: https://github.com/markup-carve/carve-py/compare/v0.1.8...v0.1.9
[0.1.8]: https://github.com/markup-carve/carve-py/compare/v0.1.7...v0.1.8
[0.1.7]: https://github.com/markup-carve/carve-py/compare/v0.1.6...v0.1.7
[0.1.6]: https://github.com/markup-carve/carve-py/compare/v0.1.5...v0.1.6
[0.1.5]: https://github.com/markup-carve/carve-py/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/markup-carve/carve-py/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/markup-carve/carve-py/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/markup-carve/carve-py/compare/v0.1.1...v0.1.2

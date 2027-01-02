# Carve 0.2 Python guide

This package uses the published Carve 0.2 engine (`carve-lang` 0.2.5,
imported as `carve`) at the version in `Cargo.lock`. Its Python functions
return dictionaries with the same camelCase keys as the public Rust JSON
boundary. The [type stub](../carve.pyi) documents the records.

## Build from source

Building a wheel from a checkout requires Rust 1.89 or newer and `maturin`
1.5 or newer, below 2.0.

```sh
python -m pip install "maturin>=1.5,<2"
maturin build --release --out dist
python -m pip install dist/*.whl
```

## Render and parse

```python
import carve

html = carve.render("Hello *world*")["html"]
html_with_notes = carve.render("Hello", diagnostics=True)
tree = carve.parse("= Title", positions=True)["tree"]
parsed = carve.parse("= Title", diagnostics=True)
```

`carve.to_html(source, options=None)` remains as a string result convenience
function. `carve.call(request)` exposes the complete 0.2 JSON call set,
including `sourceBytes`, `decodeTree`, and `includeDependencies`.

## Options and safety

Pass a 0.2 option dictionary as the second argument. The engine rejects
unknown keys, values outside their declared range, and options a call cannot
use. `rawHtml` is false by default. Keep it false for untrusted documents.

```python
safe = carve.render(user_text, {"rawHtml": False, "urlPolicy": {"deny": ["javascript"]}})
static = carve.render(source, {"mode": "static", "profile": "comment"})
linked = carve.render("Hello :rocket:", {"symbols": {"rocket": "🚀"}})
```

The 0.1 `safe` keyword becomes `rawHtml` plus `urlPolicy`. The 0.1
`lowercase_heading_ids` setting becomes `headingIds`. Other renamed keys
include `sourceLines`, `smartTypography`, `strictLosses`, `alignTables`, and
the social URL templates in `social` (`mentionUrl`, `tagUrl`).

`headingShift` (a count from 0 to 5) adds that many levels to every rendered
heading, for pages whose template already writes the title as `<h1>`. Ids and
the parsed tree keep the authored levels. It replaces the
`carve.headingLevelShift` extension, which the engine no longer registers.

```python
carve.render("= Chapter", {"headingShift": 1})["html"]  # the heading renders as <h2>
```

## Threads

The engine recurses once per nesting level of the document, up to its limit of
200 nested blocks. Python cannot catch a stack that runs out: the process ends.
Give a thread that calls Carve a stack of at least 2 MB. This matters where you
set a smaller `threading.stack_size`, or where the platform's default is smaller:

```python
threading.stack_size(2 * 1024 * 1024)  # before the thread starts
threading.Thread(target=lambda: carve.to_html(source)).start()
```

## Errors

A refused call raises `carve.CarveError`, a `ValueError`. It carries the engine's
error record: `name`, `category` and `status`, and where the error has them
`path`, `reason`, `option`, `diagnostics`, `suppressedDiagnostics`, `profile`,
`limit`, `from` and `report` (otherwise `None`). A source that is too long for its
profile sets `profile` and `limit`. An import error sets `from`, which is a Python
keyword: read it with `getattr(error, "from")`.

```python
try:
    carve.render("[x](javascript:a)", {"strictLosses": True})
except carve.CarveError as error:
    print(error.name, error.category)  # CarveRenderError render-loss
    print(error.diagnostics[0]["code"])  # destination-denied
```

With `strictLosses`, `render`, `to_html` and `to_html_with_extensions` raise on a
loss. `render(..., diagnostics=True)` and `render_with_host` return an empty
`html` and the losses in `diagnostics`.

## Includes

The engine reads includes only when the caller gives a root. File identity is
part of the same option. The root must point to a readable directory.

```python
result = carve.render("{{ intro.crv }}", {
    "includes": {"root": "/absolute/docs", "file": "book.crv"}
})
```

`depth` limits how deep includes nest, `bytes` the size of all included text,
`count` the number of includes tried (nested and failed ones too), and
`"allowAbsolute": False` refuses absolute paths. A host can lower the three
limits but not raise them.

## Diagnostics and trees

```python
warnings = carve.lint("= Title")["diagnostics"]
rendered = carve.render("= Title", diagnostics=True)
tree = carve.parse("= Title")["tree"]
written = carve.write(tree, "html")
```

Lint diagnostics carry `code`, `severity`, `channel`, `message`, and optional
`path`, `range`, `file`, `includedBy`, and `foreignType`. `includedBy` lists the
includes that led to `file`, from the top document inward, each with its `range`
and, inside another included file, its `file`. `range.startOffset` and
`range.endOffset` count UTF-8 bytes, as in the 0.2 tooling contract. Convert
them before using them as Python string indices.

A call can leave diagnostics out of the list, for example losses past the
`maxLosses` option. `suppressedDiagnostics` counts them. `lint` and
`import_document` always return it, `render` and `parse` return it with
`diagnostics=True`, and `write` returns it only when it left some out. `fmt` lists
at most 100 include findings and returns no count.

Style checks are off by default. Turn one on, or turn a default check off, by
its code in the `rules` option:

```python
carve.lint(source, {"rules": {"table-column-arity": "on", "heading-marker-mixed": "on"}})
```

Since carve-lang 0.2.3 these are off unless selected: `block-opener-overindented`,
`fence-closer-indented`, `figure-group-single-panel`, `heading-marker-mixed`,
`list-item-block-overindented`, `plus-attach`,
`references-placement-in-container`, `slash-emphasis-across-lines` and
`table-column-arity`.

## Formatting and import

`carve.fmt` and `carve.to_carve` run the canonical Carve writer.
`carve.import_document(source, source_format)` imports `html` (the default),
`gfm`, `markdown` (CommonMark only) or `djot` and returns `tree`, `source`, and
`diagnostics`. `carve.from_html` imports HTML. `carve.from_markdown` imports
GitHub Flavored Markdown, as the 0.1 importer did; pass `"markdown"` to
`import_document` only for strict CommonMark, which leaves tables as text.
These importers are outside the 0.2 specification (C2-T-003).

```python
carve.to_carve("# Hi")  # "= Hi\n"
carve.from_html("<p>Hello <strong>world</strong></p>")["source"]  # "Hello *world*\n"
```

## Include regions

`carve.select_include_region(source, name, mode="carve")` returns the 1-based,
inclusive `(start, end)` content lines of `@region:name` with the engine's
marker rules, so an editor jumping to a region agrees with include expansion.
`mode="code"` also reads the source-comment markers. An empty region has
`end == start - 1`. A missing region, or a malformed or unmatched marker,
raises `carve.IncludeRegionError` with `rule == "include-region-invalid"`.

## Standard extensions

The engine's standard extensions are provisional. `carve.extensions()` lists
them, for example `carve.cite`, `carve.tabs` and `carve.wiki`. Select them with
`extensions`, and their standard renderers with `renderers`:

```python
carve.to_html(source, extensions=["carve.tabs"], renderers={"carve.tabs": "standard"})
carve.render(source, {"extensions": ["carve.wiki"]})
```

To configure a bundled extension, put its name and options in one entry. Plain
names and configured entries can share the list. Unknown option names and
incorrect value types raise `carve.CarveError` with `name` set to
`CarveOptionError`.

```python
carve.render('"Hallo"', {
    "extensions": [{"name": "carve.smartQuotes", "options": {"locale": "de"}}]
})["html"]  # <p>„Hallo“</p>

carve.to_html(":wiki[Guide]", extensions=[
    {"name": "carve.wiki", "options": {"css_class": "docs", "new_window": True}}
], renderers={"carve.wiki": "standard"})
```

`carve.tableChart` draws a chart from each pipe table with the attribute
`chart=bar`, `chart=line` or `chart=pie` and keeps the table below it. The first
column holds the labels. The page needs Chart.js to draw the JSON in the
`<div class="chart">`. With the option `table` set to `details`, the table goes into
a collapsed `<details>`, and `summary` sets its label. `static` mode writes the
plain table. So does a table that cannot be drawn, for example one with a merged
cell or a value that is not a plain number; the diagnostics give the reason.
A panel of a figure group stays a table without a diagnostic.

```python
carve.to_html("{chart=bar}\n|= Quarter |= Sales |\n| Q1 | 120 |\n", extensions=[
    {"name": "carve.tableChart", "options": {"table": "details", "summary": "Numbers"}}
], renderers={"carve.tableChart": "standard"})
```

The standard renderers of three extensions take settings: `mode` (`css` or
`aria`) for `carve.tabs` and `carve.codeGroup`, and `locale`, `openDoubleQuote`,
`closeDoubleQuote`, `openSingleQuote` and `closeSingleQuote` for
`carve.smartQuotes`. An option in the extension entry wins over the setting.

```python
carve.to_html('"Hallo"', extensions=["carve.smartQuotes"],
              renderers={"carve.smartQuotes": {"standard": {"locale": "de"}}})
```

`to_html` and `render_with_host` add the `renderers` argument to the `renderers`
option by extension name, and the argument wins for a name in both. This holds
with and without `transforms`. In `to_html`, a non-empty `extensions` argument
replaces the `extensions` option, and a selection in the options for an extension
that is no longer enabled is dropped when the argument selects a standard renderer.
A selection may also name an extension that an enabled one brings with it, such as
`carve.spoiler` with `carve.spoilerBlock` or `carve.term` with `carve.glossary`.

`renderers` also accepts Python callables through the native host. A callable
handles both channels; a dictionary with `interactive` and `static` callables
selects each channel. The renderer receives a JSON-shaped declared extension
node and returns HTML text or an output node (see below). Ordered transforms
receive a JSON-shaped resolved document and return the edited document. Pass
`tree=` to `carve.render_with_host` for an already declared extension tree.

```python
import carve

result = carve.render_with_host("= Guide", transforms=[lambda tree: tree])
print(result["html"])
```

A declaration with `"required": True` needs a registration of that name and
version in `renderers`, unless it is one of the engine's standard extensions.
Without one, a supplied tree raises `carve.CarveError` with `name` set to
`CarveTreeError`, and a transform that returns such a tree fails. Register an
extension that only a transform handles with its version alone:
`{"ex.note": {"version": "1"}}`.

A renderer returns a string of HTML or one output node as a dictionary:

- `{"type": "element", "name": "aside", "attributes": [["class", "note"]], "children": [...]}`
- `{"type": "text", "value": "a < b"}`, which the engine escapes
- `{"type": "fragment", "children": [...]}`
- `{"type": "content", "block": True, "nodes": node["fallback"]}`, tree nodes the engine renders
- `{"type": "raw", "html": "<b>x</b>"}`

A result whose JSON nests deeper than 127 levels, which is about 60 nested nodes,
counts as a failed renderer. The limit is higher for a `tree=` that nests deeper
than that itself.

HTML strings and `raw` nodes are trusted: the engine writes them unchanged, also
with `rawHtml` set to `False`. Escape text from the document yourself or return
a `text` node.

Callbacks run on the calling thread, except for a `tree=` whose JSON nests deeper
than 127 levels: that render gets a thread of its own with a larger stack.

A renderer exception or any other result emits `extension-renderer-failed`
and renders the node's fallback. A failed transform emits
`extension-transform-failed` and keeps the prior document view.
This host path reads the 0.2 render options, including `mode`, `profile`, `symbols`, `urlPolicy`, and `includes`. A renderer dictionary can set `version` when a source transform introduces a declaration; a supplied tree provides its declared version automatically.

## Pending engine features

`carve.to_markdown`, `carve.to_plain_text`, and `carve.to_ansi` use the
pinned engine's export writers. The 0.1 math block, list table, diagram,
glossary, details and other bundled extensions are standard extensions of the
0.2 engine; `carve.extensions()` lists their names. The 0.2 engine provides the navigation extensions, including heading numbers,
permalinks, table of contents, external links, and autolink.
Host transforms and renderers can claim and render other source constructs.

The 0.1 stamps, decision trace and source patch tools have no 0.2 core call. Use the 0.1 branch for those
workflows until a separate 0.2 host implementation is designed.

Other 0.1 calls map to 0.2 ones:

- `to_html(source, extensions)` with a list as the second argument: the second
  argument is now an options dictionary. Pass the list as
  `to_html(source, extensions=[...])` or use `to_html_with_extensions`.
- `render_ast_json(tree_json)`: `write(tree, "html")` renders a 0.2 tree.
- `render_with_includes(...)`: `render(source, {"includes": {...}})` with the
  include root shown under Includes. `max_depth` and `max_bytes` became `depth`
  and `bytes` there. The other 0.1 include limits and caption hints have no 0.2
  option.
- `from_html(source, mode)`: `from_html(source)` and `import_document` take no
  mode and return the 0.2 import record.

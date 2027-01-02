"""Typed Carve 0.2 Python API over the Rust JSON boundary."""

from typing import Any, Callable, Dict, List, Literal, Optional, Tuple, TypedDict, Union

__version__: str

class EnginePanicError(Exception): ...

class IncludeRegionError(ValueError):
    """The region is not opened in the file, or a marker is malformed or unmatched."""

    rule: str

class Range(TypedDict):
    startOffset: int
    endOffset: int

class _Include(TypedDict):
    range: Range

class IncludedBy(_Include, total=False):
    """An include node that led to the file of a diagnostic, from the top document inward."""

    file: str

class Diagnostic(TypedDict, total=False):
    code: str
    severity: str
    channel: str
    message: str
    path: str
    range: Range
    file: str
    foreignType: str
    includedBy: List[IncludedBy]

class RenderResult(TypedDict, total=False):
    html: str
    diagnostics: List[Diagnostic]
    suppressedDiagnostics: int

class ParseResult(TypedDict, total=False):
    tree: Dict[str, Any]
    diagnostics: List[Diagnostic]
    suppressedDiagnostics: int

class LintResult(TypedDict):
    diagnostics: List[Diagnostic]
    suppressedDiagnostics: int

class FormatResult(TypedDict):
    source: str
    diagnostics: List[Diagnostic]

class _Written(TypedDict):
    output: str
    diagnostics: List[Diagnostic]

class WriteResult(_Written, total=False):
    suppressedDiagnostics: int

class CarveError(ValueError):
    """An error of the engine, with the fields of its error record.

    The import format of an import error is `getattr(error, "from")`: the name is a keyword.
    """

    name: str
    category: str
    status: int
    path: Optional[str]
    reason: Optional[str]
    option: Optional[str]
    diagnostics: Optional[List[Diagnostic]]
    suppressedDiagnostics: Optional[int]
    profile: Optional[str]
    limit: Optional[int]
    report: Optional[Dict[str, Any]]

Options = Dict[str, Any]
ExtensionEntry = Union[str, Dict[str, Any]]

def call(request: Dict[str, Any]) -> Dict[str, Any]:
    """Run one public Carve 0.2 JSON call and return its successful result."""
    ...

def render(source: str, options: Optional[Options] = None, *, diagnostics: bool = False) -> RenderResult: ...
def parse(source: str, options: Optional[Options] = None, *, diagnostics: bool = False, positions: bool = True) -> ParseResult: ...
def parse_json(source: str, *, positions: bool = True) -> str: ...
def lint(source: str, options: Optional[Options] = None) -> LintResult: ...
def fmt(source: str, options: Optional[Options] = None) -> FormatResult: ...
def import_document(source: str, source_format: str = "html", options: Optional[Options] = None) -> Dict[str, Any]: ...
def write(tree: Dict[str, Any], target: str = "html", options: Optional[Options] = None) -> WriteResult: ...

def to_html(source: str, options: Optional[Options] = None, *, extensions: Optional[List[ExtensionEntry]] = None, renderers: Optional[Dict[str, Any]] = None, transforms: Optional[List[Callable[[Dict[str, Any]], Dict[str, Any]]]] = None) -> str: ...
def render_with_host(source: str, options: Optional[Options] = None, *, tree: Optional[Dict[str, Any]] = None, renderers: Optional[Dict[str, Any]] = None, transforms: Optional[List[Callable[[Dict[str, Any]], Dict[str, Any]]]] = None) -> RenderResult: ...
def to_html_with_extensions(source: str, extensions: List[ExtensionEntry], options: Optional[Options] = None) -> str: ...
def extensions() -> List[str]:
    """The standard extensions the engine enables by name (C2-X-039)."""
    ...
def to_carve(source: str, options: Optional[Options] = None) -> str: ...
def to_markdown(source: str) -> str: ...
def to_plain_text(source: str) -> str: ...
def to_ansi(source: str) -> str: ...
def from_html(source: str) -> Dict[str, Any]: ...
def from_markdown(source: str) -> Dict[str, Any]:
    """Import GitHub Flavored Markdown, as `import_document(source, "gfm")`."""
    ...
def select_include_region(
    source: str, name: str, mode: Literal["carve", "code"] = "carve"
) -> Tuple[int, int]:
    """The 1-based inclusive content lines of `@region:name` (C2-N-037 to C2-N-043).

    An empty region has `end == start - 1`. `mode="code"` also reads the
    source-comment markers. Raises `IncludeRegionError` with
    `rule == "include-region-invalid"`.
    """
    ...
def _panic_probe() -> str: ...

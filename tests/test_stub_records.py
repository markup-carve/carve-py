"""The result records of `carve.pyi` name the keys the engine returns."""

import ast
import pathlib

import carve
import pytest

STUB = pathlib.Path(__file__).resolve().parent.parent / "carve.pyi"


def records():
    """Each result record as its required and its optional keys."""
    out = {"TypedDict": (set(), set())}
    for node in ast.parse(STUB.read_text(encoding="utf-8")).body:
        if not isinstance(node, ast.ClassDef) or not node.bases or node.bases[0].id not in out:
            continue
        required, optional = (set(keys) for keys in out[node.bases[0].id])
        partial = any(word.arg == "total" and word.value.value is False for word in node.keywords)
        fields = {field.target.id for field in node.body if isinstance(field, ast.AnnAssign)}
        (optional if partial else required).update(fields)
        out[node.name] = (required, optional)
    return out


def test_the_stub_names_the_keys_of_a_diagnostic_in_an_included_file(tmp_path):
    (tmp_path / "mid.crv").write_text("{{ leaf.crv }}\n", encoding="utf-8")
    (tmp_path / "leaf.crv").write_text("[x](javascript:a)\n", encoding="utf-8")
    includes = {"root": str(tmp_path), "file": "book.crv"}
    result = carve.render("{{ mid.crv }}", {"includes": includes}, diagnostics=True)
    (entry,) = result["diagnostics"]
    assert entry["file"] == "leaf.crv"
    assert set(entry) <= set.union(*records()["Diagnostic"])
    required, optional = records()["IncludedBy"]
    assert [set(step) for step in entry["includedBy"]] == [required, required | optional]


RAW = "`<b>`{=html} `<b>`{=html}\n"


@pytest.mark.parametrize("record,call", [
    ("RenderResult", lambda: carve.render("Hi", diagnostics=True)),
    ("RenderResult", lambda: carve.render_with_host("Hi")),
    ("ParseResult", lambda: carve.parse("Hi", diagnostics=True)),
    ("LintResult", lambda: carve.lint("Hi")),
    ("FormatResult", lambda: carve.fmt("Hi")),
    ("WriteResult", lambda: carve.write(carve.parse("Hi")["tree"])),
    ("WriteResult", lambda: carve.write(carve.parse(RAW)["tree"], "markdown", {"maxLosses": 1})),
])
def test_the_stub_names_every_returned_key(record, call):
    required, optional = records()[record]
    keys = set(call())
    assert required <= keys
    assert keys <= required | optional


def test_lint_counts_the_include_findings_it_leaves_out(tmp_path):
    source = "".join(f"{{{{ missing{n}.crv }}}}\n\n" for n in range(120))
    result = carve.lint(source, {"includes": {"root": str(tmp_path), "file": "p.crv"}})
    assert result["suppressedDiagnostics"] == 120 - len(result["diagnostics"]) > 0


def test_write_counts_the_losses_it_leaves_out():
    tree = carve.parse(RAW)["tree"]
    result = carve.write(tree, "markdown", {"maxLosses": 1})
    assert (len(result["diagnostics"]), result["suppressedDiagnostics"]) == (1, 1)
    assert "suppressedDiagnostics" not in carve.write(tree, "markdown")

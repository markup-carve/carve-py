"""Visible Python results from the pinned Carve 0.2.1 engine."""

import carve
import pytest


@pytest.mark.parametrize(
    ("source", "kind", "glyph"),
    [
        ("--->", "long_rightwards_arrow", "⟶"),
        ("<---", "long_leftwards_arrow", "⟵"),
        ("<--->", "long_left_right_arrow", "⟷"),
        ("===>", "long_rightwards_double_arrow", "⟹"),
        ("<===", "long_leftwards_double_arrow", "⟸"),
        ("<===>", "long_left_right_double_arrow", "⟺"),
    ],
)
def test_long_arrows_reach_python(source, kind, glyph):
    node = carve.parse(source)["tree"]["children"][0]["children"][0]
    assert (node["type"], node["kind"], node["glyph"]) == (
        "smart_punctuation", kind, glyph,
    )
    assert carve.to_html(source) == f"<p>{glyph}</p>"


def test_short_substitution_arrow_is_text():
    node = carve.parse("<=>")["tree"]["children"][0]["children"][0]
    assert (node["type"], node["value"]) == ("text", "<=>")
    assert carve.to_html("<=>") == "<p>&lt;=&gt;</p>"


def test_typed_inline_renderer_receives_python_node():
    tree = {
        "type": "document", "astVersion": "3.0",
        "extensions": [{"name": "ex.inline", "version": "1", "required": False, "slots": []}],
        "children": [{"type": "paragraph", "children": [
            {"type": "inline_extension", "name": "ex.inline", "version": "1",
             "children": [], "fallback": [{"type": "text", "value": "fallback"}]},
        ]}],
    }
    result = carve.render_with_host("", tree=tree, renderers={
        "ex.inline": lambda node: "<em>" + node["name"] + "</em>",
    })
    assert result["html"] == "<p><em>ex.inline</em></p>"
    assert result["diagnostics"] == []


def test_typed_slotted_renderer_receives_declared_slot():
    tree = {
        "type": "document", "astVersion": "3.0",
        "extensions": [{"name": "ex.box", "version": "1", "required": False, "slots": ["body"]}],
        "children": [{"type": "block_extension", "name": "ex.box", "version": "1",
                      "children": [], "slots": {"body": [{"type": "paragraph", "children": [
                          {"type": "text", "value": "hello"}]}]},
                      "fallback": [{"type": "paragraph", "children": [
                          {"type": "text", "value": "fallback"}]}]}],
    }
    result = carve.render_with_host("", tree=tree, renderers={
        "ex.box": lambda node: "<aside>" + node["slots"]["body"][0]["children"][0]["value"] + "</aside>",
    })
    assert result["html"] == "<aside>hello</aside>"
    assert result["diagnostics"] == []


def test_configured_tabs_keep_aria_mode():
    source = '::: tabs\n::: tab "A"\nx\n:::\n:::\n'
    options = {"extensions": [{"name": "carve.tabs", "options": {}}]}
    result = carve.to_html(source, options, renderers={
        "carve.tabs": {"standard": {"mode": "aria"}},
    })
    assert 'role="tablist"' in result

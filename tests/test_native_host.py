"""Native 0.2 renderers and transforms through Python callables."""
import gc
import subprocess
import sys
import weakref

import carve
import pytest


def note_tree():
    return {
        "type": "document", "astVersion": "3.0",
        "extensions": [{"name": "ex.note", "version": "1", "required": False, "slots": []}],
        "children": [{"type": "block_extension", "name": "ex.note", "version": "1",
                      "children": [], "fallback": [{"type": "paragraph", "children": [
                          {"type": "text", "value": "fallback"}]}]}],
    }


def permalink(tree):
    for node in tree["children"]:
        if node["type"] == "heading":
            ident = node["generatedId"]
            node["attrs"] = {"id": ident}
            node["children"].append({"type": "link", "href": "#" + ident,
                                     "children": [{"type": "text", "value": "¶"}]})
    return tree


def test_heading_permalink_transform():
    assert carve.to_html("# Guide", transforms=[permalink]) == (
        '<section id="Guide">\n  <h1>Guide<a href="#Guide">¶</a></h1>\n</section>')


def test_renderer_channels_and_fallback():
    renderers = {"ex.note": {"static": lambda node: "<aside>" + node["name"] + "</aside>"}}
    result = carve.render_with_host("", tree=note_tree(), options={"mode": "static"}, renderers=renderers)
    assert result["html"] == "<aside>ex.note</aside>"
    result = carve.render_with_host("", tree=note_tree(), renderers=renderers)
    assert result["html"] == "<p>fallback</p>"


def test_failing_renderer_and_transform_keep_fallback_or_view():
    def boom(_value):
        raise RuntimeError("callback failed")

    result = carve.render_with_host("", tree=note_tree(), renderers={"ex.note": boom})
    assert result["html"] == "<p>fallback</p>"
    assert [entry["code"] for entry in result["diagnostics"]] == ["extension-renderer-failed"]
    result = carve.render_with_host("# Guide", transforms=[boom])
    assert result["html"] == carve.to_html("# Guide")
    assert [entry["code"] for entry in result["diagnostics"]] == ["extension-transform-failed"]
    result = carve.render_with_host("", tree=note_tree(), renderers={"ex.note": lambda _: 42})
    assert result["diagnostics"][0]["code"] == "extension-renderer-failed"


def test_callback_lifetime_during_and_after_render():
    class Renderer:
        def __call__(self, _node):
            gc.collect()
            return "<aside>alive</aside>"

    callback = Renderer()
    reference = weakref.ref(callback)
    result = carve.render_with_host("", tree=note_tree(), renderers={"ex.note": callback})
    assert result["html"] == "<aside>alive</aside>"
    assert reference() is callback
    del callback
    gc.collect()
    assert reference() is None


def test_code_fence_can_take_a_host_renderer_through_a_transform():
    source = "```mermaid\ngraph TD;\n```"

    def claim(tree):
        tree["extensions"] = [{"name": "ex.mermaid", "version": "1", "required": False, "slots": []}]
        for index, node in enumerate(tree["children"]):
            if node["type"] == "code_block" and node.get("syntax") == "mermaid":
                tree["children"][index] = {"type": "block_extension", "name": "ex.mermaid",
                                           "version": "1", "children": [], "fallback": [node]}
        return tree

    result = carve.render_with_host(source, options={"mode": "static"},
                                    renderers={"ex.mermaid": {"static": lambda node:
                                        "<svg>" + node["fallback"][0]["value"].strip() + "</svg>"}},
                                    transforms=[claim])
    assert result["html"] == "<svg>graph TD;</svg>"
    assert result["diagnostics"] == []


def test_standard_renderer_remains_selected_with_transform():
    source = "::: tabs\n::: tab {title=A}\nx\n:::\n:::\n"
    options = {"extensions": ["carve.tabs"]}
    renderers = {"carve.tabs": "standard"}
    expected = carve.to_html(source, extensions=["carve.tabs"], renderers=renderers)
    assert carve.to_html(source, extensions=["carve.tabs"], renderers=renderers,
                         transforms=[lambda tree: tree]) == expected


def test_declared_version_and_existing_render_options():
    tree = note_tree()
    tree["extensions"][0]["version"] = "2"
    tree["children"][0]["version"] = "2"
    result = carve.render_with_host("", tree=tree,
                                    renderers={"ex.note": lambda _: "<aside>version 2</aside>"})
    assert result["html"] == "<aside>version 2</aside>"
    assert carve.to_html("Ship :rocket:", {"symbols": {"rocket": "🚀"}},
                         transforms=[lambda value: value]) == "<p>Ship 🚀</p>"


def test_standard_selection_in_options_and_aria_configuration():
    source = "::: tabs\n::: tab {title=A}\nx\n:::\n:::\n"
    options = {"extensions": ["carve.tabs"],
               "renderers": {"carve.tabs": {"standard": {"mode": "aria"}}}}
    expected = carve.render(source, options)["html"]
    assert carve.to_html(source, options, transforms=[lambda tree: tree]) == expected
    assert carve.to_html(source, extensions=["carve.tabs"],
                         renderers={"carve.tabs": {"standard": {"mode": "aria"}}}) == expected


def test_transform_on_a_supplied_tree_returns():
    # In a child process: a lock held across the transform would hang this one.
    script = ("import carve; tree = carve.parse('Hi')['tree']; "
              "print(carve.render_with_host('', tree=tree, transforms=[lambda t: t])['html'])")
    result = subprocess.run([sys.executable, "-c", script], stdout=subprocess.PIPE, timeout=60)
    assert result.returncode == 0
    assert result.stdout.decode().strip() == "<p>Hi</p>"


@pytest.mark.parametrize("depth", [62, 70, 199])
def test_nested_document_reaches_the_host_callbacks(depth):
    source = "> " * depth + "x"
    expected = carve.to_html(source)
    tree = carve.parse(source)["tree"]
    seen = []
    result = carve.render_with_host(source, transforms=[lambda view: seen.append(1) or view])
    assert (result["html"], result["diagnostics"], seen) == (expected, [], [1])
    result = carve.render_with_host("", tree=tree)
    assert (result["html"], result["diagnostics"]) == (expected, [])

    note = note_tree()
    note["children"][0]["fallback"] = tree["children"]
    result = carve.render_with_host("", tree=note, renderers={
        "ex.note": lambda node: {"type": "content", "block": True, "nodes": node["fallback"]}})
    assert (result["html"], result["diagnostics"]) == (expected, [])


def test_nested_tree_renders_on_a_thread_with_a_small_stack():
    # In a child process: an exhausted stack ends the interpreter.
    script = """
import carve, threading
tree = carve.parse("> " * 199 + "x")["tree"]
note = {"type": "block_extension", "name": "ex.note", "version": "1", "children": [],
        "fallback": tree["children"]}
declared = {"type": "document", "astVersion": "3.0", "children": [note],
            "extensions": [{"name": "ex.note", "version": "1", "required": False, "slots": []}]}
content = lambda node: {"type": "content", "block": True, "nodes": node["fallback"]}
def run():
    plain = carve.render_with_host("", tree=tree)["html"]
    called = carve.render_with_host("", tree=declared, renderers={"ex.note": content})["html"]
    print(plain == called == carve.to_html("> " * 199 + "x"))
threading.stack_size(1024 * 1024)
thread = threading.Thread(target=run)
thread.start()
thread.join()
"""
    result = subprocess.run([sys.executable, "-c", script], stdout=subprocess.PIPE, timeout=60)
    assert (result.returncode, result.stdout.decode().strip()) == (0, "True")


def test_renderer_result_nested_without_bound_keeps_the_fallback():
    nested = {"type": "text", "value": "x"}
    for _ in range(600):
        nested = {"type": "fragment", "children": [nested]}
    result = carve.render_with_host("", tree=note_tree(), renderers={"ex.note": lambda _: nested})
    assert result["html"] == "<p>fallback</p>"
    assert [entry["code"] for entry in result["diagnostics"]] == ["extension-renderer-failed"]


@pytest.mark.parametrize("output,html", [
    ("<b>x</b>", "<b>x</b>"),
    ({"type": "raw", "html": "<b>x</b>"}, "<b>x</b>"),
    ({"type": "text", "value": "a < b"}, "a &lt; b"),
    ({"type": "element", "name": "aside", "attributes": [["class", "note"]],
      "children": [{"type": "text", "value": "x"}]}, '<aside class="note">x</aside>'),
    ({"type": "fragment", "children": [{"type": "text", "value": "x"}]}, "x"),
])
def test_renderer_results_the_guide_lists(output, html):
    result = carve.render_with_host("", {"rawHtml": False}, tree=note_tree(),
                                    renderers={"ex.note": lambda _: output})
    assert (result["html"], result["diagnostics"]) == (html, [])


def test_inline_renderer_receives_the_extension_node():
    tree = note_tree()
    inline = {"type": "inline_extension", "name": "ex.note", "version": "1", "children": [],
              "fallback": [{"type": "text", "value": "fallback"}]}
    tree["children"] = [{"type": "paragraph", "children": [inline]}]
    result = carve.render_with_host("", tree=tree, renderers={
        "ex.note": lambda node: "<i>" + node["type"] + " " + node["fallback"][0]["value"] + "</i>"})
    assert result["html"] == "<p><i>inline_extension fallback</i></p>"


def required_tree():
    tree = note_tree()
    tree["extensions"][0].update(required=True, slots=["title"])
    tree["children"][0]["slots"] = {"title": [{"type": "text", "value": "T"}]}
    return tree


@pytest.mark.parametrize("renderers", [
    None,
    {"ex.other": lambda _: "x"},
    {"ex.note": {"version": "2", "interactive": lambda _: "x"}},
])
def test_unregistered_required_extension_is_refused(renderers):
    with pytest.raises(carve.CarveError) as raised:
        carve.render_with_host("", tree=required_tree(), renderers=renderers)
    assert (raised.value.name, raised.value.path) == ("CarveTreeError", "/extensions/0")
    with pytest.raises(carve.CarveError) as written:
        carve.write(required_tree())
    assert str(raised.value) == str(written.value)


def test_registered_required_extension_renders():
    result = carve.render_with_host("", tree=required_tree(), renderers={
        "ex.note": lambda node: node["slots"]["title"][0]["value"]})
    assert (result["html"], result["diagnostics"]) == ("T", [])
    result = carve.render_with_host("", {"mode": "static"}, tree=required_tree(),
                                    renderers={"ex.note": {"version": "1"}})
    assert result["html"] == "<p>fallback</p>"


def test_transform_returning_an_unregistered_required_extension_fails():
    result = carve.render_with_host("Hi", transforms=[lambda _: required_tree()])
    assert result["html"] == "<p>Hi</p>"
    assert [entry["code"] for entry in result["diagnostics"]] == ["extension-transform-failed"]
    result = carve.render_with_host("Hi", transforms=[lambda _: required_tree()],
                                    renderers={"ex.note": lambda _: "<b>note</b>"})
    assert (result["html"], result["diagnostics"]) == ("<b>note</b>", [])


def resource_tree():
    tree = note_tree()
    tree["children"][0]["resourceIds"] = ["cover"]
    tree["resources"] = [{"id": "cover", "mediaType": "image/png", "digest": "sha256:" + "0" * 64}]
    return tree


def payload_tree():
    tree = resource_tree()
    del tree["children"][0]["resourceIds"]
    tree["children"][0]["payload"] = [{"format": "application/json", "value": {"resourceId": "cover"}}]
    return tree


def header_tree():
    def row(**cell):
        text = {"type": "cell_paragraph", "children": [{"type": "text", "value": "x"}]}
        return [{"type": "table_row", "children": [{"type": "table_cell", "children": [text], **cell}]}]

    tree = note_tree()
    tree["children"][0]["children"] = [{"type": "table", "columns": [], "children": [
        {"type": "table_body", "children": row(header=False, headerIds=["h"])}]}]
    tree["children"].append({"type": "table", "columns": [], "children": [
        {"type": "table_head", "children": row(header=True, attrs={"id": "h"})}]})
    return tree


@pytest.mark.parametrize("make", [resource_tree, payload_tree, header_tree])
def test_renderer_receives_a_node_with_references_outside_it(make):
    seen = []
    renderers = {"ex.note": lambda node: seen.append(node) or "<b>note</b>"}
    for result in (carve.render_with_host("", tree=make(), renderers=renderers),
                   carve.render_with_host("Hi", transforms=[lambda _: make()], renderers=renderers)):
        assert result["html"].startswith("<b>note</b>")
        assert result["diagnostics"] == []
    assert seen == [make()["children"][0]] * 2


def test_refused_transform_keeps_the_declarations_of_its_input():
    tree = note_tree()
    tree["extensions"].append({"name": "ex.inner", "version": "1", "required": False, "slots": []})
    tree["children"][0]["children"] = [{"type": "block_extension", "name": "ex.inner", "version": "1",
                                        "children": [], "fallback": []}]

    def repeat_id(view):
        twice = {"type": "paragraph", "attrs": {"id": "x"}, "children": []}
        return {**view, "extensions": [], "children": [twice, twice]}

    result = carve.render_with_host("", tree=tree, transforms=[repeat_id],
                                    renderers={"ex.note": lambda _: "<b>note</b>"})
    assert result["html"] == "<b>note</b>"
    assert [entry["code"] for entry in result["diagnostics"]] == ["extension-transform-failed"]


def envelope(document, extensions=None):
    rows = {} if extensions is None else {"extensions": extensions}
    return {"astVersion": "3.0", **rows, "document": document}


def test_envelope_and_document_declarations_are_matched_with_renderers():
    other = {"name": "ex.other", "version": "1", "required": True, "slots": []}
    renderers = {"ex.note": lambda node: node["slots"]["title"][0]["value"], "ex.other": lambda _: "x"}
    for rows in (None, [], [other], [other, *required_tree()["extensions"]]):
        tree = envelope(required_tree(), rows)
        for result in (carve.render_with_host("", tree=tree, renderers=renderers),
                       carve.render_with_host("Hi", transforms=[lambda _, tree=tree: tree], renderers=renderers)):
            assert (result["html"], result["diagnostics"]) == ("T", [])


def test_renderer_takes_version_and_nested_declarations_from_the_document_of_an_envelope():
    tree = required_tree()
    tree["extensions"][0]["version"] = tree["children"][0]["version"] = "2"
    tree["extensions"].append({"name": "ex.inner", "version": "1", "required": False, "slots": ["body"]})
    tree["children"][0]["children"] = [{"type": "block_extension", "name": "ex.inner", "version": "1",
                                        "children": [], "fallback": [], "slots": {"body": []}}]
    seen = []
    result = carve.render_with_host("", tree=envelope(tree), renderers={
        "ex.note": lambda node: seen.append(node) or "two"})
    assert (result["html"], result["diagnostics"]) == ("two", [])
    assert seen == tree["children"]


def test_malformed_declaration_gives_the_error_of_the_tree_reader():
    partial = required_tree()
    del partial["extensions"][0]["slots"]
    rows = required_tree()["extensions"]
    other_version = required_tree()
    other_version["extensions"][0]["version"] = other_version["children"][0]["version"] = "2"
    for tree, path, reason in ((partial, "/extensions/0/slots", "invalid-extension"),
                               (envelope(partial, rows), "/extensions", "invalid-extension"),
                               (envelope(other_version, rows), "/extensions", "invalid-extension"),
                               (envelope("x", rows), "/type", "not-a-tree")):
        with pytest.raises(carve.CarveError) as raised:
            carve.render_with_host("", tree=tree, renderers={"ex.note": lambda _: "x"})
        assert (raised.value.name, raised.value.path, raised.value.reason) == ("CarveTreeError", path, reason)


@pytest.mark.parametrize("outer", [None, "1\0", "1\ufffd"])
@pytest.mark.parametrize("inner", ["1\0", "1\ufffd"])
@pytest.mark.parametrize("version", [None, "1\0", "1\ufffd"])
def test_versions_match_after_the_reader_replaced_a_character(outer, inner, version):
    tree = required_tree()
    tree["extensions"][0]["version"] = tree["children"][0]["version"] = inner
    rows = None if outer is None else [{**tree["extensions"][0], "version": outer}]
    renderer = {"interactive": lambda _: "note"}
    if version is not None:
        renderer["version"] = version
    result = carve.render_with_host("", tree=envelope(tree, rows), renderers={"ex.note": renderer})
    assert (result["html"], result["diagnostics"]) == ("note", [])
    renderer["version"] = version or "1\ufffd"
    result = carve.render_with_host("Hi", transforms=[lambda _: envelope(tree, rows)], renderers={"ex.note": renderer})
    assert (result["html"], result["diagnostics"]) == ("note", [])

"""The native host reads the render options as the JSON path does."""
import carve
import pytest

CODE_GROUP = "::: code-group\n```js [NPM]\nnpm i\n```\n:::\n"
GERMAN = {"carve.smartQuotes": {"standard": {"locale": "de"}}}
ARIA = {"carve.codeGroup": {"standard": {"mode": "aria"}}}


def identity(tree):
    return tree


@pytest.mark.parametrize("source,options", [
    ("# H", {"idPrefix": "post-"}),
    ("# H\n\nSee [H][].", {"xrefDisplay": True}),
    ("[x](javascript:a) [y](https://y.org)", {"urlPolicy": {}}),
    ("::: tabs\n::: tab {title=A}\nx\n:::\n:::\n", {"extensions": ["carve.tabs", "carve.tab"]}),
    ("```js\n{syntax} {default}\n```", {"codeBlockRenderer": {"result": "<div>{default}{syntax}</div>"}}),
    ("```{syntax}\nx\n```", {"codeBlockRenderer": {"result": "{syntax}{default}{other}"}}),
    ("```\nx\n```", {"codeBlockRenderer": {"syntax": "", "result": "OOPS"}}),
    ("```js\nx\n```", {"codeBlockRenderer": {"syntax": "js", "result": "[{default}]"}}),
    ('"Hallo"', {"extensions": ["carve.smartQuotes"], "renderers": GERMAN}),
    ('"Hallo"', {"extensions": ["carve.smartQuotes"],
                 "renderers": {"carve.smartQuotes": {"standard": {"openDoubleQuote": "<<"}}}}),
    (CODE_GROUP, {"extensions": ["carve.codeGroup"], "renderers": ARIA}),
])
def test_host_and_json_paths_agree(source, options):
    expected = carve.render(source, options)["html"]
    assert carve.render_with_host(source, options)["html"] == expected
    assert carve.to_html(source, options, transforms=[identity]) == expected


def test_render_options_have_their_effect_in_the_host():
    assert 'id="post-H"' in carve.render_with_host("# H", {"idPrefix": "post-"})["html"]
    with pytest.raises(carve.CarveError) as raised:
        carve.render_with_host("# H", {"idPrefix": "a b"})
    assert raised.value.option == "idPrefix"
    html = carve.render_with_host("```js\n{syntax}\n```",
                                  {"codeBlockRenderer": {"result": "{default}"}})["html"]
    assert "{syntax}" in html


def test_standard_renderer_settings_reach_the_extension():
    assert carve.to_html('"Hallo"', extensions=["carve.smartQuotes"], renderers=GERMAN) == "<p>„Hallo“</p>"
    assert 'role="tablist"' in carve.to_html(CODE_GROUP, extensions=["carve.codeGroup"], renderers=ARIA)


def test_settings_combine_with_a_configured_entry():
    entry = {"name": "carve.codeGroup", "options": {"idPrefix": "panels"}}
    html = carve.to_html(CODE_GROUP, extensions=[entry], renderers=ARIA)
    assert 'role="tablist"' in html
    assert 'id="panels-1-tab-1"' in html
    entry = {"name": "carve.smartQuotes", "options": {"locale": "fr", "open_double_quote": "<"}}
    alone = carve.to_html('"Hallo"', extensions=[entry])
    settings = {"carve.smartQuotes": {"standard": {"locale": "de", "openDoubleQuote": ">"}}}
    assert carve.to_html('"Hallo"', extensions=[entry], renderers=settings) == alone


def test_the_tab_member_has_no_renderer_of_its_own():
    options = {"extensions": ["carve.tabs", "carve.tab"], "renderers": {"carve.tab": "standard"}}
    with pytest.raises(carve.CarveError) as expected:
        carve.render("x", options)
    with pytest.raises(carve.CarveError) as raised:
        carve.render_with_host("x", options)
    assert (str(raised.value), vars(raised.value)) == (str(expected.value), vars(expected.value))


def test_an_extension_refused_with_renderer_settings_keeps_the_error_record():
    options = {"extensions": ["carve.smartQuotes", "carve.smartQuotes"], "renderers": GERMAN}
    with pytest.raises(carve.CarveError) as expected:
        carve.render("x", options)
    with pytest.raises(carve.CarveError) as raised:
        carve.render_with_host("x", options)
    assert vars(raised.value) == vars(expected.value)

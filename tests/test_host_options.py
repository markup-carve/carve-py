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


@pytest.mark.parametrize("transforms", [None, [identity]])
def test_the_renderers_argument_adds_to_the_option(transforms):
    options = {"extensions": ["carve.codeGroup", "carve.wiki"], "renderers": ARIA}
    html = carve.to_html(CODE_GROUP, options, renderers={"carve.wiki": "standard"}, transforms=transforms)
    assert html == carve.render(CODE_GROUP, options)["html"]
    assert 'role="tablist"' in html
    html = carve.to_html(CODE_GROUP, options, renderers={"carve.codeGroup": "standard"}, transforms=transforms)
    assert 'role="tablist"' not in html


def test_the_renderers_argument_does_not_hide_a_wrong_option():
    for renderers in (42, {"carve.wiki": "typo"}):
        options = {"extensions": ["carve.wiki", "carve.tabs"], "renderers": renderers}
        messages = []
        for transforms in (None, [identity]):
            with pytest.raises(carve.CarveError) as raised:
                carve.to_html("Hi", options, renderers={"carve.tabs": "standard"}, transforms=transforms)
            messages.append(str(raised.value))
        assert messages[0] == messages[1]


@pytest.mark.parametrize("extension_options", [
    {},
    {"extensions": [{"name": "carve.wiki", "options": {"css_class": "w"}}],
     "renderers": {"carve.wiki": "standard"}},
])
def test_include_count_limits_with_and_without_extension_options(tmp_path, extension_options):
    (tmp_path / "a.crv").write_text("Text.\n", encoding="utf-8")
    includes = {"root": str(tmp_path), "file": "p.crv", "count": 1}
    source = "{{ a.crv }}\n\n{{ a.crv }}\n"
    result = carve.render(source, {"includes": includes, **extension_options}, diagnostics=True)
    assert result["html"].count("Text.") == 1
    assert "include-budget" in [row["code"] for row in result["diagnostics"]]
    assert result == carve.render(source, {"includes": includes}, diagnostics=True)
    options = {"includes": includes, **extension_options}
    assert carve.render_with_host(source, options)["html"] == result["html"]
    assert carve.to_html(source, options, transforms=[identity]) == result["html"]
    for wrong in (-1, 1.5, "1", True):
        with pytest.raises(carve.CarveError, match="a limit is not a count"):
            carve.render(source, {"includes": {**includes, "count": wrong}, **extension_options})


MEMBER_SOURCE = """= Guide

:spoiler[hi] and :cite[doe] and :term[Carve] and :index[markup]

::: spoiler
inside
:::

::: glossary
:: Carve
: A markup language.
:::

::: index
:::

::: references
:::

::: bibliography
:: doe
Doe, J. (2020). Book.
:::
"""


def accepts_member(name, member):
    try:
        carve.render("", {"extensions": [name], "renderers": {member: "standard"}})
    except carve.CarveError:
        return False
    return True


# The names one extension brings with it, as the engine accepts them (C2-X-072).
STANDARD = [*carve.extensions(), "carve.term", "carve.indexTerm"]
MEMBERS = [(name, member) for name in STANDARD for member in STANDARD
           if name != member and accepts_member(name, member)]


def test_the_engine_still_has_members():
    assert {("carve.spoilerBlock", "carve.spoiler"), ("carve.references", "carve.cite"),
            ("carve.index", "carve.indexTerm"), ("carve.glossary", "carve.term")} <= set(MEMBERS)


@pytest.mark.parametrize("name, member", MEMBERS)
@pytest.mark.parametrize("both", [False, True])
def test_a_member_takes_its_renderer_on_the_host_path(name, member, both):
    selected = {member: "standard", **({name: "standard"} if both else {})}
    options = {"extensions": [name], "renderers": selected}
    expected = carve.render(MEMBER_SOURCE, options, diagnostics=True)
    if not both:
        assert carve.render(MEMBER_SOURCE, {"extensions": [name]}, diagnostics=True) != expected
    assert carve.render_with_host(MEMBER_SOURCE, options) == expected
    assert carve.render_with_host(MEMBER_SOURCE, {"extensions": [name]}, renderers=selected) == expected
    assert carve.to_html(MEMBER_SOURCE, options, transforms=[identity]) == expected["html"]
    configured = {"extensions": [{"name": name, "options": {}}], "renderers": selected}
    assert carve.render(MEMBER_SOURCE, configured, diagnostics=True) == expected


@pytest.mark.parametrize("transforms", [None, [identity]])
def test_the_renderers_argument_keeps_a_member_selection_of_the_options(transforms):
    options = {"extensions": ["carve.spoilerBlock", "carve.wiki"], "renderers": {"carve.spoiler": "standard"}}
    html = carve.to_html(":spoiler[hi]", options, renderers={"carve.wiki": "standard"}, transforms=transforms)
    assert html == '<p><span class="spoiler">hi</span></p>'
    replaced = carve.to_html(":spoiler[hi]", options, extensions=["carve.wiki"],
                             renderers={"carve.wiki": "standard"}, transforms=transforms)
    assert replaced == '<p><span class="ext-spoiler">hi</span></p>'

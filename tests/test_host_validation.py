"""The native host refuses the options the JSON path refuses."""
import carve
import pytest


def identity(tree):
    return tree


@pytest.mark.parametrize("options", [
    {"social": {"mentionUrl": "/u/{user}"}},
    {"renderers": 42},
    {"renderers": {"carve.tabs": "standard"}},
    {"extensions": ["carve.wiki"], "renderers": {"carve.wiki": "typo"}},
    {"extensions": ["carve.tabs"], "renderers": {"carve.tabs": {"standard": {"mode": "wrong"}}}},
    {"extensions": ["carve.smartQuotes"], "renderers": {"carve.smartQuotes": {"standard": {"local": "de"}}}},
    {"rules": {}},
])
def test_refused_options_raise_the_error_of_the_json_path(options):
    with pytest.raises(carve.CarveError) as expected:
        carve.render("Hi", options)
    for call in (lambda: carve.render_with_host("Hi", options),
                 lambda: carve.to_html("Hi", options, transforms=[identity])):
        with pytest.raises(carve.CarveError) as raised:
            call()
        assert (str(raised.value), vars(raised.value)) == (str(expected.value), vars(expected.value))


def test_a_configured_entry_does_not_hide_a_wrong_renderer():
    with pytest.raises(carve.CarveError, match='only "standard" has a JSON form'):
        carve.render(":wiki[Page]", {"extensions": [{"name": "carve.wiki", "options": {}}],
                                     "renderers": {"carve.wiki": "typo"}})


def test_a_renderer_argument_needs_its_extension_with_and_without_a_transform():
    for transforms in (None, [identity]):
        with pytest.raises(carve.CarveError, match="carve.tabs is not among the enabled extensions"):
            carve.to_html("Hi", renderers={"carve.tabs": "standard"}, transforms=transforms)


def test_valid_selections_still_render():
    entry = {"name": "carve.wiki", "options": {"css_class": "docs"}}
    options = {"extensions": [entry, "carve.tabs"], "renderers": {"carve.tabs": "standard"}}
    html = carve.to_html(":wiki[Page]", options, renderers={
        "carve.wiki": "standard", "ex.note": lambda _: "x"}, transforms=[identity])
    assert 'class="docs"' in html


def test_arguments_can_replace_the_extensions_and_renderers_of_the_options():
    for enabled in ([], ["carve.wiki"]):
        options = {"extensions": enabled, "renderers": {"carve.wiki": "standard"}}
        for transforms in (None, [identity]):
            assert carve.to_html("Hi", options, extensions=["carve.tabs"], transforms=transforms,
                                 renderers={"carve.tabs": "standard"}) == "<p>Hi</p>"

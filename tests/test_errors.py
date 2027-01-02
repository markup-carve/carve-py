"""The error record a refused call raises, on the JSON path and the native host path."""
import carve
import pytest

from test_native_host import note_tree

LOSSY = "before\n\n{{ missing.crv }}"
CONFIGURED = [{"name": "carve.smartQuotes", "options": {}}]


def identity(tree):
    return tree


@pytest.mark.parametrize("call", [
    lambda options: carve.render(LOSSY, options),
    lambda options: carve.to_html(LOSSY, options),
    lambda options: carve.render(LOSSY, {**options, "extensions": CONFIGURED}),
    lambda options: carve.to_html(LOSSY, options, extensions=CONFIGURED),
    lambda options: carve.to_html_with_extensions(LOSSY, CONFIGURED, options),
    lambda options: carve.to_html(LOSSY, options, transforms=[identity]),
    lambda options: carve.to_html(LOSSY, options, renderers={"ex.note": lambda _: "x"}),
])
def test_strict_loss_raises_when_the_call_returns_no_diagnostics(call):
    with pytest.raises(carve.CarveError) as raised:
        call({"strictLosses": True})
    error = raised.value
    assert (error.name, error.category, error.status) == ("CarveRenderError", "render-loss", 1)
    assert [entry["code"] for entry in error.diagnostics] == ["include-unresolved"]
    assert "before" in str(call({}))


def test_strict_loss_stays_a_record_when_diagnostics_are_returned():
    options = {"strictLosses": True, "extensions": CONFIGURED}
    for result in (carve.render(LOSSY, options, diagnostics=True),
                   carve.render_with_host(LOSSY, options)):
        assert result["html"] == ""
        assert "include-unresolved" in [entry["code"] for entry in result["diagnostics"]]


def test_render_without_diagnostics_returns_html_alone():
    assert carve.render("Hi", {"extensions": CONFIGURED}) == {"html": "<p>Hi</p>"}


def fields(call):
    with pytest.raises(carve.CarveError) as raised:
        call()
    return {key: getattr(raised.value, key) for key in
            ("name", "category", "status", "path", "reason", "option", "diagnostics")}


def test_a_strict_loss_carries_its_diagnostics():
    record = fields(lambda: carve.render("[x](javascript:a)", {"strictLosses": True}))
    assert (record["name"], record["category"], record["status"]) == ("CarveRenderError", "render-loss", 1)
    assert [entry["code"] for entry in record["diagnostics"]] == ["destination-denied"]


def test_host_and_json_paths_raise_the_same_record():
    deep = carve.parse("> " * 199 + "x")["tree"]
    deep["children"].append({"type": "nope"})
    for tree in ({}, deep):
        host = fields(lambda: carve.render_with_host("", tree=tree))
        assert host == fields(lambda: carve.write(tree))
        assert (host["name"], host["category"], host["status"]) == ("CarveTreeError", "ast-json-invalid", 2)
    # A code outside the render-loss channel is refused by the engine itself.
    options = {"allowLosses": ["unused-link-reference-definition"]}
    host = fields(lambda: carve.render_with_host("Hi", options))
    assert host == fields(lambda: carve.render("Hi", options))
    assert (host["option"], host["path"]) == ("allowLosses", "/allowLosses")


@pytest.mark.parametrize("option", [
    {"profile": "bad"}, {"bogus": 1}, {"headingShift": 9}, {"urlPolicy": {"deny": "x"}},
    {"allowLosses": ["nope"]}, {"social": {"mentionUrl": 1}}, {"rawHtml": 1},
])
def test_a_refused_option_raises_the_same_error_on_both_paths(option):
    with pytest.raises(carve.CarveError) as expected:
        carve.render("Hi", option)
    for call in (lambda: carve.render_with_host("Hi", option),
                 lambda: carve.render("Hi", {**option, "extensions": CONFIGURED})):
        with pytest.raises(carve.CarveError) as raised:
            call()
        assert vars(raised.value) == vars(expected.value)
        assert str(raised.value) == str(expected.value)
        assert raised.value.option == next(iter(option))


def test_registration_errors_carry_the_record():
    record = fields(lambda: carve.render_with_host(
        "", tree=note_tree(), renderers={"unqualified": lambda _: "x"}))
    assert (record["name"], record["status"]) == ("CarveOptionError", 2)


@pytest.mark.parametrize("call", [
    lambda: carve.render("a" * 10001, {"profile": "minimal"}),
    lambda: carve.render_with_host("a" * 10001, {"profile": "minimal"}),
])
def test_an_input_error_names_its_profile_and_limit(call):
    with pytest.raises(carve.CarveError) as raised:
        call()
    error = raised.value
    assert (error.name, error.profile, error.limit) == ("CarveInputError", "minimal", 10000)
    assert error.report is None


def test_an_import_error_names_its_format_and_limit():
    with pytest.raises(carve.CarveError) as raised:
        carve.import_document("<p>hi</p>", options={"maxNodes": 1})
    error = raised.value
    assert (error.name, getattr(error, "from"), error.option, error.limit) == (
        "ImportLimitError", "html", "maxNodes", 1)


def test_an_export_error_counts_the_losses_it_leaves_out():
    tree = carve.parse("{.tip}\nTea")["tree"]
    with pytest.raises(carve.CarveError) as raised:
        carve.write(tree, "markdown", {"strictLosses": True, "maxLosses": 0})
    assert (raised.value.diagnostics, raised.value.suppressedDiagnostics) == ([], 1)


def test_writer_refusal_carries_its_diagnostics():
    record = fields(lambda: carve.to_carve("= \r"))
    assert record["name"] == "CarveWriteError"
    assert [entry["code"] for entry in record["diagnostics"]] == ["structure-unspellable"]
    assert record["option"] is None


def test_message_is_the_one_of_the_engine():
    tree = carve.parse("Hi")["tree"]
    with pytest.raises(carve.CarveError) as raised:
        carve.write(tree, "html", {"unsupported": 1})
    assert str(raised.value) == "option unsupported: unknown option"

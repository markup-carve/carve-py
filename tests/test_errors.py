"""The error record a refused call raises, on the JSON path and the native host path."""
import carve
import pytest

from test_native_host import note_tree

CONFIGURED = [{"name": "carve.smartQuotes", "options": {}}]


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

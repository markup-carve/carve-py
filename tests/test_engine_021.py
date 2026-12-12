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

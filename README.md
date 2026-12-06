# carve-py

[![CI](https://img.shields.io/github/actions/workflow/status/markup-carve/carve-py/ci.yml?branch=main&label=CI)](https://github.com/markup-carve/carve-py/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/carve-lang)](https://pypi.org/project/carve-lang/)
[![License](https://img.shields.io/github/license/markup-carve/carve-py)](LICENSE)

`carve-lang` provides Python bindings to the Carve markup engine for Python applications. See the [Carve documentation](https://markup-carve.github.io/carve/) for the language.

## Install

Requires Python 3.8 or newer.

```sh
python -m pip install "carve-lang>=0.2,<0.3"
```

## Usage

```python
import carve

result = carve.render("# Hello *world*")
print(result["html"])

tree = carve.parse("# Hello")["tree"]
print(carve.write(tree)["output"])

diagnostics = carve.lint("# Hello")["diagnostics"]
```

Raw HTML in the source is escaped by default.

## Documentation

- [Carve documentation](https://markup-carve.github.io/carve/)
- [Python guide](https://github.com/markup-carve/carve-py/blob/main/docs/guide.md)
- [Documentation index](https://github.com/markup-carve/carve-py/blob/main/docs/README.md)

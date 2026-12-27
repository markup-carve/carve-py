"""The stack the guide names for a thread is enough for every call."""
import subprocess
import sys

import pytest

RUN = """
import carve, threading
source = {source!r}
html = carve.to_html(source)
def run():
    carve.render(source, diagnostics=True)
    carve.parse_json(source)
    carve.lint(source)
    carve.fmt(source)
    carve.to_markdown(source)
    carve.to_plain_text(source)
    carve.to_ansi(source)
    carve.from_html(html)
    carve.to_html(source, transforms=[lambda tree: tree])
    print("done")
threading.stack_size(2 * 1024 * 1024)
thread = threading.Thread(target=run)
thread.start()
thread.join()
"""


@pytest.mark.parametrize("source", [
    "> " * 199 + "x",
    "".join("  " * level + "- x\n\n" for level in range(90)),
    "".join(":" * (203 - level) + " note\n" for level in range(200)) + "x\n",
], ids=["quotes", "lists", "divs"])
def test_nested_documents_on_a_thread_with_the_documented_stack(source):
    # In a child process: an exhausted stack ends the interpreter.
    result = subprocess.run([sys.executable, "-c", RUN.format(source=source)],
                            stdout=subprocess.PIPE, timeout=60)
    assert (result.returncode, result.stdout.decode().strip()) == (0, "done")

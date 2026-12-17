"""Whether .github/workflows/engine-tu11x.yml builds, and whether it attests, for the event that started it.

Started by hand (workflow_dispatch) it builds, and attests where its input ``attest`` is true. For a push the head
commit's message decides by its markers, and a marker counts only in the run of bracketed words that ends the message
(`markers`): "... tests/test_workflows.py. [wayland] [tu11x]" builds; a message that names a marker in its
text ("only with [attest] or the input by hand") does not count it there. It builds where that run holds ``[tu11x]``,
and attests where it holds ``[tu11x]`` and ``[attest]`` both. The message comes in the environment (MESSAGE), never
written into the script. Output: ``build`` and ``attest``, "true" or "false", into $GITHUB_OUTPUT (printed without it).
"""

from __future__ import annotations

import os
import re
import sys

BUILD = "tu11x"
ATTEST = "attest"
_TAIL = re.compile(r"(?:\s*\[[a-z0-9-]+\])+\s*\Z")


def markers(message: str) -> list[str]:
    """The markers of *message*: the words of the bracketed run that ends it ("[wayland] [tu11x]" ->
    wayland, tu11x); none where it ends otherwise. Lower case only, as the project writes them."""
    tail = _TAIL.search(message or "")
    return re.findall(r"\[([a-z0-9-]+)\]", tail.group(0)) if tail else []


def decide(event: str, message: str, attest_input: str = "") -> dict[str, bool]:
    """``build`` and ``attest`` for the event *event* (``github.event_name``), the head commit's *message* (a push's)
    and the input *attest_input* (by hand: "true" or "false")."""
    if event == "workflow_dispatch":
        return {"build": True, "attest": attest_input.strip().lower() == "true"}
    if event != "push":
        return {"build": False, "attest": False}
    found = set(markers(message))
    return {"build": BUILD in found, "attest": BUILD in found and ATTEST in found}


def main() -> int:
    got = decide(os.environ.get("EVENT", ""), os.environ.get("MESSAGE", ""), os.environ.get("ATTEST", ""))
    lines = [f"{key}={'true' if value else 'false'}" for key, value in got.items()]
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())

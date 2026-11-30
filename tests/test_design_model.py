"""The window's tokens are the design model's: colours in both modes, spacing, the top bar.

design/frametrace-design/design-model.yaml is the source of truth; frametrace/theme.py copies
it for Tk. This test keeps the copy honest (design audit S2-12). The model is read with a small
reader for the subset of YAML it uses (nested maps, quoted strings, inline maps), so no YAML
package is needed.
"""

import re
from pathlib import Path

from frametrace import theme

MODEL = Path(__file__).resolve().parents[1] / "design" / "frametrace-design" / "design-model.yaml"
KEY = re.compile(r"^( *)([\w]+):\s*(.*)$")
PAIR = re.compile(r'([\w]+):\s*("[^"]*"|[^,}\s]+)')


def _closing(raw: str) -> int:
    """Where an inline map ends: its first "}" outside quotes ("1px {neutral.300}" is text)."""
    quoted = False
    for i, ch in enumerate(raw):
        if ch == '"':
            quoted = not quoted
        elif ch == "}" and not quoted:
            return i
    raise ValueError(f"no closing brace: {raw}")


def _value(raw: str):
    """A scalar or inline map from the text after "key:", trailing comment dropped."""
    raw = raw.strip()
    if raw.startswith('"'):
        return raw[1 : raw.index('"', 1)]
    if raw.startswith("{"):
        return {k: _value(v) for k, v in PAIR.findall(raw[1 : _closing(raw)])}
    raw = raw.split("#", 1)[0].strip()
    return int(raw) if raw.isdigit() else raw


def read_model(path: Path = MODEL) -> dict[tuple[str, ...], object]:
    """Every scalar in the model by its key path; list items are skipped."""
    out: dict[tuple[str, ...], object] = {}
    stack: list[tuple[int, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = KEY.match(line)
        if not m:
            continue  # blank, comment, list item or a list's continuation
        indent, key, rest = len(m[1]), m[2], m[3]
        while stack and stack[-1][0] >= indent:
            stack.pop()
        where = (*(k for _, k in stack), key)
        value = _value(rest) if rest.strip() and not rest.lstrip().startswith("#") else None
        if value is None or value == "":
            stack.append((indent, key))  # a nested map starts here
        elif isinstance(value, dict):
            for k, v in value.items():
                out[(*where, k)] = v
        else:
            out[where] = value
    return out


def _colours(model: dict, mode: str) -> dict[str, str]:
    """The model's semantic colours for one mode, resolved to hex."""

    def resolve(ref: str) -> str:
        family, step = ref.strip("{}").split(".")
        return str(model[("primitives", "colors", family, step)]).upper()

    found = {}
    for path, value in model.items():
        if path[:3] == ("tokens", "colors", mode) and len(path) == 4:
            found[path[3]] = resolve(value)
        elif path[:2] == ("tokens", "colors") and len(path) == 4 and path[3] == mode:
            found[path[2]] = resolve(value)  # success: { light: ..., dark: ... }
    return found


def test_model_reader_finds_the_tokens():
    model = read_model()
    assert model[("primitives", "colors", "brand", "500")] == "#F5C518"
    assert model[("tokens", "colors", "dark", "trace")] == "{brand.500}"
    assert model[("tokens", "colors", "error", "light")] == "{red.700}"
    assert model[("tokens", "spacing", "sm_plus")] == 12
    assert len(_colours(model, "dark")) > 30


def test_theme_colours_are_the_models_in_both_modes():
    model = read_model()
    for mode, palette in theme.PALETTES.items():
        want = _colours(model, mode)
        have = {k: v.upper() for k, v in palette.items()}
        assert sorted(have) == sorted(want), f"{mode}: token names differ"
        wrong = {k: (have[k], want[k]) for k in want if have[k] != want[k]}
        assert not wrong, f"{mode}: theme.py (have, model) {wrong}"


def test_theme_spacing_is_the_models():
    model = read_model()
    steps = {p[2]: v for p, v in model.items() if p[:2] == ("tokens", "spacing")}
    assert steps == theme.SPACE


def test_top_bar_height_is_the_models():
    assert read_model()[("components", "top_bar", "height")] == theme.CONTROL["top_bar"]

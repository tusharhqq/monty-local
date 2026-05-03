from __future__ import annotations

import importlib.util
from pathlib import Path

from hypothesis import given, strategies as st

_POEM_MODULE_PATH = Path(__file__).resolve().parent.parent / 'poem_sunny.py'
_SPEC = importlib.util.spec_from_file_location('poem_sunny', _POEM_MODULE_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
poem: str = _MODULE.poem


@given(st.integers(min_value=0, max_value=len(poem)))
def test_poem_sunny_slice_recombines(index: int) -> None:
    assert poem[:index] + poem[index:] == poem

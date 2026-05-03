"""Property tests for Monty wire JSON decoding (`_decode_monty_json`).

These run fully offline and target the serialization boundary between sandbox and host.
"""

from __future__ import annotations

import math
from typing import Any

import pytest
from hypothesis import assume, given, strategies as st


def _no_dollar_keys(obj: Any) -> bool:
    if isinstance(obj, dict):
        return all(not (isinstance(k, str) and k.startswith('$')) and _no_dollar_keys(v) for k, v in obj.items())
    if isinstance(obj, list):
        return all(_no_dollar_keys(v) for v in obj)
    return True


@st.composite
def _json_like(draw: Any) -> Any:
    return draw(
        st.recursive(
            st.none() | st.booleans() | st.integers(-(10**9), 10**9) | st.text(max_size=12),
            lambda children: st.one_of(
                st.lists(children, max_size=6),
                st.dictionaries(
                    keys=st.text(st.characters(min_codepoint=32, max_codepoint=126), min_size=1, max_size=8).filter(
                        lambda t: not t.startswith('$')
                    ),
                    values=children,
                    max_size=6,
                ),
            ),
            max_leaves=80,
        )
    )


_MONTY_WIRE_JSON = st.deferred(
    lambda: st.one_of(
        st.none(),
        st.booleans(),
        st.integers(-(10**6), 10**6),
        st.text(max_size=8),
        st.lists(_MONTY_WIRE_JSON, max_size=5),
        st.dictionaries(
            keys=st.text(st.characters(min_codepoint=33, max_codepoint=126), min_size=1, max_size=6).filter(
                lambda t: not t.startswith('$')
            ),
            values=_MONTY_WIRE_JSON,
            max_size=5,
        ),
        st.builds(lambda xs: {'$tuple': xs}, st.lists(_MONTY_WIRE_JSON, max_size=5)),
        st.builds(
            lambda pairs: {'$dict': pairs},
            st.lists(st.tuples(_MONTY_WIRE_JSON, _MONTY_WIRE_JSON), max_size=5),
        ),
        st.builds(lambda s: {'$float': s}, st.sampled_from(['0.0', '-1.5', '2e3', 'nan', 'inf', '-inf'])),
        st.builds(lambda raw: {'$bytes': list(raw)}, st.binary(min_size=0, max_size=24)),
        st.builds(lambda _: {'$ellipsis': True}, st.just(True)),
        st.builds(lambda xs: {'$set': xs}, st.lists(_MONTY_WIRE_JSON, max_size=4)),
        st.builds(lambda xs: {'$frozenset': xs}, st.lists(_MONTY_WIRE_JSON, max_size=4)),
    )
)


@given(payload=_json_like())
def test_decode_is_identity_for_json_like_without_dollar_keys(hacmonty_module: Any, payload: Any) -> None:
    assume(_no_dollar_keys(payload))
    assert hacmonty_module._decode_monty_json(payload) == payload


@given(raw=st.binary(min_size=0, max_size=48))
def test_decode_bytes_tag_round_trips(hacmonty_module: Any, raw: bytes) -> None:
    assert hacmonty_module._decode_monty_json({'$bytes': list(raw)}) == raw


@given(token=st.sampled_from(['0.0', '1.25', '-3e100', 'nan', 'inf', '-inf']))
def test_decode_float_tag_matches_python_float(hacmonty_module: Any, token: str) -> None:
    decoded = hacmonty_module._decode_monty_json({'$float': token})
    expected = float(token)
    if math.isnan(expected):
        assert isinstance(decoded, float)
        assert math.isnan(decoded)
    else:
        assert decoded == expected


def test_decode_tuple_tag_structure(hacmonty_module: Any) -> None:
    assert hacmonty_module._decode_monty_json({'$tuple': [1, {'$tuple': []}]}) == (1, ())


def test_decode_dict_tag_preserves_key_value_pairs(hacmonty_module: Any) -> None:
    wire = {'$dict': [[1, 2], ['a', {'$dict': [[True, None]]}]]}
    assert hacmonty_module._decode_monty_json(wire) == {1: 2, 'a': {True: None}}


def test_decode_ellipsis_tag(hacmonty_module: Any) -> None:
    assert hacmonty_module._decode_monty_json({'$ellipsis': True}) is Ellipsis


def test_decode_dataclass_tag_raises(hacmonty_module: Any) -> None:
    with pytest.raises(ValueError, match=r'cannot decode dataclass'):
        hacmonty_module._decode_monty_json({'$dataclass': {'name': 'Nope'}, 'fields': []})


@pytest.mark.parametrize(
    ('wire', 'expected'),
    (
        ({'$tuple': [1], '$dict': []}, (1,)),
        ({'$dict': [[1, 2]], '$tuple': [9]}, (9,)),
    ),
)
def test_multi_tag_dict_precedence_tuple_wins(hacmonty_module: Any, wire: dict, expected: object) -> None:
    assert hacmonty_module._decode_monty_json(wire) == expected


@given(wire=_MONTY_WIRE_JSON)
def test_random_wire_tree_decodes_without_crash(hacmonty_module: Any, wire: Any) -> None:
    """Decoder must not crash with internal errors; invalid $dict keys raise TypeError."""
    try:
        hacmonty_module._decode_monty_json(wire)
    except TypeError:
        # e.g. ``{'$dict': [[[], None]]}`` decodes to a list key — unhashable for ``dict``.
        pass

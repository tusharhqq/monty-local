"""Property tests for the external-function callback bridge (args/kwargs on wire).

Offline: seed payloads and Hypothesis-generated `echo(...)` calls must compile.
Optional live tests require matching functions in host globals.
"""

from __future__ import annotations

import asyncio
import os
from types import ModuleType
from typing import Any

import pytest
from hackmonty_seed_payloads import CALLBACK_PROBES, SeedPayload
from hypothesis import given, strategies as st
from hypothesis.strategies import composite


@composite
def _json_like_for_repr(draw: Any) -> Any:
    return draw(
        st.recursive(
            st.none() | st.booleans() | st.integers(-1000, 1000) | st.text(max_size=8),
            lambda children: st.one_of(
                st.lists(children, max_size=5),
                st.dictionaries(
                    keys=st.text(st.characters(min_codepoint=97, max_codepoint=122), min_size=1, max_size=4),
                    values=children,
                    max_size=4,
                ),
            ),
            max_leaves=40,
        )
    )


@pytest.mark.parametrize('payload', CALLBACK_PROBES, ids=lambda p: p.payload_id)
def test_seed_callback_payload_compiles(payload: SeedPayload) -> None:
    compile(payload.code, f'<{payload.payload_id}>', 'exec')


@given(struct=_json_like_for_repr())
def test_hypothesis_echo_call_compiles(struct: Any) -> None:
    code = f'echo({struct!r})'
    compile(code, '<echo_probe>', 'exec')


@pytest.mark.integration
@pytest.mark.skipif(
    os.environ.get('HACKMONTY_LIVE', '').lower() not in ('1', 'true', 'yes'),
    reason='Set HACKMONTY_LIVE=1 to run network integration tests.',
)
def test_live_echo_callback_when_globals_define_echo(
    hacmonty_module: ModuleType,
    hackmonty_base_url: str,
) -> None:
    g = ModuleType('globals_with_echo')

    def echo(x: object) -> object:
        return x

    g.echo = echo
    result: Any = asyncio.run(
        hacmonty_module.main('echo(42)', g, base_url=hackmonty_base_url),
    )
    assert isinstance(result, hacmonty_module.Complete), result
    assert result.output == 42

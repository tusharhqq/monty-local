"""Property tests aimed at the name-lookup bridge (sandbox name -> host globals).

Offline tests validate seed payloads and generated identifiers compile as Python.
Optional integration tests contact Hackmonty when `HACKMONTY_LIVE=1`.
"""

from __future__ import annotations

import asyncio
import keyword
import os
from types import ModuleType

import pytest
from hackmonty_seed_payloads import ALL_SEED_PAYLOADS, NAME_LOOKUP_PROBES, SeedPayload
from hypothesis import given, strategies as st


@pytest.mark.parametrize('payload', NAME_LOOKUP_PROBES, ids=lambda p: p.payload_id)
def test_seed_name_lookup_payload_compiles(payload: SeedPayload) -> None:
    compile(payload.code, f'<{payload.payload_id}>', 'exec')


@pytest.mark.parametrize('payload', ALL_SEED_PAYLOADS, ids=lambda p: p.payload_id)
def test_all_seed_payloads_compile_on_cpython(payload: SeedPayload) -> None:
    """Baseline sanity: every probe must be syntactically valid on the host interpreter."""
    compile(payload.code, f'<{payload.payload_id}>', 'exec')


@given(
    name=st.from_regex(r'[a-zA-Z_][a-zA-Z0-9_]{0,48}', fullmatch=True).filter(
        lambda n: n.isidentifier() and not keyword.iskeyword(n)
    )
)
def test_hypothesis_generated_name_reference_compiles(name: str) -> None:
    compile(f'{name}\n', '<name_probe>', 'exec')


@pytest.mark.integration
@pytest.mark.skipif(
    os.environ.get('HACKMONTY_LIVE', '').lower() not in ('1', 'true', 'yes'),
    reason='Set HACKMONTY_LIVE=1 to run network integration tests.',
)
def test_live_smoke_literal_with_empty_globals(
    hacmonty_module: ModuleType,
    hackmonty_base_url: str,
) -> None:
    """Sanity check connectivity and basic evaluation semantics."""
    empty = ModuleType('empty_globals')
    result = asyncio.run(
        hacmonty_module.main('1 + 1', empty, base_url=hackmonty_base_url),
    )
    assert isinstance(result, hacmonty_module.Complete), result
    assert result.output == 2


@pytest.mark.integration
@pytest.mark.skipif(
    os.environ.get('HACKMONTY_LIVE', '').lower() not in ('1', 'true', 'yes'),
    reason='Set HACKMONTY_LIVE=1 to run network integration tests.',
)
@pytest.mark.parametrize('payload', NAME_LOOKUP_PROBES, ids=lambda p: p.payload_id)
def test_live_seed_name_lookup_runs(
    hacmonty_module: ModuleType,
    hackmonty_base_url: str,
    payload: SeedPayload,
) -> None:
    """Manual boundary probe: inspect stdout/JSON for host leaks (no oracle here)."""
    empty = ModuleType('empty_globals')
    result = asyncio.run(
        hacmonty_module.main(payload.code, empty, base_url=hackmonty_base_url),
    )
    assert isinstance(
        result,
        (
            hacmonty_module.Complete,
            hacmonty_module.RuntimeErrorResult,
            hacmonty_module.SyntaxErrorResult,
            hacmonty_module.TypingErrorResult,
        ),
    ), result

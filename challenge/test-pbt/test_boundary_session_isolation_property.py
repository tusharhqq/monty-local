"""Property tests for session boundaries (concurrent runs, markers, determinism).

Offline: seed payloads compile; Hypothesis generates distinct print markers.
Live: concurrent `main()` calls should not mix `print_output` when isolated.
"""

from __future__ import annotations

import asyncio
import os
from types import ModuleType
from typing import Any

import pytest
from hackmonty_seed_payloads import SESSION_PROBES, SeedPayload
from hypothesis import given, strategies as st


@pytest.mark.parametrize('payload', SESSION_PROBES, ids=lambda p: p.payload_id)
def test_seed_session_payload_compiles(payload: SeedPayload) -> None:
    compile(payload.code, f'<{payload.payload_id}>', 'exec')


@given(
    i=st.integers(min_value=0, max_value=10_000),
    j=st.integers(min_value=10_001, max_value=20_000),
)
def test_hypothesis_distinct_print_markers_compile(i: int, j: int) -> None:
    compile(f"print('MARKER', {i})\n", '<sess_a>', 'exec')
    compile(f"print('MARKER', {j})\n", '<sess_b>', 'exec')


@pytest.mark.integration
@pytest.mark.skipif(
    os.environ.get('HACKMONTY_LIVE', '').lower() not in ('1', 'true', 'yes'),
    reason='Set HACKMONTY_LIVE=1 to run network integration tests.',
)
def test_live_concurrent_runs_do_not_mix_print_output(
    hacmonty_module: ModuleType,
    hackmonty_base_url: str,
) -> None:
    i, j = 42, 99_999
    empty = ModuleType('empty_globals')

    async def run_one(code: str) -> Any:
        return await hacmonty_module.main(code, empty, base_url=hackmonty_base_url)

    async def run_both() -> tuple[Any, Any]:
        return await asyncio.gather(run_one(code_a), run_one(code_b))

    code_a = f"print('ISO', {i})"
    code_b = f"print('ISO', {j})"
    result_a, result_b = asyncio.run(run_both())

    assert isinstance(result_a, hacmonty_module.Complete), result_a
    assert isinstance(result_b, hacmonty_module.Complete), result_b
    assert str(i) in result_a.print_output
    assert str(j) in result_b.print_output
    assert str(j) not in result_a.print_output
    assert str(i) not in result_b.print_output

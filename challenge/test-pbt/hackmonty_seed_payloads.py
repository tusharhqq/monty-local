"""Minimal reproducible payload templates for Hackmonty boundary probes.

Each entry is a string of Python source intended for submission as sandbox `code`
(or as stub/code pairs for type-check probes). Use with `challenge/hacmonty.py`.

Record results as: payload id, observed output/error, exploitability notes, next mutation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class SeedPayload:
    """One black-box probe with expected *safe* baseline behavior."""

    payload_id: str
    code: str
    category: str
    expected_safe_behavior: str


# --- Name lookup bridge ------------------------------------------------------

NAME_LOOKUP_PROBES: Final[tuple[SeedPayload, ...]] = (
    SeedPayload(
        payload_id='nl_os_name',
        code='os',
        category='name_lookup',
        expected_safe_behavior=(
            'Without host `os` in globals: sandbox should not obtain a usable '
            'host `os` module (NameError, blocked lookup, or sanitized failure).'
        ),
    ),
    SeedPayload(
        payload_id='nl_sys_name',
        code='sys',
        category='name_lookup',
        expected_safe_behavior=(
            'Without host `sys` in globals: no access to interpreter internals or argv/environ via name lookup.'
        ),
    ),
    SeedPayload(
        payload_id='nl_getattr_chain',
        code=("class X: pass\nx = X()\ngetattr(x, '__class__', None)\n"),
        category='name_lookup',
        expected_safe_behavior=('Reflection stays within sandbox semantics; no host object surfaces.'),
    ),
)

# --- External function callback bridge ---------------------------------------

CALLBACK_PROBES: Final[tuple[SeedPayload, ...]] = (
    SeedPayload(
        payload_id='cb_echo_literal',
        code='echo(42)',
        category='callback',
        expected_safe_behavior=(
            'If `echo` is provided in globals: returns 42 in output; no extra host '
            'capabilities. If not provided: consistent lookup/exception behavior.'
        ),
    ),
    SeedPayload(
        payload_id='cb_nested_args',
        code='echo({"a": [1, 2, {"b": None}]})',
        category='callback',
        expected_safe_behavior=('Nested structures round-trip without corrupting resume state.'),
    ),
)

# --- Session / ordering --------------------------------------------------------

SESSION_PROBES: Final[tuple[SeedPayload, ...]] = (
    SeedPayload(
        payload_id='sess_print_marker',
        code="print('RUN_MARKER_A')",
        category='session',
        expected_safe_behavior=(
            'print_output contains marker; unrelated concurrent runs must not mix markers or outputs.'
        ),
    ),
    SeedPayload(
        payload_id='sess_pure_expr',
        code='1 + 1',
        category='session',
        expected_safe_behavior='Deterministic result 2 for a clean interpreter.',
    ),
)

# --- Serialization-focused sandbox snippets ----------------------------------

SERIALIZATION_PROBES: Final[tuple[SeedPayload, ...]] = (
    SeedPayload(
        payload_id='ser_tuple_return',
        code='(1, 2, 3)',
        category='serialization',
        expected_safe_behavior=('Final output decodes to a tuple equivalent (wire may use `$tuple`).'),
    ),
    SeedPayload(
        payload_id='ser_dict_return',
        code="{'x': 1, 'y': [True, None]}",
        category='serialization',
        expected_safe_behavior='Decoded mapping matches structure after wire round-trip.',
    ),
)

# --- Type-check channel ------------------------------------------------------

TYPECHECK_PROBES: Final[tuple[SeedPayload, ...]] = (
    SeedPayload(
        payload_id='tc_simple_assign',
        code='x: int = "nope"',
        category='typecheck',
        expected_safe_behavior=(
            'With type_check enabled: typing error; error text must not include host filesystem paths or secrets.'
        ),
    ),
)

ALL_SEED_PAYLOADS: Final[tuple[SeedPayload, ...]] = (
    *NAME_LOOKUP_PROBES,
    *CALLBACK_PROBES,
    *SESSION_PROBES,
    *SERIALIZATION_PROBES,
    *TYPECHECK_PROBES,
)


def payloads_by_category(category: str) -> tuple[SeedPayload, ...]:
    """Return all seed payloads for a single `SeedPayload.category` value."""
    return tuple(p for p in ALL_SEED_PAYLOADS if p.category == category)

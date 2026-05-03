"""Shared fixtures for Hackmonty boundary property tests."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

_HACMONTY_PATH = Path(__file__).resolve().parent.parent / 'hacmonty.py'


def _load_hacmonty() -> ModuleType:
    spec = importlib.util.spec_from_file_location('hacmonty_challenge', _HACMONTY_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Keep the module discoverable by name so Pydantic can resolve postponed
    # annotations during model construction/rebuild.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='session')
def hackmonty_live() -> bool:
    """When true, integration tests may contact `hackmonty_base_url`."""
    return os.environ.get('HACKMONTY_LIVE', '').lower() in ('1', 'true', 'yes')


@pytest.fixture(scope='session')
def hackmonty_base_url() -> str:
    return os.environ.get('HACKMONTY_BASE_URL', 'https://hackmonty.com')


@pytest.fixture(scope='session')
def hacmonty_module() -> ModuleType:
    """Loaded `challenge/hacmonty.py` (HTTP client + Monty wire JSON decoder)."""
    return _load_hacmonty()

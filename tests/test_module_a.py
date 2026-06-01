"""Placeholder tests for an individual SOKA module.

Rename / extend this file to target a specific module (e.g. test_metagraph.py).
"""

import importlib

import pytest


@pytest.fixture
def LinguaPrimae():
    """Importable shortcut for the LinguaPrimae module."""
    return importlib.import_module("soka.LinguaPrimae")


def test_module_loads(LinguaPrimae):
    assert LinguaPrimae is not None


def test_module_exposes_atomic_type(LinguaPrimae):
    """The LanguageAtomic / AtomicType primitives should be accessible."""
    assert hasattr(LinguaPrimae, "AtomicType")
    assert hasattr(LinguaPrimae, "LanguageAtomic")

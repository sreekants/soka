"""Placeholder tests for an individual SOKA module.

Rename / extend this file to target a specific module (e.g. test_metagraph.py).
"""

import importlib

import pytest


@pytest.fixture
def lingua_primae():
    """Importable shortcut for the LinguaPrimae module."""
    return importlib.import_module("soka.LinguaPrimae")


def test_module_loads(lingua_primae):
    assert lingua_primae is not None


def test_module_exposes_atomic_type(lingua_primae):
    """The LanguageAtomic / AtomicType primitives should be accessible."""
    assert hasattr(lingua_primae, "AtomicType")
    assert hasattr(lingua_primae, "LanguageAtomic")

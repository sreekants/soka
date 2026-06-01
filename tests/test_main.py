"""Smoke tests for the main demo entry point and top-level package imports."""

import importlib


def test_soka_package_imports():
    """The main `soka` package should import cleanly."""
    module = importlib.import_module("soka")
    assert module is not None


def test_core_submodules_importable():
    """Each of the seven SOKA layers should be importable."""
    for name in (
        "soka.LinguaPrimae",
        "soka.Metagraph",
        "soka.Reactive",
        "soka.Deliberative",
        "soka.Query",
        "soka.Conflict",
    ):
        assert importlib.import_module(name) is not None

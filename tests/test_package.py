"""Smoke test so CI has something to run before the first modules land."""

import finsight


def test_package_imports():
    assert finsight.__version__.startswith("2.")

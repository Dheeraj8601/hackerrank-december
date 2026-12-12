"""Mark tests using the release corpus separately from isolated fixtures."""
import pytest


def pytest_collection_modifyitems(items):
    for item in items:
        if {"tools", "data"} & set(item.fixturenames) or item.name == "test_duplicate_csv":
            item.add_marker(pytest.mark.integration)

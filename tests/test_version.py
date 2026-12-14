"""Test minimal pour valider la chaîne."""

import bujo


def test_version():
    """La version est définie."""
    assert bujo.__version__ == "0.1.0"

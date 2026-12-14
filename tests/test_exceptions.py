"""Tests de la hiérarchie des exceptions de bujo."""
from __future__ import annotations

import pytest

from bujo.exceptions import (
    BujoError,
    CorruptedJournalError,
    DuplicateCollectionError,
    EmptyNameError,
    EntryNotFoundError,
    InvalidDateError,
    InvalidTransitionError,
    NotATaskError,
    PersistenceError,
    ValidationError,
)


@pytest.mark.parametrize(
    ("child", "parent"),
    [
        (ValidationError, BujoError),
        (ValidationError, ValueError),
        (EmptyNameError, ValidationError),
        (InvalidDateError, ValidationError),
        (EntryNotFoundError, BujoError),
        (InvalidTransitionError, BujoError),
        (NotATaskError, InvalidTransitionError),
        (DuplicateCollectionError, BujoError),
        (PersistenceError, BujoError),
        (CorruptedJournalError, PersistenceError),
    ],
)
def test_exception_hierarchy(child: type, parent: type) -> None:
    """Chaque exception hérite bien de sa classe parente."""
    assert issubclass(child, parent)


def test_empty_name_error_caught_as_value_error() -> None:
    """Une EmptyNameError peut être attrapée comme une ValueError."""
    with pytest.raises(ValueError):
        raise EmptyNameError("nom vide")

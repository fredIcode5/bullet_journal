"""Énumérations du modèle Bullet Journal."""
from __future__ import annotations

from enum import Enum


class EntryType(Enum):
    """Type d'une entrée du journal."""

    TASK = "task"
    EVENT = "event"
    NOTE = "note"


class TaskState(Enum):
    """États possibles d'une tâche."""

    TODO = "todo"
    DONE = "done"
    CANCELLED = "cancelled"
    MIGRATED = "migrated"
    SCHEDULED = "scheduled"

    @property
    def symbol(self) -> str:
        """Symbole BuJo associé à l'état."""
        return {
            TaskState.TODO: "•",
            TaskState.DONE: "×",
            TaskState.CANCELLED: "~",
            TaskState.MIGRATED: ">",
            TaskState.SCHEDULED: "<",
        }[self]


class Signifier(Enum):
    """Signifiant BuJo qu'on peut ajouter devant une entrée."""

    PRIORITY = "priority"
    INSPIRATION = "inspiration"

    @property
    def symbol(self) -> str:
        """Symbole BuJo associé au signifiant."""
        if self is Signifier.PRIORITY:
            return "*"
        return "!"

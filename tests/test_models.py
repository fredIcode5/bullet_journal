"""Tests du modèle : énumérations, Entry et Task."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

import pytest

from bujo.exceptions import (
    EmptyNameError,
    InvalidDateError,
    InvalidTransitionError,
)
from bujo.models.entry import Entry
from bujo.models.enums import EntryType, Signifier, TaskState
from bujo.models.event import Event
from bujo.models.note import Note
from bujo.models.task import Task


class DummyEntry(Entry):
    """Sous-classe concrète minimale d'Entry, utilisée pour les tests."""

    @property
    def entry_type(self) -> EntryType:
        """Type fictif."""
        return EntryType.NOTE

    @property
    def symbol(self) -> str:
        """Symbole fictif."""
        return "?"


def test_entry_type_values() -> None:
    """Les types d'entrée ont les bonnes valeurs texte."""
    assert EntryType.TASK.value == "task"
    assert EntryType("note") is EntryType.NOTE


@pytest.mark.parametrize(
    ("state", "symbol"),
    [
        (TaskState.TODO, "•"),
        (TaskState.DONE, "×"),
        (TaskState.CANCELLED, "~"),
        (TaskState.MIGRATED, ">"),
        (TaskState.SCHEDULED, "<"),
    ],
)
def test_task_state_symbol(state: TaskState, symbol: str) -> None:
    """Chaque état de tâche a son symbole BuJo."""
    assert state.symbol == symbol


def test_signifier_symbol() -> None:
    """Chaque signifiant a son symbole BuJo."""
    assert Signifier.PRIORITY.symbol == "*"
    assert Signifier.INSPIRATION.symbol == "!"


def test_entry_is_abstract() -> None:
    """Entry ne peut pas être instanciée directement."""
    with pytest.raises(TypeError):
        Entry("x")  # type: ignore[abstract]


@pytest.mark.parametrize("name", ["", "   "])
def test_empty_name_rejected(name: str) -> None:
    """Un nom vide ou fait d'espaces lève EmptyNameError."""
    with pytest.raises(EmptyNameError):
        DummyEntry(name)


def test_entry_attributes() -> None:
    """Le constructeur remplit tous les attributs."""
    day = date(2026, 12, 20)
    entry = DummyEntry("  pain  ", "boulangerie", day)
    assert entry.name == "pain"
    assert entry.description == "boulangerie"
    assert entry.log_date == day
    assert isinstance(entry.created_at, datetime)
    assert len(entry.id) == 32


def test_entry_default_day_is_today() -> None:
    """Sans jour précisé, l'entrée appartient au log du jour."""
    assert DummyEntry("x").log_date == date.today()


def test_homonyms_have_distinct_ids() -> None:
    """Deux entrées de même nom ont des identifiants différents."""
    assert DummyEntry("pain").id != DummyEntry("pain").id


def test_id_is_read_only() -> None:
    """L'identifiant ne peut pas être modifié."""
    entry = DummyEntry("x")
    with pytest.raises(AttributeError):
        entry.id = "abc"  # type: ignore[misc]


def test_entry_str() -> None:
    """__str__ affiche le symbole puis le nom."""
    assert str(DummyEntry("pain")) == "? pain"


def test_rename_entry() -> None:
    """On peut renommer une entrée, mais pas avec un nom vide."""
    entry = DummyEntry("pain")
    entry.name = "  baguette  "
    assert entry.name == "baguette"
    with pytest.raises(EmptyNameError):
        entry.name = "   "
    assert entry.name == "baguette"


def test_signifiers() -> None:
    """Ajouter, tester et retirer des signifiants."""
    entry = DummyEntry("pain")
    assert entry.signifiers == frozenset()
    entry.add_signifier(Signifier.PRIORITY)
    entry.add_signifier(Signifier.PRIORITY)
    assert entry.has_signifier(Signifier.PRIORITY)
    assert entry.signifiers == frozenset({Signifier.PRIORITY})
    entry.remove_signifier(Signifier.PRIORITY)
    entry.remove_signifier(Signifier.PRIORITY)
    assert not entry.has_signifier(Signifier.PRIORITY)


def test_new_task_is_todo() -> None:
    """Une nouvelle tâche est à l'état TODO, avec le symbole •."""
    task = Task("pain")
    assert task.state is TaskState.TODO
    assert task.entry_type is EntryType.TASK
    assert str(task) == "• pain"


def test_task_state_is_read_only() -> None:
    """L'état d'une tâche ne peut pas être modifié directement."""
    task = Task("pain")
    with pytest.raises(AttributeError):
        task.state = TaskState.DONE  # type: ignore[misc]


def test_complete() -> None:
    """complete() fait passer la tâche à DONE."""
    task = Task("pain")
    task.complete()
    assert task.state is TaskState.DONE
    assert str(task) == "× pain"


def test_complete_twice_raises() -> None:
    """Terminer deux fois la même tâche lève une erreur."""
    task = Task("pain")
    task.complete()
    with pytest.raises(InvalidTransitionError):
        task.complete()
    assert task.state is TaskState.DONE


def test_cancel() -> None:
    """cancel() fait passer la tâche à CANCELLED."""
    task = Task("pain")
    task.cancel()
    assert task.state is TaskState.CANCELLED


def test_reopen_after_complete() -> None:
    """Une tâche terminée peut être rouverte."""
    task = Task("pain")
    task.complete()
    task.reopen()
    assert task.state is TaskState.TODO


def test_reopen_todo_raises() -> None:
    """Rouvrir une tâche déjà à faire lève une erreur."""
    with pytest.raises(InvalidTransitionError):
        Task("pain").reopen()


def test_cancel_done_raises() -> None:
    """Abandonner une tâche terminée lève une erreur."""
    task = Task("pain")
    task.complete()
    with pytest.raises(InvalidTransitionError):
        task.cancel()


def test_note() -> None:
    """Une note a le type NOTE et le symbole –."""
    note = Note("Idée de cadeau")
    assert note.entry_type is EntryType.NOTE
    assert str(note) == "– Idée de cadeau"


def test_event() -> None:
    """Un événement garde sa date et son heure."""
    event = Event("Dentiste", date(2026, 12, 20), time(14, 30))
    assert event.entry_type is EntryType.EVENT
    assert event.event_date == date(2026, 12, 20)
    assert event.event_time == time(14, 30)
    assert str(event) == "○ Dentiste"


def test_event_without_time() -> None:
    """L'heure d'un événement est facultative."""
    assert Event("Noël", date(2026, 12, 25)).event_time is None


def test_event_invalid_date() -> None:
    """Une date qui n'est pas un objet date lève InvalidDateError."""
    with pytest.raises(InvalidDateError):
        Event("Dentiste", "20/12/2026")  # type: ignore[arg-type]


def test_event_empty_name() -> None:
    """Un événement sans nom lève EmptyNameError."""
    with pytest.raises(EmptyNameError):
        Event("  ", date(2026, 12, 20))


def test_public_imports() -> None:
    """Tout le modèle est importable depuis bujo.models."""
    import bujo.models

    for name in bujo.models.__all__:
        assert hasattr(bujo.models, name)


def test_migrate() -> None:
    """La migration crée une nouvelle tâche liée à l'ancienne."""
    tomorrow = date.today() + timedelta(days=1)
    old = Task("pain", "boulangerie")
    old.add_signifier(Signifier.PRIORITY)
    new = old.migrate(tomorrow)
    assert old.state is TaskState.MIGRATED
    assert str(old) == "> pain"
    assert new.state is TaskState.TODO
    assert new.log_date == tomorrow
    assert new.id != old.id
    assert new.name == "pain"
    assert new.description == "boulangerie"
    assert new.has_signifier(Signifier.PRIORITY)
    assert old.migrated_to == new.id
    assert new.migrated_from == old.id


def test_schedule() -> None:
    """La planification passe l'ancienne tâche à SCHEDULED."""
    next_month = date.today() + timedelta(days=31)
    old = Task("vacances")
    new = old.schedule(next_month)
    assert old.state is TaskState.SCHEDULED
    assert new.log_date == next_month


def test_migrate_done_task_raises() -> None:
    """On ne peut pas migrer une tâche terminée."""
    task = Task("pain")
    task.complete()
    with pytest.raises(InvalidTransitionError):
        task.migrate(date.today() + timedelta(days=1))


def test_migrate_to_past_raises() -> None:
    """Migrer vers le passé lève InvalidDateError, la tâche reste intacte."""
    task = Task("pain")
    with pytest.raises(InvalidDateError):
        task.migrate(date.today() - timedelta(days=1))
    assert task.state is TaskState.TODO
    assert task.migrated_to is None


def test_migrate_invalid_date_raises() -> None:
    """Une date cible qui n'est pas une date lève InvalidDateError."""
    with pytest.raises(InvalidDateError):
        Task("pain").migrate("demain")  # type: ignore[arg-type]


def test_migrated_task_is_final() -> None:
    """Une tâche migrée ne peut plus changer d'état."""
    task = Task("pain")
    task.migrate(date.today() + timedelta(days=1))
    with pytest.raises(InvalidTransitionError):
        task.reopen()

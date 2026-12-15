"""Tests du Journal, niveau 1 : ajouter, terminer, supprimer, lister."""
from __future__ import annotations

import logging
from datetime import date, time, timedelta

import pytest

from bujo.exceptions import (
    EmptyNameError,
    EntryNotFoundError,
    InvalidTransitionError,
    NotATaskError,
)
from bujo.journal import Journal
from bujo.models import Event, Note, Task, TaskState


@pytest.fixture
def journal() -> Journal:
    """Un journal vide."""
    return Journal()


def test_new_journal_is_empty(journal: Journal) -> None:
    """Un journal neuf ne contient rien."""
    assert len(journal) == 0
    assert journal.pending_tasks() == []


def test_add_task_today(journal: Journal) -> None:
    """Sans jour précisé, la tâche va dans le journal du jour."""
    task = journal.add_task("Acheter du pain", "boulangerie")
    assert isinstance(task, Task)
    assert task.name == "Acheter du pain"
    assert task.description == "boulangerie"
    assert task.log_date == date.today()
    assert task.id in journal
    assert journal.get(task.id) is task


def test_add_task_other_day(journal: Journal, day: date) -> None:
    """On peut ajouter une tâche à un autre jour."""
    task = journal.add_task("Rendre le projet", day=day)
    assert task.log_date == day


def test_add_event_and_note(journal: Journal, day: date) -> None:
    """On peut ajouter un événement et une note."""
    event = journal.add_event("Dentiste", day, time(14, 30), day=day)
    note = journal.add_note("Idée de cadeau", day=day)
    assert isinstance(event, Event)
    assert event.event_time == time(14, 30)
    assert isinstance(note, Note)
    assert len(journal) == 2


def test_add_task_empty_name(journal: Journal) -> None:
    """Un nom vide est refusé et rien n'est ajouté."""
    with pytest.raises(EmptyNameError):
        journal.add_task("   ")
    assert len(journal) == 0


def test_get_unknown_id(journal: Journal) -> None:
    """Un id inconnu lève EntryNotFoundError."""
    with pytest.raises(EntryNotFoundError):
        journal.get("id-inconnu")


def test_complete_task(journal: Journal) -> None:
    """complete_task termine la tâche."""
    task = journal.add_task("pain")
    journal.complete_task(task.id)
    assert task.state is TaskState.DONE


def test_cancel_and_reopen_task(journal: Journal) -> None:
    """cancel_task abandonne la tâche, reopen_task la remet à faire."""
    task = journal.add_task("pain")
    journal.cancel_task(task.id)
    assert task.state is TaskState.CANCELLED
    journal.reopen_task(task.id)
    assert task.state is TaskState.TODO


def test_complete_task_twice(journal: Journal) -> None:
    """Terminer deux fois la même tâche lève InvalidTransitionError."""
    task = journal.add_task("pain")
    journal.complete_task(task.id)
    with pytest.raises(InvalidTransitionError):
        journal.complete_task(task.id)


def test_complete_a_note(journal: Journal) -> None:
    """Terminer une note lève NotATaskError."""
    note = journal.add_note("Idée")
    with pytest.raises(NotATaskError):
        journal.complete_task(note.id)


def test_complete_unknown_task(journal: Journal) -> None:
    """Terminer une tâche inconnue lève EntryNotFoundError."""
    with pytest.raises(EntryNotFoundError):
        journal.complete_task("id-inconnu")


def test_delete_entry(journal: Journal) -> None:
    """Supprimer une entrée la retire du journal et la renvoie."""
    task = journal.add_task("pain")
    other = journal.add_task("lait")
    assert journal.delete_entry(task.id) is task
    assert task.id not in journal
    assert len(journal) == 1
    assert journal.pending_tasks() == [other]
    with pytest.raises(EntryNotFoundError):
        journal.get(task.id)


def test_delete_unknown_entry(journal: Journal) -> None:
    """Supprimer un id inconnu lève EntryNotFoundError."""
    with pytest.raises(EntryNotFoundError):
        journal.delete_entry("id-inconnu")


def test_pending_tasks(journal: Journal) -> None:
    """pending_tasks exclut les tâches terminées, abandonnées et les notes."""
    today = date.today()
    yesterday = today - timedelta(days=1)
    todo_today = journal.add_task("pain", day=today)
    todo_yesterday = journal.add_task("lait", day=yesterday)
    done = journal.add_task("loyer", day=today)
    cancelled = journal.add_task("sport", day=today)
    journal.add_note("Idée", day=today)
    journal.complete_task(done.id)
    journal.cancel_task(cancelled.id)
    assert journal.pending_tasks() == [todo_yesterday, todo_today]


def test_actions_are_logged(
    journal: Journal, caplog: pytest.LogCaptureFixture
) -> None:
    """Les ajouts sont journalisés en INFO, les refus en WARNING."""
    with caplog.at_level(logging.INFO, logger="bujo"):
        journal.add_task("pain")
        with pytest.raises(EntryNotFoundError):
            journal.get("id-inconnu")
    levels = [record.levelname for record in caplog.records]
    assert "INFO" in levels
    assert "WARNING" in levels

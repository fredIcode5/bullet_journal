"""Tests de la sérialisation des entrées : to_dict() et from_dict()."""
from __future__ import annotations

import json
from datetime import date, time

import pytest

from bujo.exceptions import EmptyNameError
from bujo.models import Entry, Event, Note, Signifier, Task, TaskState


def test_task_to_dict(priority_task: Task) -> None:
    """to_dict écrit les dates en ISO et les énumérations en texte."""
    data = priority_task.to_dict()
    assert data["type"] == "task"
    assert data["name"] == "Rendre le projet"
    assert data["log_date"] == "2026-12-20"
    assert data["state"] == "todo"
    assert data["signifiers"] == ["priority"]
    json.dumps(data)  # le dictionnaire doit être écrivable en JSON


def test_task_round_trip(done_task: Task) -> None:
    """Une tâche relue est identique à l'originale."""
    done_task.add_signifier(Signifier.INSPIRATION)
    copy = Entry.from_dict(done_task.to_dict())
    assert isinstance(copy, Task)
    assert copy.id == done_task.id
    assert copy.name == done_task.name
    assert copy.description == done_task.description
    assert copy.created_at == done_task.created_at
    assert copy.log_date == done_task.log_date
    assert copy.state is TaskState.DONE
    assert copy.signifiers == done_task.signifiers


def test_migrated_task_round_trip(task: Task, tomorrow: date) -> None:
    """Les liens de migration sont conservés."""
    new = task.migrate(tomorrow)
    old_copy = Entry.from_dict(task.to_dict())
    new_copy = Entry.from_dict(new.to_dict())
    assert isinstance(old_copy, Task) and isinstance(new_copy, Task)
    assert old_copy.state is TaskState.MIGRATED
    assert old_copy.migrated_to == new.id
    assert new_copy.migrated_from == task.id


def test_event_round_trip(event: Event) -> None:
    """Un événement relu garde sa date et son heure."""
    copy = Entry.from_dict(event.to_dict())
    assert isinstance(copy, Event)
    assert copy.id == event.id
    assert copy.event_date == event.event_date
    assert copy.event_time == time(14, 30)


def test_event_without_time_round_trip() -> None:
    """Un événement sans heure reste sans heure."""
    event = Event("Noël", date(2026, 12, 25))
    assert event.to_dict()["event_time"] is None
    copy = Entry.from_dict(event.to_dict())
    assert isinstance(copy, Event)
    assert copy.event_time is None


def test_note_round_trip(note: Note) -> None:
    """Une note relue est identique à l'originale."""
    copy = Entry.from_dict(note.to_dict())
    assert isinstance(copy, Note)
    assert copy.id == note.id
    assert str(copy) == str(note)


def test_from_dict_unknown_type() -> None:
    """Un type inconnu lève ValueError."""
    data = Note("x").to_dict()
    data["type"] = "dragon"
    with pytest.raises(ValueError):
        Entry.from_dict(data)


def test_from_dict_missing_key() -> None:
    """Une clé obligatoire manquante lève KeyError."""
    data = Task("x").to_dict()
    del data["name"]
    with pytest.raises(KeyError):
        Entry.from_dict(data)


def test_from_dict_empty_name() -> None:
    """Un nom vide est refusé, comme à la création."""
    data = Task("x").to_dict()
    data["name"] = "   "
    with pytest.raises(EmptyNameError):
        Entry.from_dict(data)


def test_from_dict_bad_date() -> None:
    """Une date mal écrite lève ValueError."""
    data = Task("x").to_dict()
    data["log_date"] = "20/12/2026"
    with pytest.raises(ValueError):
        Entry.from_dict(data)


def test_from_dict_bad_state() -> None:
    """Un état de tâche inconnu lève ValueError."""
    data = Task("x").to_dict()
    data["state"] = "perdu"
    with pytest.raises(ValueError):
        Entry.from_dict(data)


def test_from_dict_empty_id() -> None:
    """Un identifiant vide lève ValueError."""
    data = Task("x").to_dict()
    data["id"] = ""
    with pytest.raises(ValueError):
        Entry.from_dict(data)

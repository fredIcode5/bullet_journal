"""Tests des pages du journal : Log, DailyLog, MonthlyLog, FutureLog et
Collection."""
from __future__ import annotations

from datetime import date

import pytest

from bujo.exceptions import EmptyNameError, InvalidDateError
from bujo.journal import Collection, DailyLog, FutureLog, Log, MonthlyLog
from bujo.models import Event, Note, Task


def test_log_is_abstract() -> None:
    """Log ne peut pas être instanciée directement."""
    with pytest.raises(TypeError):
        Log()  # type: ignore[abstract]


def test_daily_log_title() -> None:
    """Le titre d'un Daily Log est écrit en français."""
    assert DailyLog(date(2026, 12, 15)).title == "Mardi 15 décembre 2026"
    assert DailyLog(date(2026, 3, 1)).title == "Dimanche 1 mars 2026"


def test_daily_log_invalid_day() -> None:
    """Un jour qui n'est pas une date lève InvalidDateError."""
    with pytest.raises(InvalidDateError):
        DailyLog("15/12/2026")  # type: ignore[arg-type]


def test_monthly_log_title() -> None:
    """Le titre d'un Monthly Log donne le mois et l'année."""
    log = MonthlyLog(2026, 12)
    assert log.year == 2026
    assert log.month == 12
    assert log.title == "Décembre 2026"


@pytest.mark.parametrize("month", [0, 13])
def test_monthly_log_invalid_month(month: int) -> None:
    """Un mois hors de 1..12 lève InvalidDateError."""
    with pytest.raises(InvalidDateError):
        MonthlyLog(2026, month)


def test_empty_log(day: date) -> None:
    """Une page neuve est vide."""
    log = DailyLog(day)
    assert log.day == day
    assert len(log) == 0
    assert log.entries == []
    assert log.tasks() == []


def test_log_contents(
    day: date, task: Task, done_task: Task, event: Event, note: Note
) -> None:
    """La page sait lister ses entrées, ses tâches et ses tâches ouvertes."""
    log = DailyLog(day)
    for entry in (task, done_task, event, note):
        log._add(entry)
    assert len(log) == 4
    assert log.entries == [task, done_task, event, note]
    assert log.tasks() == [task, done_task]
    assert log.open_tasks() == [task]
    assert task.id in log
    assert "id-inconnu" not in log
    assert list(log) == [task, done_task, event, note]


def test_entries_is_a_copy(day: date, task: Task) -> None:
    """Modifier la liste renvoyée ne modifie pas la page."""
    log = DailyLog(day)
    log._add(task)
    log.entries.clear()
    assert len(log) == 1


def test_remove_entry(day: date, task: Task, note: Note) -> None:
    """Retirer une entrée la renvoie et l'enlève de la page."""
    log = DailyLog(day)
    log._add(task)
    log._add(note)
    assert log._remove(task.id) is task
    assert task.id not in log
    assert log.entries == [note]


# ----------------------------------------------------------------------
# Niveau 3 : Future Log et collections
# ----------------------------------------------------------------------


def test_future_log_tasks_by_month(note: Note) -> None:
    """Le Future Log trie ses tâches par mois, sans compter les notes."""
    log = FutureLog()
    march = Task("Déclarer les impôts", log_date=date(2099, 3, 1))
    april = Task("Réviser la voiture", log_date=date(2099, 4, 1))
    january = Task("Vœux", log_date=date(2100, 1, 1))
    for entry in (april, january, march, note):
        log._add(entry)
    assert log.title == "Future Log"
    assert log.tasks_for(2099, 3) == [march]
    assert log.tasks_for(2099, 5) == []
    assert log.months() == [(2099, 3), (2099, 4), (2100, 1)]


@pytest.mark.parametrize("month", [0, 13])
def test_future_log_invalid_month(month: int) -> None:
    """Un mois hors de 1..12 lève InvalidDateError."""
    with pytest.raises(InvalidDateError):
        FutureLog().tasks_for(2099, month)


def test_collection(task: Task, note: Note) -> None:
    """Une collection a un nom, qui sert de titre, et contient des entrées."""
    books = Collection("  Livres à lire ")
    books._add(task)
    books._add(note)
    assert books.name == "Livres à lire"
    assert books.title == "Livres à lire"
    assert books.entries == [task, note]


@pytest.mark.parametrize("name", ["", "   ", None])
def test_collection_empty_name(name: object) -> None:
    """Un nom vide ou qui n'est pas un texte lève EmptyNameError."""
    with pytest.raises(EmptyNameError):
        Collection(name)  # type: ignore[arg-type]

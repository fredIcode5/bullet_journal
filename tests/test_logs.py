"""Tests des pages du journal : Log, DailyLog et MonthlyLog."""
from __future__ import annotations

from datetime import date

import pytest

from bujo.exceptions import InvalidDateError
from bujo.journal import DailyLog, Log, MonthlyLog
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

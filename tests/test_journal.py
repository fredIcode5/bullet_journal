"""Tests du Journal, niveau 1 : ajouter, terminer, supprimer, lister."""
from __future__ import annotations

import logging
from datetime import date, time, timedelta

import pytest

from bujo.exceptions import (
    EmptyNameError,
    EntryNotFoundError,
    InvalidDateError,
    InvalidTransitionError,
    NotATaskError,
)
from bujo.journal import Journal
from bujo.journal.journal import next_month_of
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


# ----------------------------------------------------------------------
# Niveau 2 : pages du jour et du mois
# ----------------------------------------------------------------------


def test_daily_log_existing_page(journal: Journal, day: date) -> None:
    """daily_log renvoie la page qui contient les entrées du jour."""
    task = journal.add_task("pain", day=day)
    page = journal.daily_log(day)
    assert page.day == day
    assert page.entries == [task]


def test_daily_log_today_is_created(journal: Journal) -> None:
    """Sans jour précisé, daily_log renvoie la page du jour, vide au départ."""
    page = journal.daily_log()
    assert page.day == date.today()
    assert len(page) == 0
    assert journal.daily_log() is page


def test_daily_logs_of_month(journal: Journal) -> None:
    """daily_logs renvoie les pages du mois, dans l'ordre des jours."""
    journal.add_task("b", day=date(2026, 12, 20))
    journal.add_task("a", day=date(2026, 12, 1))
    journal.add_task("autre mois", day=date(2027, 1, 1))
    days = [page.day for page in journal.daily_logs(2026, 12)]
    assert days == [date(2026, 12, 1), date(2026, 12, 20)]


def test_monthly_log(journal: Journal) -> None:
    """La page du mois regroupe les entrées de tous les jours du mois."""
    first = journal.add_task("début", day=date(2026, 12, 1))
    last = journal.add_note("fin", day=date(2026, 12, 31))
    journal.add_task("janvier", day=date(2027, 1, 1))
    log = journal.monthly_log(2026, 12)
    assert log.title == "Décembre 2026"
    assert log.entries == [first, last]


@pytest.mark.parametrize("month", [0, 13])
def test_invalid_month(journal: Journal, month: int) -> None:
    """Un mois hors de 1..12 lève InvalidDateError."""
    with pytest.raises(InvalidDateError):
        journal.daily_logs(2026, month)
    with pytest.raises(InvalidDateError):
        journal.monthly_log(2026, month)
    with pytest.raises(InvalidDateError):
        journal.migrate_month(2026, month)


@pytest.mark.parametrize(
    ("year", "month", "expected"),
    [(2026, 1, (2026, 2)), (2026, 11, (2026, 12)), (2026, 12, (2027, 1))],
)
def test_next_month_of(
    year: int, month: int, expected: tuple[int, int]
) -> None:
    """Le mois suivant de décembre est janvier de l'année suivante."""
    assert next_month_of(year, month) == expected


# ----------------------------------------------------------------------
# Niveau 2 : migrations
# ----------------------------------------------------------------------


def test_migrate_task(journal: Journal, tomorrow: date) -> None:
    """migrate_task range la nouvelle tâche dans la page du jour cible."""
    old = journal.add_task("pain")
    new = journal.migrate_task(old.id, tomorrow)
    assert old.state is TaskState.MIGRATED
    assert new.log_date == tomorrow
    assert journal.get(new.id) is new
    assert new in journal.daily_log(tomorrow).entries
    assert journal.pending_tasks() == [new]


def test_migrate_task_errors(journal: Journal, tomorrow: date) -> None:
    """Migrer une note, une tâche terminée ou vers le passé est refusé."""
    note = journal.add_note("Idée")
    done = journal.add_task("loyer")
    journal.complete_task(done.id)
    todo = journal.add_task("pain")
    with pytest.raises(NotATaskError):
        journal.migrate_task(note.id, tomorrow)
    with pytest.raises(InvalidTransitionError):
        journal.migrate_task(done.id, tomorrow)
    with pytest.raises(InvalidDateError):
        journal.migrate_task(todo.id, date.today() - timedelta(days=1))
    assert len(journal) == 3


def test_migrate_day(journal: Journal, tomorrow: date) -> None:
    """migrate_day migre seulement les tâches à faire du jour."""
    today = date.today()
    pain = journal.add_task("pain", day=today)
    lait = journal.add_task("lait", day=today)
    done = journal.add_task("loyer", day=today)
    journal.complete_task(done.id)
    journal.add_note("Idée", day=today)
    new_tasks = journal.migrate_day(today, tomorrow)
    assert [t.name for t in new_tasks] == ["pain", "lait"]
    assert pain.state is TaskState.MIGRATED
    assert lait.state is TaskState.MIGRATED
    assert done.state is TaskState.DONE
    assert journal.daily_log(today).open_tasks() == []
    assert journal.daily_log(tomorrow).open_tasks() == new_tasks


def test_migrate_day_to_same_day(journal: Journal) -> None:
    """Migrer un jour vers lui-même ne boucle pas à l'infini."""
    today = date.today()
    journal.add_task("pain", day=today)
    new_tasks = journal.migrate_day(today, today)
    assert len(new_tasks) == 1
    assert journal.daily_log(today).open_tasks() == new_tasks


def test_migrate_day_empty(journal: Journal, tomorrow: date) -> None:
    """Migrer un jour sans page ne fait rien."""
    assert journal.migrate_day(date(2026, 1, 1), tomorrow) == []


def test_migrate_day_to_past(journal: Journal) -> None:
    """Migrer vers le passé est refusé et aucune tâche n'est touchée."""
    today = date.today()
    task = journal.add_task("pain", day=today)
    with pytest.raises(InvalidDateError):
        journal.migrate_day(today, today - timedelta(days=1))
    assert task.state is TaskState.TODO


def test_migrate_month_december_to_january(journal: Journal) -> None:
    """Les tâches de décembre partent au 1er janvier de l'année suivante."""
    first = journal.add_task("début", day=date(2099, 12, 1))
    last = journal.add_task("fin", day=date(2099, 12, 31))
    done = journal.add_task("fait", day=date(2099, 12, 15))
    journal.complete_task(done.id)
    new_tasks = journal.migrate_month(2099, 12)
    assert [t.name for t in new_tasks] == ["début", "fin"]
    assert all(t.log_date == date(2100, 1, 1) for t in new_tasks)
    assert first.state is TaskState.MIGRATED
    assert last.state is TaskState.MIGRATED
    assert done.state is TaskState.DONE


def test_migrate_past_month_goes_to_today(journal: Journal) -> None:
    """Pour un mois déjà passé, les tâches sont recopiées à aujourd'hui."""
    journal.add_task("vieille tâche", day=date(2020, 5, 10))
    new_tasks = journal.migrate_month(2020, 5)
    assert [t.log_date for t in new_tasks] == [date.today()]

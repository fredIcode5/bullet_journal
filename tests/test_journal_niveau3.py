"""Tests du Journal, niveau 3 : Future Log, collections et index."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from bujo.exceptions import (
    CollectionNotFoundError,
    DuplicateCollectionError,
    EmptyNameError,
    EntryNotFoundError,
    InvalidDateError,
    InvalidTransitionError,
    NotATaskError,
    ValidationError,
)
from bujo.journal import Collection, Journal
from bujo.models import Signifier, TaskState


@pytest.fixture
def journal() -> Journal:
    """Un journal vide."""
    return Journal()


# ----------------------------------------------------------------------
# Future Log : planifier
# ----------------------------------------------------------------------


def test_new_future_log_is_empty(journal: Journal) -> None:
    """Le Future Log d'un journal neuf existe et il est vide."""
    assert journal.future_log.title == "Future Log"
    assert len(journal.future_log) == 0
    assert journal.future_log is journal.future_log


def test_schedule_task(journal: Journal) -> None:
    """La tâche planifiée part au Future Log, datée du 1er du mois."""
    old = journal.add_task("Déclarer les impôts", "en ligne")
    old.add_signifier(Signifier.PRIORITY)
    new = journal.schedule_task(old.id, 2099, 4)
    assert old.state is TaskState.SCHEDULED
    assert old.symbol == "<"
    assert new.state is TaskState.TODO
    assert new.log_date == date(2099, 4, 1)
    assert new.migrated_from == old.id
    assert new.has_signifier(Signifier.PRIORITY)
    assert journal.future_log.entries == [new]
    assert journal.get(new.id) is new
    assert len(journal) == 2


def test_scheduled_task_is_not_pending(journal: Journal) -> None:
    """Une tâche planifiée n'est pas « à faire » tant qu'elle n'est pas
    ramenée dans le journal."""
    task = journal.add_task("Réviser la voiture")
    journal.schedule_task(task.id, 2099, 4)
    assert journal.pending_tasks() == []


def test_schedule_december_to_january(journal: Journal) -> None:
    """Une tâche de décembre peut être planifiée en janvier de l'année
    suivante."""
    task = journal.add_task("Vœux", day=date(2099, 12, 31))
    new = journal.schedule_task(task.id, 2100, 1)
    assert new.log_date == date(2100, 1, 1)
    assert journal.future_log.months() == [(2100, 1)]


def test_schedule_current_or_past_month_is_refused(journal: Journal) -> None:
    """Le mois en cours et les mois passés sont refusés ; la tâche reste à
    faire."""
    task = journal.add_task("pain")
    today = date.today()
    last_month = today.replace(day=1) - timedelta(days=1)
    with pytest.raises(InvalidDateError):
        journal.schedule_task(task.id, today.year, today.month)
    with pytest.raises(InvalidDateError):
        journal.schedule_task(task.id, last_month.year, last_month.month)
    assert task.state is TaskState.TODO
    assert len(journal.future_log) == 0


@pytest.mark.parametrize(
    ("year", "month"), [(2099, 0), (2099, 13), (10000, 1), ("2099", 4)]
)
def test_schedule_invalid_month(journal: Journal, year: object,
                                month: int) -> None:
    """Un mois ou une année impossibles lèvent InvalidDateError."""
    task = journal.add_task("pain")
    with pytest.raises(InvalidDateError):
        journal.schedule_task(task.id, year, month)  # type: ignore[arg-type]
    assert task.state is TaskState.TODO


def test_schedule_errors(journal: Journal) -> None:
    """Planifier une note, une tâche terminée ou un id inconnu est refusé."""
    note = journal.add_note("Idée")
    done = journal.add_task("loyer")
    journal.complete_task(done.id)
    with pytest.raises(NotATaskError):
        journal.schedule_task(note.id, 2099, 4)
    with pytest.raises(InvalidTransitionError):
        journal.schedule_task(done.id, 2099, 4)
    with pytest.raises(EntryNotFoundError):
        journal.schedule_task("id-inconnu", 2099, 4)
    assert len(journal.future_log) == 0


def test_actions_on_a_scheduled_task(journal: Journal) -> None:
    """Une tâche du Future Log se termine et se supprime comme les autres."""
    first = journal.schedule_task(journal.add_task("a").id, 2099, 4)
    second = journal.schedule_task(journal.add_task("b").id, 2099, 4)
    journal.complete_task(first.id)
    assert first.state is TaskState.DONE
    journal.delete_entry(second.id)
    assert journal.future_log.entries == [first]


# ----------------------------------------------------------------------
# Future Log : ramener les tâches d'un mois
# ----------------------------------------------------------------------


def test_pull_future_tasks(journal: Journal) -> None:
    """Les tâches du mois quittent le Future Log pour le 1er du mois."""
    april = journal.schedule_task(journal.add_task("avril").id, 2099, 4)
    may = journal.schedule_task(journal.add_task("mai").id, 2099, 5)
    pulled = journal.pull_future_tasks(2099, 4)
    assert pulled == [april]
    assert journal.future_log.entries == [may]
    assert journal.daily_log(date(2099, 4, 1)).entries == [april]
    assert journal.monthly_log(2099, 4).entries == [april]
    assert april in journal.pending_tasks()
    assert journal.get(april.id) is april


def test_pull_january_after_december(journal: Journal) -> None:
    """Ramener janvier fonctionne après un passage d'année."""
    task = journal.add_task("Vœux", day=date(2099, 12, 31))
    new = journal.schedule_task(task.id, 2100, 1)
    assert journal.pull_future_tasks(2100, 1) == [new]
    assert journal.daily_logs(2100, 1)[0].day == date(2100, 1, 1)


def test_pull_empty_month(journal: Journal) -> None:
    """Ramener un mois sans tâche planifiée ne fait rien."""
    assert journal.pull_future_tasks(2099, 4) == []
    assert len(journal) == 0


@pytest.mark.parametrize("month", [0, 13])
def test_pull_invalid_month(journal: Journal, month: int) -> None:
    """Un mois hors de 1..12 lève InvalidDateError."""
    with pytest.raises(InvalidDateError):
        journal.pull_future_tasks(2099, month)


# ----------------------------------------------------------------------
# Collections
# ----------------------------------------------------------------------


def test_create_and_get_collection(journal: Journal) -> None:
    """On crée une collection, puis on la retrouve par son nom."""
    books = journal.create_collection("Livres à lire")
    assert isinstance(books, Collection)
    assert journal.get_collection("Livres à lire") is books
    assert journal.get_collection("  Livres à lire  ") is books
    assert journal.collections == [books]


def test_duplicate_collection(journal: Journal) -> None:
    """Deux collections ne peuvent pas porter le même nom."""
    journal.create_collection("Livres à lire")
    with pytest.raises(DuplicateCollectionError):
        journal.create_collection(" Livres à lire")
    assert len(journal.collections) == 1


def test_collection_empty_name(journal: Journal) -> None:
    """Un nom de collection vide lève EmptyNameError."""
    with pytest.raises(EmptyNameError):
        journal.create_collection("  ")


def test_unknown_collection(journal: Journal) -> None:
    """Chercher, supprimer ou remplir une collection inconnue est refusé."""
    note = journal.add_note("Dune")
    with pytest.raises(CollectionNotFoundError):
        journal.get_collection("Films")
    with pytest.raises(CollectionNotFoundError):
        journal.delete_collection("Films")
    with pytest.raises(CollectionNotFoundError):
        journal.add_to_collection("Films", note)


def test_add_to_collection(journal: Journal) -> None:
    """Une entrée rangée dans une collection est le même objet."""
    note = journal.add_note("Dune")
    task = journal.add_task("Lire Fondation")
    journal.create_collection("Livres à lire")
    journal.add_to_collection("Livres à lire", note)
    journal.add_to_collection("Livres à lire", task)
    books = journal.get_collection("Livres à lire")
    assert books.entries == [note, task]
    journal.complete_task(task.id)
    assert books.entries[1].state is TaskState.DONE


def test_add_something_else_to_collection(journal: Journal) -> None:
    """Seule une entrée peut être rangée dans une collection."""
    journal.create_collection("Livres à lire")
    with pytest.raises(ValidationError):
        journal.add_to_collection("Livres à lire", "Dune")  # type: ignore


def test_delete_collection_keeps_entries(journal: Journal) -> None:
    """Supprimer une collection ne supprime pas les entrées du journal."""
    note = journal.add_note("Dune")
    books = journal.create_collection("Livres à lire")
    journal.add_to_collection("Livres à lire", note)
    assert journal.delete_collection("Livres à lire") is books
    assert journal.collections == []
    assert journal.get(note.id) is note


def test_delete_entry_removes_it_from_collections(journal: Journal) -> None:
    """Une entrée supprimée du journal disparaît aussi des collections."""
    note = journal.add_note("Dune")
    other = journal.add_note("Fondation")
    journal.create_collection("Livres à lire")
    journal.create_collection("Science-fiction")
    journal.add_to_collection("Livres à lire", note)
    journal.add_to_collection("Livres à lire", other)
    journal.add_to_collection("Science-fiction", note)
    journal.delete_entry(note.id)
    assert journal.get_collection("Livres à lire").entries == [other]
    assert journal.get_collection("Science-fiction").entries == []


# ----------------------------------------------------------------------
# Index
# ----------------------------------------------------------------------


def test_index_of_new_journal(journal: Journal) -> None:
    """Un journal neuf a seulement un Future Log vide."""
    assert journal.index() == [("Future Log", 0)]


def test_index(journal: Journal) -> None:
    """L'index donne le titre et le nombre d'entrées de chaque page."""
    journal.add_task("b", day=date(2026, 12, 15))
    journal.add_note("c", day=date(2026, 12, 15))
    note = journal.add_note("a", day=date(2026, 12, 1))
    journal.schedule_task(journal.add_task("plus tard").id, 2099, 4)
    journal.create_collection("Livres à lire")
    journal.add_to_collection("Livres à lire", note)
    journal.create_collection("Films")
    assert journal.index() == [
        ("Future Log", 1),
        ("Mardi 1 décembre 2026", 1),
        ("Mardi 15 décembre 2026", 2),
        (journal.daily_log().title, 1),
        ("Livres à lire", 1),
        ("Films", 0),
    ]

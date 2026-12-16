"""Tests de la recherche multicritère : search(journal, ...)."""
from __future__ import annotations

from datetime import date, datetime, time

import pytest

from bujo.exceptions import InvalidDateError, ValidationError
from bujo.journal import Journal, search
from bujo.models import EntryType, Signifier, Task, TaskState


@pytest.fixture
def journal() -> Journal:
    """Un journal de décembre 2026 avec des entrées variées.

    - 1er : tâche « Acheter du PAIN », à faire, prioritaire (*) ;
    - 1er : tâche « Payer le loyer », terminée ;
    - 15 : événement « Réunion d'équipe » ;
    - 20 : note « Recette du pain », inspiration (!) ;
    - 31 : tâche « Préparer le réveillon », à faire.
    """
    journal = Journal()
    bread = journal.add_task("Acheter du PAIN", "boulangerie",
                             day=date(2026, 12, 1))
    bread.add_signifier(Signifier.PRIORITY)
    rent = journal.add_task("Payer le loyer", day=date(2026, 12, 1))
    journal.complete_task(rent.id)
    journal.add_event("Réunion d'équipe", date(2026, 12, 15), time(10, 0),
                      "salle B", day=date(2026, 12, 15))
    recipe = journal.add_note("Recette du pain", "levain",
                              day=date(2026, 12, 20))
    recipe.add_signifier(Signifier.INSPIRATION)
    journal.add_task("Préparer le réveillon", day=date(2026, 12, 31))
    return journal


def names(entries: list) -> list[str]:
    """Noms des entrées trouvées, dans l'ordre."""
    return [entry.name for entry in entries]


def test_no_criterion_returns_everything(journal: Journal) -> None:
    """Sans critère, la recherche renvoie toutes les entrées."""
    assert len(search(journal)) == len(journal) == 5


def test_by_entry_type(journal: Journal) -> None:
    """Critère entry_type : garde un seul type d'entrée."""
    assert names(search(journal, entry_type=EntryType.EVENT)) == [
        "Réunion d'équipe",
    ]
    assert len(search(journal, entry_type=EntryType.TASK)) == 3


def test_by_state(journal: Journal) -> None:
    """Critère state : garde les tâches dans cet état, jamais les notes."""
    assert names(search(journal, state=TaskState.DONE)) == ["Payer le loyer"]
    assert names(search(journal, state=TaskState.TODO)) == [
        "Acheter du PAIN", "Préparer le réveillon",
    ]


def test_by_signifier(journal: Journal) -> None:
    """Critère signifier : garde les entrées qui portent ce signifiant."""
    assert names(search(journal, signifier=Signifier.INSPIRATION)) == [
        "Recette du pain",
    ]


def test_by_start(journal: Journal) -> None:
    """Critère start : le jour donné est compris."""
    assert names(search(journal, start=date(2026, 12, 20))) == [
        "Recette du pain", "Préparer le réveillon",
    ]


def test_by_end(journal: Journal) -> None:
    """Critère end : le jour donné est compris."""
    assert names(search(journal, end=date(2026, 12, 1))) == [
        "Acheter du PAIN", "Payer le loyer",
    ]


def test_last_day_of_month(journal: Journal) -> None:
    """Une période qui finit le 31 garde les entrées du 31."""
    found = search(journal, start=date(2026, 12, 31), end=date(2026, 12, 31))
    assert names(found) == ["Préparer le réveillon"]


def test_by_keyword_ignores_case(journal: Journal) -> None:
    """Critère keyword : nom ou description, sans tenir compte de la casse."""
    assert names(search(journal, keyword="pain")) == [
        "Acheter du PAIN", "Recette du pain",
    ]
    assert names(search(journal, keyword="LEVAIN")) == ["Recette du pain"]
    assert search(journal, keyword="piscine") == []


def test_combined_criteria(journal: Journal) -> None:
    """Les critères se combinent : tous doivent être vrais."""
    found = search(
        journal,
        entry_type=EntryType.TASK,
        state=TaskState.TODO,
        keyword="pain",
        start=date(2026, 12, 1),
        end=date(2026, 12, 15),
    )
    assert names(found) == ["Acheter du PAIN"]
    assert search(journal, keyword="pain", signifier=Signifier.PRIORITY,
                  entry_type=EntryType.NOTE) == []


def test_search_includes_future_log_and_collections(journal: Journal) -> None:
    """La recherche voit aussi le Future Log et les collections, sans
    doublon."""
    task = journal.add_task("Déclarer les impôts")
    planned = journal.schedule_task(task.id, 2099, 4)
    journal.create_collection("Livres à lire")
    book = Task("Lire Dune")
    journal.add_to_collection("Livres à lire", book)
    recipe = search(journal, keyword="recette")[0]
    journal.add_to_collection("Livres à lire", recipe)
    assert search(journal, start=date(2099, 1, 1)) == [planned]
    assert search(journal, keyword="dune") == [book]
    assert search(journal, keyword="recette") == [recipe]


@pytest.mark.parametrize(
    "criteria",
    [
        {"entry_type": "task"},
        {"state": "todo"},
        {"signifier": "*"},
        {"keyword": 42},
    ],
)
def test_wrong_type_is_refused(journal: Journal, criteria: dict) -> None:
    """Un critère du mauvais type lève ValidationError."""
    with pytest.raises(ValidationError):
        search(journal, **criteria)


@pytest.mark.parametrize(
    "criteria",
    [
        {"start": "2026-12-01"},
        {"end": datetime(2026, 12, 1, 10, 0)},
        {"start": date(2026, 12, 31), "end": date(2026, 12, 1)},
    ],
)
def test_wrong_dates_are_refused(journal: Journal, criteria: dict) -> None:
    """Une date mal donnée, ou start après end, lève InvalidDateError."""
    with pytest.raises(InvalidDateError):
        search(journal, **criteria)

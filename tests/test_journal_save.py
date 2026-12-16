"""Tests de la sauvegarde du journal : Journal.to_dict() et from_dict().

Le module de sauvegarde JSON transforme KeyError et ValueError en
CorruptedJournalError : ces tests vérifient aussi que from_dict ne lève que
ces deux familles d'erreurs sur des données abîmées.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date, time
from typing import Any

import pytest

from bujo.exceptions import ValidationError
from bujo.journal import Journal
from bujo.journal.journal import FORMAT_VERSION
from bujo.models import Event, Signifier, Task, TaskState


@pytest.fixture
def full_journal(tomorrow: date) -> Journal:
    """Un journal qui utilise toutes les sortes de pages et d'entrées."""
    journal = Journal()
    bread = journal.add_task("Acheter du pain", "boulangerie")
    bread.add_signifier(Signifier.PRIORITY)
    rent = journal.add_task("Payer le loyer", day=date(2026, 12, 1))
    journal.complete_task(rent.id)
    journal.add_event("Dentiste", date(2026, 12, 20), time(14, 30),
                      day=date(2026, 12, 20))
    idea = journal.add_note("Offrir un carnet", day=date(2026, 12, 20))
    idea.add_signifier(Signifier.INSPIRATION)
    journal.migrate_task(bread.id, tomorrow)
    taxes = journal.add_task("Déclarer les impôts")
    journal.schedule_task(taxes.id, 2099, 4)
    journal.daily_log(date(2026, 12, 25))  # page vide, gardée aussi
    journal.create_collection("Livres à lire")
    journal.add_to_collection("Livres à lire", idea)
    journal.add_to_collection("Livres à lire", Task("Lire Dune"))
    journal.create_collection("Films")
    return journal


def round_trip(journal: Journal) -> Journal:
    """Écrit le journal en JSON puis le relit, comme une sauvegarde."""
    return Journal.from_dict(json.loads(json.dumps(journal.to_dict())))


def test_to_dict_structure(full_journal: Journal) -> None:
    """Le dictionnaire a une version, les pages, le Future Log et les
    collections."""
    data = full_journal.to_dict()
    assert data["version"] == FORMAT_VERSION == 1
    days = [page["day"] for page in data["daily_logs"]]
    assert days == sorted(days)
    assert {"2026-12-01", "2026-12-20", "2026-12-25"} <= set(days)
    assert len(data["future_log"]) == 1
    assert [c["name"] for c in data["collections"]] == [
        "Livres à lire", "Films",
    ]


def test_empty_journal_round_trip() -> None:
    """Un journal vide se relit en journal vide."""
    copy = round_trip(Journal())
    assert len(copy) == 0
    assert copy.index() == [("Future Log", 0)]


def test_round_trip_gives_the_same_journal(full_journal: Journal) -> None:
    """Journal.from_dict(j.to_dict()) redonne le même journal."""
    copy = round_trip(full_journal)
    assert copy.to_dict() == full_journal.to_dict()
    assert copy.index() == full_journal.index()
    assert len(copy) == len(full_journal)
    assert [t.id for t in copy.pending_tasks()] == [
        t.id for t in full_journal.pending_tasks()
    ]


def test_round_trip_keeps_states_and_links(full_journal: Journal) -> None:
    """États, liens de migration, heures et signifiants sont conservés."""
    copy = round_trip(full_journal)
    rent = copy.daily_log(date(2026, 12, 1)).tasks()[0]
    assert rent.state is TaskState.DONE
    old_bread = copy.daily_log().tasks()[0]
    assert old_bread.state is TaskState.MIGRATED
    new_bread = copy.get(old_bread.migrated_to)
    assert new_bread.migrated_from == old_bread.id
    assert new_bread.has_signifier(Signifier.PRIORITY)
    dentist = copy.daily_log(date(2026, 12, 20)).entries[0]
    assert isinstance(dentist, Event)
    assert dentist.event_time == time(14, 30)
    planned = copy.future_log.entries[0]
    assert copy.get(planned.id) is planned
    assert planned.log_date == date(2099, 4, 1)


def test_round_trip_keeps_shared_entries(full_journal: Journal) -> None:
    """Une note à la fois dans une page et une collection reste un seul
    objet après relecture."""
    copy = round_trip(full_journal)
    idea = copy.daily_log(date(2026, 12, 20)).entries[1]
    books = copy.get_collection("Livres à lire")
    assert books.entries[0] is idea
    assert books.entries[1].name == "Lire Dune"
    assert books.entries[1].id not in copy  # rangée seulement en collection


def test_loose_entry_in_two_collections() -> None:
    """Une entrée hors journal rangée dans deux collections reste un seul
    objet après relecture."""
    journal = Journal()
    film = Task("Voir Interstellar")
    for name in ("Films", "Week-end"):
        journal.create_collection(name)
        journal.add_to_collection(name, film)
    copy = round_trip(journal)
    assert (copy.get_collection("Films").entries[0]
            is copy.get_collection("Week-end").entries[0])


def _set(key: str, value: Any) -> Callable[[dict[str, Any]], None]:
    """Renvoie une fonction qui remplace ``data[key]`` par ``value``."""
    def change(data: dict[str, Any]) -> None:
        """Remplace la valeur."""
        data[key] = value
    return change


def _first_page(key: str, value: Any) -> Callable[[dict[str, Any]], None]:
    """Renvoie une fonction qui abîme la première page des jours."""
    def change(data: dict[str, Any]) -> None:
        """Remplace une valeur de la première page."""
        data["daily_logs"][0][key] = value
    return change


def _duplicate_entry(data: dict[str, Any]) -> None:
    """Recopie une entrée dans le Future Log : son id est alors en double."""
    data["future_log"].append(data["daily_logs"][0]["entries"][0])


def _duplicate_collection(data: dict[str, Any]) -> None:
    """Recopie une collection : son nom est alors en double."""
    data["collections"].append(data["collections"][0])


def _bad_entry(data: dict[str, Any]) -> None:
    """Remplace le nom d'une entrée par un nombre."""
    data["daily_logs"][0]["entries"][0]["name"] = 42


@pytest.mark.parametrize(
    "damage",
    [
        _set("version", 2),
        _set("version", None),
        _set("daily_logs", "pas une liste"),
        _first_page("day", "20/12/2026"),
        _first_page("day", None),
        _first_page("entries", ["pas un dictionnaire"]),
        _duplicate_entry,
        _duplicate_collection,
        _bad_entry,
    ],
)
def test_damaged_data_is_refused(
    full_journal: Journal, damage: Callable[[dict[str, Any]], None]
) -> None:
    """Des données abîmées lèvent une ValueError (ValidationError)."""
    data = full_journal.to_dict()
    damage(data)
    with pytest.raises(ValueError):
        Journal.from_dict(data)


@pytest.mark.parametrize(
    "key", ["daily_logs", "future_log", "collections"]
)
def test_missing_key_raises_key_error(full_journal: Journal, key: str) -> None:
    """Une partie manquante lève KeyError."""
    data = full_journal.to_dict()
    del data[key]
    with pytest.raises(KeyError):
        Journal.from_dict(data)


def test_not_a_dict_is_refused() -> None:
    """Une liste à la place du journal lève ValidationError."""
    with pytest.raises(ValidationError):
        Journal.from_dict([])  # type: ignore[arg-type]

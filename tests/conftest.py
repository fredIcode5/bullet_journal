"""Fixtures pytest partagées par tous les fichiers de test.

Une fixture est une fonction qui prépare un objet prêt à l'emploi. Un test
la reçoit simplement en la nommant dans ses paramètres, par exemple
``def test_x(task: Task) -> None``. pytest trouve ce fichier tout seul :
les blocs B et C peuvent donc utiliser ces fixtures sans rien importer.
"""
from __future__ import annotations

from datetime import date, time, timedelta

import pytest

from bujo.models import Event, Note, Signifier, Task


@pytest.fixture
def day() -> date:
    """Un jour fixe, pour des tests qui ne dépendent pas de la date du jour."""
    return date(2026, 12, 20)


@pytest.fixture
def tomorrow() -> date:
    """Le jour de demain, utile pour migrer une tâche vers le futur."""
    return date.today() + timedelta(days=1)


@pytest.fixture
def task(day: date) -> Task:
    """Une tâche à faire, avec une description."""
    return Task("Acheter du pain", "boulangerie", day)


@pytest.fixture
def done_task(day: date) -> Task:
    """Une tâche déjà terminée."""
    done = Task("Payer le loyer", log_date=day)
    done.complete()
    return done


@pytest.fixture
def priority_task(day: date) -> Task:
    """Une tâche marquée prioritaire (signifiant *)."""
    urgent = Task("Rendre le projet", log_date=day)
    urgent.add_signifier(Signifier.PRIORITY)
    return urgent


@pytest.fixture
def event(day: date) -> Event:
    """Un événement avec une date et une heure."""
    return Event("Dentiste", day, time(14, 30), log_date=day)


@pytest.fixture
def note(day: date) -> Note:
    """Une note simple."""
    return Note("Idée de cadeau", log_date=day)

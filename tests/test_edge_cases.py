"""Cas limites du calendrier : dernier jour du mois et décembre -> janvier."""
from __future__ import annotations

from datetime import date

import pytest

from bujo.journal import Journal, search
from bujo.journal.journal import next_month_of
from bujo.models import TaskState


@pytest.fixture
def journal() -> Journal:
    """Un journal vide."""
    return Journal()


@pytest.mark.parametrize(
    ("last_day", "next_first"),
    [
        (date(2099, 1, 31), date(2099, 2, 1)),
        (date(2099, 4, 30), date(2099, 5, 1)),
        (date(2100, 2, 28), date(2100, 3, 1)),  # 2100 n'est pas bissextile
        (date(2096, 2, 29), date(2096, 3, 1)),  # 2096 est bissextile
        (date(2099, 12, 31), date(2100, 1, 1)),
    ],
)
def test_migrate_last_day_to_first_of_next_month(
    journal: Journal, last_day: date, next_first: date
) -> None:
    """Migrer le dernier jour du mois vers le 1er du mois suivant."""
    old = journal.add_task("Rendre le rapport", day=last_day)
    new_tasks = journal.migrate_day(last_day, next_first)
    assert [t.log_date for t in new_tasks] == [next_first]
    assert old.state is TaskState.MIGRATED
    # La page du dernier jour reste dans son mois, la nouvelle dans le
    # mois suivant.
    month_pages = journal.daily_logs(last_day.year, last_day.month)
    assert [page.day for page in month_pages] == [last_day]
    next_year, next_month = next_month_of(last_day.year, last_day.month)
    assert journal.monthly_log(next_year, next_month).entries == new_tasks


def test_monthly_log_keeps_the_last_day(journal: Journal) -> None:
    """La page du mois contient les entrées du 31 et pas celles du 1er du
    mois suivant."""
    last = journal.add_note("Bilan de l'année", day=date(2099, 12, 31))
    journal.add_note("Bonnes résolutions", day=date(2100, 1, 1))
    assert journal.monthly_log(2099, 12).entries == [last]


def test_migrate_month_from_december(journal: Journal) -> None:
    """Les tâches du 31 décembre partent au 1er janvier suivant."""
    journal.add_task("Réveillon", day=date(2099, 12, 31))
    new_tasks = journal.migrate_month(2099, 12)
    assert [t.log_date for t in new_tasks] == [date(2100, 1, 1)]
    assert journal.monthly_log(2100, 1).entries == new_tasks


def test_schedule_and_pull_across_years(journal: Journal) -> None:
    """Planifier en janvier depuis le 31 décembre, puis ramener janvier."""
    task = journal.add_task("Vœux", day=date(2099, 12, 31))
    planned = journal.schedule_task(task.id, 2100, 1)
    assert search(journal, start=date(2100, 1, 1)) == [planned]
    assert journal.pull_future_tasks(2100, 1) == [planned]
    assert journal.monthly_log(2100, 1).entries == [planned]
    assert journal.future_log.entries == []

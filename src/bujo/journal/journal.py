"""Classe Journal : le Bullet Journal, qui range les entrées par jour."""
from __future__ import annotations

import logging
from datetime import date, time

from bujo.exceptions import EntryNotFoundError, NotATaskError
from bujo.journal.logs import DailyLog
from bujo.models import Entry, Event, Note, Task

logger = logging.getLogger(__name__)


class Journal:
    """Bullet Journal : ensemble de pages, une par jour.

    Le journal garde deux dictionnaires :

    - ``_daily_logs`` : jour -> page du jour ;
    - ``_locations`` : id d'une entrée -> page où elle se trouve.

    Grâce à cet index, retrouver une entrée par son id est immédiat, sans
    parcourir toutes les pages.
    """

    def __init__(self) -> None:
        """Crée un journal vide."""
        self._daily_logs: dict[date, DailyLog] = {}
        self._locations: dict[str, DailyLog] = {}

    # ------------------------------------------------------------------
    # Ajout d'entrées
    # ------------------------------------------------------------------

    def add_task(
        self,
        name: str,
        description: str = "",
        day: date | None = None,
    ) -> Task:
        """Ajoute une tâche au journal du jour ``day``.

        Parameters
        ----------
        name : str
            Nom de la tâche.
        description : str, optional
            Description de la tâche.
        day : date or None, optional
            Jour du journal où ranger la tâche ; aujourd'hui par défaut.

        Returns
        -------
        Task
            La tâche créée.

        Raises
        ------
        EmptyNameError
            Si le nom est vide.
        """
        task = Task(name, description, day)
        self._add(task)
        return task

    def add_event(
        self,
        name: str,
        event_date: date,
        event_time: time | None = None,
        description: str = "",
        day: date | None = None,
    ) -> Event:
        """Ajoute un événement au journal du jour ``day``.

        Returns
        -------
        Event
            L'événement créé.

        Raises
        ------
        EmptyNameError
            Si le nom est vide.
        InvalidDateError
            Si ``event_date`` n'est pas une date.
        """
        event = Event(name, event_date, event_time, description, day)
        self._add(event)
        return event

    def add_note(
        self,
        name: str,
        description: str = "",
        day: date | None = None,
    ) -> Note:
        """Ajoute une note au journal du jour ``day``.

        Returns
        -------
        Note
            La note créée.

        Raises
        ------
        EmptyNameError
            Si le nom est vide.
        """
        note = Note(name, description, day)
        self._add(note)
        return note

    def _add(self, entry: Entry) -> None:
        """Range une entrée dans la page de son jour, créée si besoin."""
        if entry.log_date not in self._daily_logs:
            self._daily_logs[entry.log_date] = DailyLog(entry.log_date)
        page = self._daily_logs[entry.log_date]
        page._add(entry)
        self._locations[entry.id] = page
        logger.info("Ajout de « %s » au %s", entry.name, entry.log_date)

    # ------------------------------------------------------------------
    # Accès et actions sur les entrées
    # ------------------------------------------------------------------

    def get(self, entry_id: str) -> Entry:
        """Renvoie l'entrée d'id ``entry_id``.

        Raises
        ------
        EntryNotFoundError
            Si aucune entrée n'a cet id.
        """
        if entry_id not in self._locations:
            logger.warning("Entrée introuvable : %s", entry_id)
            raise EntryNotFoundError(f"Aucune entrée avec l'id {entry_id}.")
        return self._locations[entry_id]._get(entry_id)

    def _get_task(self, entry_id: str) -> Task:
        """Renvoie la tâche d'id ``entry_id``.

        Raises
        ------
        EntryNotFoundError
            Si aucune entrée n'a cet id.
        NotATaskError
            Si l'entrée est un événement ou une note.
        """
        entry = self.get(entry_id)
        if not isinstance(entry, Task):
            logger.warning("« %s » n'est pas une tâche", entry.name)
            raise NotATaskError(f"« {entry.name} » n'est pas une tâche.")
        return entry

    def complete_task(self, entry_id: str) -> None:
        """Marque la tâche ``entry_id`` comme terminée.

        Raises
        ------
        EntryNotFoundError
            Si aucune entrée n'a cet id.
        NotATaskError
            Si l'entrée n'est pas une tâche.
        InvalidTransitionError
            Si la tâche n'est pas à faire.
        """
        self._get_task(entry_id).complete()

    def cancel_task(self, entry_id: str) -> None:
        """Marque la tâche ``entry_id`` comme abandonnée.

        Raises
        ------
        EntryNotFoundError
            Si aucune entrée n'a cet id.
        NotATaskError
            Si l'entrée n'est pas une tâche.
        InvalidTransitionError
            Si la tâche n'est pas à faire.
        """
        self._get_task(entry_id).cancel()

    def reopen_task(self, entry_id: str) -> None:
        """Remet la tâche ``entry_id`` à l'état « à faire ».

        Raises
        ------
        EntryNotFoundError
            Si aucune entrée n'a cet id.
        NotATaskError
            Si l'entrée n'est pas une tâche.
        InvalidTransitionError
            Si la tâche n'est ni terminée ni abandonnée.
        """
        self._get_task(entry_id).reopen()

    def delete_entry(self, entry_id: str) -> Entry:
        """Supprime l'entrée ``entry_id`` du journal et la renvoie.

        Raises
        ------
        EntryNotFoundError
            Si aucune entrée n'a cet id.
        """
        entry = self.get(entry_id)
        page = self._locations.pop(entry_id)
        page._remove(entry_id)
        logger.info("Suppression de « %s »", entry.name)
        return entry

    def pending_tasks(self) -> list[Task]:
        """Tâches encore à faire, de la plus ancienne à la plus récente.

        Les tâches terminées, abandonnées, migrées ou planifiées sont
        exclues.
        """
        pending: list[Task] = []
        for day in sorted(self._daily_logs):
            pending.extend(self._daily_logs[day].open_tasks())
        return pending

    def __len__(self) -> int:
        """Nombre total d'entrées dans le journal."""
        return len(self._locations)

    def __contains__(self, entry_id: object) -> bool:
        """Indique si une entrée d'id ``entry_id`` est dans le journal."""
        return entry_id in self._locations

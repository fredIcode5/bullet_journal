"""Classe Event : un événement du Bullet Journal."""
from __future__ import annotations

from datetime import date, time
from typing import Any

from bujo.exceptions import InvalidDateError
from bujo.models.entry import Entry
from bujo.models.enums import EntryType


class Event(Entry):
    """Événement du journal, prévu à une date (et éventuellement une heure).

    Parameters
    ----------
    name : str
        Nom de l'événement, non vide.
    event_date : date
        Jour où a lieu l'événement.
    event_time : time or None, optional
        Heure de l'événement, aucune par défaut.
    description : str, optional
        Description libre, vide par défaut.
    log_date : date or None, optional
        Jour du log auquel appartient l'événement ; aujourd'hui par défaut.

    Raises
    ------
    InvalidDateError
        Si ``event_date`` n'est pas une date.
    """

    def __init__(
        self,
        name: str,
        event_date: date,
        event_time: time | None = None,
        description: str = "",
        log_date: date | None = None,
    ) -> None:
        """Crée un événement après avoir vérifié sa date."""
        if not isinstance(event_date, date):
            raise InvalidDateError("La date de l'événement est invalide.")
        super().__init__(name, description, log_date)
        self._event_date: date = event_date
        self._event_time: time | None = event_time

    @property
    def event_date(self) -> date:
        """Jour de l'événement."""
        return self._event_date

    @property
    def event_time(self) -> time | None:
        """Heure de l'événement, ou None."""
        return self._event_time

    @property
    def entry_type(self) -> EntryType:
        """Type de l'entrée : un événement."""
        return EntryType.EVENT

    @property
    def symbol(self) -> str:
        """Symbole BuJo d'un événement : un cercle."""
        return "○"

    def to_dict(self) -> dict[str, Any]:
        """Ajoute la date et l'heure de l'événement au dictionnaire."""
        data = super().to_dict()
        data["event_date"] = self.event_date.isoformat()
        if self.event_time is None:
            data["event_time"] = None
        else:
            data["event_time"] = self.event_time.isoformat()
        return data

    @classmethod
    def _create_from_dict(cls, data: dict[str, Any]) -> Event:
        """Appelle le constructeur d'Event avec sa date et son heure."""
        event_time = None
        if data.get("event_time") is not None:
            event_time = time.fromisoformat(data["event_time"])
        return cls(
            data["name"],
            date.fromisoformat(data["event_date"]),
            event_time,
            data.get("description", ""),
            date.fromisoformat(data["log_date"]),
        )

"""Classe abstraite Entry, base de toutes les entrées du journal."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Any
from uuid import uuid4

from bujo.exceptions import EmptyNameError
from bujo.models.enums import EntryType, Signifier

logger = logging.getLogger(__name__)


class Entry(ABC):
    """Entrée abstraite du Bullet Journal (tâche, événement ou note).

    Parameters
    ----------
    name : str
        Nom de l'entrée, non vide.
    description : str, optional
        Description libre, vide par défaut.
    log_date : date or None, optional
        Jour du log auquel appartient l'entrée ; aujourd'hui par défaut.

    Raises
    ------
    EmptyNameError
        Si le nom est vide ou ne contient que des espaces.
    """

    def __init__(
        self,
        name: str,
        description: str = "",
        log_date: date | None = None,
    ) -> None:
        """Crée une entrée après avoir validé son nom."""
        self.name = name
        self._id: str = uuid4().hex
        self._description: str = description
        self._created_at: datetime = datetime.now()
        self._log_date: date = log_date or date.today()
        self._signifiers: set[Signifier] = set()
        logger.debug("Entrée créée : %s", self._name)

    @property
    def id(self) -> str:
        """Identifiant unique de l'entrée (lecture seule)."""
        return self._id

    @property
    def name(self) -> str:
        """Nom de l'entrée."""
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        """Modifie le nom après avoir vérifié qu'il n'est pas vide."""
        if not value.strip():
            raise EmptyNameError("Le nom ne peut pas être vide.")
        self._name = value.strip()

    @property
    def description(self) -> str:
        """Description de l'entrée."""
        return self._description

    @property
    def created_at(self) -> datetime:
        """Date et heure de création de l'entrée."""
        return self._created_at

    @property
    def log_date(self) -> date:
        """Jour du log auquel appartient l'entrée."""
        return self._log_date

    @property
    def signifiers(self) -> frozenset[Signifier]:
        """Signifiants de l'entrée (copie non modifiable)."""
        return frozenset(self._signifiers)

    def add_signifier(self, signifier: Signifier) -> None:
        """Ajoute un signifiant à l'entrée."""
        self._signifiers.add(signifier)

    def remove_signifier(self, signifier: Signifier) -> None:
        """Retire un signifiant ; ne fait rien s'il est absent."""
        self._signifiers.discard(signifier)

    def has_signifier(self, signifier: Signifier) -> bool:
        """Indique si l'entrée porte ce signifiant."""
        return signifier in self._signifiers

    @property
    @abstractmethod
    def entry_type(self) -> EntryType:
        """Type de l'entrée, défini par chaque sous-classe."""

    @property
    @abstractmethod
    def symbol(self) -> str:
        """Symbole BuJo de l'entrée, défini par chaque sous-classe."""

    def __str__(self) -> str:
        """Renvoie le symbole suivi du nom, ex. « • Acheter du pain »."""
        return f"{self.symbol} {self.name}"

    # ------------------------------------------------------------------
    # Sérialisation : conversion en dictionnaire (pour JSON) et retour
    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Convertit l'entrée en dictionnaire prêt à être écrit en JSON.

        Les dates sont écrites au format ISO (``"2026-12-20"``) et les
        énumérations par leur valeur texte (``"task"``, ``"priority"``).
        Les sous-classes complètent ce dictionnaire avec leurs champs.

        Returns
        -------
        dict
            Les données de l'entrée.
        """
        return {
            "type": self.entry_type.value,
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "created_at": self.created_at.isoformat(),
            "log_date": self.log_date.isoformat(),
            "signifiers": sorted(s.value for s in self._signifiers),
        }

    @staticmethod
    def from_dict(data: dict[str, Any]) -> Entry:
        """Recrée une entrée à partir d'un dictionnaire produit par to_dict.

        La bonne classe (Task, Event ou Note) est choisie grâce à la clé
        ``"type"``. Toutes les données sont revalidées.

        Parameters
        ----------
        data : dict
            Dictionnaire produit par :meth:`to_dict`.

        Returns
        -------
        Entry
            Une Task, un Event ou une Note.

        Raises
        ------
        KeyError
            Si une clé obligatoire manque.
        ValueError
            Si une valeur est invalide (type inconnu, nom vide, date mal
            écrite...).
        """
        # Import ici et pas en haut du fichier : task.py, event.py et
        # note.py importent déjà entry.py (sinon : import circulaire).
        from bujo.models.event import Event
        from bujo.models.note import Note
        from bujo.models.task import Task

        classes: dict[EntryType, type[Entry]] = {
            EntryType.TASK: Task,
            EntryType.EVENT: Event,
            EntryType.NOTE: Note,
        }
        entry_class = classes[EntryType(data["type"])]
        entry = entry_class._create_from_dict(data)
        entry._restore_from_dict(data)
        return entry

    @classmethod
    def _create_from_dict(cls, data: dict[str, Any]) -> Entry:
        """Appelle le constructeur avec les données du dictionnaire."""
        return cls(  # type: ignore[call-arg]
            data["name"],
            data.get("description", ""),
            date.fromisoformat(data["log_date"]),
        )

    def _restore_from_dict(self, data: dict[str, Any]) -> None:
        """Remet l'id, la date de création et les signifiants d'origine."""
        if not isinstance(data["id"], str) or not data["id"]:
            raise ValueError("L'identifiant de l'entrée est invalide.")
        self._id = data["id"]
        self._created_at = datetime.fromisoformat(data["created_at"])
        self._signifiers = {Signifier(s) for s in data.get("signifiers", [])}

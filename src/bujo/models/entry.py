"""Classe abstraite Entry, base de toutes les entrées du journal."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import date, datetime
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

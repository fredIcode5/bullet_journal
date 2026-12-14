"""Classe Note : une note du Bullet Journal."""
from __future__ import annotations

from bujo.models.entry import Entry
from bujo.models.enums import EntryType


class Note(Entry):
    """Note libre du journal (une idée, une information).

    Parameters
    ----------
    name : str
        Texte de la note, non vide.
    description : str, optional
        Description libre, vide par défaut.
    log_date : date or None, optional
        Jour du log auquel appartient la note ; aujourd'hui par défaut.
    """

    @property
    def entry_type(self) -> EntryType:
        """Type de l'entrée : une note."""
        return EntryType.NOTE

    @property
    def symbol(self) -> str:
        """Symbole BuJo d'une note : un tiret."""
        return "–"

"""Recherche multicritère dans le journal : la fonction ``search``."""
from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from bujo.exceptions import InvalidDateError, ValidationError
from bujo.models import Entry, EntryType, Signifier, Task, TaskState

if TYPE_CHECKING:  # import seulement pour les annotations de type
    from bujo.journal.journal import Journal


def search(
    journal: Journal,
    *,
    entry_type: EntryType | None = None,
    state: TaskState | None = None,
    signifier: Signifier | None = None,
    start: date | None = None,
    end: date | None = None,
    keyword: str | None = None,
) -> list[Entry]:
    """Cherche les entrées du journal qui vérifient tous les critères donnés.

    Les critères se combinent : une entrée est gardée seulement si elle
    vérifie **tous** les critères fournis. Un critère laissé à ``None`` est
    ignoré ; sans aucun critère, toutes les entrées sont renvoyées. Les
    arguments après ``*`` se donnent obligatoirement par leur nom, par
    exemple ``search(journal, keyword="pain")``.

    Parameters
    ----------
    journal : Journal
        Journal où chercher (pages des jours, Future Log et collections).
    entry_type : EntryType or None, optional
        Garde seulement ce type d'entrée.
    state : TaskState or None, optional
        Garde seulement les tâches dans cet état (exclut événements et
        notes).
    signifier : Signifier or None, optional
        Garde seulement les entrées qui portent ce signifiant.
    start : date or None, optional
        Garde seulement les entrées dont le jour du log est ce jour ou
        après.
    end : date or None, optional
        Garde seulement les entrées dont le jour du log est ce jour ou
        avant.
    keyword : str or None, optional
        Garde seulement les entrées dont le nom ou la description contient
        ce texte, sans tenir compte des majuscules (``casefold()``).

    Returns
    -------
    list of Entry
        Les entrées trouvées, dans l'ordre de ``Journal.all_entries()``.

    Raises
    ------
    ValidationError
        Si un critère n'a pas le bon type, par exemple ``entry_type="task"``
        au lieu de ``EntryType.TASK``.
    InvalidDateError
        Si ``start`` ou ``end`` n'est pas une date, ou si ``start`` est
        après ``end``.
    """
    _check_type(entry_type, EntryType, "entry_type")
    _check_type(state, TaskState, "state")
    _check_type(signifier, Signifier, "signifier")
    _check_type(keyword, str, "keyword")
    _check_day(start, "start")
    _check_day(end, "end")
    if start is not None and end is not None and start > end:
        raise InvalidDateError("start doit être avant end.")
    # casefold() est une version plus complète de lower() : « Straße »
    # et « STRASSE » deviennent tous deux « strasse ».
    needle = keyword.casefold() if keyword is not None else None

    def matches(entry: Entry) -> bool:
        """Indique si ``entry`` vérifie tous les critères fournis."""
        if entry_type is not None and entry.entry_type is not entry_type:
            return False
        if state is not None and not (
            isinstance(entry, Task) and entry.state is state
        ):
            return False
        if signifier is not None and not entry.has_signifier(signifier):
            return False
        if start is not None and entry.log_date < start:
            return False
        if end is not None and entry.log_date > end:
            return False
        if needle is not None:
            text = f"{entry.name}\n{entry.description}".casefold()
            if needle not in text:
                return False
        return True

    return [entry for entry in journal.all_entries() if matches(entry)]


def _check_type(value: object, expected: type, name: str) -> None:
    """Lève ValidationError si ``value`` n'est ni None ni du type attendu."""
    if value is not None and not isinstance(value, expected):
        raise ValidationError(
            f"{name} doit être de type {expected.__name__}, "
            f"reçu : {type(value).__name__}."
        )


def _check_day(value: object, name: str) -> None:
    """Lève InvalidDateError si ``value`` n'est ni None ni un jour."""
    # datetime est une sous-classe de date : on refuse un instant (jour +
    # heure), qu'on ne peut pas comparer à un jour.
    if value is not None and (
        not isinstance(value, date) or isinstance(value, datetime)
    ):
        raise InvalidDateError(f"{name} doit être une date (datetime.date).")

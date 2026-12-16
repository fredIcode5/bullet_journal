"""Pages du journal : la classe abstraite Log et ses sous-classes.

DailyLog (un jour), MonthlyLog (un mois), FutureLog (les mois à venir) et
Collection (une page thématique).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from datetime import date

from bujo.exceptions import EmptyNameError, InvalidDateError
from bujo.models import Entry, Task, TaskState

#: Noms des jours, du lundi (0) au dimanche (6), comme date.weekday().
DAY_NAMES = [
    "Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche",
]

#: Noms des mois, de janvier (indice 1) à décembre (indice 12).
MONTH_NAMES = [
    "", "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]


class Log(ABC):
    """Page abstraite du journal, qui contient des entrées.

    Les entrées sont rangées dans un dictionnaire ``id -> entrée`` : on
    retrouve ou on retire une entrée directement par son id, sans parcourir
    toute la page. Le dictionnaire garde l'ordre d'ajout.
    """

    def __init__(self) -> None:
        """Crée une page vide."""
        self._entries: dict[str, Entry] = {}

    @property
    @abstractmethod
    def title(self) -> str:
        """Titre de la page, défini par chaque sous-classe."""

    @property
    def entries(self) -> list[Entry]:
        """Entrées de la page, dans l'ordre d'ajout (copie)."""
        return list(self._entries.values())

    def tasks(self) -> list[Task]:
        """Toutes les tâches de la page, quel que soit leur état."""
        return [e for e in self._entries.values() if isinstance(e, Task)]

    def open_tasks(self) -> list[Task]:
        """Tâches de la page qui sont encore à faire (état TODO)."""
        return [t for t in self.tasks() if t.state is TaskState.TODO]

    def _add(self, entry: Entry) -> None:
        """Ajoute une entrée à la page (réservé au Journal)."""
        self._entries[entry.id] = entry

    def _get(self, entry_id: str) -> Entry:
        """Renvoie l'entrée d'id ``entry_id`` (réservé au Journal)."""
        return self._entries[entry_id]

    def _remove(self, entry_id: str) -> Entry:
        """Retire une entrée de la page et la renvoie (réservé au Journal)."""
        return self._entries.pop(entry_id)

    def __len__(self) -> int:
        """Nombre d'entrées de la page."""
        return len(self._entries)

    def __contains__(self, entry_id: object) -> bool:
        """Indique si l'entrée d'id ``entry_id`` est sur la page."""
        return entry_id in self._entries

    def __iter__(self) -> Iterator[Entry]:
        """Permet de parcourir la page avec une boucle ``for``."""
        return iter(self.entries)


class DailyLog(Log):
    """Page d'un jour (Daily Log).

    Parameters
    ----------
    day : date
        Jour de la page.

    Raises
    ------
    InvalidDateError
        Si ``day`` n'est pas une date.
    """

    def __init__(self, day: date) -> None:
        """Crée la page vide du jour ``day``."""
        if not isinstance(day, date):
            raise InvalidDateError("Le jour de la page est invalide.")
        super().__init__()
        self._day = day

    @property
    def day(self) -> date:
        """Jour de la page."""
        return self._day

    @property
    def title(self) -> str:
        """Titre du jour, par exemple « Mardi 15 décembre 2026 »."""
        day_name = DAY_NAMES[self._day.weekday()]
        month_name = MONTH_NAMES[self._day.month]
        return f"{day_name} {self._day.day} {month_name} {self._day.year}"


class MonthlyLog(Log):
    """Page d'un mois (Monthly Log).

    Parameters
    ----------
    year : int
        Année du mois.
    month : int
        Numéro du mois, de 1 à 12.

    Raises
    ------
    InvalidDateError
        Si le mois n'est pas compris entre 1 et 12.
    """

    def __init__(self, year: int, month: int) -> None:
        """Crée la page vide du mois ``month`` de l'année ``year``."""
        if not 1 <= month <= 12:
            raise InvalidDateError(f"Mois invalide : {month}.")
        super().__init__()
        self._year = year
        self._month = month

    @property
    def year(self) -> int:
        """Année du mois."""
        return self._year

    @property
    def month(self) -> int:
        """Numéro du mois, de 1 à 12."""
        return self._month

    @property
    def title(self) -> str:
        """Titre du mois, par exemple « Décembre 2026 »."""
        return f"{MONTH_NAMES[self._month].capitalize()} {self._year}"


class FutureLog(Log):
    """Future Log : la page unique des tâches planifiées pour plus tard.

    Chaque tâche planifiée y est rangée avec, pour ``log_date``, le 1er jour
    du mois prévu. Le journal n'a qu'un seul Future Log (voir
    ``Journal.future_log``).
    """

    @property
    def title(self) -> str:
        """Titre de la page : « Future Log »."""
        return "Future Log"

    def tasks_for(self, year: int, month: int) -> list[Task]:
        """Tâches planifiées pour le mois ``month`` de l'année ``year``.

        Raises
        ------
        InvalidDateError
            Si le mois n'est pas compris entre 1 et 12.
        """
        if not 1 <= month <= 12:
            raise InvalidDateError(f"Mois invalide : {month}.")
        return [
            task for task in self.tasks()
            if (task.log_date.year, task.log_date.month) == (year, month)
        ]

    def months(self) -> list[tuple[int, int]]:
        """Mois qui ont au moins une tâche planifiée, triés.

        Returns
        -------
        list of tuple
            Couples ``(année, mois)``, du plus proche au plus lointain.
        """
        months = {(t.log_date.year, t.log_date.month) for t in self.tasks()}
        return sorted(months)


class Collection(Log):
    """Collection : une page thématique, comme « Livres à lire ».

    Une collection rassemble des entrées autour d'un thème, quelle que soit
    leur date. Une entrée du journal peut aussi être rangée dans une
    collection : c'est alors le même objet, pas une copie.

    Parameters
    ----------
    name : str
        Nom de la collection, non vide. Il sert aussi de titre.

    Raises
    ------
    EmptyNameError
        Si le nom est vide, ne contient que des espaces ou n'est pas un
        texte.
    """

    def __init__(self, name: str) -> None:
        """Crée la collection vide ``name``."""
        if not isinstance(name, str) or not name.strip():
            raise EmptyNameError(
                "Le nom de la collection ne peut pas être vide."
            )
        super().__init__()
        self._name = name.strip()

    @property
    def name(self) -> str:
        """Nom de la collection."""
        return self._name

    @property
    def title(self) -> str:
        """Titre de la page : le nom de la collection."""
        return self._name

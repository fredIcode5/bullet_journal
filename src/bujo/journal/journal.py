"""Classe Journal : le Bullet Journal, qui range les entrées par page."""
from __future__ import annotations

import logging
from datetime import date, time
from typing import Any

from bujo.exceptions import (
    CollectionNotFoundError,
    DuplicateCollectionError,
    EntryNotFoundError,
    InvalidDateError,
    NotATaskError,
    ValidationError,
)
from bujo.journal.logs import Collection, DailyLog, FutureLog, Log, MonthlyLog
from bujo.models import Entry, Event, Note, Task

logger = logging.getLogger(__name__)

#: Version du format produit par ``Journal.to_dict()``. Elle change si la
#: structure du dictionnaire change, pour refuser un ancien fichier au lieu
#: de le lire de travers.
FORMAT_VERSION = 1


class Journal:
    """Bullet Journal : pages du jour, Future Log et collections.

    Le journal garde trois dictionnaires et une page unique :

    - ``_daily_logs`` : jour -> page du jour ;
    - ``_future_log`` : la page des tâches planifiées pour les mois à venir ;
    - ``_collections`` : nom -> collection ;
    - ``_locations`` : id d'une entrée -> page (jour ou Future Log) où elle
      se trouve.

    Grâce à cet index, retrouver une entrée par son id est immédiat, sans
    parcourir toutes les pages.
    """

    def __init__(self) -> None:
        """Crée un journal vide."""
        self._daily_logs: dict[date, DailyLog] = {}
        self._future_log = FutureLog()
        self._collections: dict[str, Collection] = {}
        self._locations: dict[str, Log] = {}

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
        # L'entrée disparaît aussi des collections où elle était rangée.
        for collection in self._collections.values():
            if entry_id in collection:
                collection._remove(entry_id)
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

    # ------------------------------------------------------------------
    # Niveau 2 : les pages du jour et du mois
    # ------------------------------------------------------------------

    def daily_log(self, day: date | None = None) -> DailyLog:
        """Renvoie la page du jour ``day`` (aujourd'hui par défaut).

        La page est créée, vide, si elle n'existe pas encore.

        Raises
        ------
        InvalidDateError
            Si ``day`` n'est pas une date.
        """
        day = day or date.today()
        if day not in self._daily_logs:
            self._daily_logs[day] = DailyLog(day)
        return self._daily_logs[day]

    def daily_logs(self, year: int, month: int) -> list[DailyLog]:
        """Pages existantes du mois, du premier au dernier jour.

        Raises
        ------
        InvalidDateError
            Si le mois n'est pas compris entre 1 et 12.
        """
        _check_month(month)
        return [
            self._daily_logs[day]
            for day in sorted(self._daily_logs)
            if day.year == year and day.month == month
        ]

    def monthly_log(self, year: int, month: int) -> MonthlyLog:
        """Page du mois : toutes les entrées du mois, dans l'ordre des jours.

        Raises
        ------
        InvalidDateError
            Si le mois n'est pas compris entre 1 et 12.
        """
        log = MonthlyLog(year, month)
        for page in self.daily_logs(year, month):
            for entry in page:
                log._add(entry)
        return log

    # ------------------------------------------------------------------
    # Niveau 2 : les migrations
    # ------------------------------------------------------------------

    def migrate_task(self, entry_id: str, target_date: date) -> Task:
        """Migre la tâche ``entry_id`` vers le jour ``target_date``.

        L'ancienne tâche reste à sa place, marquée « migrée » (``>``) ; la
        nouvelle tâche est rangée dans la page de ``target_date``.

        Returns
        -------
        Task
            La nouvelle tâche.

        Raises
        ------
        EntryNotFoundError
            Si aucune entrée n'a cet id.
        NotATaskError
            Si l'entrée n'est pas une tâche.
        InvalidTransitionError
            Si la tâche n'est pas à faire.
        InvalidDateError
            Si ``target_date`` est invalide ou dans le passé.
        """
        new_task = self._get_task(entry_id).migrate(target_date)
        self._add(new_task)
        return new_task

    def migrate_day(self, from_day: date, to_day: date) -> list[Task]:
        """Migre toutes les tâches à faire de ``from_day`` vers ``to_day``.

        Returns
        -------
        list of Task
            Les nouvelles tâches (vide s'il n'y avait rien à migrer).

        Raises
        ------
        InvalidDateError
            Si ``to_day`` est invalide ou dans le passé. Dans ce cas, aucune
            tâche n'est migrée.
        """
        _check_target(to_day)
        if from_day not in self._daily_logs:
            return []
        # open_tasks() renvoie une nouvelle liste : on peut ajouter des
        # tâches au journal pendant la boucle sans la perturber.
        tasks = self._daily_logs[from_day].open_tasks()
        migrated = [self.migrate_task(task.id, to_day) for task in tasks]
        logger.info(
            "%d tâche(s) migrée(s) du %s au %s",
            len(migrated), from_day, to_day,
        )
        return migrated

    def migrate_month(self, year: int, month: int) -> list[Task]:
        """Migre les tâches à faire d'un mois vers le mois suivant.

        Les tâches sont recopiées au 1er du mois suivant (décembre 2026 ->
        1er janvier 2027). Si ce jour est déjà passé, elles sont recopiées
        à aujourd'hui.

        Returns
        -------
        list of Task
            Les nouvelles tâches.

        Raises
        ------
        InvalidDateError
            Si le mois n'est pas compris entre 1 et 12.
        """
        next_year, next_month = next_month_of(year, month)
        target = max(date(next_year, next_month, 1), date.today())
        migrated: list[Task] = []
        for page in self.daily_logs(year, month):
            migrated.extend(self.migrate_day(page.day, target))
        return migrated

    # ------------------------------------------------------------------
    # Niveau 3 : le Future Log
    # ------------------------------------------------------------------

    @property
    def future_log(self) -> FutureLog:
        """Page unique des tâches planifiées pour les mois à venir."""
        return self._future_log

    def schedule_task(self, entry_id: str, year: int, month: int) -> Task:
        """Planifie la tâche ``entry_id`` pour un mois futur.

        S'appuie sur ``Task.schedule()`` : l'ancienne tâche reste à sa
        place, marquée « planifiée » (``<``), et la nouvelle tâche, datée du
        1er du mois, est rangée dans le Future Log.

        Parameters
        ----------
        entry_id : str
            Id de la tâche à planifier.
        year : int
            Année du mois visé.
        month : int
            Mois visé, de 1 à 12, strictement après le mois en cours.

        Returns
        -------
        Task
            La nouvelle tâche, rangée dans le Future Log.

        Raises
        ------
        InvalidDateError
            Si le mois n'existe pas ou n'est pas dans le futur.
        EntryNotFoundError
            Si aucune entrée n'a cet id.
        NotATaskError
            Si l'entrée n'est pas une tâche.
        InvalidTransitionError
            Si la tâche n'est pas à faire.
        """
        try:
            target = date(year, month, 1)
        except (TypeError, ValueError) as exc:
            raise InvalidDateError(f"Mois invalide : {month}/{year}.") from exc
        # Le 1er du mois visé doit être après le 1er du mois en cours.
        if target <= date.today().replace(day=1):
            raise InvalidDateError(
                f"Le mois {month:02d}/{year} n'est pas dans le futur."
            )
        new_task = self._get_task(entry_id).schedule(target)
        self._future_log._add(new_task)
        self._locations[new_task.id] = self._future_log
        logger.info(
            "« %s » planifiée pour %02d/%d", new_task.name, month, year,
        )
        return new_task

    def pull_future_tasks(self, year: int, month: int) -> list[Task]:
        """Ramène dans le journal les tâches planifiées pour ce mois.

        Les tâches quittent le Future Log et rejoignent la page du 1er jour
        du mois : elles apparaissent alors dans ``monthly_log`` et, si elles
        sont à faire, dans ``pending_tasks``.

        Returns
        -------
        list of Task
            Les tâches ramenées (vide s'il n'y en avait pas).

        Raises
        ------
        InvalidDateError
            Si le mois n'est pas compris entre 1 et 12.
        """
        tasks = self._future_log.tasks_for(year, month)
        for task in tasks:
            self._future_log._remove(task.id)
            self._add(task)
        logger.info(
            "%d tâche(s) ramenée(s) du Future Log pour %02d/%d",
            len(tasks), month, year,
        )
        return tasks

    # ------------------------------------------------------------------
    # Niveau 3 : les collections
    # ------------------------------------------------------------------

    @property
    def collections(self) -> list[Collection]:
        """Collections du journal, dans l'ordre de création (copie)."""
        return list(self._collections.values())

    def create_collection(self, name: str) -> Collection:
        """Crée une collection vide, par exemple « Livres à lire ».

        Returns
        -------
        Collection
            La collection créée.

        Raises
        ------
        EmptyNameError
            Si le nom est vide.
        DuplicateCollectionError
            Si une collection porte déjà ce nom.
        """
        collection = Collection(name)
        if collection.name in self._collections:
            raise DuplicateCollectionError(
                f"La collection « {collection.name} » existe déjà."
            )
        self._collections[collection.name] = collection
        logger.info("Collection créée : « %s »", collection.name)
        return collection

    def get_collection(self, name: str) -> Collection:
        """Renvoie la collection ``name``.

        Raises
        ------
        CollectionNotFoundError
            Si aucune collection ne porte ce nom.
        """
        key = name.strip() if isinstance(name, str) else name
        if key not in self._collections:
            logger.warning("Collection introuvable : %s", name)
            raise CollectionNotFoundError(f"Aucune collection « {name} ».")
        return self._collections[key]

    def delete_collection(self, name: str) -> Collection:
        """Supprime la collection ``name`` et la renvoie.

        Les entrées du journal qui y étaient rangées restent dans leurs
        pages : seule la collection disparaît.

        Raises
        ------
        CollectionNotFoundError
            Si aucune collection ne porte ce nom.
        """
        collection = self.get_collection(name)
        del self._collections[collection.name]
        logger.info("Collection supprimée : « %s »", collection.name)
        return collection

    def add_to_collection(self, name: str, entry: Entry) -> None:
        """Range l'entrée ``entry`` dans la collection ``name``.

        Raises
        ------
        CollectionNotFoundError
            Si aucune collection ne porte ce nom.
        ValidationError
            Si ``entry`` n'est pas une entrée (Task, Event ou Note).
        """
        collection = self.get_collection(name)
        if not isinstance(entry, Entry):
            raise ValidationError(
                "Seule une entrée peut être rangée dans une collection."
            )
        collection._add(entry)

    def all_entries(self) -> list[Entry]:
        """Toutes les entrées du journal, chacune une seule fois.

        Ordre : les pages des jours (de la plus ancienne à la plus récente),
        puis le Future Log, puis les entrées rangées seulement dans des
        collections.
        """
        pages: list[Log] = [
            self._daily_logs[day] for day in sorted(self._daily_logs)
        ]
        pages.append(self._future_log)
        pages.extend(self._collections.values())
        # Dictionnaire id -> entrée : une entrée présente sur deux pages
        # n'est gardée qu'une fois, à sa première place.
        unique: dict[str, Entry] = {}
        for page in pages:
            for entry in page:
                unique.setdefault(entry.id, entry)
        return list(unique.values())

    # ------------------------------------------------------------------
    # Niveau 3 : l'index
    # ------------------------------------------------------------------

    def index(self) -> list[tuple[str, int]]:
        """Table des matières : titre et nombre d'entrées de chaque page.

        Ordre : le Future Log, puis les pages des jours (de la plus ancienne
        à la plus récente), puis les collections (ordre de création).

        Returns
        -------
        list of tuple
            Couples ``(titre de la page, nombre d'entrées)``.
        """
        pages: list[Log] = [self._future_log]
        pages.extend(self._daily_logs[day] for day in sorted(self._daily_logs))
        pages.extend(self._collections.values())
        return [(page.title, len(page)) for page in pages]

    # ------------------------------------------------------------------
    # Niveau 3 : sauvegarde en dictionnaire (pour JSON) et relecture
    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Convertit tout le journal en dictionnaire prêt pour JSON.

        Chaque entrée est convertie par ``Entry.to_dict()``. Les pages des
        jours sont écrites dans l'ordre des jours, même vides.

        Returns
        -------
        dict
            ``{"version": 1, "daily_logs": [...], "future_log": [...],
            "collections": [...]}``.
        """
        return {
            "version": FORMAT_VERSION,
            "daily_logs": [
                {
                    "day": day.isoformat(),
                    "entries": [e.to_dict() for e in self._daily_logs[day]],
                }
                for day in sorted(self._daily_logs)
            ],
            "future_log": [e.to_dict() for e in self._future_log],
            "collections": [
                {
                    "name": collection.name,
                    "entries": [e.to_dict() for e in collection],
                }
                for collection in self._collections.values()
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Journal:
        """Recrée un journal à partir du résultat de :meth:`to_dict`.

        Chaque entrée est recréée par ``Entry.from_dict()``, qui revalide
        tout. Une entrée qui est à la fois dans une page et dans une
        collection redevient un seul et même objet.

        Parameters
        ----------
        data : dict
            Dictionnaire produit par :meth:`to_dict`.

        Returns
        -------
        Journal
            Le journal recréé.

        Raises
        ------
        KeyError
            Si une clé obligatoire manque.
        ValueError
            Si une valeur est invalide : version inconnue, date mal écrite,
            nom vide, id en double, collection en double... (les erreurs de
            validation de bujo héritent de ``ValueError``).
        """
        if not isinstance(data, dict):
            raise ValidationError("Le journal doit être un dictionnaire.")
        if data.get("version") != FORMAT_VERSION:
            raise ValidationError(
                f"Version de format inconnue : {data.get('version')!r}."
            )
        journal = cls()
        for page_data in _as_list(data["daily_logs"], "daily_logs"):
            page = journal.daily_log(_parse_day(page_data["day"]))
            for entry_data in _as_list(page_data["entries"], "entries"):
                journal._restore(_load_entry(entry_data), page)
        for entry_data in _as_list(data["future_log"], "future_log"):
            journal._restore(_load_entry(entry_data), journal._future_log)
        # Entrées rangées seulement dans des collections, déjà recréées.
        loose: dict[str, Entry] = {}
        for coll_data in _as_list(data["collections"], "collections"):
            try:
                collection = journal.create_collection(coll_data["name"])
            except DuplicateCollectionError as exc:
                raise ValidationError(str(exc)) from exc
            for entry_data in _as_list(coll_data["entries"], "entries"):
                entry = _load_entry(entry_data)
                if entry.id in journal._locations:
                    entry = journal._locations[entry.id]._get(entry.id)
                else:
                    entry = loose.setdefault(entry.id, entry)
                collection._add(entry)
        return journal

    def _restore(self, entry: Entry, page: Log) -> None:
        """Range une entrée relue dans ``page`` (réservé à from_dict).

        Raises
        ------
        ValidationError
            Si une entrée de même id est déjà dans le journal.
        """
        if entry.id in self._locations:
            raise ValidationError(f"Identifiant en double : {entry.id}.")
        page._add(entry)
        self._locations[entry.id] = page

    def __len__(self) -> int:
        """Nombre total d'entrées dans le journal."""
        return len(self._locations)

    def __contains__(self, entry_id: object) -> bool:
        """Indique si une entrée d'id ``entry_id`` est dans le journal."""
        return entry_id in self._locations


def next_month_of(year: int, month: int) -> tuple[int, int]:
    """Renvoie l'année et le mois qui suivent ``month``/``year``.

    Décembre est suivi de janvier de l'année suivante :
    ``next_month_of(2026, 12) == (2027, 1)``.

    Raises
    ------
    InvalidDateError
        Si le mois n'est pas compris entre 1 et 12.
    """
    _check_month(month)
    if month == 12:
        return year + 1, 1
    return year, month + 1


def _check_month(month: int) -> None:
    """Lève InvalidDateError si le mois n'est pas compris entre 1 et 12."""
    if not 1 <= month <= 12:
        raise InvalidDateError(f"Mois invalide : {month}.")


def _check_target(target: date) -> None:
    """Lève InvalidDateError si la date cible est invalide ou passée."""
    if not isinstance(target, date) or target < date.today():
        raise InvalidDateError("La date cible est invalide ou passée.")


def _as_list(value: Any, key: str) -> list[Any]:
    """Vérifie que ``value`` est une liste et la renvoie.

    Raises
    ------
    ValidationError
        Si ``value`` n'est pas une liste.
    """
    if not isinstance(value, list):
        raise ValidationError(f"« {key} » doit être une liste.")
    return value


def _load_entry(data: Any) -> Entry:
    """Recrée une entrée avec ``Entry.from_dict()``.

    Raises
    ------
    KeyError
        Si une clé obligatoire manque.
    ValueError
        Si la donnée n'est pas un dictionnaire d'entrée valide.
    """
    if not isinstance(data, dict):
        raise ValidationError("Une entrée doit être un dictionnaire.")
    try:
        return Entry.from_dict(data)
    except (TypeError, AttributeError) as exc:
        # Valeur du mauvais type, par exemple un nom qui n'est pas un texte.
        raise ValidationError(f"Entrée invalide : {exc}") from exc


def _parse_day(value: Any) -> date:
    """Relit un jour écrit au format ISO (``"2026-12-20"``).

    Raises
    ------
    InvalidDateError
        Si ``value`` n'est pas une date ISO valide.
    """
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise InvalidDateError(f"Jour invalide : {value!r}.") from exc

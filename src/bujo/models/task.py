"""Classe Task : une tâche du Bullet Journal."""
from __future__ import annotations

import logging
from datetime import date
from typing import Any

from bujo.exceptions import InvalidDateError, InvalidTransitionError
from bujo.models.entry import Entry
from bujo.models.enums import EntryType, TaskState

logger = logging.getLogger(__name__)


class Task(Entry):
    """Tâche du journal, dont l'état évolue au fil de sa vie.

    Une tâche commence à l'état ``TODO``. Son état n'est jamais modifié
    directement : il change uniquement via les méthodes d'action.

    Parameters
    ----------
    name : str
        Nom de la tâche, non vide.
    description : str, optional
        Description libre, vide par défaut.
    log_date : date or None, optional
        Jour du log auquel appartient la tâche ; aujourd'hui par défaut.
    """

    #: Transitions autorisées : état de départ -> états d'arrivée possibles.
    #: MIGRATED et SCHEDULED sont des états finaux.
    ALLOWED_TRANSITIONS: dict[TaskState, frozenset[TaskState]] = {
        TaskState.TODO: frozenset({
            TaskState.DONE,
            TaskState.CANCELLED,
            TaskState.MIGRATED,
            TaskState.SCHEDULED,
        }),
        TaskState.DONE: frozenset({TaskState.TODO}),
        TaskState.CANCELLED: frozenset({TaskState.TODO}),
        TaskState.MIGRATED: frozenset(),
        TaskState.SCHEDULED: frozenset(),
    }

    def __init__(
        self,
        name: str,
        description: str = "",
        log_date: date | None = None,
    ) -> None:
        """Crée une tâche à l'état TODO."""
        super().__init__(name, description, log_date)
        self._state: TaskState = TaskState.TODO
        self._migrated_from: str | None = None
        self._migrated_to: str | None = None

    @property
    def state(self) -> TaskState:
        """État actuel de la tâche (lecture seule)."""
        return self._state

    @property
    def migrated_from(self) -> str | None:
        """Id de la tâche dont celle-ci est la copie migrée, sinon None."""
        return self._migrated_from

    @property
    def migrated_to(self) -> str | None:
        """Id de la nouvelle tâche créée par la migration, sinon None."""
        return self._migrated_to

    @property
    def entry_type(self) -> EntryType:
        """Type de l'entrée : une tâche."""
        return EntryType.TASK

    @property
    def symbol(self) -> str:
        """Symbole BuJo correspondant à l'état actuel."""
        return self._state.symbol

    def _transition(self, new_state: TaskState) -> None:
        """Passe à ``new_state`` si la transition est autorisée.

        Raises
        ------
        InvalidTransitionError
            Si la transition depuis l'état actuel est interdite.
        """
        if new_state not in self.ALLOWED_TRANSITIONS[self._state]:
            raise InvalidTransitionError(
                f"Transition interdite pour « {self.name} » : "
                f"{self._state.value} -> {new_state.value}"
            )
        logger.info(
            "Tâche « %s » : %s -> %s",
            self.name, self._state.value, new_state.value,
        )
        self._state = new_state

    def complete(self) -> None:
        """Marque la tâche comme terminée (TODO -> DONE)."""
        self._transition(TaskState.DONE)

    def cancel(self) -> None:
        """Marque la tâche comme abandonnée (TODO -> CANCELLED)."""
        self._transition(TaskState.CANCELLED)

    def reopen(self) -> None:
        """Remet une tâche terminée ou abandonnée à l'état TODO."""
        self._transition(TaskState.TODO)

    def migrate(self, target_date: date) -> Task:
        """Migre la tâche vers un autre jour.

        L'ancienne tâche passe à MIGRATED et une nouvelle tâche, identique
        mais avec un nouvel id, est créée à ``target_date``.

        Parameters
        ----------
        target_date : date
            Jour où la tâche est recopiée.

        Returns
        -------
        Task
            La nouvelle tâche, à l'état TODO.

        Raises
        ------
        InvalidTransitionError
            Si la tâche n'est pas à l'état TODO.
        InvalidDateError
            Si ``target_date`` n'est pas une date ou est dans le passé.
        """
        return self._move_to(target_date, TaskState.MIGRATED)

    def schedule(self, target_date: date) -> Task:
        """Planifie la tâche pour plus tard (Future Log).

        Fonctionne comme :meth:`migrate`, mais l'ancienne tâche passe à
        SCHEDULED.
        """
        return self._move_to(target_date, TaskState.SCHEDULED)

    def _move_to(self, target_date: date, new_state: TaskState) -> Task:
        """Crée la copie de la tâche à ``target_date`` et relie les deux."""
        # 1. On vérifie tout AVANT de modifier quoi que ce soit.
        if self._state is not TaskState.TODO:
            raise InvalidTransitionError(
                f"Seule une tâche à faire peut être déplacée : {self.name}"
            )
        if not isinstance(target_date, date):
            raise InvalidDateError("La date cible est invalide.")
        if target_date < date.today():
            raise InvalidDateError("Impossible de déplacer vers le passé.")

        # 2. On crée la nouvelle tâche, avec les mêmes signifiants.
        new_task = Task(self.name, self.description, target_date)
        for signifier in self.signifiers:
            new_task.add_signifier(signifier)

        # 3. On relie les deux tâches, puis on change l'état de l'ancienne.
        new_task._migrated_from = self.id
        self._migrated_to = new_task.id
        self._transition(new_state)
        return new_task

    def to_dict(self) -> dict[str, Any]:
        """Ajoute l'état et les liens de migration au dictionnaire."""
        data = super().to_dict()
        data["state"] = self.state.value
        data["migrated_from"] = self.migrated_from
        data["migrated_to"] = self.migrated_to
        return data

    def _restore_from_dict(self, data: dict[str, Any]) -> None:
        """Remet aussi l'état et les liens de migration d'origine."""
        super()._restore_from_dict(data)
        self._state = TaskState(data["state"])
        self._migrated_from = data.get("migrated_from")
        self._migrated_to = data.get("migrated_to")

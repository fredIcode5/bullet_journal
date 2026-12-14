"""Classe Task : une tâche du Bullet Journal."""
from __future__ import annotations

import logging
from datetime import date

from bujo.exceptions import InvalidTransitionError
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

    @property
    def state(self) -> TaskState:
        """État actuel de la tâche (lecture seule)."""
        return self._state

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

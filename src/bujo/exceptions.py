"""Exceptions propres à la bibliothèque bujo.

Toutes les exceptions héritent de :class:`BujoError`, ce qui permet
d'attraper n'importe quelle erreur du journal avec un seul ``except``.
"""
from __future__ import annotations


class BujoError(Exception):
    """Classe de base de toutes les erreurs de bujo."""


class ValidationError(BujoError, ValueError):
    """Donnée invalide fournie par l'utilisateur."""


class EmptyNameError(ValidationError):
    """Le nom d'une entrée est vide ou ne contient que des espaces."""


class InvalidDateError(ValidationError):
    """La date fournie est invalide (mauvais type ou date passée)."""


class EntryNotFoundError(BujoError):
    """Aucune entrée ne correspond à l'identifiant demandé."""


class InvalidTransitionError(BujoError):
    """Changement d'état interdit pour une tâche."""


class NotATaskError(InvalidTransitionError):
    """Action réservée aux tâches appliquée à un événement ou une note."""


class DuplicateCollectionError(BujoError):
    """Une collection portant ce nom existe déjà."""


class CollectionNotFoundError(BujoError):
    """Aucune collection ne porte le nom demandé."""


class PersistenceError(BujoError):
    """Erreur lors de la sauvegarde ou du chargement du journal."""


class CorruptedJournalError(PersistenceError):
    """Le fichier du journal est illisible ou mal formé."""

Choix de conception
===================

Cette page explique les principaux choix faits dans la bibliothèque
``bujo``, en particulier dans le modèle des entrées (``bujo.models``).


1. Pourquoi une classe abstraite ``Entry`` ?
--------------------------------------------

Une tâche, un événement et une note ont beaucoup en commun : un
identifiant, un nom, une description, une date de création, un jour de log
et des signifiants. Ce code commun est écrit **une seule fois** dans
``Entry`` ; ``Task``, ``Event`` et ``Note`` en héritent et n'ajoutent que ce
qui leur est propre.

``Entry`` est **abstraite** (elle hérite de ``ABC``) car une « entrée » sans
type précis n'a pas de sens dans un Bullet Journal. Ses propriétés
``symbol`` et ``entry_type`` sont des méthodes abstraites : Python refuse
de créer ``Entry("x")`` (``TypeError``) et oblige chaque sous-classe à les
définir. On ne peut donc pas oublier de donner un symbole à un nouveau type
d'entrée.

C'est aussi ce qui permet le **polymorphisme** : le reste du code appelle
``str(entry)``, ``entry.symbol`` ou ``entry.to_dict()`` sans savoir s'il
s'agit d'une tâche, d'un événement ou d'une note. Chaque classe répond à
sa façon (``•``, ``○`` ou ``–`` pour le symbole ; ``Task`` et ``Event``
complètent ``to_dict()`` avec leurs propres champs grâce à ``super()``).


2. Pourquoi un identifiant unique ?
-----------------------------------

Deux entrées peuvent avoir le même nom : on peut avoir « Acheter du pain »
lundi et mardi. Le nom ne suffit donc pas à désigner une entrée.

Chaque entrée reçoit à sa création un identifiant unique,
``uuid4().hex`` (32 caractères aléatoires). Il est **en lecture seule**
(``@property`` sans *setter*) : il ne change jamais, même si l'entrée est
renommée. Le journal (bloc B) s'en sert pour retrouver, terminer ou
supprimer une entrée, et la sauvegarde JSON le conserve pour que les liens
entre entrées restent valides après un rechargement.


3. Pourquoi la migration crée-t-elle une nouvelle tâche ?
---------------------------------------------------------

Dans la méthode Bullet Journal, migrer une tâche, c'est la **recopier** à
une nouvelle date et marquer l'ancienne d'un ``>``. On a suivi ce principe :
``Task.migrate(target_date)`` ne déplace pas la tâche, elle

1. passe l'ancienne tâche à l'état ``MIGRATED`` (symbole ``>``) ;
2. crée une nouvelle tâche à faire, avec un **nouvel id**, à
   ``target_date``, en copiant le nom, la description et les signifiants ;
3. relie les deux par ``migrated_to`` et ``migrated_from``.

Ainsi, l'**historique est conservé** : on voit dans le log d'origine que la
tâche a été repoussée, et on peut remonter la chaîne des migrations.

La méthode **vérifie tout avant de modifier quoi que ce soit** (tâche à
l'état ``TODO``, date valide et non passée). Si une vérification échoue,
une exception est levée et la tâche reste intacte. ``schedule()``
fonctionne de la même façon vers le Future Log (état ``SCHEDULED``,
symbole ``<``) ; les deux méthodes partagent le même code privé
``_move_to()``.


4. Pourquoi l'état d'une tâche est-il protégé ?
-----------------------------------------------

L'état d'une tâche est stocké dans un attribut privé ``_state`` et exposé
par une ``@property`` **sans setter** : écrire ``task.state = ...`` lève
``AttributeError``. L'état ne change que par les méthodes ``complete()``,
``cancel()``, ``reopen()``, ``migrate()`` et ``schedule()``.

Toutes passent par une seule méthode privée, ``_transition()``, qui
consulte la table ``ALLOWED_TRANSITIONS`` :

=============  ===============================================
État actuel    États autorisés ensuite
=============  ===============================================
``TODO``       ``DONE``, ``CANCELLED``, ``MIGRATED``, ``SCHEDULED``
``DONE``       ``TODO``
``CANCELLED``  ``TODO``
``MIGRATED``   aucun (état final)
``SCHEDULED``  aucun (état final)
=============  ===============================================

Toute autre transition lève ``InvalidTransitionError``. Les règles sont
donc écrites à un seul endroit, faciles à lire et à tester.

Une tâche **abandonnée** (``CANCELLED``, symbole ``~``) n'est pas
supprimée : elle reste dans le journal pour garder une trace de ce qui a
été décidé, et peut être rouverte si on change d'avis. Supprimer une entrée
reste possible, mais c'est une action différente (bloc B).


5. Pourquoi des exceptions personnalisées ?
-------------------------------------------

Toutes les erreurs de la bibliothèque héritent de ``BujoError``. Un
utilisateur peut donc attraper n'importe quelle erreur du journal avec un
seul ``except BujoError``, ou être précis (``except EmptyNameError``).

Les erreurs de données (``EmptyNameError``, ``InvalidDateError``) héritent
aussi de ``ValueError`` via ``ValidationError`` : du code qui attend une
``ValueError`` classique continue de fonctionner. Un nom d'exception
précis rend aussi les messages et les tests plus clairs qu'une
``ValueError`` générique.


6. Pourquoi des dictionnaires et un index ?
-------------------------------------------

Le journal (bloc B) range ses pages dans des dictionnaires (par exemple
``dict[date, DailyLog]``) et garde un index ``id -> page``. Retrouver une
entrée par son identifiant est alors immédiat, au lieu de parcourir toutes
les pages et toutes les entrées comme il faudrait le faire avec une liste.


7. Pourquoi le format JSON plutôt que ``pickle`` ?
--------------------------------------------------

Chaque entrée sait se convertir en dictionnaire simple avec ``to_dict()``
(dates au format ISO ``"2026-12-20"``, énumérations par leur valeur texte
``"task"``, ``"done"``...) et se recréer avec ``Entry.from_dict()``.

Ce dictionnaire est enregistré en **JSON** plutôt qu'avec ``pickle`` :

- **sécurité** : charger un fichier ``pickle`` peut exécuter du code
  arbitraire, alors qu'un fichier JSON ne contient que des données ;
- **lisibilité** : un fichier JSON se lit et se corrige dans un simple
  éditeur de texte ;
- **robustesse** : un fichier ``pickle`` dépend des noms de classes
  Python ; un fichier JSON reste lisible si le code évolue ;
- **validation** : ``from_dict()`` repasse par les constructeurs, donc un
  nom vide, une date mal écrite ou un type inconnu sont refusés
  (``ValueError`` ou ``KeyError``) au lieu de créer un objet incohérent.

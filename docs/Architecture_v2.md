> **Mise à jour 16/12/2026 :** lire `../DEMARRAGE_CORRIGE.md`. RF=3 : baseline, panne Cassandra et panne d’un Sentinel réussies dans la console utilisateur ; la promotion Redis a échoué avant correction. Le réseau privé numérique et la migration sont intégrés. 34 tests locaux PASS, le basculement réel corrigé reste à valider. Les résultats anciens ci-dessous sont historiques.

# Séjoura v2 — addendum technique et état de validation

La version 2 conserve les 11 tables métier du dossier initial et ajoute une 12e table
opérationnelle (`reservation_work`) pour la reprise automatique des interruptions.
Ce document met à jour les éléments ayant changé depuis le rapport et la capsule v1.

## Architecture
Navigateur HTML/CSS/JavaScript → API Python → Cassandra et Redis.
Le profil de démonstration SQLite + mémoire est explicitement indépendant.
Les fichiers Compose configurent le vrai profil léger RF=1 et le profil HA RF=3.
L'API n'effectue jamais une transition automatique et silencieuse vers la démo.

## Modèle de données (12 tables)

| Table | Partition | Clustering | But |
|---|---|---|---|
| users | user_id | — | Profil, email, hash du mot de passe |
| users_by_email | email | — | Connexion et unicité LWT |
| properties | property_id | — | Fiche complète |
| catalog_by_bucket | bucket | price_cents, property_id | Catalogue global (8 buckets) |
| properties_by_country | country | price_cents, property_id | Recherche pays/prix |
| properties_by_location | (country,city) | price_cents, property_id | Recherche localisation/prix |
| reservations | reservation_id | — | Commande, utilisateur, statut, dates, total |
| reservations_by_user | user_id | created_at DESC, reservation_id | Historique trié |
| reservation_lines | reservation_id | line_id | Propriété, dates, prix, frais, total |
| availability_by_property | property_id | stay_date | Nuit occupée et identifiant commande |
| favorites_by_user | user_id | property_id | Favoris durables |
| reservation_work | bucket | reservation_id | Index de reprise (8 buckets, horodatage) |

Le schéma réel se trouve dans db/schema.cql. Les relations logiques passent par UUID
ou property_id. Les tables de projection du catalogue évitent les jointures et
ALLOW FILTERING. Le code charge les fiches par identifiant et filtre capacité,
chambres et dates. Le catalogue est fictif et statique, sans admin annonceur demandé.

## Réservations et reprise
1. Le client conserve un UUID de tentative.
2. Le serveur lit les articles du panier Redis, recalcule les prix à partir de
   Cassandra et vérifie les dates sans cache.
3. Il inscrit le travail à reprendre dans reservation_work, puis crée la commande
   EN_ATTENTE, ses lignes et l'index utilisateur dans un batch Cassandra.
4. Un batch conditionnel LWT IF NOT EXISTS sur une même partition property_id
   revendique toutes les nuits d'un séjour. Les dates sont [arrivée, départ).
5. Si un autre logement échoue, l'API marque ANNULEE, libère seulement les nuits
   détenues par l'UUID de cette commande et supprime le travail.
6. Si toutes les nuits sont acquises, l'état devient CONFIRMEE. Le serveur supprime
   précisément les articles achetés du panier (line_id = item_id), publie une
   notification avec déduplication Redis atomique, puis supprime le travail.
7. Si Redis tombe après confirmation, la réservation reste confirmée ; le travail
   durable reste disponible.
8. Le worker de reprise scrute les 8 partitions reservation_work toutes les
   30 secondes ; après 120 secondes, il règle les commandes abandonnées et
   termine la compensation / la publication retardée. Les commandes déjà
   confirmées ne sont pas annulées. Les relances client réutilisent le même UUID.

LWT protège la concurrence des nuits, une saga protège la cohérence entre plusieurs
logements. Le projet est conçu pour une seule instance d'API ; sur un système
multi-instance il faut ownership/fencing et des tests de partition réseau.

## Redis

| Clé | Type | TTL |
|---|---|---|
| session:<token> | JSON | 1800 s |
| cart:<user_id> | JSON | 7200 s après modification |
| property:<id> | JSON | 300 s |
| availability:<id>:<début>:<fin> | JSON booléen | 60 s |
| notifications:queue | List | consommée par le worker |
| notification:published:<reservation_id> | marqueur déduplication | 7 jours |

SET NX EX + RPUSH sont exécutés atomiquement par Lua en mode Redis. Le callback de
livraison journalise un événement fictif ; aucun paiement ni e-mail réel.
Les comptes, réservations, favoris et nuits occupées restent persistants après
expiration ou perte de Redis. Les paniers peuvent être reconstitués.

## Profil HA
RF=3 NetworkTopologyStrategy dans datacenter1, QUORUM=2 et SERIAL pour LWT.
Chaque Sentinel utilise son propre volume de configuration persistant. Redis
primaire + réplica et trois Sentinels quorum de détection 2. Le client redis-py
redécouvre le primaire. La réplication Redis est asynchrone, donc une courte
indisponibilité ou perte de dernières écritures temporaires reste possible.
Même hôte et API unique restent des points de défaillance.

## États et tests observés
- 15 tests backend réussis en mode demo : compte, recherche, devis, panier, favoris,
  historique, conflits entre commandes, TTL, hachage, compensation, reprise
  automatique, confirmation après panne Redis, déduplication, annulation partielle,
  prix autoritaire et santé/ressources statiques.
- Smoke test HTTP démo réussi.
- Test JavaScript runtime/API : appel HTTP + rendu des templates réussi. Ce n'est
  pas un test Chromium.
- Les containers Cassandra/Redis, le contrôle CQL direct et les scénarios Sentinel
  n'ont pas été exécutés dans le workspace. Utiliser verify_nosql.bat / verify_ha.bat
  et le README pour vérifier les vraies bases sur Docker.
- Les images docs/mockups restent des maquettes. ops/browser_test.py permet de
  produire des captures réelles lorsque Chromium est installé.

## Démonstration
Démarrer start_nosql.bat puis verify_nosql.bat. Vérifier mode nosql dans /api/health.
Démontrer le parcours et la page Architecture technique. Présenter l'index
reservation_work comme amélioration opérationnelle de la version 2.

## Extension HA — configuration persistante et preuve automatisée

Le profil Docker HA conserve maintenant **un fichier redis.conf modifiable par
nœud Redis**, dans son volume (appendonly, replica-announce-ip stable).
L'initialisation ne réinitialise pas le rôle à chaque démarrage :
les changements de rôle après basculement peuvent être persistés par Sentinel
via CONFIG REWRITE. Les trois Sentinels ont une identité DNS distincte et un
fichier de configuration persistant.

Le script **validate_ha.bat** (ou `py -3 ops/ha_drill.py --start`) lance une
validation réelle, sans se rabattre sur la démo : état UN/DN du cluster, RF=3 et
QUORUM, écritures pendant la panne Cassandra, quorum Sentinel après perte
d'un Sentinel, basculement **automatique** après arrêt du primaire Redis actuel,
conservation du panier et de la session préalablement vérifiés sur le réplica,
conservation de la réservation et des favoris Cassandra, puis nouvelles écritures
et restauration de tous les services. Le programme contrôle aussi que l'instance
API n'a pas redémarré pendant l'essai. Il écrit un rapport JSON et Markdown avec
mesures observées (pas une preuve de zéro interruption) et état PASS/FAIL.

**34 tests locaux réussis** (dont 2 tests de régression du chargement CQL et 4 du traitement des résultats LWT) : 15 tests métier en démo, 7 tests simulés du contrôleur
HA, 2 tests shell de persistance des fichiers de rôle. Les conteneurs et la
réplication réels ne sont toujours pas testés dans le workspace : la tentative
de précontrôle échoue car le CLI Docker est absent. Le rapport réel est généré
uniquement après exécution sur Docker Desktop.

Références techniques (documentation officielle) :
- https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/
- https://redis.io/docs/latest/operate/oss_and_stack/management/replication/
- https://cassandra.apache.org/doc/latest/cassandra/troubleshooting/use_nodetool.html

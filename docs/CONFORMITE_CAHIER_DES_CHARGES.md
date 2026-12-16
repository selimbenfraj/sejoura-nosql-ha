# Séjoura — Matrice de conformité au cahier des charges DSIA-5

Source : « Cahier des Charges – Plateforme de Location de Maisons/Jour », mini projet DSIA-5 étudiant étranger(2).pdf, 4 pages. Vérification du 16 décembre 2026 à partir du code final et de la sortie Docker fournie par l'utilisateur.

| Exigence du sujet | Preuve dans le projet | État |
|---|---|---|
| I.1 Inscription, connexion | `app/service.py` signup/login, `app/storage.py` users/users_by_email, Redis session | Implémenté ; tests locaux, parcours réel de vérification |
| I.1 Modification du profil | `update_profile`, formulaire `profilePage`, stockage durable | Implémenté ; tests locaux |
| I.1 Historique passé et futur | `history`, reservations_by_user (clustering décroissant), reservation_lines | Implémenté ; commandes réelles validées |
| I.2 Catalogue complet | `app/catalog.json`, `properties`, `propertyCard`, `detailPage`, six photos fictives | Implémenté |
| I.2 Recherche avancée | `search`, projections par prix/pays/ville, filtres chambres, voyageurs et disponibilités | Implémenté ; tests locaux |
| I.2 Détail complet | Fiche avec contenu, équipement, capacité, image, prix, devis | Implémenté |
| I.3 Séjour et sélection | `stay`, `quote`, `add_cart`, favoris | Implémenté ; parcours réel validé |
| I.3 Calcul du prix | Centimes entiers, nuit × tarif + 5 % | Implémenté ; total vérifié |
| I.3 Commande ferme et statut | `checkout`, LWT, EN_ATTENTE/CONFIRMEE/ANNULEE/TERMINEE | Implémenté ; concurrence et confirmation réelles validées |
| I.4 Ajout/suppression, compte et total | `cart`, `add_cart`, `remove_cart`, `cartPage` | Implémenté ; TTL/suppression panier réels validés |
| I.4 Revalidation finale | Lecture Cassandra sans cache + batch LWT par logement | Validé réellement (un gagnant concurrent) |
| II.1 Utilisateurs, propriétés, commande, lignes, disponibilité, favoris | `db/schema.cql`, 12 tables ; propriétés d'une commande via reservation_lines | 12 tables réelles confirmées |
| II.1 Modèle orienté requêtes | Partitions et clustering adaptés ; huit buckets catalogue et index de reprise | Implémenté ; détails dans le rapport |
| II.2 Sessions et panier | `session:<token>` TTL 1800 s ; `cart:<uid>` TTL 7200 s | Validé réellement |
| II.2 Cache des annonces | `property:<id>` TTL 300 s ; availability TTL 60 s | Validé réellement |
| II.2 File d'attente | `notifications:queue`, RPUSH/LPOP, déduplication Lua, simulation de livraison | Implémenté ; pas d'envoi SMTP réel |
| III Cassandra RF et QUORUM | `compose.ha.yaml` : 3 nœuds, RF=3, QUORUM=2, SERIAL pour LWT | Validé réellement par la console RF=3 : panne d’un nœud, QUORUM, reprise |
| III Redis réplication et basculement automatique | Primaire+réplica, 3 Sentinels, quorum 2, découverte redis-py | Panne d’un Sentinel validée ; promotion Redis échouée avant correction DNS/TILT. Correctif IP fixes intégré, nouveau test réel requis |
| III Reconstruction en cas de perte Redis | Favoris et annonces durables ; reconnexion et reconstruction manuelle du panier ; index reservation_work pour la reprise | Implémenté ; pas de récupération garantie du contenu exact du panier volatil |
| IV Maquettes des écrans | `docs/mockups/` : accueil, résultats, formulaire/détail, panier, favoris, profil/historique, inscription | Livré ; maquettes (pas captures réelles) |
| IV But et source de chaque écran | Rapport final, pages 9–11 | Livré |
| V.1 Document écrit | Rapport final PDF (13 pages) : introduction, architecture, schéma/PK/CK, Redis/TTL, HA, maquettes, validation | Livré et révisé |
| V.2 Capsule architecture | Capsule finale MP4 révisée, visuels français, narration anglaise synthétique | Livrée ; mise en ligne à effectuer |
| VI Rendu | 24/12/2026, document + lien vidéo à l'adresse indiquée par le sujet | Envoi par l'étudiant ; non envoyé |

## Validation réelle déjà observée (console fournie par l'utilisateur)

```text
PASS: real API health, mode nosql, RF=1
PASS: 12 real Cassandra tables and NetworkTopologyStrategy replication
PASS: actual Cassandra conditional batch, concurrent claims, only one winner
PASS: Redis real property/availability/session/cart TTLs and Cassandra favorites
PASS: Cassandra reservation and lines, actual Redis cart deletion, idempotency, conflict
PASS: cancellation releases actual Cassandra nights
REAL NOSQL VERIFICATION PASSED
```

La console RF=3 a également validé ces six contrôles, puis la panne et le retour d’un Cassandra ainsi que la panne et le retour d’un Sentinel. Le dernier test réel s’est arrêté sur la promotion Redis (timeout). La version corrigée utilise un réseau Redis privé à IP statiques et une migration des configurations persistantes. Les tests locaux ne constituent pas une preuve de basculement réel.

## Dernières étapes

1. Pour le cluster existant, suivre `DEMARRAGE_CORRIGE.md`, puis `py -3 ops/upgrade_ha.py`. Aucun volume supprimé.
2. Exécuter `py -3 ops/ha_drill.py`, conserver les rapports générés. Seul un véritable PASS confirme le basculement.
3. Héberger et vérifier le lien vidéo, puis transmettre PDF et lien au destinataire du sujet avant l’échéance. Le ZIP peut être joint.
4. Les limites sont explicites : RF=3/QUORUM=2 tolère une panne Cassandra ; Redis asynchrone peut perdre des écritures récentes ; un seul hôte et une seule API.

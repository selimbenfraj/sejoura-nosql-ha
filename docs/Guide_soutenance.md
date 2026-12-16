> **Mise à jour 16/12/2026 :** lire `../DEMARRAGE_CORRIGE.md`. RF=3 : baseline, panne Cassandra et panne d’un Sentinel réussies dans la console utilisateur ; la promotion Redis a échoué avant correction. Le réseau privé numérique et la migration sont intégrés. 34 tests locaux PASS, le basculement réel corrigé reste à valider. Les résultats anciens ci-dessous sont historiques.

# Guide de soutenance — Séjoura
## 1. Pitch 45 secondes
« Séjoura est une plateforme pédagogique de location à la journée. L'utilisateur
cherche un logement, ajoute ses dates au panier et confirme une commande. Cassandra
garde les données durables et les nuits effectivement occupées ; Redis accélère
les opérations temporaires, comme la session et le panier. J'ai modélisé Cassandra
à partir des requêtes, et les réservations revalident toujours les dates côté serveur.
Le profil HA configure trois nœuds Cassandra et un Redis primaire/réplica surveillé
par trois Sentinels. »

## 2. Avant l'évaluation
- Décompresser le ZIP, ouvrir le README.
- Démarrer Docker Desktop puis le profil léger. Attendre /api/health sain.
- Exécuter smoke.py avec --expect nosql et garder la console ouverte.
- Si Docker ne démarre pas, utiliser start_demo.bat. Dire explicitement que le
  mode démo est SQLite + mémoire et montrer CQL/configuration en parallèle.
- Ouvrir le rapport PDF et la capsule vidéo ; prévoir un compte avec e-mail fictif.
- Ne pas supprimer les volumes ou exécuter les essais HA sans avoir du temps.

## 3. Déroulé 5 minutes
0:00–0:45 : pitch + diagramme architecture.
0:45–1:45 : recherche Tunisie, filtres, détail Villa Azur, favoris.
1:45–2:30 : devis 3 nuits, panier, confirmation, historique, annulation.
2:30–3:45 : CQL (schema, availability_by_property), Redis (SCAN, TTL).
3:45–4:30 : RF=3, QUORUM=2, Redis Sentinel, limites.
4:30–5:00 : tests et conclusion, questions.

## 4. Questions probables
**Pourquoi deux bases ?** Cassandra assure le stockage distribué et durable.
Redis garde en RAM des informations temporaires et évite des lectures répétées.

**Qu'est-ce qu'une clé de partition ?** Elle détermine comment les lignes sont
distribuées. Pour availability_by_property, property_id désigne la partition.
stay_date est la clé de clustering et ordonne les nuits à l'intérieur de cette partition.

**Pourquoi pas une jointure SQL ?** Cassandra est orientée requête. On dénormalise
des projections (catalogue par pays, lieu, prix), puis le code lit les détails par ID.
La duplication réduit certaines requêtes coûteuses mais exige la synchronisation
des projections si le catalogue devient modifiable.

**Pourquoi pas ALLOW FILTERING ?** Les partitions et l'ordre par prix correspondent
aux requêtes. Le code filtre chambres/capacité après la lecture ciblée. Le catalogue
global utilise huit buckets ; le prix est une clé de clustering.

**Comment empêcher une double réservation ?** Un devis n'est qu'une estimation.
La confirmation enregistre une commande EN_ATTENTE et utilise un batch LWT
(condition IF NOT EXISTS sur chaque nuit) dans la même partition logement.
Une seule tentative concurrente réserve les nuits. En cas de conflit sur un autre
logement, la saga libère seulement les nuits de la commande en attente.

**Pourquoi QUORUM ?** RF=3 → floor(3/2)+1=2 répliques ; une indisponibilité peut
être tolérée. Les lectures/écritures de l'application utilisent QUORUM en profil HA,
et SERIAL s'ajoute pour les LWT. RF=1 en profil léger utilise ONE.

**Pourquoi les réservations ne sont pas dans Redis ?** Elles doivent rester après
l'expiration d'un cache/session ou après une panne Redis. Redis n'est pas la source
de vérité pour les dates ni les commandes.

**TTL ?** Expiration automatique : session 1800 s, panier 7200 s depuis la dernière
modification, détail 300 s, disponibilité 60 s. Une session expirée oblige à se reconnecter.

**Sentinel ou Cluster Redis ?** Sentinel supervise et bascule un primaire sur un
réplica ; il ne fait pas du sharding automatique. Trois sentinels, quorum 2.
Redis Cluster répartit les slots entre primaires ; ce n'était pas indispensable ici.

**Si la base Redis tombe ?** Catalogue public peut relire Cassandra ; les fonctions
privées attendent le retour du service, puis l'utilisateur se reconnecte si session
perdue. Les favoris et commandes sont stables dans Cassandra. La réplication est
asynchrone, donc les dernières écritures temporaires peuvent être perdues.

**Pourquoi un panier peut-il être indisponible ?** Ajouter n'immobilise pas les nuits.
Le prix et la disponibilité sont revérifiés lors de la validation ferme.

**Comment lire la file ?** RPUSH notifications:queue puis LPOP du worker ; il journalise
une notification simulée. La production devrait utiliser un consommateur fiable
et un outbox durable pour éviter les pertes. Aucun e-mail réel n'est envoyé.

**Quels tests ont été exécutés ?** Quinze tests HTTP/métier et smoke test en mode démo, ainsi qu’un test JavaScript appelant réellement l’API.
Les contrôles réels RF=1 et RF=3 ont réussi (6/6 vérifications). Panne Cassandra et d’un Sentinel : PASS. Promotion Redis : timeout avant correction ; exécuter la migration et relancer le test.
Les maquettes ne sont pas des screenshots.

**Limites ?** Cluster sur un hôte, application seule, catalogue statique, notification
simulée, saga récupérable automatiquement par index et worker, limitée à une API. Ces points sont les axes d'industrialisation.

## 5. Remise (date limite du sujet : 24/12/2026)
Joindre le rapport PDF, le code ZIP si demandé, et un lien accessible à l'évaluateur
vers la capsule MP4 (utiliser une plateforme de partage approuvée par l'établissement).
Vérifier les permissions du lien avant l'envoi. Le fichier vidéo est fourni ; il n'a
pas été publié et aucun e-mail n'a été envoyé.

Objet : Mini-projet NoSQL — Séjoura — Selim Ben Fraj

Bonjour Monsieur,

Veuillez trouver ci-joint le dossier de conception de mon mini-projet de plateforme
de location à la journée, Séjoura, ainsi que l'archive du projet et le lien vers la
capsule vidéo de présentation de l'architecture.

Lien vidéo : [à ajouter après hébergement]

Cordialement,
Selim Ben Fraj

## Mise à jour v2 (code final)

- Démarrer avec start_nosql.bat, attendre la santé réelle, puis verify_nosql.bat.
- Le schéma comporte 11 tables métier plus reservation_work, soit 12 tables.
- La récupération automatique scanne seulement l’index de travail et intervient
  après 120 secondes. Elle libère les nuits des commandes abandonnées et
  poursuit le nettoyage des commandes confirmées après une panne Redis.
- La déduplication des notifications est atomique via Lua (Redis).
- Le mode léger utilise NetworkTopologyStrategy RF=1 ; le cluster HA RF=3.
- Les 15 tests métier utilisent la démo ; 19 autres tests locaux couvrent le contrôleur HA, ses scripts et les correctifs CQL/LWT. Les 6 contrôles réels RF=1 et RF=3 ont réussi d’après la console utilisateur. Ne pas annoncer une validation HA non exécutée.

### Démonstration HA automatisée
Démarrer Docker Desktop et arrêter le profil léger. Double-cliquer sur
validate_ha.bat. Le script provoque des indisponibilités contrôlées d'un nœud
Cassandra, d'un Sentinel et du primaire Redis actuellement actif, et remet
chaque service en route. Il vérifie la continuité d'une réservation, du panier
et de la session, ainsi que de nouvelles écritures. Présenter le fichier
docs/ha_validation_result.md si le test affiche réellement HA VALIDATION PASS.
Ne pas confondre les 34 tests locaux (dont 13 tests de logique HA simulée/fichiers)
avec la validation réelle du cluster, bloquée ici faute de Docker.

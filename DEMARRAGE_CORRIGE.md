# Séjoura — version corrigée HA (16 décembre 2026)

## Installation existante sur Windows (votre cas)

1. Extraire cette archive **dans un nouveau répertoire**. Garder l'ancien dossier et les volumes.
2. Ouvrir PowerShell dans le nouveau dossier `Sejoura`. Démarrer Docker Desktop.
3. Vérifier qu'aucun autre projet ne prend le port 8085. Le réseau privé `172.30.50.0/24` ne doit pas chevaucher un autre réseau Docker ou VPN.
4. Exécuter :

```powershell
$env:SEJOURA_PORT = "8085"
py -3 ops/upgrade_ha.py
```

La migration vérifie le cluster existant, la réplication et le quorum, refuse les conflits de sous-réseau Docker détectés, sauvegarde les configurations persistantes à la première modification, arrête temporairement l'API / Redis / Sentinels puis les recrée avec leurs volumes existants. Elle **ne recrée pas Cassandra**. Les trois nœuds Cassandra restent sur le réseau initial. Le script vérifie les identités des conteneurs Cassandra après migration. La migration exige un cluster HA existant sain et le master Sentinel historique identifié par son nom. Si elle échoue, consulter les logs : ne jamais effacer les volumes pour contourner l'erreur.

Après `MIGRATION PASS` :

```powershell
docker compose -p sejoura-ha -f compose.ha.yaml ps
Invoke-RestMethod http://localhost:8085/api/health
py -3 ops/ha_drill.py
```

Le test s'arrête explicitement si les cinq IP fixes ne sont pas présentes ou si Sentinel est en TILT. En cas d'échec, il enregistre les logs et restaure les services arrêtés. N'ouvrez pas un autre terminal pour forcer un basculement pendant le test.

## Nouvelle installation (sans ancien cluster)

```powershell
$env:SEJOURA_PORT = "8085"
docker compose -p sejoura-ha -f compose.ha.yaml up -d --build
py -3 ops/ha_drill.py --wait-seconds 300
```

Attendre la santé de Cassandra (plusieurs minutes). Le test exécute la vérification Cassandra/Redis, puis trois scénarios de panne et une vérification finale. Une exécution normale doit afficher `HA VALIDATION PASS`, pas seulement `REAL NOSQL VERIFICATION PASSED`.

## Diagnostics

```powershell
docker compose -p sejoura-ha -f compose.ha.yaml ps -a
docker compose -p sejoura-ha -f compose.ha.yaml logs --tail=100 sentinel1 sentinel2 sentinel3 redis-master redis-replica app
docker compose -p sejoura-ha -f compose.ha.yaml exec -T sentinel1 redis-cli -p 26379 INFO sentinel
docker compose -p sejoura-ha -f compose.ha.yaml exec -T sentinel1 redis-cli -p 26379 SENTINEL CKQUORUM sejoura
```

Les cinq adresses sont fixes et les annonces numériques :
- Redis master initial : 172.30.50.11 ; replica initial : 172.30.50.12
- Sentinels : 172.30.50.21, .22, .23
- L'API est membre du réseau Cassandra initial et du réseau Redis HA.
- Le nom de service n'est jamais utilisé pour conclure quel Redis est actuellement primaire.
- Les configurations précédentes avec des noms sont migrées sans remplacer le rôle, l'identité Sentinel et l'époque d'élection. Les adresses de découverte obsolètes sont écartées et redécouvertes. Un monitor ou replicaof inconnu entraîne un arrêt explicite.

## Rendu

- `docs/Sejoura_Rapport_Final.pdf` : document structuré, modèle CQL, Redis et TTL, architecture, maquettes et résultats.
- `docs/Sejoura_Capsule_Architecture_Final.mp4` : capsule explicative, visuels français et narration anglaise synthétique.
- `docs/CONFORMITE_CAHIER_DES_CHARGES.md` : matrice de traçabilité.
- `docs/ha_validation_result.json` et `.md` : générés exclusivement par le test réel ; joindre ceux de votre nouveau run après PASS.

Échéance du sujet : jeudi 24 décembre 2026. Héberger la vidéo sur un service autorisé, vérifier que le lien fonctionne et envoyer le document et son lien au destinataire du sujet. Aucun envoi automatique effectué.

## Statut honnête

Test local Python, smoke HTTP en mode démo et contrat JavaScript contrôlés. Les logs utilisateur RF=3 démontrent Cassandra réelle, LWT/TTL, panne Cassandra et panne d'un Sentinel ; la promotion du replica Redis a cependant échoué avant correction. La version corrigée n'a pas encore effectué un basculement Docker réel dans cet environnement (CLI Docker absent). Les tests simulés ne prouvent pas la promotion. Le projet reste un prototype académique sur un seul hôte (API unique, réplication Redis asynchrone, notifications simulées). Pas de garantie contre toutes les pannes ni de zéro perte de données Redis.

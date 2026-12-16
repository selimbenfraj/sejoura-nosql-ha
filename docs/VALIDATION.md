> **Mise à jour 16/12/2026 :** lire `../DEMARRAGE_CORRIGE.md`. RF=3 : baseline, panne Cassandra et panne d’un Sentinel réussies dans la console utilisateur ; la promotion Redis a échoué avant correction. Le réseau privé numérique et la migration sont intégrés. 34 tests locaux PASS, le basculement réel corrigé reste à valider. Les résultats anciens ci-dessous sont historiques.

# Validation v2

| Check | Result | Environment |
|---|---|---|
| Python HTTP and business logic tests | 15/15 PASS | SQLite + MemoryCache demo |
| HTTP smoke scenario | PASS | Demo server |
| JavaScript template/API runtime contract | PASS | Node + real demo HTTP API, no DOM browser |
| Python compile / JavaScript syntax | PASS | Workspace |
| Compose YAML structure | PASS | YAML parser; Docker not installed |
| Real Cassandra/Redis schema, LWT, Redis TTL | NOT RUN | Run ops/verify_nosql.py in Docker |
| Cassandra node outage / Redis Sentinel promotion | NOT RUN | Run documented HA drill |
| Full browser UI | NOT RUN | Run optional ops/browser_test.py |

Fault injections in the test log intentionally generate HTTP 503; successful test
assertions verify recovery rather than representing accidental test failures.
The cluster test script must run against mode nosql and cannot pass in demo mode.

## HA extension

9 further checks have been executed (7 mocked-controller and 2 shell-persistence
tests), bringing the workspace suite to **24/24 PASS**. These do not imply real
HA. The real preflight was attempted and blocked by the missing Docker CLI.
Use **validate_ha.bat**, wait for the real result and retain
ha_validation_result.json / ha_validation_result.md. See HA_VALIDATION.md.

## Schema startup hotfix

The user-provided real Docker logs established that Cassandra and Redis started, but the application could not finish DDL initialization due to a semicolon in a comment. Two regression tests verify the 12 bundled DDL statements and comment/BOM handling. The full local suite now passes **26/26** (see `test-results-schema-hotfix.txt`). Live Docker startup after the correction and HA failover remain to be verified.

## Conditional batch result hotfix

User-reported real Docker verification after the schema fix: API health (NoSQL, RF=1) and 12 real Cassandra tables/RF passed; concurrent LWT verification hit the Python driver's multi-row result error. The adapter now reads the batch flag directly and verifies consistent boolean flags. **30/30 local tests passed (historical run before HA network correction)**, including the four added LWT result regressions. Real LWT, complete Redis integration verification, and the HA drill must still be rerun. See `test-results-lwt-hotfix.txt`.

## Actual RF=1 verification (user console, 15 December 2026)

All six real integration checks passed following the quick CQL/LWT fixes. The exact user-reported console excerpt is preserved in `CONFORMITE_CAHIER_DES_CHARGES.md`. Real HA remains pending. Earlier NOT RUN rows describe historical workspace-only validation.

> **Correctif HA du 16/12/2026 :** lire [DEMARRAGE_CORRIGE.md](DEMARRAGE_CORRIGE.md) avant de démarrer. Les instructions de migration conservent les volumes et Cassandra. Les anciennes affirmations de test se rapportent aux versions précédentes.

# Séjoura 2.0 — Complete Cassandra + Redis rental project

**Academic application, fictional properties, simulated reservations and notifications.**
No payment processing or external e-mail delivery. Source code is included, not just a mockup.
French UI; installation commands below work on Windows with Docker Desktop.

## Quick start (Windows, recommended)

1. Extract the ZIP and open the `Sejoura` folder.
2. Launch **Docker Desktop** and wait until Docker is running (Linux containers).
3. Double-click **start_nosql.bat**. It builds the app, starts Cassandra and Redis,
   waits for a real NoSQL health response and opens the website.
4. Open http://localhost:8080 if the browser did not open automatically.
5. Double-click **verify_nosql.bat** for real end-to-end database verification.

Alternatively, from PowerShell in this folder:

```powershell
docker compose up -d --build
docker compose ps
docker compose logs -f app
```

Wait for `Sejoura [nosql]`. First-time image downloads and Cassandra startup can
take several minutes. Ctrl+C exits log viewing without stopping containers. Open
http://localhost:8080/api/health and check `mode: nosql`, both health flags true,
`replication_factor: 1` and `cache_topology: Standalone`.

**Actual NoSQL verification (no Python installation needed on the host):**

```powershell
docker compose exec -T app python ops/verify_nosql.py --expect-rf 1
```

This checks true CQL tables and replication; races two independent Cassandra LWT
claims; checks real Redis TTLs; creates fictitious accounts and bookings through
HTTP; confirms and cancels a reservation; verifies cart deletion and denial of a
competing booking. It asserts NoSQL mode and will refuse to validate the demo.

**If 8080 is used by another application:** set an alternate port before starting:
```powershell
$env:SEJOURA_PORT = "8081"
docker compose up -d --build
```
Then open http://localhost:8081. The container-internal test still uses port 8080.

Stop the stack without deleting data:

```powershell
docker compose down
```

Do not use `down -v` unless you deliberately want to erase the database volumes.

## Plan B (without Docker)

Double-click `start_demo.bat` or:

```powershell
py -3 -m app.server --mode demo
```

Use `python` if the Windows `py` command is unavailable. Python **3.10+** is enough,
with no pip dependencies. Linux/macOS: `./start_demo.sh`. Go to
http://localhost:8080. The orange banner correctly labels SQLite + in-process memory,
not Cassandra/Redis. Stop the Docker stack first or change local port
(`python -m app.server --mode demo --port 8081`).

Do not present demo mode as a Cassandra/Redis execution.

## Evaluation walkthrough (3–5 minutes)

- Register a fictional account (e.g. `evaluation@example.test`, password
  `DemoPass2026!`; avoid using real personal information). Log in.
- On the homepage search Tunisia, choose a property, filter rooms, guests, prices
  and dates. Explore the property and its amenities.
- Open Villa Azur (85 EUR/night), choose three future nights, see the estimate
  85 × 3 + 5% service = **267.75 EUR**. Add the property to favorites and cart.
- Confirm the booking. The server verifies Cassandra availability and reprices
  from authoritative storage; the status is Confirmée, cart is cleared.
- Open history; modify profile; try the same property dates, which are now taken.
- Cancel the future booking; availability is restored.
- Click **Architecture technique** in the footer to show the live database status,
  RF, consistency and Redis topology. Use the commands below to demonstrate
  persistent and temporary data.

## Observe the real databases

CQL:

```powershell
docker compose exec cassandra cqlsh
```

```sql
USE sejoura;
DESCRIBE TABLES;
SELECT * FROM properties LIMIT 3;
SELECT * FROM reservations LIMIT 5;
SELECT * FROM reservation_lines LIMIT 5;
SELECT * FROM availability_by_property LIMIT 10;
SELECT * FROM reservation_work LIMIT 10;
```

Redis:

```powershell
docker compose exec redis redis-cli
```

```text
SCAN 0 MATCH property:* COUNT 100
TTL property:p01
SCAN 0 MATCH availability:* COUNT 100
SCAN 0 MATCH cart:* COUNT 100
SCAN 0 MATCH session:* COUNT 100
LLEN notifications:queue
```

Don't expose session tokens on publicly shared screenshots. The queue is consumed
by a background worker; a zero list length can mean successful consumption.
See `docker compose logs app` for simulated confirmation delivery.

## Full high-availability profile — one-click real failover validation

The HA topology contains 3 Cassandra nodes, RF=3 NetworkTopologyStrategy, QUORUM
reads/writes + SERIAL conditional writes; Redis primary/replica with 3 Sentinels
and detection quorum 2. Docker Desktop should have sufficient RAM (8–12 GB is
recommended for this educational cluster). The single-host, single-API limitation
remains; the drill verifies database-node/service faults, not loss of the host.

### Recommended: automated failure test (Windows)

1. Start Docker Desktop.
2. In PowerShell, from the extracted Sejoura folder, stop the lightweight profile
   first (the HA stack uses the same HTTP port by default):
   ```powershell
   docker compose down
   ```
3. Double-click **validate_ha.bat**, or run this command:
   ```powershell
   py -3 ops/ha_drill.py --start
   ```
   Use `python` if the Windows `py` launcher is unavailable. Python 3.10+ and Docker
   Compose are the only host requirements for the controller. No pip installation
   is necessary. For an already-running HA stack omit `--start`.

The validator checks actual Docker containers and service health, not the offline
demo. It starts the cluster (if requested); verifies 3 Cassandra UN nodes,
RF=3, QUORUM, real conditional writes, Redis TTLs and Sentinel quorum; creates
isolated fictitious test data; stops Cassandra3 and tests reads/writes; restores
Cassandra3; stops one Sentinel and checks the remaining quorum; restores it;
verifies the existing session and cart on the actual Redis replica; stops the
**currently active Redis primary** (it may be either of the two service names);
waits for automatic Sentinel promotion; proves old session/cart/booking/favorite
continuity and fresh booking writes; restores the former primary and verifies
that it rejoins as a synchronized replica. The API container must not restart.
Services are restarted in finally blocks, and volumes are never deleted.
The script cancels the synthetic order at the end. Fictitious accounts/history
remain in the educational database.

A real run produces `docs/ha_validation_result.json` and
`docs/ha_validation_result.md`. A successful run exits 0 and prints
`HA VALIDATION PASS`. A failure exits nonzero and includes the precise failed
step and any restoration warnings. **A PASS is not prefilled.** Promotion/recovery
times are observed elapsed times from issuing the stop command, not a measured
zero-downtime guarantee. Save the evidence to show in the evaluation.

The development workspace could not perform the live test: the Docker CLI/daemon
is unavailable. See docs/ha_workspace_attempt.log. The controller and persisted
role configuration tests passed using simulations; these are not real failover
results.

### Manual HA start / inspection

If you want to show the cluster without running failure drills, double-click
**start_ha.bat**, or use:

```powershell
docker compose -f compose.ha.yaml up -d --build
docker compose -f compose.ha.yaml ps
docker compose -f compose.ha.yaml logs -f app
docker compose -f compose.ha.yaml exec cassandra1 nodetool status
docker compose -f compose.ha.yaml exec -T app python ops/verify_nosql.py --expect-rf 3
```

Wait for three Cassandra nodes **UN**. For Linux/macOS, launch with
`./start_nosql.sh ha`, then `python3 ops/ha_drill.py`.
Inspect the active Redis master and quorum:

```powershell
docker compose -f compose.ha.yaml exec sentinel1 redis-cli -p 26379 SENTINEL get-master-addr-by-name sejoura
docker compose -f compose.ha.yaml exec sentinel1 redis-cli -p 26379 SENTINEL ckquorum sejoura
docker compose -f compose.ha.yaml exec sentinel1 redis-cli -p 26379 SENTINEL replicas sejoura
```

The HA scripts initialize a writable Redis configuration only on first start;
Sentinel role changes can be persisted through CONFIG REWRITE. Redis instances
announce stable service hostnames; each Sentinel has a distinct persistent
configuration volume and announcement name. Reusing an old v2 volume after an
earlier failed-over topology may require manual inspection and reconciliation;
do not erase volumes to force a test pass. Fresh HA project volumes let the
initial primary/replica bootstrap cleanly.

### Cassandra failure drill

```powershell
docker compose -f compose.ha.yaml stop cassandra3
docker compose -f compose.ha.yaml exec -T app python ops/smoke.py --expect nosql
docker compose -f compose.ha.yaml start cassandra3
docker compose -f compose.ha.yaml exec cassandra1 nodetool status
```

Wait until all nodes are UN again.

### Redis Sentinel failure drill

Only perform when the cluster has a healthy primary and replica. Determine the
active primary using `SENTINEL get-master-addr-by-name` and `ROLE` on both Redis
services. In the initial deployment, redis-master is the primary:

```powershell
docker compose -f compose.ha.yaml exec redis-master redis-cli ROLE
docker compose -f compose.ha.yaml exec redis-replica redis-cli ROLE
docker compose -f compose.ha.yaml stop redis-master
docker compose -f compose.ha.yaml exec sentinel1 redis-cli -p 26379 SENTINEL get-master-addr-by-name sejoura
```

Wait for promotion, health recovery, then:
```powershell
docker compose -f compose.ha.yaml exec -T app python ops/smoke.py --expect nosql
docker compose -f compose.ha.yaml start redis-master
docker compose -f compose.ha.yaml exec sentinel1 redis-cli -p 26379 SENTINEL replicas sejoura
```

If redis-replica is already the current primary, stop/restart that service instead.
Sentinel persists its elected topology in its own volumes. Redis replication is
asynchronous: recent temporary state may be lost. Reconnect and reconstruct cart
from the durable catalogue/favorites if necessary. This educational topology is
not multi-host deployment and the Python API remains a single instance.

## Architecture / source structure

```
Sejoura/
  app/
    server.py           HTTP API, health, worker and recovery loop
    service.py          auth, quote, cart, checkout saga, compensation
    storage.py          CassandraStore + explicit DemoStore
    cache.py            RedisCache + explicit MemoryCache
    catalog.json        6 fictitious properties
    static/             HTML/CSS/JavaScript and 6 local property images
  db/schema.cql         11 core tables + reservation_work operational index
  Dockerfile            app image and NoSQL Python drivers
  compose.yaml          real Cassandra/RF=1 and Redis
  compose.ha.yaml       real RF=3 + Sentinel
  ops/
    sentinel.conf       Redis Sentinel configuration
    verify_nosql.py     actual cluster LWT, TTL, HTTP and data checks
    ha_drill.py         automatic Docker controlled-failure controller and evidence
    ha_probe.py         persistent booking plus session/cart continuity probe
    redis-ha-entrypoint.sh / sentinel-entrypoint.sh  durable role configuration
    smoke.py            API smoke test
    browser_test.py     full Playwright browser scenario (optional)
  tests/
    test_project.py     HTTP and fault injection tests
    frontend_contract.mjs  JS templates calling live API (not a browser)
  docs/                 technical design, evaluation guide, test results, UI mockups
  start_nosql.bat       one-click Windows start, waits for real health
  start_ha.bat          one-click Windows HA start
  verify_nosql.bat      real database checks from the app container
  verify_ha.bat         same checks for RF=3
  validate_ha.bat       one-click actual failure drill and report
  start_demo.bat       no-dependency local demo
```

See `docs/Architecture_v2.md` for the precise table/query mapping and v2 changes.

## Tests and verification status

**Executed in the development workspace:**
- 15 HTTP/domain/failure-injection tests using the explicitly labeled demo adapter.
- 7 simulated HA controller tests, 2 shell config persistence tests 2 schema-loader regression tests and 4 LWT result regression tests (30 total).
- Full HTTP smoke test in demo mode.
- Node JavaScript runtime/API contract (actual HTTP calls and generated templates).
- Python compile, JavaScript syntax, Compose YAML structure and shell syntax checks.

```powershell
py -3 -m unittest discover -s tests -v
py -3 ops/smoke.py --expect demo
node tests/frontend_contract.mjs
```

The latter two require a running demo server on localhost:8080; use a fresh demo
database for deterministic dates. The browser test is optional and needs Playwright:
```powershell
py -3 -m pip install playwright
py -3 -m playwright install chromium
py -3 ops/browser_test.py
```

**Not executed in the workspace:** actual Docker containers, Cassandra/Redis
integration and HA failure drills, full browser automation (Docker/DB binaries
and Chromium executable unavailable). The supplied real verification script is
designed to be run after launching Docker. No fake success results are included.

## API

| Method | Route | Function |
|---|---|---|
| GET | /api/health | Real mode, version, RF, consistency, TTLs and health |
| GET | /api/properties | Search with country, city, rooms, guests, min/max price, dates |
| GET | /api/properties/{id} | Property detail |
| GET | /api/properties/{id}/quote?checkin=...&checkout=... | Quote and availability |
| POST | /api/auth/register, /login, /logout | Authentication |
| GET / PUT | /api/profile | Own profile |
| GET / POST | /api/cart | Cart / add |
| DELETE | /api/cart/{id} | Remove item |
| GET | /api/favorites | Favorites |
| PUT / DELETE | /api/favorites/{property_id} | Add/remove favorite |
| GET / POST | /api/reservations | History / checkout |
| POST | /api/reservations/{id}/cancel | Cancel future booking |

Private routes need `Authorization: Bearer <token>`. The session is an opaque token
with a Redis TTL of 30 minutes. Passwords are PBKDF2-HMAC-SHA256 with a random salt.
Currency values are in integer cents. The checkout arrival is inclusive, departure
exclusive; stays have 1–30 nights within 365 days. In v2 the reservation line UUID
matches the purchased cart item so recovery does not erase new cart entries.

## Boundaries

This is a completed educational prototype, not a financial or production lodging
service. One API instance; native Cassandra LWT protects date claims across sessions,
but coordinating independent API instances and crash recovery requires distributed
ownership/fencing in production. Multi-property checkout is a compensating saga,
not a cross-partition ACID transaction. The operational recovery index permits
retries after interruptions; an unknown Cassandra write may still require manual
reconciliation after a prolonged partition. The notification queue publication
is deduplicated with a Redis marker (7 days); delivery is simulated and best-effort,
not SMTP and not exactly once. HA does not make the single host/API redundant.
For public deployment add TLS, authentication between services, secret management,
backup/restore, rate limiting, a robust mail consumer, durable distributed
outbox/reconciliation, pagination, data lifecycle and load/failover tests.

## Cassandra startup hotfix (15 December 2026)

A Windows Docker run reached Cassandra but failed on a semicolon in a comment in `db/schema.cql`. The schema loader now removes full-line comments before splitting the bundled simple DDL, accepts UTF-8 BOM, and includes two regression tests. All 26 local tests passed; the actual Docker startup and HA drill must still be confirmed. If Windows blocks port 8080, use `$env:SEJOURA_PORT = "8085"` and `docker compose up -d --build app`. No database reset is required.

## Conditional batch result hotfix

The first real Docker verification confirmed the API, Cassandra/Redis connection, all 12 tables and RF=1. It then exposed a rejected multi-row Cassandra LWT batch result incompatible with the driver's single-row `was_applied` accessor. The reservation adapter now checks the returned batch flags directly and rejects malformed/empty responses. Four new regression tests simulate accepted and rejected batches using the actual claim method, taking the full local suite to 30/30 PASS. Repeat `ops/verify_nosql.py` in Docker to confirm real concurrent claims and all remaining integration checks. HA runtime validation remains pending.

## Final submission review

See `docs/CONFORMITE_CAHIER_DES_CHARGES.md` for the item-by-item assignment review and the user-provided real Docker RF=1 PASS output. The updated 13-page PDF and architecture MP4 align with the 12-table model and 30 local tests. Live HA testing and hosting/sending the video link remain the final tasks.

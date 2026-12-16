# Proof of high availability — evaluation checklist

## Corrected HA release (16 December 2026)

For an existing running cluster follow `../DEMARRAGE_CORRIGE.md` and execute `py -3 ops/upgrade_ha.py` before the drill. The fixed network uses explicit IP addresses rather than Docker DNS in the Sentinel event loop; the original Cassandra network remains unchanged.

## Fresh installation (Windows)
Stop only the non-HA project (`docker compose down`), launch Docker Desktop, then
double-click `validate_ha.bat`. The wrapper invokes:
```powershell
py -3 ops/ha_drill.py --start
```
The cluster has 9 services: three Cassandra, two Redis, three Sentinels, one API.
No external databases or paid services are required.

## Observations required for a real PASS

| Stage | Actual required observation |
|---|---|
| Baseline | API mode nosql, RF=3, QUORUM, Sentinel; three Cassandra UN; one Redis primary and synchronized replica; three Sentinels agree; real CQL LWT + Redis TTL checks |
| Cassandra outage | Exactly 2 UN and 1 DN; existing reservation and cart readable; new booking/confirmation/cancellation while the node is stopped |
| Cassandra restore | 3 UN again |
| Sentinel outage | 2 usable Sentinels and quorum; API still responds |
| Redis failover | The current primary is **stopped**, the synchronized replica becomes primary without a manual FAILOVER command, Sentinel consensus and API reconnection observed |
| Redis continuity | Original token, cart item, favorite and confirmed booking preserved; another booking succeeds |
| Redis restore | Former primary is synchronized replica of the promoted node |
| Final | API never restarted, full topology healthy, probe order canceled |

Reports:
- `docs/ha_validation_result.json` (structured evidence)
- `docs/ha_validation_result.md` (readable evidence)

Only a successful real Docker run prints `HA VALIDATION PASS`. A failed run prints
`HA VALIDATION FAIL` and returns a nonzero exit code. The program restores every
service it stopped, including on an exception; it reports remaining restoration
errors if Docker itself becomes unavailable. No Docker volumes are removed. A new
validation run creates synthetic test accounts and canceled reservation records.

## Evidence and status

- User console, RF=3: baseline real NoSQL controls, Cassandra one-node outage/rejoin, and Sentinel single-node outage/rejoin PASS.
- User console, pre-correction: automatic Redis promotion timed out; HA VALIDATION FAIL. DNS failures and TILT were observed in older logs.
- Corrected release: 34 local test cases, HTTP smoke in demo mode and JavaScript contract; simulated HA and shell tests do not prove actual failover.
- Browser test unavailable: Playwright Chromium binary not installed in the workspace.
- No Docker CLI in this environment. Actual promotion and rejoin after correction remain to be verified on Docker Desktop.

## Boundaries
RF=3/QUORUM tolerates one Cassandra-node outage, not two. Sentinel replication is
asynchronous: recent Redis data can be lost; the test explicitly checks that a
particular session and cart reached the replica before the controlled failure.
Temporary interruption during promotion may occur. These checks cover container
outages on one local Docker host, not production network partitions or complete
host loss; API remains a single instance. This is an academic application.

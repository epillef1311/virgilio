# VIRGILIO threat model

[Português](threat-model.md) · [Architecture](architecture.en.md) · [Access and permissions](access.en.md)

## Assets and assumptions

I modeled a Debian installation on a private network. A device on that network can query the summary without signing in. A reader can investigate incidents. An administrator can change rules and record decisions. The operating system account running the Hub has direct access to the data. These are four distinct levels of access.

The priorities are protecting sessions and credentials, device inventory and presence times, evidence integrity and the ability to recover history. The model assumes a trusted Debian operator who verifies the certificate. The demo uses a separate temporary database.

## Trust boundaries

~~~mermaid
flowchart LR
  A[Client on allowed network] -->|HTTPS| H[Hub]
  H -->|No login| S[Summary and metrics]
  H -->|Session and role| P[Investigation API]
  P <--> D[(Private SQLite)]
  J[Journal and disks] --> R[Optional isolated readers]
  R -->|Local reports| C[Hub collector]
  C --> D
  C --> S
  D -->|Local copy| B[Backup under Hub account]
~~~

1. **Network → Hub.** The allowed network limits who can connect. The session identifies who can query detailed records.
2. **Readers → collector.** The Hub receives limited reports. Missing data must remain distinguishable from a count of zero.
3. **Application → filesystem.** The web process and local maintenance share the Hub account. Recovery is available only from the command line. A backup on the same host shares that host’s risks.

## STRIDE analysis

I grouped the scenarios using [Microsoft’s STRIDE categories](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats). The controls reflect the current code. The final column describes what each control leaves exposed.

| Category | Scenario | Control and evidence | Residual risk |
| --- | --- | --- | --- |
| S · Spoofing | Someone reuses an administrator session. | [In-memory sessions](../src/virgilio/access.py) expire after 30 minutes. Cookies use Secure, HttpOnly and SameSite Strict. | A compromised client can act while the session remains valid. |
| T · Tampering | Two analysts update a case from different revisions. | [Revision checks and evidence links](../src/virgilio/incidents.py) using the event ID and timestamp. | The host account can still write directly to the database. |
| R · Repudiation | An operator disputes a dismissal. | [Case history](../src/virgilio/incidents.py) records the actor, action, time and revision. | Shared accounts weaken attribution. Someone controlling the host can alter local records. |
| I · Information disclosure | A network client tries to identify devices through the summary. | [Selected public fields](../src/server.py) and a [private text exclusion test](../tests/test_release.py). | Counts and times reveal patterns. Configured names are also visible through `/shares`. |
| D · Denial of service | Repeated sign-in attempts consume resources. | [Per-IP login limit](../src/virgilio/access.py) of six attempts per 60 seconds, reset on success. | Clients sharing an IP share the limit. This local control covers sign-in only. |
| E · Elevation of privilege | A reader tries to edit rules or devices. | [Server-side authorization](../src/virgilio/access.py), origin validation and CSRF tokens for authenticated writes. | A compromised administrator session already has these permissions. |

## Verification

Run these tests from the project root with Python 3.13. They use disposable data.

~~~sh
python3 -B -m unittest -v tests.test_access tests.test_incidents tests.test_release.PublicTests.test_summary_drops_private_text tests.test_maintenance.RecoveryTests.test_corrupt_or_incomplete
~~~

The tests cover sessions, authorization, incident lifecycle, summary filtering and rejection of invalid backups. They do not simulate host compromise or measure capacity under load.

**Operational priority.** A host failure can affect both the database and its local backup. Keep an independent copy and [rehearse recovery](operations.en.md#verify-a-backup). To reduce network exposure, review public fields and leave `HUB_SHARES` empty when share names are private.

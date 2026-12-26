# Architecture

[Português](architecture.md)

~~~mermaid
flowchart LR
    N[Neighbor cache] --> C[Collector]
    S[System metrics] --> C
    J[Optional isolated readers] --> R[Local counters]
    R --> C
    C --> D[(Private SQLite)]
    C --> A[Fixed summary fields]
    A --> H[LAN dashboard]
    D --> P[Authenticated API]
    P --> U[Investigation UI]
    D --> B[Local backup timer]
~~~

~~~mermaid
sequenceDiagram
    participant C as Collector
    participant D as SQLite
    participant P as Authenticated API
    participant U as Analyst
    C->>D: Store transition and correlate in one transaction
    U->>P: Review incident
    P->>D: Read evidence and revision
    D-->>P: Return current record
    P-->>U: Display incident timeline
    U->>P: Submit decision and expected revision
    P->>D: Check revision and append action
~~~

## Investigations

The demo opens sample cases directly so you can explore the interface. The following tests exercise detection logic with simulated inputs and disposable storage. Each case includes a timeline, a decision and a command to reproduce the result.

- [SSH authentication failures](investigations/ssh-authentication.en.md)
- [Devices outside the inventory](investigations/unknown-device.en.md)
- [File integrity and service outages](investigations/file-integrity.en.md)
- [Unusual device presence](investigations/unusual-access.en.md)

## From observation to incident

[Collection](../src/virgilio/monitor.py) compares each observation with the [stored state](../src/virgilio/storage.py). A transition can produce an event. The [correlation engine](../src/virgilio/correlation.py) checks unlinked evidence against the enabled rule. It opens a case when the threshold is met or attaches new evidence to the active case for that rule. A failed write rolls back the transaction.

| Default rule | Trigger | Severity |
| --- | --- | --- |
| network | 3 distinct devices under review in 5 minutes | Medium |
| services | 2 distinct services become unavailable in 5 minutes | High |
| ssh | Rolling count reaches 5 failures in 5 minutes | High |
| keys | One change in the observed state of `authorized_keys` | Critical |

Administrators can adjust rules. The [behavior module](../src/virgilio/behavior.py) runs separately. A device risk score never changes trust automatically. See the [threat model](threat-model.en.md) for trust boundaries and remaining risks.

## Components

- `src/server.py` serves the Hub and an explicit list of frontend assets. Requests for investigation data go through `src/virgilio/access.py`. Sessions stay in memory.
- `src/virgilio/runtime.py` publishes local observations. Analysis and reporting use separate transactions. The investigation dashboard queries SQLite through the authenticated API.
- `src/virgilio/behavior.py` compares medians by UTC hour. Only confirmed presence contributes to a device profile. Signals associated with dismissed cases stop contributing to risk.
- `src/virgilio/investigation.py` combines events, presence and decisions without duplicating history. Cases appear on a profile only when linked evidence connects them to the device.
- The browser exports eight totals with fixed names. The preview includes additional context that stays out of the file.
- `scripts/maintenance.py` handles local operations. The web service has no recovery endpoint.

## Access boundaries

Summary responses expose counts and time information on the allowed network. Detailed records stay behind the authenticated API. The collector reads optional summaries from separate services. Backups run under the Hub account. The demo creates a temporary data store and never starts the production collector.

## Project structure in v1.1

| Directory | Contents |
| --- | --- |
| src/virgilio | Collection, storage, analysis and API |
| frontend | Pages, scripts and styles |
| deploy/systemd | Hub and collector units |
| config | Sample configuration with synthetic data |
| scripts | Installation, accounts, recovery and distribution |
| tests | Tests using temporary databases |
| demo | Local environment with synthetic data |

### Other themes

![Timeline in the Matrix theme](screenshots/matrix.png)
![Incidents in the Cyberpunk theme](screenshots/cyberpunk.png)

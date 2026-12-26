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
    participant U as Analyst
    C->>D: Store transition and evaluate rules
    U->>D: Read timeline through authenticated API
    U->>D: Attach event ID and timestamp to a case
    D-->>U: Return saved evidence and revision
    U->>D: Resolve or dismiss with expected revision
~~~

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

# Security policy

[Português](docs/security.pt.md)

VIRGILIO is the new name for Sentinel Home. VIRGILIO 1.1 is the current release. Security reports for Sentinel Home 1.0.x are also welcome. Earlier development snapshots have no separate maintenance branch.

## Private reports

Use **Security → Report a vulnerability** on the official repository when private reporting is enabled. If unavailable, request a private contact from the maintainer without posting technical details. Never attach real configuration, database copies, tokens, certificates, journal output or private screenshots to public issues. Include the version, affected component, impact and a minimal synthetic example in the private report.

## Trust boundary

Use a private, trusted network. The landing page, /shares, /status and /sentinel are visible without login to allowed clients. They can reveal configured share names, timing, service health and activity counts. Leave HUB_SHARES empty unless disclosure is intended. Links to other services use their own transport and authentication.

The investigative APIs require a session. Administrators manage devices, rules and incidents. Readers can mark their own notifications as read. Both roles see private inventory and can download aggregate reports. Low counts can still imply patterns of use.

Only trusted operators should have access to the host account. The backup checksum detects accidental changes. Anyone controlling the account could change both the file and its checksum. Keep an independent protected copy off the host. No production backup or certificate belongs in a contribution.

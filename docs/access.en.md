# Access and permissions

[Português](access.md)

## What the network can see

Run the Hub on a trusted private network. Any device in the allowed range can open the home page and query these endpoints without signing in.

| Endpoint | Available data |
| --- | --- |
| `/shares` | Configured share names |
| `/status` | Server metrics and service availability |
| `/sentinel` | Timestamps, counts and a summary of recent events |

To hide share names, leave `HUB_SHARES` empty in `~/.config/imac-hub/hub.env` and restart the Hub. Each linked service handles its own authentication.

## Dashboard access

Open `/seguranca` and sign in with a local account. The API requires a session to query the inventory, history and incidents. Sessions live in memory and end when the Hub restarts.

| Action | Reader (`reader`) | Administrator (`admin`) |
| --- | --- | --- |
| View devices, events and incidents | Yes | Yes |
| Export aggregate reports | Yes | Yes |
| Mark your own notifications as read | Yes | Yes |
| Edit devices, rules and incidents | No | Yes |

To create an account, follow the [installation guide](operations.en.md#first-installation).

## Local data

The SQLite database lives at `~/.local/state/sentinel-home/events.db`. Restrict access to the system account that runs the Hub. Reports export counts only, but small totals can reveal usage patterns.

The backup checksum detects accidental changes. Anyone who controls the Hub account can change both the file and its checksum. Keep a protected copy off the server and [test the restore process](operations.en.md#verify-a-backup).

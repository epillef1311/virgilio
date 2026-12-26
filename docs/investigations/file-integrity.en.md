# File integrity and service outages

[Português](file-integrity.md) · [All cases](../architecture.en.md#investigations)

**Question.** Do two changes in the same second share a cause? The test uses a temporary file named `authorized_keys` and synthetic service states. It touches no actual keys.

| Simulated second | State | Result |
| --- | --- | --- |
| 1 | File missing and Jellyfin unavailable | The monitor stores the initial file state and one failed service. |
| 2 and 3 | Jellyfin returns and fails again | Only one distinct service has failed. |
| 4 | The file appears with test text and qBittorrent becomes unavailable | The `keys` rule opens a critical case with one piece of evidence. The `services` rule opens a separate high-severity case with two. |

**Decision.** Investigate separately. The integrity rule compares previous and current states. It uses SHA-256 when the file is readable. Missing files and denied access are also possible states. The signal cannot identify the author or validate the contents as an SSH key.

**Next step.** Check the change against a trusted baseline and the maintenance record. Verify service availability independently. Planned maintenance could explain both signals. Link the cases only if additional evidence supports a connection.

## Reproduce the case

Run from the project root with Python 3.13. This test uses an in-memory database. The timeline summarizes the test inputs and database results. The terminal prints the test verdict.

~~~sh
python3 -B -m unittest -v tests.test_correlation.Rules.test_services_and_keys
~~~

[Test scenario](../../tests/test_correlation.py) · [Detection logic](../../src/virgilio/correlation.py) · [Source of observations](../../src/virgilio/monitor.py)

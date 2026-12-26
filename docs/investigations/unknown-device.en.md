# Devices outside the inventory

[Português](unknown-device.md) · [All cases](../architecture.en.md#investigations)

**Question.** Why does the fourth address trigger the first incident? The `network` rule requires three distinct addresses under review within 300 seconds. The starting boundary is exclusive.

| Simulated second | Observation | Evidence |
| --- | --- | --- |
| 1 and 2 | A appears twice | One transition. |
| 301 | B and C appear | A has expired. Two signals remain. |
| 302 | D appears | B, C and D open one medium-severity case. |
| 303 and 304 | E appears twice | Four pieces of evidence in the same case. The repeated observation creates no duplicate link. |

**Decision.** Keep the devices under review. A new address may belong to a visitor or a known device using address randomization. Address counts cannot establish how many people were present.

**Next step.** Compare timestamps and available names with the approved inventory. Confirm identity independently before changing trust. The test also checks that B’s address stays out of the public summary.

## Reproduce the case

Run from the project root with Python 3.13. This test uses an in-memory database. The timeline summarizes the test inputs and database results. The terminal prints the test verdict.

~~~sh
python3 -B -m unittest -v tests.test_correlation.Rules.test_distinct_window_and_followup
~~~

[Test scenario](../../tests/test_correlation.py) · [Detection logic](../../src/virgilio/correlation.py) · [Source of observations](../../src/virgilio/monitor.py)

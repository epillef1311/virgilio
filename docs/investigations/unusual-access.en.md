# Unusual device presence

[Português](unusual-access.md) · [All cases](../architecture.en.md#investigations)

**Question.** Should an unusual hour change a device’s trust status? The test starts with a device under review and uses synthetic presence confirmations without simulating logins.

| UTC period | Observation | Result |
| --- | --- | --- |
| Days 1 to 8 | Confirmed presence at midnight | The profile accumulates eight days of history. |
| Day 9, 10:00 | No prior observations from 09:00 through the 11:00 hour | The deviation adds 30 points. Trust stays under review. |
| After simulated review | The test opens a manual case linked to the event and dismisses it | The signal stops contributing. The score returns to zero. |

**Decision.** Treat this as a change in routine. The rule compares the observed hour and its two adjacent hours against at least seven prior days within a 14-day window. A shift change could explain it. Network presence cannot establish a login.

**Next step.** Check collection coverage and time zone before contacting the owner. Record the reason for dismissal. An unavailable score due to insufficient history or missing data differs from zero.

## Reproduce the case

Run from the project root with Python 3.13. This test uses an in-memory database. The timeline summarizes the test inputs and database results. The terminal prints the test verdict.

~~~sh
python3 -B -m unittest -v tests.test_behavior.BehaviorTests.test_device_learning
~~~

[Test scenario](../../tests/test_behavior.py) · [Detection logic](../../src/virgilio/behavior.py) · [Source of observations](../../src/virgilio/presence.py)

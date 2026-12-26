# SSH authentication failures

[Português](ssh-authentication.md) · [All cases](../architecture.en.md#investigations)

**Question.** If five consecutive readings each show four failures, how many failures does the engine consider? The default `ssh` rule uses the rolling five-minute count. Adding overlapping readings would count the same records repeatedly.

| Simulated second | Failures in window | Result |
| --- | --- | --- |
| 0 to 4 | 4 each time | No incident. |
| 6 | 5 | A high-severity case opens. The test dismisses it. |
| 7 and 8 | Missing, then 6 | The gap preserves the prior state. Staying above the threshold does not open a new case. |
| 9 | 0 | The count falls below the threshold. |
| 10 | 5 | A fresh transition opens the second case. |

**Decision.** The counter confirms two threshold crossings. It cannot identify an account, source or successful login on its own. A client with outdated credentials can also produce this pattern.

**Next step.** With authorization, check the server for maintenance or accepted logins during that interval. Record the conclusion before closing the case. The test dismissal checks when the rule can fire again.

## Reproduce the case

Run from the project root with Python 3.13. This test uses an in-memory database. The timeline summarizes the test inputs and database results. The terminal prints the test verdict.

~~~sh
python3 -B -m unittest -v tests.test_correlation.Rules.test_ssh_no_double_count_and_rearm
~~~

[Test scenario](../../tests/test_correlation.py) · [Detection logic](../../src/virgilio/correlation.py) · [Source of observations](../../src/virgilio/monitor.py)

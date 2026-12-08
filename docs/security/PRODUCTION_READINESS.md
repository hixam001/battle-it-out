# Production readiness

## Verdict: NO-GO

For production, with real participants or real credentials. No Critical or High finding is open in the
code, but the deployment that the remaining controls depend on does not exist, and none of the
blocking manual actions has been performed.

Local development and rehearsal with dummy data are not affected by this verdict.

## Release gates

| Gate | State | Detail |
|---|---|---|
| No open Critical or High finding | Met | SEC-001, 002, 020, 021 fixed and verified locally |
| Authentication and authorization verified | Met locally | existing permission tests and a sweep of every API route; not verified through a real proxy |
| Tests and builds pass | Met with one exception | see [SECURITY_TEST_RESULTS.md](SECURITY_TEST_RESULTS.md); CI passes; one accessibility browser test fails on the development machine, with and without this change |
| Deployment controls verified | **Not met** | no host, proxy, TLS certificate, database server or backup destination |
| Mandatory manual actions done | **Not met** | M-01 to M-06 and M-13 in [MANUAL_ACTIONS.md](MANUAL_ACTIONS.md) |
| Remaining risks accepted by the owner | **Not met** | SEC-004 until a firewall exists, SEC-016, SEC-019; decisions D-01, D-03, D-04, D-06 |

## What would change the verdict

1. Choose hosting and deploy a staging copy that matches production.
2. Perform M-02, M-03, M-05 and M-06 there and run the manual checks in the
   [test plan](SECURITY_TEST_PLAN.md).
3. Have a person test the bot sandbox on that kernel (M-04), including the corrections made after the
   automated review, which nobody has reviewed.
4. If any earlier deployment ran real bots, do M-01 and M-13.
5. Set up an authenticator for every staff account, and accept the open findings.

With 1 to 4 done and no new Critical or High finding, the verdict could become CONDITIONAL GO, with
the remaining findings accepted in writing.

## Outside this audit

The product has open launch gates of its own (benchmarked limits, email provider, retention values and
others) in `docs/PROJECT_MEMORY.md`. This verdict does not cover them.

# Component-test reporting contract

`run_all_tests.py` now lists the component inventory by default without executing
anything. The existing interactive live suite is explicitly opt-in with
`--run-live`; it may access cameras, paid APIs and physical robot hardware.
Do not run live checks without appropriate supervision and authorization.

The report compares results with the declared test list. A missing, skipped,
failed, timed-out or errored required test cannot count as a pass. Duplicate
or unexpected results also invalidate the report. Optional failures are shown
but do not change the required-check result. Repeated runs start with a clean
result list. The summary counts timeouts separately.

For an opted-in run, exit status 0 means that all required child checks reported
success, 1 means required checks were incomplete/failed or the result set was
invalid, and 2 means cancellation (or command-line usage error). Listing tests
without execution returns 0 but explicitly says none were run. These exit codes
are development diagnostics, not safety certification or operational clearance.
Individual child tests may still report success despite internal warnings or
incomplete checks; this change does not validate their internal semantics.

## Offline regression tests

```sh
python3 -m unittest discover -s tests -p test_runner_reporting.py -v
python3 run_all_tests.py
```

The tests mock input, filesystem checks and child execution. Neither command
above launches a hardware test or calls any external service.

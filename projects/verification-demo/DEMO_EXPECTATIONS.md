# Independent Evaluation Rubric: DEMO_EXPECTATIONS.md

This rubric defines the expected verification outcomes for the PROVENANCE Multi-Scenario Demo across all four verification tiers.

## Summary Matrix

| Scenario | Tier | Candidate V1 (Defective) Expected | Candidate V2 (Clean) Expected |
| :--- | :--- | :--- | :--- |
| **Student Management** | T1 | **FAIL** on negative marks (`test_student_negative_scores_rejected`) | **PASS** |
| | T2 | **FAIL** counterexample: `score=-1 => passing=True` | **PASS** (40 examples) |
| | T3-G | Abstracted to state boundary | **PASS** |
| | T3-L | Offline / Requires Provider Key | Offline / Requires Provider Key |
| **Order Management** | T1 | **FAIL** on cancellation (`test_cancelled_orders_cannot_ship`) | **PASS** |
| | T2 | **FAIL** shrunk trace: `['cancel()', 'ship()']` | **PASS** |
| | T3-G | **FAIL** SAT countermodel: `['cancel()', 'ship()']` | **PASS** (UNSAT at K=6) |
| | T3-L | Offline / Requires Provider Key | Offline / Requires Provider Key |
| **Payment Processing**| T1 | **FAIL** on duplicate capture & negative amount | **PASS** |
| | T2 | **FAIL** double capture counterexample | **PASS** |
| | T3-G | **FAIL** SAT countermodel on duplicate capture | **PASS** (UNSAT at K=6) |
| | T3-L | Offline / Requires Provider Key | Offline / Requires Provider Key |
| **Clean Control** | T1 | **PASS** | **PASS** |
| | T2 | **PASS** | **PASS** |
| | T3-G | **PASS** | **PASS** |
| | T3-L | Offline / Requires Provider Key | Offline / Requires Provider Key |

## Overall Run Expectation
- **Candidate V1:** Overall status = `failed`. Multiple distinct invariant violations detected across T1, T2, and T3-G.
- **Candidate V2:** Overall status = `passed`. 0 violations across all active methods.

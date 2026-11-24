# PROVENANCE Multi-Scenario Verification Demo Project

This is an independent, standalone demonstration software project created to exercise the real verification workflow of the PROVENANCE platform.

## Contained Scenarios
1. **Student Management:** Grade calculation and boundary validation.
   - V1: Accepts negative scores, inappropriately passes negative marks.
   - V2: Strictly enforces `0 <= score <= 100`, validates grade boundaries.
2. **Order Management:** State machine transitions.
   - V1: Permits forbidden `ship()` transition after `cancel()`.
   - V2: Strictly rejects invalid transitions with `InvalidStateTransition`.
3. **Payment Processing:** Financial invariants.
   - V1: Accepts non-positive amounts and permits duplicate payment captures.
   - V2: Rejects non-positive amounts and prevents double-capture.
4. **Clean Control:** Monotonically increasing sequence IDs and session integrity.
   - Passes clean across all methods in both V1 and V2.

## Verification Workflow
1. Upload this archive via PROVENANCE UI (`+ UPLOAD ARCHIVE` in Projects Directory).
2. Select Candidate V1 in the Workstation.
3. Click `Run Verification`:
   - T1: Fails on student negative marks, order shipping after cancel, and double capture.
   - T2: Fails with shrunk counterexamples under Hypothesis.
   - T3-G: Fails with SAT countermodel trajectory under Z3.
4. Switch to Candidate V2 in the Workstation dropdown.
5. Click `Run Verification`:
   - All tests and properties pass with 0 defects!

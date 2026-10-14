# PROVENANCE - Verification Methodology

## Active Methods
1. T1 Conventional Testing: Executes candidate test suites using pytest. Evaluates concrete test cases.
2. T2 Property-Based Testing: Uses Hypothesis state-machine strategies to generate random operation sequences. Shrinks failing sequences to minimal counterexamples.
3. T3-G Bounded SMT Verification: Translates discrete transition systems into Z3 formulas with bound depth N=6. Yields SAT countermodels on violation or bounded UNSAT on verification.
4. T3-L LLM-Assisted Formalization: Translates natural language requirements into Z3 logic. Must be verified independently; LLM proposals are never treated as ground truth.

## Reference Mechanism
- Independent Oracle: Executable contract checker asserting behavioral postconditions against candidate classes.

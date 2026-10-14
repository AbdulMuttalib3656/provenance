# PROVENANCE — Authoritative Product Requirements Document (APRD)

## 1. Problem Statement & Mission
AI coding assistants generate code that frequently passes basic unit tests while violating stateful invariants, access boundaries, or business logic.
> **Core Principle**: "AI may help formulate what software should do. Independent verification determines whether the implementation satisfies those requirements within the declared verification scope."

## 2. Target Users
- Software Engineers reviewing AI-generated pull requests.
- QA & Security Engineers testing stateful transitions and RBAC rules.
- Researchers evaluating formal and dynamic verification methods.

## 3. Scope of Active Verification Methods
- **T1 Conventional Testing**: Executes project pytest suites against actual candidate source.
- **T2 Property-Based Testing**: Uses Hypothesis for random sequence generation and shrinking.
- **T3-G Bounded SMT Verification**: Encodes state transition models into Z3 with bounded steps (N=6).
- **T3-L LLM Formalization**: Translates natural-language invariants into Z3 logic, requiring human approval and independent solver validation.
- **Independent Oracle**: Executable reference oracle used for research evaluation, not an active method selector.
- **Explicit Exclusion**: T2-Enhanced Differential Testing is excluded from active Workstation pipelines and active APIs.

## 4. Candidate Lifecycle & Generate Fix
1. Inspect candidate V1 and contract.
2. Execute verification.
3. Review counterexample and failing source line.
4. Generate fix proposal (labeled NOT YET VERIFIED).
5. Accept proposal to create V2.
6. Rerun verification to confirm fault elimination.

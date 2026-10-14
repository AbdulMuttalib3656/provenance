# PROVENANCE

Independent software verification platform for AI-generated software.


## Core Principle
> "A1 may help formulate what software should do. Independent verification determines whether the implementation satisfies those requirements within the declared verification scope."

## Authoritative Verification Methods
- **T1 Conventional Testing<**: Executes project test suites against actual candidate source.
- **T2 Property-Based Testing<**: Uses Hypothesis for random sequence generation and shrinking.
- **T3-G Bounded SMT Verification**: Uses Z3 SMT solver over bounded transition models (N=6).
- **T3-L LLM-Assisted Formalization**: Exploratory natural-language-to-Z3 translator.

[research-only note: T2-Enhanced Differential Testing is an offline research experiment and is excluded from active Workstation methods.]

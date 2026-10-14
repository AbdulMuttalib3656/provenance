# PROVENANCE - System Architecture

## Component Boundaries
- Frontend: Single-page application using vanilla modern JavaScript and modular CSS.
- API Layer: FastAPI application exposing product, custom project, and research endpoints.
- Verification Engine: Modular dispatcher invoking genuine test suites (pytest), property testing (Hypothesis), bounded SMT (Z3), and exploratory formalization (LLM).
- Security Guard: Process sandbox with execution timeouts and path traversal prevention.
- Persistent Storage: SQLite database with append-only verification history.

## Architectural Guarantees
1. Single Entry Point: All API operations flow through backend/src/provenance/api/app.py.
2. Candidate Isolation: Each candidate runs in an isolated subprocess to prevent state leaks.
3. Offline Core: All T1, T2, T3-G, and Oracle verification runs 100% locally without network or API dependencies.

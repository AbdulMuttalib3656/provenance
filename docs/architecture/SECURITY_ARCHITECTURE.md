# PROVENANCE - Security & Isolation Architecture

## Execution Isolation
1. Subprocess Sandboxing: Candidate tests and dynamic property generation run in isolated subprocesses with 60-second timeouts.
2. Path Traversal Defense: File paths are canonicalized and verified to reside strictly within project boundaries.
3. Server-Side Secrets: LLM provider API keys are read server-side only from environment variables and never sent to the browser.
4. Offline Capabilities: Full local verification functions without external connectivity.

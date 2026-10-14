# PROVENANCE - Testing Guide

## Testing Layers
1. Unit Tests: Test isolated components, configuration loading, and data parsers.
2. Workflow Tests: Test candidate V1 failure detection, V2 clean verification, and comparative states.
3. Exclusion Tests: Verify that excluded methods (T2-Enhanced) cannot be invoked via API, CLI, or UI.
4. Security Tests: Test path traversal protections and candidate execution timeouts.

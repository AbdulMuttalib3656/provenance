# PROVENANCE - API Contracts

## Endpoints
- GET /api/product/projects: List all demo and custom projects with readiness and history.
- GET /api/product/projects/{id}: Retrieve detailed project metadata, files, and contracts.
- GET /api/product/projects/{id}/files/{path}: Safely read project source code (traversal guarded).
- POST /api/product/projects/{id}/verify: Execute verification suite (T1, T2, T3-G) on candidate version.
- POST /api/product/projects/{id}/explain: AI explanation of detected invariant failure (offline fallback).
- POST /api/product/projects/{id}/repair: AI patch generation and unified diff (labeled NOT YET VERIFIED).
- POST /api/product/projects/{id}/apply-repair: Apply patch and create new candidate version (V2).
- GET /api/product/projects/{id}/history: Retrieve historical verification runs.

# PROVENANCE - Data Model & Schemas

## 1. Project Entity
- project_id: string (unique slug, e.g., 'order-service')
- name: string
- description: string
- is_custom: boolean
- versions: list of version strings ('1', '2')

## 2. Requirement Contract (provenance.yaml)
- project: { name, version }
- invariants: list of { id, description, expected }
- bounds: dictionary of model exploration bounds

## 3. Verification Run Record
- run_id: string (e.g., 'prod-order-service-8f92ab1c')
- project_id: string
- version: string ('1', '2')
- methods: list of executed methods (['t1', 't2', 't3-g'])
- status: 'fault_detected' | 'no_violations_within_bounds' | 'error'
- method_results: per-method outcome dictionaries
- faults: list of structured diagnostic fault objects with counterexamples
- timestamp: ISO-8601 UTC

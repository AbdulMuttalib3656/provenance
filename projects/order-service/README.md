# Order & Payment Service

A stateful order management service with a behavioral contract verified by PROVENANCE.

## What this demonstrates

This is the **flagship PROVENANCE demo**. V1 has two faulty methods that violate
three contract scenarios; V2 corrects those scenarios. The Workstation:

1. Runs the project T1 suite against the selected source version.
2. Runs four independent, project-local oracle probes.
3. Reports product T2 and T3-G as not run; this service has no Hypothesis
   property harness or supported SMT candidate encoding.
4. Leaves T3-L explicitly exploratory and not run.
5. Presents AI-generated repairs as unverified until re-verification.

## Project layout

```
order-service/
├── src/
│   ├── order_service.py      # V1 — FAULTY (2 methods, 3 scenarios)
│   └── order_service_v2.py   # V2 — Repaired and verified
├── tests/
│   └── test_orders.py        # T1 suite (7 tests)
├── verification/
│   └── oracle.py             # Four independent contract probes
└── provenance.yaml           # Behavioral contract
```

## The faults in V1

### FAULT-01: cancelled_orders_cannot_ship

**Location**: `src/order_service.py`, method `ship()`, line ~57

**Expected behavior**: `ship()` raises `InvalidTransition` when order status is `CANCELLED`.

**Observed behavior**: `ship()` succeeds, setting `status = SHIPPED` on a cancelled order.

**Counterexample**:
```python
svc = OrderService()
order = Order(...)
svc.pay(order)     # CREATED -> PAID
svc.cancel(order)  # PAID -> CANCELLED
svc.ship(order)    # Should raise — but doesn't! status = SHIPPED
```

### ship_requires_payment

The same missing `PAID` precondition also allows a newly created, unpaid order
to ship. T1 and the independent oracle exercise this as a distinct contract
scenario from shipping a cancelled order.

### FAULT-02: payment_cannot_be_captured_twice

**Location**: `src/order_service.py`, method `capture_payment()`, line ~75

**Expected behavior**: `capture_payment()` raises `InvalidTransition` when `payment_status == CAPTURED`.

**Observed behavior**: `capture_payment()` succeeds on an already-captured payment, allowing double-charging.

**Counterexample**:
```python
svc = OrderService()
order = Order(...)
svc.pay(order)             # payment_status = CAPTURED
svc.capture_payment(order) # Should raise — but succeeds! Double-charge possible.
```

## Running the tests

```bash
python -m pytest projects/order-service/tests/test_orders.py
```

The candidate is V1 by default and intentionally fails three regression
scenarios. The Workstation runner selects V1 or V2 explicitly and executes the
same suite against that source version.

## How PROVENANCE detects these

1. **T1**: The seven-test project suite includes regressions for all three
   failing scenarios in V1.
2. **Independent Oracle**: Four specific probes cover the contract invariants;
   three mismatch on V1 and all four pass on V2. This is scenario coverage,
   not exhaustive state-space exploration.
3. **T2/T3-G**: Not run for this object-oriented service in the Workstation.
   Research benchmark figures belong to a separate candidate set and workflow.

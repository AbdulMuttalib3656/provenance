"""Bounded SMT / Z3 Formal Verification Model for Order & Payment Service.

Directly encodes the discrete state-transition semantics of the OrderService
candidate (V1 and V2) and verifies them against the contract invariants:
1. cancelled_orders_cannot_ship: ship() cannot execute when status == CANCELLED.
2. ship_requires_payment: ship() cannot execute when payment_status != CAPTURED.
3. payment_cannot_be_captured_twice: capture_payment() cannot execute when payment_status == CAPTURED.
4. delivered_orders_cannot_be_cancelled: cancel() cannot execute when status == DELIVERED.

Uses Z3 to search for bounded execution sequences violating contract invariants.
Surfaces concrete counterexample models (SAT) for V1 and mathematically
proves absence of counterexamples within the bound (UNSAT) for V2.
"""
from __future__ import annotations
import time
import z3

# Numerical representations for SMT encoding:
# OrderStatus:
# 0: CREATED, 1: PAID, 2: SHIPPED, 3: DELIVERED, 4: CANCELLED, 5: REFUNDED
STATUS_NAMES = {0: "CREATED", 1: "PAID", 2: "SHIPPED", 3: "DELIVERED", 4: "CANCELLED", 5: "REFUNDED"}

# PaymentStatus:
# 0: PENDING, 1: CAPTURED, 2: REFUNDED
PAYMENT_NAMES = {0: "PENDING", 1: "CAPTURED", 2: "REFUNDED"}

# Events:
# 0: pay, 1: ship, 2: deliver, 3: cancel, 4: capture_payment, 5: refund
EVENT_NAMES = {0: "pay", 1: "ship", 2: "deliver", 3: "cancel", 4: "capture_payment", 5: "refund"}


def encode_candidate_transition(s, p, e, version: str = "1"):
    """Encodes the state update and precondition guard of candidate version."""
    # Common transitions:
    pay_cond = (s == 0)
    pay_s = 1
    pay_p = 1

    deliv_cond = (s == 2)
    deliv_s = 3
    deliv_p = p

    canc_cond = z3.Or(s == 0, s == 1)
    canc_s = 4
    canc_p = p

    ref_cond = (s == 4)
    ref_s = 5
    ref_p = 2

    if str(version) == "2":
        # V2: Corrected preconditions
        ship_cond = (s == 1)               # Correct guard: requires status == PAID
        ship_s = 2
        ship_p = p

        cap_cond = (p == 0)                # Correct guard: requires payment_status == PENDING
        cap_s = s
        cap_p = 1
    else:
        # V1: Faulty candidate implementation
        ship_cond = (s != 3)               # BUG: only checks status != DELIVERED; misses PAID guard
        ship_s = 2
        ship_p = p

        cap_cond = z3.BoolVal(True)        # BUG: unconditional capture, allows second capture
        cap_s = s
        cap_p = 1

    # Precondition validation for chosen event
    valid = z3.If(e == 0, pay_cond,
            z3.If(e == 1, ship_cond,
            z3.If(e == 2, deliv_cond,
            z3.If(e == 3, canc_cond,
            z3.If(e == 4, cap_cond,
            z3.If(e == 5, ref_cond, z3.BoolVal(False)))))))

    # Post-state computation
    s_next = z3.If(e == 0, pay_s,
             z3.If(e == 1, ship_s,
             z3.If(e == 2, deliv_s,
             z3.If(e == 3, canc_s,
             z3.If(e == 4, cap_s,
             z3.If(e == 5, ref_s, s))))))

    p_next = z3.If(e == 0, pay_p,
             z3.If(e == 1, ship_p,
             z3.If(e == 2, deliv_p,
             z3.If(e == 3, canc_p,
             z3.If(e == 4, cap_p,
             z3.If(e == 5, ref_p, p))))))

    return s_next, p_next, valid


def verify_order_service_smt(version: str = "1", max_steps: int = 6, timeout_ms: int = 10000) -> dict:
    """Run Z3 bounded SMT solver on OrderService candidate."""
    if str(version).lower().lstrip("v") not in ("1", "2"):
        # This hand-written model only encodes V1 and V2. Any other version would be
        # silently modelled as V1, so report that no model exists for it.
        return {
            "unsupported": True,
            "message": f"No SMT transition model is encoded for candidate version {version}; only V1 and V2 are modelled.",
        }
    t0 = time.perf_counter()
    solver = z3.Solver()
    solver.set("timeout", timeout_ms)

    s_vars = [z3.Int(f"status_{i}") for i in range(max_steps + 1)]
    p_vars = [z3.Int(f"payment_{i}") for i in range(max_steps + 1)]
    e_vars = [z3.Int(f"event_{i}") for i in range(max_steps)]
    v_vars = [z3.Bool(f"valid_{i}") for i in range(max_steps)]

    # Initial state: CREATED (0), PENDING (0)
    solver.add(s_vars[0] == 0)
    solver.add(p_vars[0] == 0)

    # Encode transitions along bounded sequence
    for i in range(max_steps):
        solver.add(z3.And(e_vars[i] >= 0, e_vars[i] <= 5))
        s_next, p_next, valid = encode_candidate_transition(s_vars[i], p_vars[i], e_vars[i], version=version)
        v_vars[i] = valid
        solver.add(z3.Implies(valid, z3.And(s_vars[i + 1] == s_next, p_vars[i + 1] == p_next)))
        solver.add(z3.Implies(z3.Not(valid), z3.And(s_vars[i + 1] == s_vars[i], p_vars[i + 1] == p_vars[i])))

    # Violation clauses for each named contract invariant:
    # 1. cancelled_orders_cannot_ship: event 1 (ship) executed while status is 4 (CANCELLED)
    # 2. ship_requires_payment: event 1 (ship) executed while payment is not 1 (CAPTURED)
    # 3. payment_cannot_be_captured_twice: event 4 (capture_payment) executed while payment is already 1 (CAPTURED)
    # 4. delivered_orders_cannot_be_cancelled: event 3 (cancel) executed while status is 3 (DELIVERED)

    invariant_violations = {
        "cancelled_orders_cannot_ship": [
            z3.And(v_vars[i], e_vars[i] == 1, s_vars[i] == 4) for i in range(max_steps)
        ],
        "ship_requires_payment": [
            z3.And(v_vars[i], e_vars[i] == 1, p_vars[i] != 1) for i in range(max_steps)
        ],
        "payment_cannot_be_captured_twice": [
            z3.And(v_vars[i], e_vars[i] == 4, p_vars[i] == 1) for i in range(max_steps)
        ],
        "delivered_orders_cannot_be_cancelled": [
            z3.And(v_vars[i], e_vars[i] == 3, s_vars[i] == 3) for i in range(max_steps)
        ]
    }

    # Search for any invariant violation
    disjunctive_violations = []
    for inv_id, clauses in invariant_violations.items():
        disjunctive_violations.extend(clauses)

    solver.push()
    solver.add(z3.Or(disjunctive_violations))
    check_result = solver.check()

    if check_result == z3.sat:
        model = solver.model()
        # Find which step and invariant failed
        active_violation = None
        failing_step_idx = 0
        for inv_id, clauses in invariant_violations.items():
            for idx, c in enumerate(clauses):
                if z3.is_true(model.eval(c)):
                    active_violation = inv_id
                    failing_step_idx = idx
                    break
            if active_violation:
                break

        # Reconstruct counterexample event trace
        trace = []
        for i in range(failing_step_idx + 1):
            if z3.is_true(model.eval(v_vars[i])):
                e_int = model.eval(e_vars[i]).as_long()
                trace.append(f"{EVENT_NAMES.get(e_int, 'unknown')}()")

        runtime_s = time.perf_counter() - t0
        return {
            "method": "t3-g",
            "solver": "Z3",
            "solver_status": "sat",
            "status": "violation_found",
            "bounds": {"states": 6, "events": 6, "max_sequence_length": max_steps},
            "violating_invariant": active_violation or "contract_invariant_violation",
            "counterexample": {
                "sequence": trace,
                "solver_model": {
                    "failing_event": EVENT_NAMES.get(model.eval(e_vars[failing_step_idx]).as_long()),
                    "pre_status": STATUS_NAMES.get(model.eval(s_vars[failing_step_idx]).as_long()),
                    "pre_payment": PAYMENT_NAMES.get(model.eval(p_vars[failing_step_idx]).as_long()),
                }
            },
            "runtime_s": runtime_s
        }
    elif check_result == z3.unsat:
        runtime_s = time.perf_counter() - t0
        return {
            "method": "t3-g",
            "solver": "Z3",
            "solver_status": "unsat",
            "status": "no_violation",
            "bounds": {"states": 6, "events": 6, "max_sequence_length": max_steps},
            "counterexample": None,
            "runtime_s": runtime_s
        }
    else:
        return {
            "method": "t3-g",
            "solver": "Z3",
            "solver_status": "unknown",
            "status": "unknown",
            "error": "Solver returned unknown or timed out",
            "runtime_s": time.perf_counter() - t0
        }

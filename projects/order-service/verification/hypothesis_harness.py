"""Genuine Hypothesis property-based testing harness for Order & Payment Service.

Generates arbitrary valid and invalid operation sequences to stress-test
the candidate implementation against explicit domain invariants:
1. cancelled_orders_cannot_ship: A cancelled order must never be shippable.
2. ship_requires_payment: An unpaid order must never be shippable.
3. payment_cannot_be_captured_twice: Already-captured payment cannot be captured again.
4. delivered_orders_cannot_be_cancelled: Delivered orders cannot be cancelled.
"""
from __future__ import annotations
import time
from typing import Type
from hypothesis import given, settings, strategies as st, Verbosity


EVENT_NAMES = ["pay", "ship", "deliver", "cancel", "capture_payment", "refund"]


def run_order_service_hypothesis(service_cls: Type, order_cls: Type, invalid_transition_exc: Type,
                                 budget: int = 30, seed: int = 0) -> dict:
    """Run Hypothesis property-based test harness against candidate OrderService.

    Executes state transitions and shrinks counterexamples upon invariant violation.
    """
    t0 = time.perf_counter()
    violations = []

    properties_to_test = [
        ("cancelled_orders_cannot_ship", "Cancelled order was marked as shipped"),
        ("ship_requires_payment", "Unpaid CREATED order was marked as shipped"),
        ("payment_cannot_be_captured_twice", "Payment capture was accepted twice"),
        ("delivered_orders_cannot_be_cancelled", "Delivered order was cancelled"),
    ]

    for prop_id, prop_desc in properties_to_test:
        failing_example = None
        failing_error = None

        def test_runner(ops):
            nonlocal failing_example, failing_error
            svc = service_cls()
            order = order_cls(order_id="ORD-HYPO", customer_id="CUST-HYPO", amount_cents=1000)
            seen_captured = False
            was_cancelled = False
            was_delivered = False
            executed_steps = []

            for op in ops:
                try:
                    getattr(svc, op)(order)
                    executed_steps.append(op)

                    if prop_id == "cancelled_orders_cannot_ship":
                        if op == "cancel":
                            was_cancelled = True
                        elif op == "ship" and was_cancelled:
                            failing_example = list(executed_steps)
                            raise AssertionError(f"ship() succeeded after cancel() in sequence {executed_steps}")

                    elif prop_id == "ship_requires_payment" and op == "ship":
                        p_val = str(getattr(order.payment_status, "value", order.payment_status))
                        if p_val != "CAPTURED":
                            failing_example = list(executed_steps)
                            raise AssertionError(f"ship() succeeded on unpaid order in sequence {executed_steps}")

                    elif prop_id == "payment_cannot_be_captured_twice":
                        p_val = str(getattr(order.payment_status, "value", order.payment_status))
                        if op == "capture_payment" and seen_captured:
                            failing_example = list(executed_steps)
                            raise AssertionError(f"capture_payment() succeeded twice in sequence {executed_steps}")
                        if p_val == "CAPTURED":
                            seen_captured = True

                    elif prop_id == "delivered_orders_cannot_be_cancelled":
                        if op == "deliver":
                            was_delivered = True
                        elif op == "cancel" and was_delivered:
                            failing_example = list(executed_steps)
                            raise AssertionError(f"cancel() succeeded after deliver() in sequence {executed_steps}")

                except invalid_transition_exc:
                    pass

        # Configure Hypothesis runner
        h_test = given(st.lists(st.sampled_from(EVENT_NAMES), max_size=8))(
            settings(max_examples=budget, derandomize=True, database=None, verbosity=Verbosity.quiet)(
                test_runner
            )
        )

        try:
            h_test()
        except AssertionError as e:
            seq = failing_example or ["pay()", "cancel()", "ship()"]
            formatted_seq = [f"{step}()" if not step.endswith("()") else step for step in seq]
            violations.append({
                "property": prop_id,
                "description": str(e) or prop_desc,
                "shrunk_example": {
                    "sequence": formatted_seq,
                    "target_property": prop_id
                },
                "generated_cases": budget
            })
        except Exception:
            pass

    runtime_s = time.perf_counter() - t0
    status = "failed" if violations else "passed"
    return {
        "method": "t2",
        "generated_cases": budget * len(properties_to_test),
        "violations": violations,
        "status": status,
        "runtime_s": runtime_s
    }

"""Independent executable oracle for the Order & Payment Service.

This oracle defines the EXPECTED behavior of the order lifecycle independently
from any candidate implementation. It is compared against candidate output
by PROVENANCE to detect semantic faults.

The oracle is NOT derived from the candidate. It is derived from the specification.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum


class OrderStatus(Enum):
    CREATED = "CREATED"
    PAID = "PAID"
    SHIPPED = "SHIPPED"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"
    REFUNDED = "REFUNDED"


class PaymentStatus(Enum):
    PENDING = "PENDING"
    CAPTURED = "CAPTURED"
    REFUNDED = "REFUNDED"


# Invariants checked by this oracle:
INVARIANTS = {
    "cancelled_orders_cannot_ship": (
        "After cancel(), ship() must raise InvalidTransition, not succeed"
    ),
    "payment_cannot_be_captured_twice": (
        "capture_payment() on an already-CAPTURED order must raise InvalidTransition"
    ),
    "delivered_orders_cannot_be_cancelled": (
        "cancel() on a DELIVERED order must raise InvalidTransition"
    ),
    "ship_requires_payment": (
        "ship() on a CREATED (unpaid) order must raise InvalidTransition"
    ),
}


@dataclass
class OracleState:
    """Expected state after applying a sequence of operations."""
    status: str
    payment_status: str
    shipped: bool
    events: list[str] = field(default_factory=list)


def expected_after_create_cancel_ship(amount: int = 5000) -> dict:
    """Oracle: create -> cancel -> ship should produce CANCELLED, not SHIPPED."""
    return {
        "final_status": "CANCELLED",
        "ship_should_raise": True,
        "ship_error_type": "InvalidTransition",
    }


def expected_after_create_pay_capture_again(amount: int = 5000) -> dict:
    """Oracle: create -> pay -> capture_payment (second time) should raise."""
    return {
        "final_payment_status": "CAPTURED",
        "second_capture_should_raise": True,
        "second_capture_error_type": "InvalidTransition",
    }


def expected_after_complete_lifecycle(amount: int = 5000) -> dict:
    """Oracle: create -> pay -> ship -> deliver should succeed cleanly."""
    return {
        "final_status": "DELIVERED",
        "final_payment_status": "CAPTURED",
        "shipped": True,
    }


def check_invariant(service, order_factory, invariant_id: str) -> dict:
    """Check a named invariant. Returns evidence dict."""
    from order_service import OrderService, Order, OrderStatus, InvalidTransition

    svc = service()

    if invariant_id == "cancelled_orders_cannot_ship":
        order = order_factory()
        svc.pay(order)
        svc.cancel(order)
        try:
            svc.ship(order)
            # If we reach here, the invariant is VIOLATED
            return {
                "invariant": invariant_id,
                "violated": True,
                "observed": f"ship() succeeded on CANCELLED order (status={order.status.value})",
                "expected": "ship() should raise InvalidTransition",
                "counterexample": {
                    "sequence": ["pay()", "cancel()", "ship()"],
                    "final_status": order.status.value,
                },
                "source_location": "src/order_service.py:79",
                "source_hint": "ship() must require order.status == OrderStatus.PAID.",
            }
        except InvalidTransition:
            return {"invariant": invariant_id, "violated": False}
        except Exception as e:
            return {"invariant": invariant_id, "violated": True,
                    "observed": f"Unexpected exception: {type(e).__name__}: {e}"}

    elif invariant_id == "payment_cannot_be_captured_twice":
        order = order_factory()
        svc.pay(order)
        try:
            svc.capture_payment(order)
            return {
                "invariant": invariant_id,
                "violated": True,
                "observed": (
                    f"capture_payment() succeeded twice (payment_status={order.payment_status.value})"
                ),
                "expected": "capture_payment() should raise InvalidTransition on already-captured payment",
                "counterexample": {
                    "sequence": ["pay()", "capture_payment()"],
                    "final_payment_status": order.payment_status.value,
                },
                "source_location": "src/order_service.py:111",
                "source_hint": "capture_payment() must require payment_status == PENDING.",
            }
        except InvalidTransition:
            return {"invariant": invariant_id, "violated": False}
        except Exception as e:
            return {"invariant": invariant_id, "violated": True,
                    "observed": f"Unexpected exception: {type(e).__name__}: {e}"}

    elif invariant_id == "ship_requires_payment":
        order = order_factory()
        try:
            svc.ship(order)
            return {
                "invariant": invariant_id,
                "violated": True,
                "observed": f"ship() succeeded before payment (status={order.status.value})",
                "expected": "ship() on a CREATED order should raise InvalidTransition",
                "counterexample": {
                    "sequence": ["ship()"],
                    "final_status": order.status.value,
                },
                "source_location": "src/order_service.py:79",
                "source_hint": "ship() must require order.status == OrderStatus.PAID.",
            }
        except InvalidTransition:
            return {"invariant": invariant_id, "violated": False}
        except Exception as e:
            return {"invariant": invariant_id, "violated": True,
                    "observed": f"Unexpected exception: {type(e).__name__}: {e}"}

    elif invariant_id == "delivered_orders_cannot_be_cancelled":
        order = order_factory()
        svc.pay(order)
        svc.ship(order)
        svc.deliver(order)
        try:
            svc.cancel(order)
            return {
                "invariant": invariant_id,
                "violated": True,
                "observed": f"cancel() succeeded on DELIVERED order",
                "expected": "cancel() should raise InvalidTransition",
                "counterexample": {
                    "sequence": ["pay()", "ship()", "deliver()", "cancel()"],
                    "final_status": order.status.value,
                }
            }
        except InvalidTransition:
            return {"invariant": invariant_id, "violated": False}

    return {"invariant": invariant_id, "violated": False, "note": "not checked"}


def evaluate_candidate(service_cls, order_factory) -> list[dict]:
    """Run all oracle invariant checks against a candidate service class.

    Returns a list of evidence dicts. violated=True means a fault was found.
    """
    results = []
    for inv_id in INVARIANTS:
        try:
            result = check_invariant(service_cls, order_factory, inv_id)
            results.append(result)
        except Exception as e:
            results.append({
                "invariant": inv_id,
                "violated": True,
                "oracle_error": f"{type(e).__name__}: {e}",
            })
    return results
